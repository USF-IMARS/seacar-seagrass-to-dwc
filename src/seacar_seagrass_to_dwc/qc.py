"""OBIS data-quality checks on a completed Darwin Core Archive.

Mirrors the checks in the OBIS manual (https://manual.obis.org/data_qc.html)
and the obistools R package, in the order they recommend:

  taxa                ``match_taxa``: every scientificNameID resolves in WoRMS,
                      names match, taxa are marine (OBIS drops non-marine taxa)
  required_fields     ``check_fields``: OBIS required / recommended terms
  coordinates         ``plot_map``: coordinates present, in range, non-zero and
                      inside the expected area (Florida)
  onland              ``check_onland``: points on land per the OBIS shoreline
  depth               ``check_depth``: depth vs OBIS bathymetry with a margin;
                      points with no bathymetry
  dates               ``check_eventdate``: eventDate is valid ISO 8601
  identifiers         ``check_eventids`` + unique occurrenceID/measurementID
  extension_eventids  ``check_extension_eventids``: extension keys exist in core

and two from DarwinCore_quickCheck (https://github.com/mathewbiddle/DarwinCore_quickCheck):

  flatten             ``check_merge_tables``: event -> occurrence -> eMoF join
                      one-to-many into exactly one row per measurement, and each
                      measurement's eventID agrees with its occurrence's
  terms               every meta.xml column is a current (non-deprecated)
                      Darwin Core term, per the TDWG term list

plus a ``describe`` summary of every column (the Hmisc ``describe`` the manual
uses to spot missing values, duplicate IDs and outliers).

Shoreline distance and bathymetry come from the OBIS xylookup service
(https://api.obis.org/xylookup) and taxa from the WoRMS REST API -- the same
sources obistools uses. Both are cached under ``data/qc_cache/`` and are
best-effort: when offline, the checks that need them report ``skip``.
"""
from __future__ import annotations

import json
import logging
import re
from datetime import date, datetime
from pathlib import Path

import pandas as pd
import requests
from lxml import etree

logger = logging.getLogger(__name__)

XYLOOKUP_URL = "https://api.obis.org/xylookup"
TDWG_TERMS_URL = "https://raw.githubusercontent.com/tdwg/rs.tdwg.org/master/terms/terms.csv"
DWC_NS = "http://rs.tdwg.org/dwc/terms/"
APHIA_URL = "https://www.marinespecies.org/rest/AphiaRecordByAphiaID/{}"
LSID_PATTERN = re.compile(r"^urn:lsid:marinespecies\.org:taxname:(\d+)$")

# Where the archive's points are expected to fall: Florida and its coastal waters.
EXPECTED_AREA = {"name": "Florida", "south": 24.3, "north": 31.1, "west": -87.7, "east": -79.8}
# check_onland(buffer=): a point is on land when it is more than this far inland.
ONLAND_BUFFER_M = 0
ONLAND_BUFFERS_M = [0, 100, 250, 500, 1000]
# check_depth(depthmargin=): depth may exceed the (coarse) bathymetry by this much.
# Seagrass grows in water a few metres deep, where gridded bathymetry is often
# reported as 0 m or as land, so a margin keeps every shallow record from flagging.
DEPTH_MARGIN_M = 5
DEPTH_MARGINS_M = [0, 1, 2, 5, 10]

# OBIS required / recommended terms, by table (check_fields plus the OBIS manual's
# Event and eMoF guidance). Location and date are inherited from the Event core.
FIELD_LEVELS = {
    "event": [
        ("eventID", "required"),
        ("eventDate", "required"),
        ("decimalLatitude", "required"),
        ("decimalLongitude", "required"),
        ("geodeticDatum", "recommended"),
        ("countryCode", "recommended"),
        ("samplingProtocol", "recommended"),
        ("sampleSizeValue", "recommended"),
        ("sampleSizeUnit", "recommended"),
        ("coordinateUncertaintyInMeters", "recommended"),
        ("minimumDepthInMeters", "recommended"),
        ("maximumDepthInMeters", "recommended"),
    ],
    "occurrence": [
        ("occurrenceID", "required"),
        ("eventID", "required"),
        ("scientificName", "required"),
        ("scientificNameID", "required"),
        ("occurrenceStatus", "required"),
        ("basisOfRecord", "required"),
        ("taxonRank", "recommended"),
        ("kingdom", "recommended"),
    ],
    "emof": [
        ("eventID", "required"),
        ("measurementType", "required"),
        ("measurementValue", "required"),
        ("measurementUnit", "recommended"),
        ("measurementTypeID", "recommended"),
        ("measurementUnitID", "recommended"),
    ],
}
VOCABULARIES = {
    "occurrenceStatus": {"present", "absent"},
    "basisOfRecord": {
        "HumanObservation", "MachineObservation", "PreservedSpecimen", "LivingSpecimen",
        "FossilSpecimen", "MaterialSample", "MaterialCitation", "MaterialEntity",
        "Occurrence", "Event", "Taxon",
    },
}

