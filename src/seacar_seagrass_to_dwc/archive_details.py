"""Summarise a completed Darwin Core Archive for the Quarto review site.

Everything in this module comes from the final archive on disk: the three
tab-delimited tables, ``meta.xml`` / ``eml.xml``, and the zip package. It never
reads raw SEACAR exports or transformation CSVs, so the rendered report is a
check on what will actually be published.
"""
from __future__ import annotations

import json
import math
import zipfile
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
from lxml import etree

from . import qc
from .contract import ARCHIVE_FILES, ARCHIVE_TABLES, archive_zip_name, read_table
from .validate import validate_archive

MAX_MAP_POINTS = 2000
SAMPLE_ROWS = 3


def _jsonable(value):
    if value is None:
        return None
    if isinstance(value, (pd.Timestamp, datetime)):
        return value.isoformat()
    if hasattr(value, "item"):
        value = value.item()
    if isinstance(value, float) and pd.isna(value):
        return None
    return value


def _round(value, digits: int = 6):
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if pd.isna(number):
        return None
    return round(number, digits)


def _short(value, limit: int = 240) -> str:
    text = str(value)
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _local(root, name: str):
    found = root.xpath(f".//*[local-name()='{name}']")
    return found[0] if found else None


def _local_all(root, name: str):
    return root.xpath(f".//*[local-name()='{name}']")


def _text(element, name: str) -> str:
    if element is None:
        return ""
    found = _local(element, name)
    if found is None:
        return ""
    return "".join(found.itertext()).strip()


def _party(element) -> dict:
    given = _text(element, "givenName")
    surname = _text(element, "surName")
    organization = _text(element, "organizationName")
    name = " ".join(part for part in [given, surname] if part) or organization
    return {
        "name": name,
        "organization": organization,
        "role": _text(element, "positionName") or _text(element, "role"),
        "email": _text(element, "electronicMailAddress"),
        "phone": _text(element, "phone"),
    }


def _parse_eml(path: Path) -> dict:
    if not path.is_file():
        return {}
    try:
        root = etree.parse(str(path)).getroot()
    except (OSError, etree.XMLSyntaxError):
        return {}

    bbox_el = _local(root, "boundingCoordinates")
    bbox = None
    if bbox_el is not None:
        values = {
            key: _text(bbox_el, f"{key}BoundingCoordinate")
            for key in ["west", "east", "north", "south"]
        }
        if all(values.values()):
            bbox = {key: _float(value) for key, value in values.items()}

    date_range = None
    coverage = _local(root, "temporalCoverage")
    if coverage is not None:
        # The first calendarDate is the begin date; the last is the end date.
        dates = [
            "".join(el.itertext()).strip()
            for el in coverage.xpath(".//*[local-name()='calendarDate']")
        ]
        if dates:
            date_range = {"start": dates[0], "end": dates[-1]}

    contacts = []
    for element in _local_all(root, "associatedParty"):
        contact = _party(element)
        if contact["name"]:
            contacts.append(contact)

    return {
        "package_id": root.get("packageId") or "",
        "title": _text(root, "title"),
        "organization": _text(_local(root, "creator"), "organizationName"),
        "contacts": contacts,
        "pub_date": _text(root, "pubDate"),
        "source_url": _text(_local(root, "metadataProvider"), "onlineUrl"),
        "citation": _text(_local(root, "gbif"), "citation"),
        "abstract": _text(_local(root, "abstract"), "para"),
        "methods": _text(_local(root, "methods"), "para"),
        "keywords": [
            "".join(element.itertext()).strip()
            for element in _local_all(root, "keyword")
            if "".join(element.itertext()).strip()
        ],
        "geographic_description": _text(_local(root, "geographicCoverage"), "geographicDescription"),
        "bbox": bbox,
        "date_range": date_range,
    }


