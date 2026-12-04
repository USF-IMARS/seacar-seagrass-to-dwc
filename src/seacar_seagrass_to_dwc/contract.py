"""Shared constants and checks for the Darwin Core Archive build/validate scripts.

The transformation stage writes three CSV tables using the exact column names
below (see docs/dwc-target.md). Keeping the contract in one place means the
build script, validator, and prompts cannot drift apart.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

DWC = "http://rs.tdwg.org/dwc/terms/"
GBIF = "http://rs.gbif.org/terms/1.0/"
META_XMLNS = "http://rs.tdwg.org/dwc/text/"
EML_NS = "eml://ecoinformatics.org/eml-2.1.1"
DC_NS = "http://purl.org/dc/terms/"
XSI_NS = "http://www.w3.org/2001/XMLSchema-instance"

EVENT_ROW_TYPE = f"{DWC}Event"
OCCURRENCE_ROW_TYPE = f"{DWC}Occurrence"
EMOF_ROW_TYPE = f"{GBIF}MeasurementOrFact"

# (column name, Darwin Core term URI), in output order.
EVENT_FIELDS = [
    ("eventID", f"{DWC}eventID"),
    ("eventDate", f"{DWC}eventDate"),
    ("year", f"{DWC}year"),
    ("month", f"{DWC}month"),
    ("samplingProtocol", f"{DWC}samplingProtocol"),
    ("sampleSizeValue", f"{DWC}sampleSizeValue"),
    ("sampleSizeUnit", f"{DWC}sampleSizeUnit"),
    ("habitat", f"{DWC}habitat"),
    ("decimalLatitude", f"{DWC}decimalLatitude"),
    ("decimalLongitude", f"{DWC}decimalLongitude"),
    ("geodeticDatum", f"{DWC}geodeticDatum"),
    ("countryCode", f"{DWC}countryCode"),
    ("stateProvince", f"{DWC}stateProvince"),
    ("locality", f"{DWC}locality"),
    ("verbatimDepth", f"{DWC}verbatimDepth"),
    ("eventRemarks", f"{DWC}eventRemarks"),
]

OCCURRENCE_FIELDS = [
    ("occurrenceID", f"{DWC}occurrenceID"),
    ("eventID", f"{DWC}eventID"),  # coreid join column
    ("basisOfRecord", f"{DWC}basisOfRecord"),
    ("occurrenceStatus", f"{DWC}occurrenceStatus"),
    ("scientificName", f"{DWC}scientificName"),
    ("scientificNameID", f"{DWC}scientificNameID"),
    ("taxonRank", f"{DWC}taxonRank"),
    ("kingdom", f"{DWC}kingdom"),
    ("phylum", f"{DWC}phylum"),
    ("class", f"{DWC}class"),
    ("order", f"{DWC}order"),
    ("family", f"{DWC}family"),
    ("genus", f"{DWC}genus"),
    ("vernacularName", f"{DWC}vernacularName"),
    ("taxonID", f"{DWC}taxonID"),
    ("occurrenceRemarks", f"{DWC}occurrenceRemarks"),
]

EMOF_FIELDS = [
    ("measurementID", f"{DWC}measurementID"),
    ("eventID", f"{DWC}eventID"),  # coreid join column
    ("occurrenceID", f"{DWC}occurrenceID"),  # blank for event-level facts
    ("measurementType", f"{DWC}measurementType"),
    ("measurementValue", f"{DWC}measurementValue"),
    ("measurementUnit", f"{DWC}measurementUnit"),
    ("measurementMethod", f"{DWC}measurementMethod"),
    ("measurementRemarks", f"{DWC}measurementRemarks"),
]

EVENT_COLUMNS = [name for name, _ in EVENT_FIELDS]
OCCURRENCE_COLUMNS = [name for name, _ in OCCURRENCE_FIELDS]
EMOF_COLUMNS = [name for name, _ in EMOF_FIELDS]

# Archive table key -> (file inside the DwC-A, contract columns).
ARCHIVE_TABLES = {
    "event": ("event.txt", EVENT_COLUMNS),
    "occurrence": ("occurrence.txt", OCCURRENCE_COLUMNS),
    "emof": ("extendedmeasurementorfact.txt", EMOF_COLUMNS),
}
ARCHIVE_FILES = [filename for filename, _ in ARCHIVE_TABLES.values()] + ["meta.xml", "eml.xml"]


def archive_zip_name(dataset_id: str) -> str:
    return f"seacar-{dataset_id}-dwca.zip"


def read_table(path: Path, columns: list[str], sep: str = ",") -> pd.DataFrame:
    """Read a transformation table, require the contract columns, and drop extras."""
    if not path.is_file():
        raise FileNotFoundError(f"missing table: {path}")
    df = pd.read_csv(path, sep=sep, dtype=str, keep_default_na=False)
    missing = [c for c in columns if c not in df.columns]
    if missing:
        raise ValueError(f"{path}: missing required columns: {', '.join(missing)}")
    extra = [c for c in df.columns if c not in columns]
    if extra:
        print(f"warning: {path}: ignoring extra columns: {', '.join(extra)}")
    return df[columns].fillna("").astype(str)


def read_dataset_json(path: Path) -> dict:
    if not path.is_file():
        raise FileNotFoundError(f"missing dataset metadata: {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"{path}: invalid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"{path}: expected a JSON object")
    return data


def _clean_value(value: str) -> str:
    return (
        str(value)
        .replace("\t", " ")
        .replace("\r", " ")
        .replace("\n", " ")
        .strip()
    )


def clean_table(df: pd.DataFrame) -> pd.DataFrame:
    """Remove tab/newline characters so the TSV writer never needs quoting."""
    return df.apply(lambda column: column.map(_clean_value))


def event_coverage(event: pd.DataFrame) -> tuple[dict | None, dict | None]:
    """Return (bbox, date_range) computed from the event table where possible."""
    lat = pd.to_numeric(event["decimalLatitude"], errors="coerce").dropna()
    lon = pd.to_numeric(event["decimalLongitude"], errors="coerce").dropna()
    bbox = None
    if not lat.empty and not lon.empty:
        bbox = {
            "south": float(lat.min()),
            "north": float(lat.max()),
            "west": float(lon.min()),
            "east": float(lon.max()),
        }

    dates = event["eventDate"].replace("", pd.NA).dropna().astype(str)
    date_range = None
    if not dates.empty:
        date_range = {"start": dates.min(), "end": dates.max()}

    return bbox, date_range


def validate_tables(
    event: pd.DataFrame,
    occurrence: pd.DataFrame,
    emof: pd.DataFrame,
) -> tuple[list[str], list[str]]:
    """Return (errors, warnings) for referential integrity and required keys."""
    errors: list[str] = []
    warnings: list[str] = []

    for label, df, key in [
        ("event", event, "eventID"),
        ("occurrence", occurrence, "occurrenceID"),
        ("emof", emof, "measurementID"),
    ]:
        if df[key].eq("").any():
            errors.append(f"{label}: {int(df[key].eq('').sum())} blank {key} value(s)")
        duplicated = int(df[key].duplicated().sum())
        if duplicated:
            errors.append(f"{label}: {duplicated} duplicate {key} value(s)")

    event_ids = set(event["eventID"])

    orphan_occurrences = sorted(set(occurrence["eventID"]) - event_ids)
    if orphan_occurrences:
        errors.append(
            f"occurrence: {len(orphan_occurrences)} eventID value(s) not in event.csv "
            f"(examples: {', '.join(orphan_occurrences[:5])})"
        )

    orphan_emof = sorted(set(emof["eventID"]) - event_ids)
    if orphan_emof:
        errors.append(
            f"emof: {len(orphan_emof)} eventID value(s) not in event.csv "
            f"(examples: {', '.join(orphan_emof[:5])})"
        )

    occurrence_ids = set(occurrence["occurrenceID"])
    emof_occurrence_ids = {v for v in emof["occurrenceID"] if v}
    orphan_facts = sorted(emof_occurrence_ids - occurrence_ids)
    if orphan_facts:
        errors.append(
            f"emof: {len(orphan_facts)} occurrenceID value(s) not in occurrence.csv "
            f"(examples: {', '.join(orphan_facts[:5])})"
        )

    if occurrence.empty:
        warnings.append("occurrence.csv has no data rows (valid for non-taxon datasets)")
    if emof.empty:
        warnings.append("emof.csv has no data rows")

    return errors, warnings