# ISO 8601 shapes accepted by obistools::check_eventdate, single dates or "a/b" intervals.
_ISO_DATE = (
    r"\d{4}(?:-\d{2}(?:-\d{2}(?:T\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}(?::?\d{2})?)?)?)?)?"
)
_ISO_PATTERN = re.compile(rf"^{_ISO_DATE}(?:/{_ISO_DATE})?$")
DESCRIBE_SKIP_STATS = {"eventRemarks", "occurrenceRemarks", "measurementRemarks", "samplingProtocol"}


# --------------------------------------------------------------------------- lookups

def _post_json(url: str, payload: dict, timeout: int = 60):
    response = requests.post(url, json=payload, timeout=timeout)
    response.raise_for_status()
    return response.json()


def _get_json(url: str, timeout: int = 30):
    response = requests.get(url, timeout=timeout)
    if response.status_code == 204:  # WoRMS: no such record
        return None
    response.raise_for_status()
    return response.json()


def _get_text(url: str, timeout: int = 30) -> str:
    response = requests.get(url, timeout=timeout)
    response.raise_for_status()
    return response.text


def _load_cache(path: Path | None) -> dict:
    if path and path.is_file():
        try:
            return json.loads(path.read_text())
        except json.JSONDecodeError:
            pass
    return {"xy": {}, "aphia": {}, "dwc_terms": {}}


def _save_cache(path: Path | None, cache: dict) -> None:
    if path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(cache, indent=1, sort_keys=True))


def _xy_key(lon: float, lat: float) -> str:
    return f"{lon:.6f},{lat:.6f}"


def lookup_xy(points: list[tuple[float, float]], cache: dict, chunk: int = 1000) -> str | None:
    """Fill ``cache['xy']`` with shore distance (m, negative on land) and
    bathymetry (m, positive below sea level) per (lon, lat). Returns an error
    message when the service could not be reached."""
    missing = [p for p in points if _xy_key(*p) not in cache["xy"]]
    for start in range(0, len(missing), chunk):
        batch = missing[start:start + chunk]
        try:
            results = _post_json(XYLOOKUP_URL, {
                "points": [[lon, lat] for lon, lat in batch],
                "shoreline": True, "grids": True, "areas": False,
            })
        except Exception as exc:  # network, HTTP or JSON errors
            logger.warning("OBIS xylookup failed: %s", exc)
            return f"OBIS xylookup unavailable ({type(exc).__name__})"
        for (lon, lat), result in zip(batch, results):
            cache["xy"][_xy_key(lon, lat)] = {
                "shoredistance": result.get("shoredistance"),
                "bathymetry": (result.get("grids") or {}).get("bathymetry"),
            }
    return None


def lookup_aphia(aphia_ids: list[str], cache: dict) -> str | None:
    """Fill ``cache['aphia']`` with the WoRMS record (or None) per AphiaID."""
    for aphia_id in aphia_ids:
        if aphia_id in cache["aphia"]:
            continue
        try:
            record = _get_json(APHIA_URL.format(aphia_id))
        except Exception as exc:
            logger.warning("WoRMS lookup failed for AphiaID %s: %s", aphia_id, exc)
            return f"WoRMS unavailable ({type(exc).__name__})"
        cache["aphia"][aphia_id] = record and {
            key: record.get(key)
            for key in ["scientificname", "status", "valid_name", "valid_AphiaID",
                        "rank", "isMarine", "isBrackish"]
        }
    return None


