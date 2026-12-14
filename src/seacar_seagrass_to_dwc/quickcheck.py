"""DarwinCore_quickCheck, reproduced on the archive tables.

The web checker (https://mathewbiddle.github.io/DarwinCore_quickCheck/,
DwC_check.py) prints a two-column table of check name and a ✅ / ⚠️ / ❌ message,
then a "Summary of Loaded DataFrames" (rows, columns and
``describe(include='all').T`` per table). This module runs the same checks with
the same names and messages, so the report section reads like the web output.

Two more rows come from the project's notebook rather than its web page: the
one-to-many table merge (check_merge_tables, commented out on the web page) and
the Darwin Core term check (check_all_columns). Our versions of those live in
qc.check_flatten / qc.check_terms and keep their detail tables.

Tables are read the way the web page reads its CSV uploads: every value a
string, empty cells missing.
"""
from __future__ import annotations

from pathlib import Path
from urllib.parse import quote

import pandas as pd

from . import qc

SOURCE_URL = "https://mathewbiddle.github.io/DarwinCore_quickCheck/"
WORMS_BY_NAME = "https://www.marinespecies.org/rest/AphiaRecordsByName/{}?like=true&marine_only=true"

REQUIRED = {
    "event": ["eventID", "eventDate", "decimalLatitude", "decimalLongitude",
              "countryCode", "geodeticDatum"],
    "occurrence": ["occurrenceID", "scientificName", "basisOfRecord", "occurrenceStatus"],
    "emof": ["eventID", "occurrenceID", "measurementValue", "measurementType", "measurementUnit"],
}
TABLE_LABELS = {"event": "Event", "occurrence": "Occurrence", "emof": "EMOF"}
SUMMARY_TOP_CHARS = 120
# Added to the web checker's describe() table for all-numeric columns, to spot outliers.
SUMMARY_QUANTILES = [0.05, 0.25, 0.5, 0.75, 0.95]


def _as_uploaded(frame: pd.DataFrame) -> pd.DataFrame:
    """What the web page sees: strings, with empty cells as missing values."""
    return frame.astype(str).replace("", pd.NA)


def _status(message: str) -> str:
    for prefix, status in [("✅", "pass"), ("⚠️", "warn"), ("❌", "fail"), ("⏭️", "skip")]:
        if message.lstrip().startswith(prefix):
            return status
    return "warn"


def _row(check_id: str, check: str, message: str | list[str]) -> dict:
    messages = message if isinstance(message, list) else [message]
    status = qc._worst(*(_status(m) for m in messages)) if messages else "pass"
    if messages and all(_status(m) == "skip" for m in messages):
        status = "skip"
    return {"id": check_id, "check": check, "status": status, "messages": messages}


# --------------------------------------------------------------------------- checks

def required_columns(df: pd.DataFrame, table: str) -> str:
    missing = sorted(set(REQUIRED[table]).difference(df.columns))
    if missing:
        return f"❌ Failed! Missing required DwC {missing} columns."
    return "✅ Passed required columns!"


def duplicates(df: pd.DataFrame, key: str) -> str:
    ids = df[key]
    dupes = ids[ids.duplicated()].unique().tolist()
    if dupes:
        return f"❌ Duplicate {key}s found: {dupes[:20]}" + (" …" if len(dupes) > 20 else "")
    return f"✅ No duplicate {key}s!"


def null_values(df: pd.DataFrame) -> str:
    missing = df.columns[df.isna().any()].to_list()
    if missing:
        return f"⚠️  Columns {missing} have missing values."
    return "✅ Passed null values check!"


def coordinate(df: pd.DataFrame, column: str, limit: int) -> str:
    if column not in df.columns:
        return f"⚠️  Cannot find `{column}` column."
    values = pd.to_numeric(df[column], errors="coerce")
    invalid = df.index[values.isna() | (values <= -limit) | (values >= limit)].tolist()
    if invalid:
        rows = invalid[:20]
        return (f"❌ Invalid `{column}` values detected. {rows}"
                + (f" … ({len(invalid)} rows)" if len(invalid) > 20 else ""))
    return f"✅ Passed `{column}` bounds!"


def depth_consistency(df: pd.DataFrame) -> str:
    if not {"minimumDepthInMeters", "maximumDepthInMeters"}.issubset(df.columns):
        return "⚠️  No depth information found (minimumDepthInMeters/maximumDepthInMeters)."
    low = pd.to_numeric(df["minimumDepthInMeters"], errors="coerce")
    high = pd.to_numeric(df["maximumDepthInMeters"], errors="coerce")
    problems = []
    for column, values in [("minimumDepthInMeters", low), ("maximumDepthInMeters", high)]:
        bad = df[column].notna() & values.isna()
        if bad.any():
            problems.append(f"⚠️  Non-numeric values in {column}, rows {df.index[bad].tolist()[:20]}")
    illogical = low > high
    if illogical.any():
        problems.append(f"❌ minimumDepthInMeters > maximumDepthInMeters, rows "
                        f"{df.index[illogical].tolist()[:20]}")
    return "\n".join(problems) if problems else "✅ Passed depth consistency test!"