def _float(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return None if pd.isna(number) else number


def _bbox_matches(eml_bbox: dict | None, bbox: dict | None) -> bool | None:
    if not eml_bbox or not bbox:
        return None
    return all(
        eml_bbox.get(key) is not None
        and abs(float(eml_bbox[key]) - float(bbox[key])) < 1e-6
        for key in ["west", "east", "north", "south"]
    )


def _date_range_matches(eml_range: dict | None, table_range: dict | None) -> bool | None:
    if not eml_range or not table_range:
        return None
    return (
        eml_range.get("start") == table_range.get("start")
        and eml_range.get("end") == table_range.get("end")
    )


def _spatial(event: pd.DataFrame, eml: dict) -> dict:
    lat = pd.to_numeric(event["decimalLatitude"], errors="coerce")
    lon = pd.to_numeric(event["decimalLongitude"], errors="coerce")
    valid = lat.notna() & lon.notna()
    bbox = None
    centroid = None
    if valid.any():
        bbox = {
            "south": _round(lat[valid].min()),
            "north": _round(lat[valid].max()),
            "west": _round(lon[valid].min()),
            "east": _round(lon[valid].max()),
        }
        centroid = {
            "lat": _round(lat[valid].mean()),
            "lon": _round(lon[valid].mean()),
        }

    stations = (
        event.loc[valid, ["decimalLatitude", "decimalLongitude", "locality"]]
        .drop_duplicates()
        .sort_values(["decimalLatitude", "decimalLongitude"])
    )
    total_stations = len(stations)
    if total_stations > MAX_MAP_POINTS:
        stations = stations.sample(MAX_MAP_POINTS, random_state=0)

    localities = []
    if valid.any():
        locality_frame = event.loc[valid].copy()
        locality_frame["_locality"] = locality_frame["locality"].replace("", "(blank)")
        for locality, group in locality_frame.groupby("_locality"):
            locality_lat = pd.to_numeric(group["decimalLatitude"], errors="coerce")
            locality_lon = pd.to_numeric(group["decimalLongitude"], errors="coerce")
            localities.append({
                "locality": locality,
                "events": int(group["eventID"].nunique()),
                "stations": int(
                    group[["decimalLatitude", "decimalLongitude"]].drop_duplicates().shape[0]
                ),
                "west": _round(locality_lon.min()),
                "east": _round(locality_lon.max()),
                "south": _round(locality_lat.min()),
                "north": _round(locality_lat.max()),
            })
        localities.sort(key=lambda row: (-row["events"], row["locality"]))

    return {
        "bbox": bbox,
        "centroid": centroid,
        "events": int(len(event)),
        "events_with_coordinates": int(valid.sum()),
        "events_without_coordinates": int((~valid).sum()),
        "unique_stations": int(total_stations),
        "unique_localities": len(localities),
        "bbox_matches_eml": _bbox_matches(eml.get("bbox"), bbox),
        "localities": localities,
        "stations": [
            {
                "lat": _round(row.decimalLatitude),
                "lon": _round(row.decimalLongitude),
                "locality": row.locality,
            }
            for row in stations.itertuples(index=False)
        ],
        "stations_truncated": total_stations > len(stations),
    }


def _temporal(event: pd.DataFrame, eml: dict) -> dict:
    dates = pd.to_datetime(event["eventDate"].replace("", pd.NA), errors="coerce", format="%Y-%m-%d")
    valid = dates.notna()
    date_range = (
        {"start": dates.min().date().isoformat(), "end": dates.max().date().isoformat()}
        if valid.any()
        else None
    )
    years = dates[valid].dt.year.astype(int)
    months = dates[valid].dt.month.astype(int)
    return {
        "date_range": date_range,
        "events": int(len(event)),
        "events_with_valid_dates": int(valid.sum()),
        "events_without_valid_dates": int((~valid).sum()),
        "unique_dates": int(dates[valid].dt.date.nunique()),
        "years_covered": int(years.nunique()),
        "events_per_year": {
            str(int(year)): int(count)
            for year, count in years.value_counts().sort_index().items()
        },
        "events_per_month": {
            str(int(month)): int(count)
            for month, count in months.value_counts().sort_index().items()
        },
        "date_range_matches_eml": _date_range_matches(eml.get("date_range"), date_range),
    }


# Event columns with numeric values worth a distribution: (column, unit column or fixed unit).
EVENT_VALUE_FIELDS = [
    ("verbatimDepth", None, "m"),            # docs/dwc-target.md: depth in metres
    ("sampleSizeValue", "sampleSizeUnit", None),
]


def _event_values(event: pd.DataFrame) -> list[dict]:
    """Distribution of each numeric event field, with blank / non-numeric counts."""
    fields = []
    for column, unit_column, unit in EVENT_VALUE_FIELDS:
        raw = event[column]
        values = pd.to_numeric(raw, errors="coerce")
        if unit_column:
            units = event.loc[raw.ne(""), unit_column].replace("", pd.NA).dropna()
            unit = units.mode().iat[0] if len(units) else None
        fields.append({
            "field": column,
            "unit": unit,
            "values": int(values.notna().sum()),
            "blank": int(raw.eq("").sum()),
            "non_numeric": int((raw.ne("") & values.isna()).sum()),
            "histogram": _value_histogram(values),
        })
    return fields


def _taxonomic(occurrence: pd.DataFrame) -> dict:
    present = occurrence["occurrenceStatus"].str.lower().eq("present")
    absent = occurrence["occurrenceStatus"].str.lower().eq("absent")

    if len(occurrence):
        grouped = (
            occurrence.assign(_present=present.astype(int), _absent=absent.astype(int))
            .groupby(
                ["scientificName", "scientificNameID", "taxonRank", "kingdom"],
                dropna=False,
            )
            .agg(
                occurrences=("occurrenceID", "count"),
                present=("_present", "sum"),
                absent=("_absent", "sum"),
            )
            .reset_index()
            .sort_values(["occurrences", "scientificName"], ascending=[False, True])
        )
        present_events = (
            occurrence.loc[present]
            .groupby("scientificName")["eventID"]
            .nunique()
        )
        grouped["events_present"] = (
            grouped["scientificName"].map(present_events).fillna(0).astype(int)
        )
        taxa = [
            {
                "scientificName": row.scientificName,
                "scientificNameID": row.scientificNameID,
                "taxonRank": row.taxonRank,
                "kingdom": row.kingdom,
                "occurrences": int(row.occurrences),
                "present": int(row.present),
                "absent": int(row.absent),
                "events_present": int(row.events_present),
            }
            for row in grouped.itertuples(index=False)
        ]
    else:
        taxa = []

    unresolved = []
    if len(occurrence):
        missing_lsid = occurrence[occurrence["scientificNameID"] == ""]
        if len(missing_lsid):
            counts = missing_lsid["scientificName"].value_counts()
            unresolved = [
                {"scientificName": name, "occurrences": int(count)}
                for name, count in counts.items()
            ]

    classification_fields = ["kingdom", "phylum", "class", "order", "family", "genus"]
    classification_blank = {
        field: int((occurrence[field] == "").sum()) for field in classification_fields
    }
    classification_blank["scientificNameID"] = int((occurrence["scientificNameID"] == "").sum())

    return {
        "taxa": len(taxa),
        "occurrences": int(len(occurrence)),
        "present": int(present.sum()),
        "absent": int(absent.sum()),
        "ranks": {
            str(k or "(blank)"): int(v)
            for k, v in occurrence["taxonRank"].value_counts().items()
        },
        "kingdoms": {
            str(k or "(blank)"): int(v)
            for k, v in occurrence["kingdom"].value_counts().items()
        },
        "taxa_table": taxa,
        "unresolved_lsid": unresolved,
        "classification_blank": classification_blank,
    }


def nice_number(raw: float) -> float:
    """Round up to 1, 2, 2.5 or 5 x 10^n (bin widths, axis tick steps)."""
    if raw <= 0:
        return 1.0
    magnitude = 10 ** math.floor(math.log10(raw))
    return next(f * magnitude for f in (1, 2, 2.5, 5, 10) if raw <= f * magnitude + 1e-12)


def _value_histogram(values: pd.Series, max_distinct: int = 25, bins: int = 20) -> dict:
    """Distribution of a measurement type's numeric values: counts per distinct
    value when there are few (coded scales such as Braun-Blanquet midpoints),
    otherwise equal-width bins."""
    values = values.dropna()
    if values.empty:
        return {"mode": "distinct", "bins": []}
    counts = values.value_counts().sort_index()
    if len(counts) <= max_distinct:
        return {
            "mode": "distinct",
            "bins": [{"value": _round(v, 4), "rows": int(n)} for v, n in counts.items()],
        }
    # round bin width so edges read cleanly: 0-5, 5-10, ...
    width = nice_number((values.max() - values.min()) / bins)
    start = np.floor(values.min() / width) * width
    edges = start + width * np.arange(int(np.ceil((values.max() - start) / width)) + 1)
    if len(edges) < 2 or edges[-1] <= values.max():
        edges = np.append(edges, edges[-1] + width)  # include the maximum in the last bin
    rows, _ = np.histogram(values, bins=edges)
    return {
        "mode": "bins",
        "bins": [
            {"from": _round(lo, 4), "to": _round(hi, 4), "rows": int(n)}
            for lo, hi, n in zip(edges[:-1], edges[1:], rows)
        ],
    }


def _measurements(emof: pd.DataFrame) -> dict:
    frame = emof.copy()
    frame["_value"] = pd.to_numeric(frame["measurementValue"], errors="coerce")
    frame["_occurrence_linked"] = frame["occurrenceID"].ne("")
    frame["_blank_value"] = frame["_value"].isna()
    frame["unit_label"] = frame["measurementUnit"].replace("", "(blank)")
    frame["_method"] = frame["measurementMethod"].replace("", "(blank)")

    if len(frame):
        grouped = (
            frame.groupby(["measurementType", "unit_label"], dropna=False)
            .agg(
                rows=("measurementID", "count"),
                occurrence_level=("_occurrence_linked", "sum"),
                event_level=("_occurrence_linked", lambda values: (~values).sum()),
                blank_values=("_blank_value", "sum"),
                min=("_value", "min"),
                max=("_value", "max"),
                mean=("_value", "mean"),
            )
            .reset_index()
            .sort_values(["rows", "measurementType"], ascending=[False, True])
        )
        histograms = {
            key: _value_histogram(group["_value"])
            for key, group in frame.groupby(["measurementType", "unit_label"], dropna=False)
        }
        types = [
            {
                "measurementType": row.measurementType,
                "measurementUnit": row.unit_label,
                "rows": int(row.rows),
                "occurrence_level": int(row.occurrence_level),
                "event_level": int(row.event_level),
                "blank_values": int(row.blank_values),
                "min": _round(row.min, 4),
                "max": _round(row.max, 4),
                "mean": _round(row.mean, 4),
                "histogram": histograms[(row.measurementType, row.unit_label)],
            }
            for row in grouped.itertuples(index=False)
        ]
        methods = [
            {"measurementMethod": str(method), "rows": int(count)}
            for method, count in frame["_method"].value_counts().items()
        ]
    else:
        types = []
        methods = []

    return {
        "rows": int(len(frame)),
        "types": types,
        "methods": methods,
        "event_level": int((~frame["_occurrence_linked"]).sum()),
        "occurrence_level": int(frame["_occurrence_linked"].sum()),
        "blank_values": int(frame["_blank_value"].sum()),
    }


def _relationships(event: pd.DataFrame, occurrence: pd.DataFrame, emof: pd.DataFrame) -> dict:
    event_ids = set(event["eventID"])
    occurrence_event_ids = set(occurrence["eventID"])
    emof_event_ids = set(emof["eventID"])
    occurrence_ids = set(occurrence["occurrenceID"])
    emof_occurrence_ids = set(emof.loc[emof["occurrenceID"] != "", "occurrenceID"])

    return {
        "events_with_occurrences": len(event_ids & occurrence_event_ids),
        "events_without_occurrences": len(event_ids - occurrence_event_ids),
        "events_with_measurements": len(event_ids & emof_event_ids),
        "events_without_measurements": len(event_ids - emof_event_ids),
        "occurrences_with_measurements": len(occurrence_ids & emof_occurrence_ids),
        "occurrences_without_measurements": len(occurrence_ids - emof_occurrence_ids),
        "measurements_event_level": int((emof["occurrenceID"] == "").sum()),
        "measurements_occurrence_level": int((emof["occurrenceID"] != "").sum()),
    }


def _samples(frame: pd.DataFrame, columns: list[str]) -> list[dict]:
    rows = frame.head(SAMPLE_ROWS)[columns].to_dict(orient="records")
    return [
        {key: _short(value, 300) for key, value in row.items()}
        for row in rows
    ]


def _archive_files(archive_dir: Path, tables: dict[str, pd.DataFrame]) -> list[dict]:
    rows = {filename: len(tables[key]) for key, (filename, _) in ARCHIVE_TABLES.items()}
    return [
        {
            "name": name,
            "bytes": (archive_dir / name).stat().st_size if (archive_dir / name).is_file() else 0,
            "rows": rows.get(name),
        }
        for name in ARCHIVE_FILES
    ]


def build(
    dataset_id: str,
    repo_root: Path | None = None,
    validation: dict | None = None,
) -> dict | None:
    """Return the archive-data summary, or ``None`` when no archive exists."""
    repo = repo_root or Path(__file__).resolve().parents[2]
    archive_dir = repo / "archives" / str(dataset_id) / "archive"
    if not (archive_dir / "event.txt").is_file():
        return None

    tables = {
        key: read_table(archive_dir / filename, columns, sep="\t")
        for key, (filename, columns) in ARCHIVE_TABLES.items()
    }
    event = tables["event"]
    occurrence = tables["occurrence"]
    emof = tables["emof"]

    if validation is None:
        errors, warnings, _ = validate_archive(str(dataset_id), archive_dir)
        validation = {"errors": errors, "warnings": warnings}
    errors = validation.get("errors") or []
    warnings = validation.get("warnings") or []

    eml = _parse_eml(archive_dir / "eml.xml")
    spatial = _spatial(event, eml)
    temporal = _temporal(event, eml)
    taxonomic = _taxonomic(occurrence)
    measurements = _measurements(emof)
    relationships = _relationships(event, occurrence, emof)
    files = _archive_files(archive_dir, tables)

    zip_path = archive_dir / archive_zip_name(dataset_id)
    zip_entries = []
    if zip_path.is_file():
        try:
            with zipfile.ZipFile(zip_path) as zf:
                zip_entries = sorted(zf.namelist())
        except zipfile.BadZipFile:
            zip_entries = []

    modified = max(
        (path.stat().st_mtime for path in archive_dir.iterdir() if path.is_file()),
        default=None,
    )
    title = eml.get("title") or f"SEACAR dataset {dataset_id}"

    return {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "dataset_id": str(dataset_id),
        "summary": {
            "title": title,
            "description": eml.get("geographic_description") or "Darwin Core Archive data summary",
            "events": int(len(event)),
            "occurrences": int(len(occurrence)),
            "measurementOrFacts": int(len(emof)),
            "taxa": taxonomic["taxa"],
            "date_start": (temporal.get("date_range") or {}).get("start"),
            "date_end": (temporal.get("date_range") or {}).get("end"),
            "validation": "passed" if not errors else "failed",
        },
        "archive": {
            "path": str(archive_dir.relative_to(repo)),
            "filename": zip_path.name,
            "zip_bytes": zip_path.stat().st_size if zip_path.is_file() else 0,
            "zip_entries": zip_entries,
            "files": files,
            "record_counts": {
                "events": int(len(event)),
                "occurrences": int(len(occurrence)),
                "measurementOrFacts": int(len(emof)),
            },
            "built_at": (
                datetime.fromtimestamp(modified).isoformat(timespec="seconds")
                if modified
                else None
            ),
        },
        "validation": {
            "passed": not errors,
            "errors": errors,
            "warnings": warnings,
        },
        "eml": eml,
        "spatial": spatial,
        "temporal": temporal,
        "taxonomic": taxonomic,
        "event_values": _event_values(event),
        "measurements": measurements,
        "relationships": relationships,
        "qc": qc.run(tables, cache_path=repo / "data" / "qc_cache" / "obis_lookups.json",
                     meta_path=archive_dir / "meta.xml"),
        "samples": {
            "event": _samples(
                event,
                ["eventID", "eventDate", "decimalLatitude", "decimalLongitude", "locality"],
            ),
            "occurrence": _samples(
                occurrence,
                ["occurrenceID", "occurrenceStatus", "scientificName", "scientificNameID"],
            ),
            "emof": _samples(
                emof,
                ["measurementID", "measurementType", "measurementValue",
                 "measurementUnit", "occurrenceID"],
            ),
        },
    }