def lookup_dwc_terms(cache: dict) -> str | None:
    """Fill ``cache['dwc_terms']`` with {localName: deprecated?} for Darwin Core."""
    if cache.get("dwc_terms"):
        return None
    try:
        import io
        terms = pd.read_csv(io.StringIO(_get_text(TDWG_TERMS_URL)), dtype=str,
                            keep_default_na=False)
    except Exception as exc:
        logger.warning("TDWG term list unavailable: %s", exc)
        return f"TDWG term list unavailable ({type(exc).__name__})"
    terms = terms[terms["term_isDefinedBy"] == DWC_NS]
    cache["dwc_terms"] = {
        row.term_localName: row.term_deprecated.lower() == "true"
        for row in terms.itertuples(index=False)
    }
    return None


# --------------------------------------------------------------------------- helpers

def _check(check_id: str, title: str, tool: str, status: str, summary: str, **details) -> dict:
    return {"id": check_id, "title": title, "tool": tool, "status": status,
            "summary": summary, **details}


def _worst(*statuses: str) -> str:
    order = ["fail", "warn", "pass", "skip"]
    present = [s for s in statuses if s]
    return min(present, key=order.index) if present else "pass"


def _stations(event: pd.DataFrame) -> pd.DataFrame:
    frame = pd.DataFrame({
        "lat": pd.to_numeric(event["decimalLatitude"], errors="coerce"),
        "lon": pd.to_numeric(event["decimalLongitude"], errors="coerce"),
        "locality": event["locality"] if "locality" in event else "",
        "depth": pd.to_numeric(event.get("verbatimDepth", pd.Series("", index=event.index)),
                               errors="coerce"),
    })
    return frame


def _examples(values, limit: int = 5) -> list[str]:
    return [str(v) for v in list(dict.fromkeys(values))[:limit]]


# --------------------------------------------------------------------------- checks

def check_taxa(occurrence: pd.DataFrame, cache: dict, lookups: bool) -> dict:
    taxa = (
        occurrence.groupby(["scientificName", "scientificNameID"], dropna=False)
        .size().reset_index(name="occurrences")
    )
    ids = {}
    for lsid in taxa["scientificNameID"]:
        match = LSID_PATTERN.match(lsid or "")
        if match:
            ids[lsid] = match.group(1)
    error = lookup_aphia(sorted(set(ids.values())), cache) if lookups and ids else None
    looked_up = lookups and not error

    rows, statuses = [], []
    for row in taxa.itertuples(index=False):
        aphia_id = ids.get(row.scientificNameID)
        record = cache["aphia"].get(aphia_id) if aphia_id else None
        issue, status = "", "pass"
        if not row.scientificNameID:
            issue, status = "no scientificNameID", "fail"
        elif not aphia_id:
            issue, status = "scientificNameID is not a WoRMS LSID", "fail"
        elif aphia_id not in cache["aphia"]:
            issue, status = "not checked (WoRMS unavailable)", "skip"
        elif record is None:
            issue, status = "AphiaID not found in WoRMS", "fail"
        elif not (record.get("isMarine") or record.get("isBrackish")):
            issue, status = "not marine or brackish in WoRMS (OBIS drops it)", "fail"
        elif record.get("scientificname") != row.scientificName:
            worms_name = record.get("scientificname")
            qualifier = re.sub(r"^\S+(?:\s\S+)?\s(?=(?:sp|spp|cf|aff)\.)", "", row.scientificName)
            if re.sub(r"\s(?:sp|spp|cf|aff)\..*$", "", row.scientificName) == worms_name:
                issue = (f"'{qualifier}' is part of scientificName; use {worms_name} and "
                         "put the qualifier in identificationQualifier")
            else:
                issue = f"WoRMS name for this AphiaID is {worms_name}"
            status = "warn"
        elif record.get("status") != "accepted":
            issue, status = f"{record.get('status')}; accepted name {record.get('valid_name')}", "warn"
        statuses.append(status)
        rows.append({
            "scientificName": row.scientificName,
            "scientificNameID": row.scientificNameID,
            "occurrences": int(row.occurrences),
            "worms_name": (record or {}).get("scientificname"),
            "worms_status": (record or {}).get("status"),
            "status": status,
            "issue": issue,
        })
    failing = sum(s == "fail" for s in statuses)
    warning = sum(s == "warn" for s in statuses)
    status = ("fail" if failing else "warn" if warning
              else "skip" if "skip" in statuses else "pass")
    summary = (
        f"{len(rows)} taxon name(s): {failing} would be dropped by OBIS, {warning} to review"
        if looked_up or not ids else
        f"{len(rows)} taxon name(s); WoRMS not reached, LSID format checked only"
    )
    return _check("taxa", "Taxon names match WoRMS", "match_taxa", status, summary,
                  rows=rows, lookup_error=error)