def _lookup_name(name: str, cache: dict) -> dict | None:
    """WoRMS AphiaRecordsByName (like, marine only), cached. None when unreachable."""
    names = cache.setdefault("worms_names", {})
    if name not in names:
        try:
            records = qc._get_json(WORMS_BY_NAME.format(quote(name)))
        except Exception as exc:
            if "400" not in str(exc):
                return None  # offline or server trouble: do not cache
            names[name] = {"status_code": 400}
        else:
            if records is None:  # 204: no marine name matches
                names[name] = {"status_code": 204}
                return names[name]
            names[name] = {"status_code": 200, "records": [
                {k: r.get(k) for k in ("scientificname", "status", "valid_name", "url")}
                for r in (records or [])
            ]}
    return names[name]


def scientific_names(df: pd.DataFrame, cache: dict, lookups: bool) -> list[str]:
    """The web check: each distinct scientificName against WoRMS by name.
    Returns the problem messages; an empty list means every name passed."""
    if "scientificName" not in df.columns:
        return ["⚠️  Missing the `scientificName` column!"]
    if not lookups:
        return ["⏭️ WoRMS lookups disabled; scientific names not checked."]
    messages = []
    for name in sorted(set(df["scientificName"].dropna())):
        found = _lookup_name(name, cache)
        if found is None:
            return ["⏭️ WoRMS not reachable; scientific names not checked."]
        if found["status_code"] != 200 or not found.get("records"):
            messages.append(f"⚠️  response.status_code={found['status_code']} for name='{name}'.")
            continue
        records = found["records"]
        unique = (f"⚠️  Found more than 1 match for name='{name}', selecting the first one"
                  if len(records) > 1 else f"Found 1 match for name='{name}'")
        first = records[0]
        if first["status"] != "accepted":
            messages.append(f"{unique}\n⚠️  Taxon result['status']='{first['status']}'. "
                            f"Accepted name: result['valid_name']='{first['valid_name']}', "
                            f"result['url']='{first['url']}'")
    return messages


# --------------------------------------------------------------------------- summary

def _numeric_stats(values: pd.Series) -> dict | None:
    """min, 5/25/50/75/95 % quantiles and max when every present value is a number."""
    present = values.dropna()
    numbers = pd.to_numeric(present, errors="coerce")
    if present.empty or numbers.isna().any():
        return None
    q = numbers.quantile(SUMMARY_QUANTILES)
    return {"min": float(numbers.min()),
            **{f"{int(k * 100)}%": round(float(v), 6) for k, v in q.items()},
            "max": float(numbers.max())}


def dataframe_summary(df: pd.DataFrame, label: str) -> dict:
    """'Summary of Loaded DataFrames': shape plus describe(include='all').T, and
    min / quantiles / max for numeric columns (the web table has no numeric stats
    because it reads every value as text)."""
    described = df.describe(include="all").T if len(df.columns) else pd.DataFrame()
    rows = []
    for column, stats in described.iterrows():
        top = stats.get("top")
        rows.append({
            "column": column,
            "count": int(stats["count"]),
            "unique": int(stats["unique"]) if pd.notna(stats.get("unique")) else None,
            "top": None if pd.isna(top) else str(top)[:SUMMARY_TOP_CHARS],
            "freq": int(stats["freq"]) if pd.notna(stats.get("freq")) else None,
            "numeric": _numeric_stats(df[column]),
        })
    return {"name": label, "rows": int(df.shape[0]), "columns": int(df.shape[1]), "describe": rows}


# --------------------------------------------------------------------------- entry

def run(tables: dict[str, pd.DataFrame], cache_path: Path | None = None,
        lookups: bool = True, meta_path: Path | None = None) -> dict:
    cache = qc._load_cache(cache_path)
    event, occurrence, emof = (_as_uploaded(tables[k]) for k in ("event", "occurrence", "emof"))

    merge = qc.check_flatten(tables)
    terms = qc.check_terms(meta_path, cache, lookups)
    prefix = {"pass": "✅", "warn": "⚠️ ", "fail": "❌", "skip": "⏭️"}
    names = scientific_names(occurrence, cache, lookups)
    rows = [
        _row("event_required", "Required columns", required_columns(event, "event")),
        _row("event_dupes", "Duplicate eventIDs", duplicates(event, "eventID")),
        _row("occurrence_required", "Required occur columns", required_columns(occurrence, "occurrence")),
        _row("occurrence_dupes", "Duplicate occurrenceIDs", duplicates(occurrence, "occurrenceID")),
        _row("emof_required", "Required emof columns", required_columns(emof, "emof")),
        _row("event_nulls", "Check event null values", null_values(event)),
        _row("occurrence_nulls", "Check occurrence null values", null_values(occurrence)),
        _row("emof_nulls", "Check emof null values", null_values(emof)),
        _row("latitude", "Check latitude", coordinate(event, "decimalLatitude", 90)),
        _row("longitude", "Check longitude", coordinate(event, "decimalLongitude", 180)),
        _row("depth", "Check depth consistency", depth_consistency(event)),
        _row("scientific_names", "Check scientific names",
             names or "✅ All scientific names are valid"),
        _row("merge", "Merge tables", f"{prefix[merge['status']]} {merge['summary']}"),
        _row("terms", "Check Darwin Core terms", f"{prefix[terms['status']]} {terms['summary']}"),
    ]
    if lookups:
        qc._save_cache(cache_path, cache)

    statuses = [r["status"] for r in rows if r["status"] != "skip"]
    return {
        "source": SOURCE_URL,
        "results": rows,
        "status": qc._worst(*statuses) if statuses else "skip",
        "merge": merge,
        "terms": terms,
        "dataframes": [dataframe_summary(frame, TABLE_LABELS[key])
                       for key, frame in [("event", event), ("occurrence", occurrence),
                                          ("emof", emof)]],
    }
