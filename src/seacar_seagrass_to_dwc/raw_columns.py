"""How the raw SEACAR export reads: one row per column of the pipe-delimited
export, with SEACAR's own definition (the Col_SAV sheet of the
SEACAR_Metadata.xlsx bundled with every export), what the column holds in this
dataset, and how the pipeline usually uses it. Plus one row per ParameterID:
the raw parameter and the measurement it became.

The report shows this at the top of each dataset page, so a reader knows where
each archive value came from before looking at the archive. Computed by the
bundle step (report_bundle.py) and cached in data/profile/<id>/raw_columns.json.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


CHUNK_ROWS = 500_000
EXAMPLES = 3
EXAMPLE_CHARS = 60

# How the pipeline's transforms usually use each SAV export column, per
# docs/dwc-target.md and prompts/transformation.md. Dataset-specific choices
# (e.g. a different event grain) are recorded in transformation.md.
COLUMN_USE = {
    "RowID": "Not used",
    "ProgramID": "Dataset id; first part of eventID",
    "ProgramName": "Dataset title (EML); not a per-record term",
    "Habitat": "habitat",
    "IndicatorID": "Not used (SEACAR indicator key)",
    "IndicatorName": "Not used (SEACAR indicator label)",
    "ParameterID": "Says what ResultValue measures; chooses measurementType; part of measurementID (P<id>)",
    "ParameterName": "Label of the parameter (with ParameterID, chooses measurementType)",
    "ParameterUnits": "Unit of ResultValue; sets measurementUnit",
    "ResultValue": "The value: measurementValue (converted where the method says, e.g. Braun-Blanquet midpoints); "
                   "a Presence/Absence value becomes occurrenceStatus",
    "SampleDate": "eventDate, year, month; part of eventID",
    "Year": "Not used (repeats SampleDate)",
    "Month": "Not used (repeats SampleDate)",
    "SEACAR_QAQCFlagCode": "Quality flag; in measurementRemarks and eventRemarks",
    "SEACAR_QAQC_Description": "Quality flag text; copied into measurementRemarks",
    "Include": "Rows with Include ≠ 1 (excluded by SEACAR QA) are dropped",
    "LocationID": "Used to find duplicate rows only",
    "ProgramLocationID": "Station; part of eventID and named in eventRemarks",
    "OriginalLatitude": "decimalLatitude (WGS84)",
    "OriginalLongitude": "decimalLongitude (WGS84)",
    "AreaID": "Not used (managed area key)",
    "ManagedAreaName": "locality",
    "AreaID_Buff": "Not used",
    "ManagedAreaName_Buff": "Not used",
    "EstuarineMarine": "Not used",
    "OIMMP": "Not used",
    "CHIMMP": "Not used",
    "CoralRegion": "Not used",
    "SpeciesID": "Taxon key into Ref_Species: scientificName, classification, WoRMS LSID; part of occurrenceID. "
                 "Non-taxon codes (e.g. Total seagrass) become event-level facts",
    "CommonIdentifier": "vernacularName; names the non-taxon codes",
    "SpeciesName": "Not used (scientificName comes from Ref_Species)",
    "GenusName": "genus",
    "Group1ID": "Not used",
    "SpeciesGroup1": "Seagrass or Macroalgae: chooses percentCover or macroalgaeCover",
    "Group2ID": "Not used",
    "SpeciesGroup2": "Not used",
    "Drift_Attached": "occurrenceRemarks",
    "SurveyMethod": "samplingProtocol",
    "HabitatClassification": "Not used",
    "ReportingLevel": "Checks the event grain (e.g. Quadrat)",
    "QuadSize_m2": "sampleSizeValue (square metre)",
    "Grid_n": "Method detail (grid points per quadrat); samplingProtocol when present",
    "AA_Reported": "Not used",
    "DA_Reported": "Not used",
    "ZeroCoverReported": "Not used",
    "PlotSize_m2": "sampleSizeValue when there is no quadrat size",
    "Depth_M": "verbatimDepth (m)",
    "QuadIdentifier": "Quadrat; last part of eventID (one event per quadrat) when filled",
    "SiteIdentifier": "Site; part of eventID when there is no quadrat key; eventRemarks",
    "ExportVersion": "Not used",
}


def load_definitions(xlsx_path: Path, sheet: str = "Col_SAV") -> dict[str, dict]:
    """Column name -> {datatype, description} from SEACAR's column dictionary."""
    try:
        sheet_df = pd.read_excel(xlsx_path, sheet_name=sheet, header=None, dtype=str)
    except (ValueError, FileNotFoundError):
        return {}
    header = sheet_df.index[sheet_df[0].str.strip().eq("Column Name")]
    if header.empty:
        return {}
    rows = sheet_df.loc[header[0] + 1:, [0, 1, 2]].dropna(subset=[0])
    return {str(name).strip(): {"datatype": None if pd.isna(kind) else str(kind).strip(),
                                "description": None if pd.isna(text) else " ".join(str(text).split())}
            for name, kind, text in rows.itertuples(index=False)}