def check_required_fields(tables: dict[str, pd.DataFrame]) -> dict:
    rows, statuses = [], []
    for table, fields in FIELD_LEVELS.items():
        frame = tables[table]
        for field, level in fields:
            present = field in frame.columns
            blank = int(frame[field].eq("").sum()) if present else len(frame)
            invalid, invalid_examples = 0, []
            if present and field in VOCABULARIES:
                values = frame.loc[frame[field].ne(""), field]
                bad = values[~values.isin(VOCABULARIES[field])]
                invalid, invalid_examples = int(len(bad)), _examples(bad)
            problem = (not present) or blank or invalid
            status = ("fail" if level == "required" else "warn") if problem else "pass"
            statuses.append(status)
            rows.append({
                "table": table, "field": field, "level": level, "in_archive": present,
                "blank": blank if present else None, "rows": int(len(frame)),
                "invalid": invalid, "invalid_examples": invalid_examples, "status": status,
            })
    missing_required = [r for r in rows if r["level"] == "required" and r["status"] != "pass"]
    missing_recommended = [r for r in rows if r["level"] == "recommended" and r["status"] != "pass"]
    summary = (
        f"{len(missing_required)} required and {len(missing_recommended)} recommended "
        "term(s) missing, blank or invalid"
    )
    return _check("required_fields", "Required fields present", "check_fields",
                  _worst(*statuses), summary, rows=rows)


def check_coordinates(event: pd.DataFrame) -> tuple[dict, pd.DataFrame]:
    points = _stations(event)
    missing = points["lat"].isna() | points["lon"].isna()
    out_of_range = ~missing & ((points["lat"].abs() > 90) | (points["lon"].abs() > 180))
    zero = ~missing & points["lat"].eq(0) & points["lon"].eq(0)
    area = EXPECTED_AREA
    outside = ~missing & ~out_of_range & ~(
        points["lat"].between(area["south"], area["north"])
        & points["lon"].between(area["west"], area["east"])
    )
    stations = (
        points.loc[~missing & ~out_of_range, ["lat", "lon", "locality"]]
        .assign(outside=outside[~missing & ~out_of_range])
        .drop_duplicates(["lat", "lon"])
        .reset_index(drop=True)
    )
    country = sorted(set(event["countryCode"]) - {""}) if "countryCode" in event else []
    state = sorted(set(event["stateProvince"]) - {""}) if "stateProvince" in event else []
    status = _worst(
        "fail" if (missing | out_of_range | zero).any() else "pass",
        "warn" if outside.any() or country not in ([], ["US"]) else "pass",
    )
    summary = (
        f"{int(missing.sum())} event(s) without coordinates, {int(out_of_range.sum())} out of range, "
        f"{int(zero.sum())} at 0,0; {int(stations['outside'].sum())} of {len(stations)} station(s) "
        f"outside the expected area ({area['name']})"
    )
    return _check(
        "coordinates", "Coordinates in the expected area", "plot_map", status, summary,
        events=int(len(event)), missing=int(missing.sum()), out_of_range=int(out_of_range.sum()),
        zero=int(zero.sum()), events_outside=int(outside.sum()),
        stations=int(len(stations)), stations_outside=int(stations["outside"].sum()),
        country_codes=country, state_provinces=state, expected_area=area,
    ), stations


def _station_rows(stations: pd.DataFrame, cache: dict) -> list[dict]:
    rows = []
    for row in stations.itertuples(index=False):
        found = cache["xy"].get(_xy_key(row.lon, row.lat)) or {}
        rows.append({
            "lat": round(float(row.lat), 6), "lon": round(float(row.lon), 6),
            "locality": row.locality, "outside": bool(row.outside),
            "shoredistance": found.get("shoredistance"),
            "bathymetry": found.get("bathymetry"),
        })
    return rows


