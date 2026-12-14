"""Shared building blocks for SEACAR SAV (seagrass) transforms.

Every SEACAR SAV export has the same 50 columns (the Col_SAV sheet of
SEACAR_Metadata.xlsx), the same species reference (Ref_Species) and the same
parameter ids. This module does the parts that are the same for every dataset,
so a dataset's ``transform.py`` only states its own choices: metadata, the
sampling protocol, which column identifies a sample, which parameters to map,
and any real quirk.

A transform reads like this::

    from seacar_seagrass_to_dwc import sav

    def main(argv=None):
        args = sav.parse_args(argv)
        source = sav.load(args.input_dir)
        rows = sav.prepare(source, sample_columns=["QuadIdentifier"])
        events = sav.events(rows, sampling_protocol=SAMPLING_PROTOCOL)
        occurrences = sav.occurrences(rows, source)
        emof = sav.measurements(rows, {"21": sav.braun_blanquet})
        sav.write(args.output_dir, source, rows, events, occurrences, emof,
                  DATASET, [sav.BRAUN_BLANQUET_PARAMETER, sav.PRESENCE_ABSENCE_PARAMETER])

Rules follow docs/dwc-target.md: keys, Braun-Blanquet midpoints, the seagrass
EOV vocabulary, short remarks. Nothing here touches the network.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Callable

import pandas as pd

from .contract import EMOF_COLUMNS as _EMOF_CORE, EVENT_COLUMNS, OCCURRENCE_COLUMNS
from .parse import REQUIRED_COLUMNS
from .taxonomy import load_species_reference, worms_query_name

NAMESPACE = "urn:seacar"
EMOF_COLUMNS = _EMOF_CORE + ["measurementAccuracy"]
HABITAT = "Submerged Aquatic Vegetation"
QUAD_SIZE_UNIT = "square metre"
UNIT_PERCENT = "Percent"  # GOOS seagrass EOV dictionary spelling

# Exact duplicates: rows identical on all of these are one reading reported twice.
DEDUPE_KEY = ["ProgramID", "LocationID", "SampleDate", "QuadIdentifier", "SiteIdentifier",
              "SpeciesID", "ParameterID", "ResultValue"]

PARAM_BRAUN_BLANQUET = "21"
PARAM_PERCENT_COVER = "24"
PARAM_PRESENCE_ABSENCE = "69"

# SEACAR's "No grass in quadrat" code: always 0, says nothing a cover row would
# not; noted on the event instead of becoming a measurement.
NO_GRASS = "3681"

# Braun-Blanquet midpoints (docs/dwc-target.md). measurementAccuracy is half the
# class range; classes 0.1 / 0.5 ("solitary" / "few") have no stated range.
BB_MIDPOINT = {0.0: 0.0, 0.1: 0.1, 0.5: 0.5, 1.0: 2.5, 2.0: 15.0, 3.0: 38.0, 4.0: 63.0, 5.0: 88.0}
BB_ACCURACY = {1.0: 2.5, 2.0: 10.0, 3.0: 12.5, 4.0: 12.5, 5.0: 12.5}
BB_METHOD = ("Braun-Blanquet cover-abundance scale; midpoint percentCover conversion "
             "(raw class kept in measurementRemarks)")
PERCENT_COVER_METHOD = "numeric percent-cover estimate"


# --------------------------------------------------------------------------- values

def clean(value) -> str:
    """A cell as a trimmed string; missing, NaN and NULL become ''."""
    if value is None:
        return ""
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    text = " ".join(str(value).split())
    return "" if text.lower() in ("nan", "none", "null", "<na>") else text


def number(value) -> str:
    """A number without trailing zeros ('.2500' -> '0.25', '1.000' -> '1');
    non-numbers are returned cleaned."""
    text = clean(value)
    try:
        f = float(text)
    except ValueError:
        return text
    if f != f:
        return ""
    return str(int(f)) if f == int(f) else repr(f)


def _float(value) -> float | None:
    try:
        return float(clean(value))
    except ValueError:
        return None


def area_name(name: str) -> str:
    """Managed-area name without SEACAR's 'NN - ' id prefixes ('15 - A/26 - B' -> 'A/B')."""
    parts = [re.sub(r"^\s*\d+\s*-\s*", "", p).strip() for p in clean(name).split("/")]
    return "/".join(p for p in parts if p)