def _example(value: str) -> str:
    return value if len(value) <= EXAMPLE_CHARS else value[:EXAMPLE_CHARS - 1] + "…"


def summarize_columns(txt_path: Path, xlsx_path: Path) -> dict:
    """Per column: SEACAR definition, filled/distinct counts, most common values."""
    definitions = load_definitions(xlsx_path)
    counts: dict[str, pd.Series] = {}
    total = 0
    for chunk in pd.read_csv(txt_path, sep="|", encoding="utf-8-sig", dtype=str,
                             keep_default_na=False, chunksize=CHUNK_ROWS):
        total += len(chunk)
        for column in chunk.columns:
            values = chunk[column].str.strip()
            values = values[values.ne("") & values.str.upper().ne("NULL")]
            found = values.value_counts()
            counts[column] = found if column not in counts else counts[column].add(found, fill_value=0)
    columns = []
    for column, found in counts.items():
        found = found.sort_values(ascending=False, kind="stable")
        definition = definitions.get(column, {})
        columns.append({
            "column": column,
            "datatype": definition.get("datatype"),
            "description": definition.get("description"),
            "filled": int(found.sum()),
            "distinct": int(len(found)),
            "examples": [_example(v) for v in found.index[:EXAMPLES]],
            "use": COLUMN_USE.get(column, "Not used"),
        })
    return {"file": txt_path.name, "rows": total, "columns": columns}


def _parameters(repo: Path, dataset_id: str) -> list[dict]:
    """Raw parameters (fetch profile) joined to the transform's mapping (its profile.json)."""
    def load(path: Path) -> dict:
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}

    raw = load(repo / "data" / "profile" / dataset_id / "raw_data_profile.json").get("parameters") or []
    mapped = load(repo / "transformations" / dataset_id / "output" / "profile.json").get("parameters")
    mapped = mapped.get("mapped", []) if isinstance(mapped, dict) else []
    by_id = {str(m.get("parameter_id")): m for m in mapped if isinstance(m, dict)}
    rows = []
    for p in raw:
        m = by_id.get(str(p.get("parameter_id")), {})
        rows.append({
            "parameter_id": str(p.get("parameter_id")),
            "name": p.get("name"),
            "units": p.get("units"),
            "rows": p.get("rows"),
            "measurement_type": m.get("measurement_type"),
            "measurement_unit": m.get("measurement_unit"),
            "mapping": m.get("mapping") or m.get("measurement_method"),
        })
    return rows


def raw_section(dataset_id: str, repo_root: Path) -> dict | None:
    """The report's raw-dataset section, or None when the raw export is not on disk."""
    dataset_id = str(dataset_id)
    raw_dir = repo_root / "data" / "raw" / dataset_id
    txt = sorted(raw_dir.glob("*.txt"))
    xlsx = sorted(raw_dir.glob("*.xlsx"))
    if not txt:
        return None
    txt_path, xlsx_path = txt[0], (xlsx[0] if xlsx else raw_dir / "SEACAR_Metadata.xlsx")
    stat = txt_path.stat()
    stamp = {"file": txt_path.name, "size": stat.st_size, "mtime": int(stat.st_mtime)}
    cache = repo_root / "data" / "profile" / dataset_id / "raw_columns.json"
    summary = None
    if cache.is_file():
        cached = json.loads(cache.read_text(encoding="utf-8"))
        if cached.get("stamp") == stamp:
            summary = cached["summary"]
    if summary is None:
        summary = summarize_columns(txt_path, xlsx_path)
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps({"stamp": stamp, "summary": summary}, indent=1), encoding="utf-8")
    # the use text is applied here, not cached, so edits to COLUMN_USE show at once
    columns = [{**c, "use": COLUMN_USE.get(c["column"], "Not used")} for c in summary["columns"]]
    return {**summary, "columns": columns, "parameters": _parameters(repo_root, dataset_id)}