def check_onland(station_rows: list[dict], error: str | None) -> dict:
    if error:
        return _check("onland", "Points not on land", "check_onland", "skip",
                      f"not run: {error}", buffers=[], flagged=[])
    known = [r for r in station_rows if r["shoredistance"] is not None]
    buffers = [
        {"buffer_m": b, "stations": sum(r["shoredistance"] < -b for r in known)}
        for b in ONLAND_BUFFERS_M
    ]
    flagged = sorted(
        (r for r in known if r["shoredistance"] < -ONLAND_BUFFER_M),
        key=lambda r: r["shoredistance"],
    )
    status = "warn" if flagged else "pass"
    summary = (
        f"{len(flagged)} of {len(station_rows)} station(s) on land "
        f"(more than {ONLAND_BUFFER_M} m inland of the OBIS shoreline)"
    )
    return _check("onland", "Points not on land", "check_onland", status, summary,
                  buffer_m=ONLAND_BUFFER_M, buffers=buffers, flagged=flagged,
                  no_shoreline=len(station_rows) - len(known))


def check_depth(event: pd.DataFrame, cache: dict, station_rows: list[dict],
                error: str | None) -> dict:
    from .archive_details import _value_histogram  # avoid an import cycle

    raw = event["verbatimDepth"] if "verbatimDepth" in event else pd.Series("", index=event.index)
    depth = pd.to_numeric(raw, errors="coerce")
    non_numeric = int((raw.ne("") & depth.isna()).sum())
    lat = pd.to_numeric(event["decimalLatitude"], errors="coerce")
    lon = pd.to_numeric(event["decimalLongitude"], errors="coerce")
    xy = [
        cache["xy"].get(_xy_key(x, y)) if pd.notna(x) and pd.notna(y) else None
        for x, y in zip(lon, lat)
    ]
    bathy = pd.Series([(r or {}).get("bathymetry") for r in xy], index=event.index, dtype=float)
    shore = pd.Series([(r or {}).get("shoredistance") for r in xy], index=event.index, dtype=float)

    has_depth = depth.notna()
    negative_offshore = int((has_depth & (depth < 0) & (shore > 0)).sum())
    margins = []
    for m in DEPTH_MARGINS_M:
        margins.append({
            "margin_m": m,
            "events_flagged": int((has_depth & bathy.notna() & (depth > bathy + m)).sum()),
            # stations where any depth > 0 m would already flag at this margin
            "stations_bathymetry_shallower": sum(
                r["bathymetry"] is not None and r["bathymetry"] + m <= 0 for r in station_rows
            ),
        })
    exceeds = next(m["events_flagged"] for m in margins if m["margin_m"] == DEPTH_MARGIN_M)
    no_bathymetry = [r for r in station_rows if r["bathymetry"] is None]
    bathymetry_values = pd.Series([r["bathymetry"] for r in station_rows], dtype=float)

    details = dict(
        depth_field="verbatimDepth", events=int(len(event)), with_depth=int(has_depth.sum()),
        non_numeric=non_numeric, negative_offshore=negative_offshore, margin_m=DEPTH_MARGIN_M,
        exceeds_bathymetry=exceeds, margins=margins,
        no_bathymetry=[] if error else no_bathymetry,
        depth_histogram=_value_histogram(depth),
        bathymetry_histogram=_value_histogram(bathymetry_values),
        lookup_error=error,
    )
    if not has_depth.any() and not non_numeric:
        return _check("depth", "Depths plausible for the location", "check_depth", "skip",
                      "no depth values recorded, nothing to check"
                      + ("" if error else f"; {len(no_bathymetry)} station(s) without bathymetry"),
                      **details)
    if error:
        status = "fail" if non_numeric else "skip"
        return _check("depth", "Depths plausible for the location", "check_depth", status,
                      f"{non_numeric} non-numeric depth(s); bathymetry not run: {error}", **details)
    status = _worst(
        "fail" if non_numeric else "pass",
        "warn" if exceeds or negative_offshore or no_bathymetry else "pass",
    )
    summary = (
        f"{int(has_depth.sum())} event depth(s): {exceeds} deeper than bathymetry + "
        f"{DEPTH_MARGIN_M} m, {negative_offshore} negative offshore, {non_numeric} non-numeric; "
        f"{len(no_bathymetry)} station(s) without bathymetry"
    )
    return _check("depth", "Depths plausible for the location", "check_depth", status, summary,
                  **details)