def cover_type(row) -> str:
    """Seagrass EOV measurementType: macroalgaeCover for SpeciesGroup1 Macroalgae, else percentCover."""
    return "macroalgaeCover" if clean(row.get("SpeciesGroup1")).lower() == "macroalgae" else "percentCover"


# --------------------------------------------------------------------------- input

def parse_args(argv=None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="Deterministic, offline SEACAR SAV -> Darwin Core transform.")
    ap.add_argument("--input-dir", required=True, type=Path)
    ap.add_argument("--output-dir", required=True, type=Path)
    return ap.parse_args(argv)


def _find(input_dir: Path, suffix: str, hint: str) -> Path:
    files = sorted(p for p in input_dir.iterdir() if p.suffix.lower() == suffix)
    if not files:
        raise FileNotFoundError(f"no {suffix} file in {input_dir}")
    return next((p for p in files if hint in p.name.lower()), files[0])


def _worms_cache(input_dir: Path) -> Path:
    for path in [input_dir / "worms_lsids.json",
                 input_dir.parent.parent / "profile" / input_dir.name / "worms_lsids.json"]:
        if path.is_file():
            return path
    raise FileNotFoundError(f"worms_lsids.json not found for {input_dir}")


def load(input_dir: Path) -> dict:
    """Read the export, Ref_Species and the WoRMS cache.

    Drops rows without a date, exact duplicates (DEDUPE_KEY) and rows SEACAR
    excluded (Include != 1), counting each. Every value is a cleaned string."""
    input_dir = Path(input_dir)
    txt, xlsx = _find(input_dir, ".txt", "sav"), _find(input_dir, ".xlsx", "metadata")
    df = pd.read_csv(txt, sep="|", encoding="utf-8-sig", dtype=str, keep_default_na=False)
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"{txt}: missing expected columns {missing}")
    df = df.apply(lambda column: column.map(clean))
    total = len(df)

    dates = pd.to_datetime(df["SampleDate"], errors="coerce")
    no_date = int(dates.isna().sum())
    df = df[dates.notna()].assign(_date=dates[dates.notna()].dt.strftime("%Y-%m-%d"))
    before = len(df)
    df = df.drop_duplicates(subset=[c for c in DEDUPE_KEY if c in df.columns])
    duplicates = before - len(df)
    excluded = df["Include"].ne("1")
    df = df[~excluded].reset_index(drop=True)

    worms_path = _worms_cache(input_dir)
    return {
        "rows": df,
        "species": load_species_reference(xlsx),
        "worms": json.loads(worms_path.read_text(encoding="utf-8")),
        "files": [txt.name, xlsx.name, worms_path.name],
        "exclusions": [
            {"reason": "missing_or_unparseable_date", "count": no_date},
            {"reason": "exact_duplicate_source_rows", "count": int(duplicates),
             "detail": "identical on " + ", ".join(DEDUPE_KEY) + "; first kept"},
            {"reason": "include_flag_excluded", "count": int(excluded.sum()),
             "detail": "Include != 1 (excluded by SEACAR QA)"},
        ],
        "source_rows": int(total),
    }


def taxon(source: dict, species_id: str) -> dict:
    """Ref_Species row for a SpeciesID as cleaned strings, plus is_taxon/higherRank."""
    try:
        row = source["species"].loc[int(species_id)]
    except (KeyError, ValueError):
        return {"is_taxon": False, "higherRank": False}
    out = {k: clean(v) for k, v in row.items() if k not in ("is_taxon", "higherRank")}
    out["is_taxon"], out["higherRank"] = bool(row["is_taxon"]), bool(row["higherRank"])
    return out


def prepare(source: dict, sample_columns: list[str]) -> pd.DataFrame:
    """Add the event key and taxon flag to every row.

    One event = one sample at one station on one date:
    ``urn:seacar:event:<ProgramID>:<ProgramLocationID>:<date>:<sample>``, where
    the sample is the first filled column of ``sample_columns`` (usually
    QuadIdentifier)."""
    rows = source["rows"].copy()
    sample = rows[sample_columns].replace("", pd.NA).bfill(axis=1).iloc[:, 0].fillna("")
    rows["_event_id"] = (NAMESPACE + ":event:" + rows["ProgramID"] + ":" + rows["ProgramLocationID"]
                         + ":" + rows["_date"] + ":" + sample)
    taxa = {sid: taxon(source, sid) for sid in rows["SpeciesID"].unique()}
    rows["_is_taxon"] = rows["SpeciesID"].map(lambda sid: taxa[sid]["is_taxon"])
    return rows