def _date_shape(value: str) -> str:
    """'year', 'month', 'date', 'datetime' or 'interval'; '' when not ISO 8601."""
    if not _ISO_PATTERN.match(value):
        return ""
    parts = value.split("/")
    for part in parts:
        try:
            if "T" in part:
                datetime.fromisoformat(part.replace("Z", "+00:00"))
            elif len(part) == 10:
                date.fromisoformat(part)
            elif len(part) == 7 and not 1 <= int(part[5:]) <= 12:
                return ""
        except ValueError:
            return ""
    if len(parts) == 2:
        return "interval" if parts[0] <= parts[1] else ""
    return {4: "year", 7: "month", 10: "date"}.get(len(value), "datetime")


def check_dates(event: pd.DataFrame, today: date | None = None) -> dict:
    today = today or date.today()
    values = event["eventDate"]
    shapes = values.map(lambda v: _date_shape(v) if v else "blank")
    invalid = values[shapes.eq("")]
    first = values.str.slice(0, 10)
    parsed = pd.to_datetime(first.where(shapes.isin(["date", "datetime", "interval"])),
                            errors="coerce", format="%Y-%m-%d")
    future = int((parsed.dt.date > today).sum())
    mismatch = 0
    if {"year", "month"} <= set(event.columns):
        year_bad = event["year"].ne("") & parsed.notna() & (
            pd.to_numeric(event["year"], errors="coerce") != parsed.dt.year
        )
        month_bad = event["month"].ne("") & parsed.notna() & (
            pd.to_numeric(event["month"], errors="coerce") != parsed.dt.month
        )
        mismatch = int((year_bad | month_bad).sum())
    blank = int(shapes.eq("blank").sum())
    status = _worst("fail" if blank or len(invalid) else "pass",
                    "warn" if future or mismatch else "pass")
    counts = {k: int(v) for k, v in shapes.replace("", "invalid").value_counts().items()}
    summary = (
        f"{int(len(values)) - blank - len(invalid)} of {len(values)} eventDate value(s) are valid "
        f"ISO 8601; {blank} blank, {len(invalid)} invalid, {future} in the future, "
        f"{mismatch} disagree with year/month"
    )
    return _check("dates", "Dates follow ISO 8601", "check_eventdate", status, summary,
                  shapes=counts, invalid_examples=_examples(invalid), future=future,
                  year_month_mismatch=mismatch)


def check_identifiers(tables: dict[str, pd.DataFrame]) -> dict:
    rows = []
    for table, key in [("event", "eventID"), ("occurrence", "occurrenceID"),
                       ("emof", "measurementID")]:
        values = tables[table][key]
        duplicated = values[values.ne("") & values.duplicated(keep=False)]
        rows.append({
            "table": table, "field": key, "rows": int(len(values)),
            "blank": int(values.eq("").sum()), "distinct": int(values[values.ne("")].nunique()),
            "duplicated": int(duplicated.duplicated().sum()) if len(duplicated) else 0,
            "examples": _examples(duplicated),
        })
    event = tables["event"]
    if "parentEventID" in event.columns:
        parents = event.loc[event["parentEventID"].ne(""), "parentEventID"]
        orphans = sorted(set(parents) - set(event["eventID"]))
        parent = {"present": True, "with_parent": int(len(parents)),
                  "orphans": len(orphans), "examples": orphans[:5]}
    else:
        parent = {"present": False, "with_parent": 0, "orphans": 0, "examples": []}
    bad = sum(r["blank"] + r["duplicated"] for r in rows) + parent["orphans"]
    summary = (
        "eventID, occurrenceID and measurementID are all present and unique"
        if not bad else f"{bad} blank, duplicate or unmatched identifier(s)"
    ) + ("" if parent["present"] else "; no parentEventID (flat event hierarchy)")
    return _check("identifiers", "IDs unique; parentEventIDs match", "check_eventids",
                  "fail" if bad else "pass", summary, rows=rows, parent=parent)


def check_extension_eventids(tables: dict[str, pd.DataFrame]) -> dict:
    event_ids = set(tables["event"]["eventID"])
    occurrence_ids = set(tables["occurrence"]["occurrenceID"])
    links = []
    for table, field, targets, target in [
        ("occurrence", "eventID", event_ids, "event"),
        ("emof", "eventID", event_ids, "event"),
        ("emof", "occurrenceID", occurrence_ids, "occurrence"),
    ]:
        values = tables[table][field]
        values = values[values.ne("")]
        orphans = values[~values.isin(targets)]
        links.append({
            "table": table, "field": field, "target": target, "rows": int(len(values)),
            "orphans": int(len(orphans)), "examples": _examples(orphans),
        })
    bad = sum(link["orphans"] for link in links)
    summary = (
        "every extension eventID / occurrenceID matches a core record"
        if not bad else f"{bad} extension row(s) point at a missing core record"
    )
    return _check("extension_eventids", "Extension IDs match the core",
                  "check_extension_eventids", "fail" if bad else "pass", summary, links=links)


def check_flatten(tables: dict[str, pd.DataFrame]) -> dict:
    """quickCheck's check_merge_tables: join event -> occurrence -> eMoF and expect
    one row per measurement. Event-level measurements (blank occurrenceID) join
    on eventID; the rest on occurrenceID, whose occurrence must share the eventID."""
    event, occurrence, emof = tables["event"], tables["occurrence"], tables["emof"]
    steps, problems = [], 0

    def merge(name, left, right, on, how="one_to_many", **kwargs):
        nonlocal problems
        try:
            joined = left.merge(right, on=on, validate=how, **kwargs)
        except pd.errors.MergeError as exc:
            problems += 1
            steps.append({"step": name, "rows": None, "error": str(exc)})
            return None
        steps.append({"step": name, "rows": int(len(joined)), "error": ""})
        return joined

    merge("event → occurrence on eventID", event[["eventID"]], occurrence[["eventID"]], "eventID")
    linked = emof[emof["occurrenceID"].ne("")]
    event_level = emof[emof["occurrenceID"].eq("")]
    via_occurrence = merge(
        "occurrence → eMoF on occurrenceID", occurrence[["occurrenceID", "eventID"]],
        linked[["occurrenceID", "eventID"]], "occurrenceID", suffixes=("_occurrence", ""),
    )
    via_event = merge("event → event-level eMoF on eventID", event[["eventID"]],
                      event_level[["eventID"]], "eventID")
    mismatched, mismatch_count = [], 0
    if via_occurrence is not None:
        bad = via_occurrence[via_occurrence["eventID"] != via_occurrence["eventID_occurrence"]]
        mismatched, mismatch_count = _examples(bad["occurrenceID"]), int(len(bad))
        problems += mismatch_count
    flattened = sum(len(j) for j in (via_occurrence, via_event) if j is not None)
    lost = int(len(emof)) - flattened
    problems += abs(lost)
    summary = (
        f"{flattened:,} of {len(emof):,} measurement rows flatten into one event + "
        f"occurrence + measurement record"
        + (f"; {mismatch_count:,} measurement(s) disagree with their occurrence's eventID"
           if mismatch_count else "")
    )
    return _check(
        "flatten", "Tables flatten into one record per measurement", "check_merge_tables",
        "fail" if problems else "pass", summary, steps=steps, emof_rows=int(len(emof)),
        flattened_rows=flattened, eventid_mismatch=mismatch_count,
        eventid_mismatch_examples=mismatched,
        tool_source="DarwinCore_quickCheck",
    )


def _meta_terms(meta_path: Path | None) -> list[dict]:
    if not meta_path or not meta_path.is_file():
        return []
    root = etree.parse(str(meta_path)).getroot()
    rows = []
    for section in root:
        if not isinstance(section.tag, str) or section.get("rowType") is None:
            continue
        location = section.findtext("{*}files/{*}location") or ""
        for field in section.findall("{*}field"):
            rows.append({"file": location, "term": field.get("term") or ""})
    return rows