def _qaqc(row) -> str:
    text = clean(row.get("SEACAR_QAQC_Description")) or clean(row.get("SEACAR_QAQCFlagCode"))
    return f"QAQC {text}" if text else ""


# --------------------------------------------------------------------------- tables

def events(rows: pd.DataFrame, sampling_protocol: str) -> pd.DataFrame:
    """One row per event: date, place, quadrat size, short remarks."""
    out = []
    for event_id, group in rows.groupby("_event_id", sort=True):
        first = group.iloc[0]
        station, site, quadrat = first["ProgramLocationID"], first["SiteIdentifier"], first["QuadIdentifier"]
        lat, lon = number(first["OriginalLatitude"]), number(first["OriginalLongitude"])
        has_coords = bool(lat and lon)
        flags = sorted({f for f in group["SEACAR_QAQCFlagCode"] if f})
        depths = [d for d in group["Depth_M"] if number(d)]
        remarks = [f"station={station}",
                   f"site={site}" if site and site != station else "",
                   f"quadrat={quadrat}" if quadrat else "",
                   "no grass in quadrat" if (group["SpeciesID"] == NO_GRASS).any() else "",
                   "QAQC=" + ",".join(flags) if flags else ""]
        date = pd.Timestamp(first["_date"])
        out.append({
            "eventID": event_id, "eventDate": first["_date"], "year": date.year, "month": date.month,
            "samplingProtocol": sampling_protocol,
            "sampleSizeValue": number(first["QuadSize_m2"]),
            "sampleSizeUnit": QUAD_SIZE_UNIT if number(first["QuadSize_m2"]) else "",
            "habitat": first["Habitat"] or HABITAT,
            "decimalLatitude": lat if has_coords else "", "decimalLongitude": lon if has_coords else "",
            "geodeticDatum": "WGS84" if has_coords else "",
            "countryCode": "US", "stateProvince": "Florida",
            "locality": area_name(first["ManagedAreaName"]),
            "verbatimDepth": number(depths[0]) if depths else "",
            "eventRemarks": "; ".join(r for r in remarks if r),
        })
    return pd.DataFrame(out, columns=EVENT_COLUMNS)


def _species_order(species_id: str) -> int:
    return int(species_id) if species_id.isdigit() else 0


def occurrences(rows: pd.DataFrame, source: dict) -> pd.DataFrame:
    """One row per real taxon per event. Presence/Absence (parameter 69) sets
    occurrenceStatus: all 0 -> absent, any other value -> present, none -> blank."""
    taxa = rows[rows["_is_taxon"]]
    presence = (taxa[taxa["ParameterID"] == PARAM_PRESENCE_ABSENCE]
                .groupby(["_event_id", "SpeciesID"])["ResultValue"]
                .agg(lambda values: {number(v) for v in values if v}))
    out = []
    for (event_id, species_id), group in taxa.groupby(["_event_id", "SpeciesID"], sort=True):
        t = taxon(source, species_id)
        first = group.iloc[0]
        values = presence.get((event_id, species_id), set())
        status = "absent" if values == {"0"} else "present" if values else ""
        query = worms_query_name(t)
        common = first["CommonIdentifier"]
        remarks = [first["Drift_Attached"],
                   f"recorded as {common}" if t["higherRank"] and common and common != t["scientificName"] else ""]
        out.append({
            "occurrenceID": f"{event_id}:{species_id}", "eventID": event_id,
            "basisOfRecord": "HumanObservation", "occurrenceStatus": status,
            "scientificName": t["scientificName"] or common,
            "scientificNameID": (source["worms"].get(query) if query else None) or "",
            "taxonRank": t.get("taxonRank") or "species",
            "kingdom": t.get("kingdom", ""), "phylum": t.get("phylum", ""), "class": t.get("class_", ""),
            "order": t.get("order", ""), "family": t.get("family", ""), "genus": t.get("genus", ""),
            "vernacularName": t.get("vernacularName", ""), "taxonID": "",
            "occurrenceRemarks": "; ".join(r for r in remarks if r),
        })
    df = pd.DataFrame(out, columns=OCCURRENCE_COLUMNS)
    if len(df):
        order = df["occurrenceID"].str.rsplit(":", n=1).str[-1].map(_species_order)
        df = df.assign(_o=order).sort_values(["eventID", "_o", "occurrenceID"]).drop(columns="_o")
    return df.reset_index(drop=True)


# --------------------------------------------------------------------------- measurements

Converter = Callable[[pd.Series], dict]


def braun_blanquet(row) -> dict:
    """Braun-Blanquet class -> percent cover midpoint. A value off the scale is
    left blank (not invented) and noted."""
    raw = _float(row["ResultValue"])
    value = BB_MIDPOINT.get(raw) if raw is not None else None
    remarks = [f"Braun-Blanquet class {number(row['ResultValue'])}" if raw is not None
               else "Braun-Blanquet class missing"]
    if value is None:
        remarks.append("class outside the Braun-Blanquet scale; value left blank")
    return {"measurementType": cover_type(row), "measurementUnit": UNIT_PERCENT,
            "measurementValue": "" if value is None else number(value),
            "measurementAccuracy": number(BB_ACCURACY[raw]) if raw in BB_ACCURACY else "",
            "measurementMethod": BB_METHOD, "remarks": remarks}


def percent_cover(row, method: str = PERCENT_COVER_METHOD) -> dict:
    """Numeric percent cover, as reported."""
    return {"measurementType": cover_type(row), "measurementUnit": UNIT_PERCENT,
            "measurementValue": number(row["ResultValue"]), "measurementAccuracy": "",
            "measurementMethod": method, "remarks": []}


def measurements(rows: pd.DataFrame, converters: dict[str, Converter],
                 repeat_note: str = "duplicate source row") -> pd.DataFrame:
    """One row per source value of a mapped parameter.

    ``converters`` maps ParameterID -> a function of the source row. Real taxa
    give occurrence-level facts; non-taxon codes (Total seagrass, Drift algae)
    give event-level facts named by their CommonIdentifier. measurementID is
    ``<eventID>:S<SpeciesID>:P<ParameterID>``; when several source rows share it,
    they are numbered ``:1``, ``:2`` ... (by value, then RowID) and noted with
    ``repeat_note``."""
    mapped = rows[rows["ParameterID"].isin(converters) & (rows["SpeciesID"] != NO_GRASS)]
    out = []
    for _, row in mapped.iterrows():
        fact = converters[row["ParameterID"]](row)
        remarks = ["" if row["_is_taxon"] else row["CommonIdentifier"], *fact.pop("remarks"), _qaqc(row)]
        value = _float(row["ResultValue"])
        out.append({
            "measurementID": f"{row['_event_id']}:S{row['SpeciesID']}:P{row['ParameterID']}",
            "eventID": row["_event_id"],
            "occurrenceID": f"{row['_event_id']}:{row['SpeciesID']}" if row["_is_taxon"] else "",
            **fact,
            "measurementRemarks": "; ".join(r for r in remarks if r),
            "_order": (1e18 if value is None else value, int(row["RowID"] or 0)),
        })
    df = pd.DataFrame(out, columns=EMOF_COLUMNS + ["_order"])
    if df.empty:
        return df[EMOF_COLUMNS]
    df = df.sort_values(["measurementID", "_order"], kind="stable")
    size = df.groupby("measurementID")["measurementID"].transform("size")
    index = df.groupby("measurementID").cumcount() + 1
    repeated = size > 1
    df.loc[repeated, "measurementRemarks"] = (df.loc[repeated, "measurementRemarks"] + f"; {repeat_note} "
                                              + index[repeated].astype(str) + " of " + size[repeated].astype(str))
    df.loc[repeated, "measurementID"] = df.loc[repeated, "measurementID"] + ":" + index[repeated].astype(str)
    key = df["measurementID"].str.extract(r":S(\d+):P(\d+)(?::(\d+))?$").fillna("0").astype(int)
    df = (df.assign(_s=key[0], _p=key[1], _n=key[2])
            .sort_values(["eventID", "_s", "_p", "_n", "measurementID"]))
    return df[EMOF_COLUMNS].reset_index(drop=True)


# --------------------------------------------------------------------------- output

def _coverage(events_df: pd.DataFrame) -> dict:
    lat = pd.to_numeric(events_df["decimalLatitude"], errors="coerce").dropna()
    lon = pd.to_numeric(events_df["decimalLongitude"], errors="coerce").dropna()
    dates = pd.to_datetime(events_df["eventDate"], errors="coerce").dropna()
    out = {}
    if len(lat) and len(lon):
        out["geographic_coverage"] = {"west": float(lon.min()), "east": float(lon.max()),
                                      "south": float(lat.min()), "north": float(lat.max())}
    if len(dates):
        out["temporal_coverage"] = {"start": dates.min().strftime("%Y-%m-%d"),
                                    "end": dates.max().strftime("%Y-%m-%d")}
    return out