def check_terms(meta_path: Path | None, cache: dict, lookups: bool) -> dict:
    """Every meta.xml column maps to a current Darwin Core term (quickCheck's
    planned check_all_columns, against the TDWG term list)."""
    fields = _meta_terms(meta_path)
    error = lookup_dwc_terms(cache) if lookups else "lookups disabled"
    known = cache.get("dwc_terms") or {}
    rows = []
    for f in fields:
        term = f["term"]
        name = term.rsplit("/", 1)[-1]
        if not term.startswith(DWC_NS):
            status, issue = "skip", "not a Darwin Core namespace term; not checked"
        elif not known:
            status, issue = "skip", "TDWG term list unavailable"
        elif name not in known:
            status, issue = "fail", "not a Darwin Core term"
        elif known[name]:
            status, issue = "warn", "deprecated Darwin Core term"
        else:
            status, issue = "pass", ""
        rows.append({**f, "name": name, "status": status, "issue": issue})
    if not fields:
        return _check("terms", "Columns are Darwin Core terms", "check_all_columns", "skip",
                      "no meta.xml to check", rows=[], tool_source="DarwinCore_quickCheck")
    bad = [r for r in rows if r["status"] in ("fail", "warn")]
    checked = [r for r in rows if r["status"] != "skip"]
    if not checked:
        status = "skip"
        summary = f"not run: {error or 'no Darwin Core terms'}"
    else:
        status = _worst(*(r["status"] for r in checked))
        summary = (f"{len(checked) - len(bad)} of {len(rows)} meta.xml column(s) are current "
                   f"Darwin Core terms; {len(bad)} unknown or deprecated")
    return _check("terms", "Columns are Darwin Core terms", "check_all_columns", status,
                  summary, rows=rows, lookup_error=error, tool_source="DarwinCore_quickCheck")


# --------------------------------------------------------------------------- describe

def describe(frame: pd.DataFrame) -> list[dict]:
    """Hmisc::describe-style summary: n, missing, distinct and, for numeric
    columns, quantiles and extremes; otherwise the most frequent values."""
    rows = []
    for column in frame.columns:
        values = frame[column][frame[column].ne("")]
        numbers = pd.to_numeric(values, errors="coerce")
        row = {
            "field": column, "n": int(len(values)), "missing": int(len(frame) - len(values)),
            "distinct": int(values.nunique()), "type": "text",
        }
        if len(values) and numbers.notna().all():
            q = numbers.quantile([0.05, 0.25, 0.5, 0.75, 0.95])
            ordered = sorted(numbers.unique())
            row.update({
                "type": "numeric",
                "mean": round(float(numbers.mean()), 4),
                "min": float(numbers.min()), "max": float(numbers.max()),
                "quantiles": {f"p{int(k * 100):02d}": round(float(v), 4) for k, v in q.items()},
                "lowest": [float(v) for v in ordered[:5]],
                "highest": [float(v) for v in ordered[-5:]],
            })
        elif column not in DESCRIBE_SKIP_STATS:
            row["top"] = [
                {"value": str(v)[:120], "rows": int(n)}
                for v, n in values.value_counts().head(5).items()
            ]
        rows.append(row)
    return rows


# --------------------------------------------------------------------------- entry

def run(tables: dict[str, pd.DataFrame], cache_path: Path | None = None,
        lookups: bool = True, meta_path: Path | None = None) -> dict:
    """Run every check on the archive tables (event / occurrence / emof) and,
    when given, the archive's meta.xml."""
    cache = _load_cache(cache_path)
    event = tables["event"]

    taxa = check_taxa(tables["occurrence"], cache, lookups)
    coordinates, stations = check_coordinates(event)
    xy_error = (
        lookup_xy([(float(r.lon), float(r.lat)) for r in stations.itertuples(index=False)], cache)
        if lookups else "lookups disabled"
    )
    station_rows = _station_rows(stations, cache)
    checks = [
        taxa,
        check_required_fields(tables),
        coordinates,
        check_onland(station_rows, xy_error),
        check_depth(event, cache, station_rows, xy_error),
        check_dates(event),
        check_identifiers(tables),
        check_extension_eventids(tables),
        check_flatten(tables),
        check_terms(meta_path, cache, lookups),
    ]
    if lookups:
        _save_cache(cache_path, cache)

    return {
        "checks": checks,
        "status": _worst(*(c["status"] for c in checks if c["status"] != "skip")),
        "stations": station_rows,
        "parameters": {
            "expected_area": EXPECTED_AREA,
            "onland_buffer_m": ONLAND_BUFFER_M,
            "depth_margin_m": DEPTH_MARGIN_M,
        },
        "describe": {name: describe(frame) for name, frame in tables.items()},
    }