def profile(source: dict, rows: pd.DataFrame, events_df, occurrences_df, emof_df,
            parameters: list[dict], warnings: list[str] = ()) -> dict:
    """profile.json: what was read, what was left out, and what to look at.

    ``parameters`` describes each mapped ParameterID ({parameter_id,
    measurement_type, measurement_unit, mapping}); rows of any other parameter
    are counted under ``unmapped`` and warned about."""
    mapped_ids = {p["parameter_id"] for p in parameters}
    by_param = rows["ParameterID"].value_counts()
    unmapped = {pid: int(n) for pid, n in by_param.items() if pid not in mapped_ids}
    notes = list(warnings)
    if unmapped:
        notes.append(f"parameters not mapped (rows): {unmapped}")
    taxa = {sid: taxon(source, sid) for sid in rows.loc[rows["_is_taxon"], "SpeciesID"].unique()}
    no_lsid = sorted({t["scientificName"] for t in taxa.values()
                      if not source["worms"].get(worms_query_name(t) or "")})
    if no_lsid:
        notes.append(f"taxa without a WoRMS LSID (scientificNameID blank): {no_lsid}")
    blank = int((emof_df["measurementValue"] == "").sum())
    if blank:
        notes.append(f"{blank} measurement(s) left blank (value off the scale or missing); see measurementRemarks")
    return {
        "record_counts": {
            "source_rows": source["source_rows"], "rows_retained": int(len(rows)),
            "rows_by_parameter": {pid: int(n) for pid, n in by_param.items()},
            "events": int(len(events_df)), "occurrences": int(len(occurrences_df)), "emof": int(len(emof_df)),
        },
        "exclusions": source["exclusions"],
        "warnings": notes,
        "input_files": source["files"],
        "parameters": {"mapped": [{**p, "rows": int(by_param.get(p["parameter_id"], 0))} for p in parameters],
                       "unmapped": unmapped},
    }


def write(output_dir: Path, source: dict, rows: pd.DataFrame, events_df, occurrences_df, emof_df,
          dataset: dict, parameters: list[dict], warnings: list[str] = ()) -> dict:
    """Write the three tables, dataset.json (metadata plus coverage) and profile.json."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    for name, df in [("event.csv", events_df), ("occurrence.csv", occurrences_df), ("emof.csv", emof_df)]:
        df.to_csv(output_dir / name, index=False, encoding="utf-8", lineterminator="\n")
    (output_dir / "dataset.json").write_text(
        json.dumps({**dataset, **_coverage(events_df)}, indent=2, ensure_ascii=False), encoding="utf-8")
    prof = profile(source, rows, events_df, occurrences_df, emof_df, parameters, warnings)
    (output_dir / "profile.json").write_text(json.dumps(prof, indent=2, ensure_ascii=False), encoding="utf-8")
    counts = prof["record_counts"]
    print(f"{counts['source_rows']} source rows -> {counts['events']} events, "
          f"{counts['occurrences']} occurrences, {counts['emof']} measurements; "
          f"{len(prof['warnings'])} warning(s) -> {output_dir}")
    return prof


# Parameter descriptions for profile.json, for the usual converters.
BRAUN_BLANQUET_PARAMETER = {"parameter_id": PARAM_BRAUN_BLANQUET, "measurement_type": "percentCover",
                            "measurement_unit": UNIT_PERCENT,
                            "mapping": "Braun-Blanquet class -> midpoint percent cover; class in measurementRemarks; "
                                       "macroalgaeCover for macroalgae"}
PERCENT_COVER_PARAMETER = {"parameter_id": PARAM_PERCENT_COVER, "measurement_type": "percentCover",
                           "measurement_unit": UNIT_PERCENT,
                           "mapping": "numeric percent cover as reported; macroalgaeCover for macroalgae"}
PRESENCE_ABSENCE_PARAMETER = {"parameter_id": PARAM_PRESENCE_ABSENCE, "measurement_type": None,
                              "measurement_unit": None,
                              "mapping": "never a measurement; sets occurrenceStatus (1 present, 0 absent)"}
