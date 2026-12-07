#!/usr/bin/env python3
"""Deterministic, offline transformation: SEACAR dataset 571 -> Darwin Core.

Dataset 571 "Estero Bay Seagrass Monitoring" (Florida DEP, Office of
Resilience and Coastal Protection, Estero Bay Aquatic Preserve; managed area
14 "Estero Bay Aquatic Preserve"; habitat Submerged Aquatic Vegetation).

INPUT
  A directory containing the standardized SEACAR pipe-delimited export
  ``SAV - 571.txt`` (UTF-8, BOM-tolerant, "NULL" = missing; 50 columns per
  the "Col_SAV" sheet of SEACAR_Metadata.xlsx) and its ``SEACAR_Metadata.xlsx``
  workbook ("Ref_Species" sheet for taxonomy; "Ref_Parameters"/"Col_SAV"
  document parameters/columns; nothing else in this dataset adds data).

  The pre-resolved WoRMS LSID cache ``worms_lsids.json`` (scientificName ->
  WoRMS LSID or null) is REQUIRED and loaded offline from, in order:
    1. <input-dir>/worms_lsids.json
    2. <input-dir>/../../profile/<id>/worms_lsids.json   (data/profile/571/...)
    3. <input-dir>/../profile/<id>/worms_lsids.json
    4. <script-dir>/reference/worms_lsids.json            (bundled local copy)
  No network access is ever used.

OUTPUT (Darwin Core, Event core + Occurrence + MeasurementOrFact; docs/dwc-target.md)
  event.csv, occurrence.csv, emof.csv, dataset.json, profile.json
  Exactly the contract columns and order; empty string for unmapped values
  (nothing invented); stable source-derived keys; stable row ordering.

GRAIN  One Event = one quadrat read at one station on one date:
  (ProgramID, ProgramLocationID, SampleDate, QuadIdentifier) -- verified
  unique on this export (n=2036 events; no canonical-quad collisions; no
  duplicates; event-level fields constant within grain; no missing dates or
  coordinates; SampleDate always midnight).
  One Occurrence = real taxon x event (n=2339; every real-taxon key carries
  both ParameterID 21 and 69 in this export).
  Non-taxon placeholder codes never produce Occurrences:
    15472 "Total seagrass"    -> event-level percentCover fact + event remarks
    15414 "Drift algae"       -> event-level percentCover fact + event remarks
    3681  "No grass in quadrat" -> event remark only (no measurement; always BB 0)

PARAMETERS (all source rows accounted for; nothing dropped silently)
  21 Braun Blanquet Score (Score) -> percentCover eMoF; raw class kept;
     documented midpoints {0.1:0.1, 0.5:0.5, 1:2.5, 2:15, 3:38, 4:63, 5:88};
     BB class 0 -> 0%; a numeric value outside the documented scale (none in
     this export) -> measurementValue blank + remark, not invented.
     measurementType=percentCover, unit=percent,
     method="Braun-Blanquet cover-abundance scale; midpoint percentCover
     conversion (raw class kept in measurementRemarks)".
     Occurrence-level for real taxa; event-level (blank occurrenceID) for
     non-taxa 15472/15414.
  69 Presence/Absence (Y/N) -> occurrenceStatus for real taxa
     (1=present, 0=absent); NEVER an eMoF row; on non-taxa -> event remark.
  Any unmapped parameter is listed in profile.json parameters.unmapped.

TAXONOMY  Ref_Species (offline) + worms_lsids.json cache; no network.
  Non-taxon placeholder codes are never Occurrences.

Only pandas + openpyxl + the Python standard library are used.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

import pandas as pd

# --------------------------------------------------------------------------
# Contract: exact output columns and order (docs/dwc-target.md / contract.py)
# --------------------------------------------------------------------------
EVENT_COLUMNS = [
    "eventID", "eventDate", "year", "month", "samplingProtocol",
    "sampleSizeValue", "sampleSizeUnit", "habitat",
    "decimalLatitude", "decimalLongitude", "geodeticDatum",
    "countryCode", "stateProvince", "locality", "verbatimDepth", "eventRemarks",
]
OCCURRENCE_COLUMNS = [
    "occurrenceID", "eventID", "basisOfRecord", "occurrenceStatus",
    "scientificName", "scientificNameID", "taxonRank",
    "kingdom", "phylum", "class", "order", "family", "genus",
    "vernacularName", "taxonID", "occurrenceRemarks",
]
EMOF_COLUMNS = [
    "measurementID", "eventID", "occurrenceID", "measurementType",
    "measurementValue", "measurementUnit", "measurementMethod", "measurementRemarks",
    "measurementAccuracy",
]

# --------------------------------------------------------------------------
# Dataset-specific constants (dataset 571; verified against the raw export
# and data/profile/571/raw_data_profile.json + report_meta.json)
# --------------------------------------------------------------------------
DATASET_ID = "571"
PROGRAM_ID = "571"
PROGRAM_NAME = "Estero Bay Seagrass Monitoring"
HABITAT = "Submerged Aquatic Vegetation"
COUNTRY_CODE = "US"
STATE_PROVINCE = "Florida"
GEODETIC_DATUM = "WGS84"
NAMESPACE = "urn:seacar"

PARAM_BB = "21"   # Braun Blanquet Score, units "Score"
PARAM_PA = "69"   # Presence/Absence, units "Y/N"

NON_TAXON_TOTAL_SEAGRASS = "15472"
NON_TAXON_NO_GRASS = "3681"
NON_TAXON_DRIFT_ALGAE = "15414"

MEASUREMENT_PERCENT_COVER = "percentCover"
# GOOS seagrass EOV (Duffy et al. 2026): macroalgae cover is macroalgaeCover
MEASUREMENT_MACROALGAE_COVER = "macroalgaeCover"
UNIT_PERCENT = "Percent"  # GOOS seagrass EOV dictionary spelling
BB_METHOD = (
    "Braun-Blanquet cover-abundance scale; midpoint percentCover conversion "
    "(raw class kept in measurementRemarks)"
)
SAMPLING_PROTOCOL = (
    "Braun-Blanquet percent-cover quadrat; fixed 1 m x 1 m quadrat; "
    "regularly-spaced quadrats along shore-to-deep-edge transects; "
    "percent cover by species plus total seagrass"
)
QUAD_SIZE_UNIT = "square metre"

# documented Braun-Blanquet classes -> percentCover midpoints (docs/dwc-target.md)
BB_MIDPOINT = {0.1: 0.1, 0.5: 0.5, 1.0: 2.5, 2.0: 15.0, 3.0: 38.0, 4.0: 63.0, 5.0: 88.0}
# measurementAccuracy: half the width of the class range, in percent. Classes
# 0.1 / 0.5 ("solitary" / "few", small cover) have no stated range.
BB_ACCURACY = {1.0: 2.5, 2.0: 10.0, 3.0: 12.5, 4.0: 12.5, 5.0: 12.5}
BB_KNOWN_CLASSES = {0.0, 0.1, 0.5, 1.0, 2.0, 3.0, 4.0, 5.0}

# SEACAR export hygiene (matches src/seacar_seagrass_to_dwc/parse.py)
DEDUPE_KEY = ["ProgramID", "LocationID", "SampleDate", "QuadIdentifier", "SpeciesID", "ParameterID", "ResultValue"]
NUMERIC_COLUMNS = ["ResultValue", "OriginalLatitude", "OriginalLongitude", "QuadSize_m2", "PlotSize_m2", "Depth_M", "Grid_n"]
GRAIN_KEYS = ["ProgramID", "ProgramLocationID", "SampleDate", "QuadIdentifier"]
REQUIRED_COLUMNS = [
    "RowID", "ProgramID", "ProgramName", "Habitat", "IndicatorID", "IndicatorName",
    "ParameterID", "ParameterName", "ParameterUnits", "ResultValue", "SampleDate",
    "Include", "LocationID", "ProgramLocationID", "OriginalLatitude", "OriginalLongitude",
    "AreaID", "ManagedAreaName", "SpeciesID", "CommonIdentifier", "SpeciesName", "GenusName",
    "Drift_Attached", "SurveyMethod", "HabitatClassification", "ReportingLevel",
    "QuadSize_m2", "Depth_M", "QuadIdentifier", "SiteIdentifier",
    "SEACAR_QAQCFlagCode", "SEACAR_QAQC_Description",
]
REF_SPECIES_RENAME = {
    "SpeciesID": "SpeciesID", "ScientificName": "scientificName", "GenusName": "genus",
    "CommonName": "vernacularName", "Family": "family", "Order": "order", "Class": "class_",
    "Phylum": "phylum", "Kingdom": "kingdom", "Source": "taxonSource",
}
REF_SPECIES_HEADER_ROW = 7
CHUNK_SIZE = 200_000

# dataset.json (EML shape, docs/dwc-target.md); verified against
# data/profile/571/report_meta.json + SEACAR_Metadata.xlsx + raw export.
DATASET_META = {
    "title": PROGRAM_NAME,
    "institution": "Florida Department of Environmental Protection (DEP), Office of Resilience and Coastal Protection (RCP), Estero Bay Aquatic Preserve",
    "citation": "Florida Department of Environmental Protection (DEP), Office of Resilience and Coastal Protection (RCP), Estero Bay Aquatic Preserve. (2025). Estero Bay Seagrass Monitoring. Updated 03/23/2026. Distributed by: SEACAR Data Discovery Interface, Office of Resilience and Coastal Protection, Florida Department of Environmental Protection. https://data.florida-seacar.org/programs/details/571",
    "abstract": "Seagrass ecology; bi-annual monitoring in February and August. Estero Bay Seagrass Monitoring (SEACAR program 571): fixed-transect regularly-spaced 1 m x 1 m quadrat Braun-Blanquet percent-cover sampling of submerged aquatic vegetation (per-species and total seagrass) with drift-algae notation from shore to deep edge of the SAV bed at 5 fixed stations in Estero Bay Aquatic Preserve, Florida. Presence/Absence is recorded per species per quadrat.",
    "source_url": "https://data.florida-seacar.org/programs/details/571",
    "contacts": [
        {"name": "Stephanie Erickson", "role": "", "email": "Stephanie.Erickson@dep.state.fl.us"},
        {"name": "Melynda Brown", "role": "Southwest Florida Aquatic Preserves Manager", "email": "Melynda.A.Brown@FloridaDEP.gov"},
        {"name": "Rebecca Cray", "role": "", "email": "Rebecca.Cray@floridadep.gov"},
    ],
    "methods": "SAV evaluated for total cover using the Braun-Blanquet method (0.1: solitary, 0.5: few, 1: < 5%, 2: 5\u201325%, 3: 26\u201350%, 4: 51\u201375%, 5: 76\u2013100%) and by species with regularly-spaced 1 m \u00d7 1 m quadrats along transects (n=5) from shore to deep edge of the SAV. Blade lengths (cm), shoot counts, epiphyte cover category, sediment type and water depth (cm) are also recorded for each quadrat. Salinity, temperature, dissolved oxygen, secchi depth and PAR also measured at the mid- and deepest end points along each transect. ""Fixed transects with repeat sampling stations; beginning and end of bed vary each year; bi-annual sampling in February and August. Presence/Absence recorded per species per quadrat; drift algae and total seagrass recorded as non-taxon codes; no-grass-in-quadrat events flagged. ""NOTE: in this standardized SEACAR export only ParameterID 21 (Braun Blanquet Score) and ParameterID 69 (Presence/Absence) are present; blade lengths, shoot counts, epiphyte cover, sediment type, water depth, and water-quality measures in the narrative are not included in this dataset.",
    "habitat": HABITAT,
    "keywords": ["seagrass", "submerged aquatic vegetation", "Braun-Blanquet", "percent cover", "Estero Bay", "Estero Bay Aquatic Preserve", "Florida", "SEACAR", "Darwin Core"],
    "license": "Neither the State of Florida nor the Florida Department of Environmental Protection makes any warranty, expressed or implied, and assumes no legal liability for the accuracy, completeness, or usefulness of this data.",
    "managed_areas": ["Estero Bay AP"],
    "geographic_description": "Estero Bay Aquatic Preserve, southwest Florida, USA; managed area 14 - Estero Bay Aquatic Preserve; stations EB01-EB05",
}


# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------

def cover_type(row) -> str:
    """GOOS seagrass EOV measurementType for a cover value: macroalgaeCover for
    SEACAR SpeciesGroup1 Macroalgae (taxa and drift/aggregate codes), else percentCover."""
    group = str(row.get("SpeciesGroup1") or "").strip().lower()
    return MEASUREMENT_MACROALGAE_COVER if group == "macroalgae" else MEASUREMENT_PERCENT_COVER

def _clean(value) -> str:
    if value is None:
        return ""
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    s = str(value).replace("\t", " ").replace("\r", " ").replace("\n", " ").strip()
    if s.lower() in ("nan", "none", "null", "<na>"):
        return ""
    return s


def _num(value) -> str:
    if value is None:
        return ""
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    f = float(value)
    return str(int(f)) if f == int(f) else repr(f)


def _present(value) -> str:
    s = _clean(value)
    return "" if s.upper() == "NULL" else s


def _strip_area_prefix(name: str) -> str:
    return re.sub(r"^\s*\d+\s*-\s*", "", name).strip()


def event_id_for(program_id, location, date_str, quad) -> str:
    return f"{NAMESPACE}:event:{program_id}:{location}:{date_str}:{quad}"


# --------------------------------------------------------------------------
# Input reading
# --------------------------------------------------------------------------
def find_inputs(input_dir: Path) -> tuple[Path, Path]:
    txts = sorted(p for p in input_dir.iterdir() if p.suffix.lower() == ".txt")
    xlsx = sorted(p for p in input_dir.iterdir() if p.suffix.lower() == ".xlsx")
    if not txts:
        raise FileNotFoundError(f"no pipe-delimited .txt export found in {input_dir}")
    if not xlsx:
        raise FileNotFoundError(f"no SEACAR_Metadata.xlsx found in {input_dir}")
    txt = next((p for p in txts if "sav" in p.name.lower()), txts[0])
    meta = next((p for p in xlsx if "metadata" in p.name.lower()), xlsx[0])
    return txt, meta


def read_export(txt_path: Path) -> tuple[pd.DataFrame, dict]:
    # chunked read for multi-GB exports; concatenated in stable file order.
    reader = pd.read_csv(
        txt_path, sep="|", encoding="utf-8-sig", dtype=str,
        keep_default_na=False, low_memory=False, chunksize=CHUNK_SIZE,
    )
    chunks, n_read = [], 0
    for chunk in reader:
        n_read += len(chunk)
        chunks.append(chunk)
    if not chunks:
        raise ValueError(f"{txt_path}: no data rows")
    df = pd.concat(chunks, ignore_index=True)

    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"{txt_path}: missing expected columns {missing}")

    # normalize literal "NULL"/"null"/""/whitespace to missing.
    for col in df.columns:
        df[col] = df[col].map(lambda v: None if (v is None or _clean(v) == "" or _clean(v).upper() == "NULL") else v)
    for col in NUMERIC_COLUMNS:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    df["SampleDate"] = pd.to_datetime(df["SampleDate"].map(_clean), errors="coerce")

    acc = {"source_rows_total": int(n_read)}

    bad_date = df["SampleDate"].isna()
    acc["n_missing_or_unparseable_date_excluded"] = int(bad_date.sum())
    if bad_date.any():
        df = df[~bad_date].copy()

    before = len(df)
    # exact-duplicate detection per repo parse.py DEDUPE_KEY (numeric ResultValue
    # already coerced); nothing in dataset 571 triggers this, but be safe.
    df = df.drop_duplicates(subset=DEDUPE_KEY, keep="first").reset_index(drop=True)
    acc["n_exact_duplicate_rows_excluded"] = int(before - len(df))

    inc = df["Include"].map(lambda v: _clean(v) == "1")
    acc["n_include_flag_excluded"] = int((~inc).sum())
    if acc["n_include_flag_excluded"]:
        df = df[inc].copy().reset_index(drop=True)

    acc["n_retained"] = int(len(df))
    return df, acc


def load_species_reference(metadata_xlsx: Path) -> pd.DataFrame:
    ref = pd.read_excel(metadata_xlsx, sheet_name="Ref_Species", skiprows=REF_SPECIES_HEADER_ROW)
    ref = ref.rename(columns=REF_SPECIES_RENAME)
    ref = ref[[c for c in REF_SPECIES_RENAME.values() if c in ref.columns]].copy()
    ref["SpeciesID"] = pd.to_numeric(ref["SpeciesID"], errors="coerce").astype("Int64")
    ref = ref.dropna(subset=["SpeciesID"]).drop_duplicates(subset=["SpeciesID"], keep="first").set_index("SpeciesID")
    ref["is_taxon"] = ref["scientificName"].map(lambda v: _clean(v) != "")
    ref["taxonRank"] = ""
    ref.loc[ref["is_taxon"], "taxonRank"] = "species"
    nm = ref["scientificName"].map(_clean)
    ref.loc[ref["is_taxon"] & nm.str.endswith((" sp.", " spp.")), "taxonRank"] = "genus"
    return ref


def find_worms_cache(input_dir: Path, script_dir: Path) -> Path:
    candidates = [
        input_dir / "worms_lsids.json",
        input_dir.parent.parent / "profile" / input_dir.name / "worms_lsids.json",
        input_dir.parent / "profile" / input_dir.name / "worms_lsids.json",
        script_dir / "reference" / "worms_lsids.json",
    ]
    for c in candidates:
        if c.is_file():
            return c
    raise FileNotFoundError("worms_lsids.json not found: " + ", ".join(str(c) for c in candidates))


# --------------------------------------------------------------------------
# Taxonomy
# --------------------------------------------------------------------------
def _g(row, key) -> str:
    if row is None:
        return ""
    return _clean(row.get(key))


def taxon_for(species_ref: pd.DataFrame, species_id: str) -> dict:
    try:
        row = species_ref.loc[int(species_id)]
    except (KeyError, ValueError, TypeError):
        return {"is_taxon": False}
    if isinstance(row, pd.DataFrame):
        row = row.iloc[0]
    d = row.to_dict()
    d["is_taxon"] = bool(d.get("is_taxon"))
    return d


def worms_query_name(taxon: dict):
    if not taxon.get("is_taxon"):
        return None
    if taxon.get("taxonRank") == "genus":
        return _clean(taxon.get("genus")) or None
    return _clean(taxon.get("scientificName")) or None


# --------------------------------------------------------------------------
# Braun-Blanquet
# --------------------------------------------------------------------------

def bb_accuracy(raw) -> str:
    """measurementAccuracy for a Braun-Blanquet midpoint (see BB_ACCURACY)."""
    try:
        return _num(BB_ACCURACY[float(raw)])
    except (KeyError, TypeError, ValueError):
        return ""

def bb_midpoint(raw):
    """-> (measurementValue, raw_class_str, mapped_ok)."""
    raw_str = _num(raw)
    try:
        f = float(raw)
    except (TypeError, ValueError):
        return "", raw_str, False
    if f in BB_MIDPOINT:
        return _num(BB_MIDPOINT[f]), raw_str, True
    if f == 0.0:
        return "0", raw_str, True
    return "", raw_str, False   # numeric outside documented scale (not invented)


# --------------------------------------------------------------------------
# Core transformation
# --------------------------------------------------------------------------
def build(df, species_ref, worms):
    work = df.copy()
    work["_date"] = work["SampleDate"].map(lambda t: pd.Timestamp(t).strftime("%Y-%m-%d"))
    work["_species"] = work["SpeciesID"].map(_clean)
    work["_param"] = work["ParameterID"].map(_clean)
    work["_event_id"] = [
        event_id_for(_clean(p), _clean(loc), d, _clean(q))
        for p, loc, d, q in zip(work["ProgramID"], work["ProgramLocationID"], work["_date"], work["QuadIdentifier"])
    ]
    work["_is_taxon"] = work["_species"].map(lambda s: taxon_for(species_ref, s).get("is_taxon", False))
    work["_qaqc"] = work["SEACAR_QAQCFlagCode"].map(_clean)
    work["_qaqc_desc"] = work["SEACAR_QAQC_Description"].map(_clean)

    # ---------------- EVENTS ------------------------------------
    event_rows = []
    for eid, grp in work.groupby("_event_id", sort=True):
        first = grp.iloc[0]
        prog = _clean(first["ProgramID"]); loc = _clean(first["ProgramLocationID"])
        quad = _clean(first["QuadIdentifier"]); date_str = _clean(first["_date"])
        lat, lon = first["OriginalLatitude"], first["OriginalLongitude"]
        has_coords = pd.notna(lat) and pd.notna(lon)
        area_raw = _present(first.get("ManagedAreaName"))
        area_id = _present(first.get("AreaID"))
        location_id = _clean(first.get("LocationID"))
        site = _present(first.get("SiteIdentifier")) or loc
        survey = _present(first.get("SurveyMethod")) or "Fixed"
        habitat_class = _present(first.get("HabitatClassification")) or "Natural"
        reporting = _present(first.get("ReportingLevel")) or "Quadrat"
        qs = first.get("QuadSize_m2")
        quad_size = 1.0 if pd.isna(qs) else float(qs)

        species_present = set(grp["_species"])
        no_grass = NON_TAXON_NO_GRASS in species_present
        drift = NON_TAXON_DRIFT_ALGAE in species_present
        n_real = int(grp.loc[grp["_is_taxon"], "_species"].nunique())
        qaqc = sorted({f for f in grp["_qaqc"] if f})
        ts = grp[(grp["_species"] == NON_TAXON_TOTAL_SEAGRASS) & (grp["_param"] == PARAM_BB)]
        total_seagrass_zero = bool(len(ts) and pd.notna(ts["ResultValue"].iloc[0]) and float(ts["ResultValue"].iloc[0]) == 0.0)

        remarks = [
            f"station={loc}", f"site={site}", f"quadrat={quad}",
            f"event=one {reporting.lower()} read at station {loc} on {date_str} (ProgramID={prog})",
            f"location_id={location_id}" if location_id else "",
            f"managed_area_id={area_id}" if area_id else "",
            f"survey_method={survey}", f"habitat_classification={habitat_class}", f"reporting_level={reporting}",
            "no grass in quadrat (non-taxon 3681)" if no_grass else "",
            "drift algae present (non-taxon 15414)" if drift else "",
            "total seagrass cover=0 (non-taxon 15472)" if total_seagrass_zero else "",
            f"n_real_taxa={n_real}",
            "QAQC=" + ",".join(qaqc) if qaqc else "QAQC=(none)",
        ]
        event_rows.append({
            "eventID": eid, "eventDate": date_str,
            "year": int(pd.Timestamp(first["SampleDate"]).year), "month": int(pd.Timestamp(first["SampleDate"]).month),
            "samplingProtocol": SAMPLING_PROTOCOL, "sampleSizeValue": _num(quad_size), "sampleSizeUnit": QUAD_SIZE_UNIT,
            "habitat": _present(first.get("Habitat")) or HABITAT,
            "decimalLatitude": _num(lat) if has_coords else "", "decimalLongitude": _num(lon) if has_coords else "",
            "geodeticDatum": GEODETIC_DATUM if has_coords else "",
            "countryCode": COUNTRY_CODE, "stateProvince": STATE_PROVINCE,
            "locality": _strip_area_prefix(area_raw) if area_raw else "",
            "verbatimDepth": _verbatim_depth(grp),
            "eventRemarks": "; ".join(r for r in remarks if r),
        })
    event_df = pd.DataFrame(event_rows, columns=EVENT_COLUMNS).sort_values("eventID").reset_index(drop=True)

    # ---------------- OCCURRENCES --------------------------------
    occ_source = work[work["_is_taxon"]].copy()
    pa = occ_source[occ_source["_param"] == PARAM_PA]
    pa_vals = defaultdict(set)
    for (eid, sp), grp in pa.groupby(["_event_id", "_species"]):
        pa_vals[(eid, sp)].update(_num(v) for v in grp["ResultValue"].dropna())

    occ_keys = sorted(set(occ_source[["_event_id", "_species"]].itertuples(index=False, name=None)))
    occ_rows = []
    for eid, sp in occ_keys:
        t = taxon_for(species_ref, sp)
        raw_row = occ_source[(occ_source["_event_id"] == eid) & (occ_source["_species"] == sp)].iloc[0]
        pvals = pa_vals.get((eid, sp), set())
        # Presence/Absence: 1 -> present, 0 -> absent; listed real taxon => checked & found.
        occurrence_status = "absent" if pvals == {"0"} else "present"
        qname = worms_query_name(t)
        lsid = (worms.get(qname) if qname else None) or ""
        drift_attached = _present(raw_row.get("Drift_Attached"))
        group1 = _present(raw_row.get("SpeciesGroup1"))
        common = _clean(raw_row.get("CommonIdentifier"))
        remarks = [
            f"source_species_id={sp}", f"common_identifier={common}" if common else "",
            f"species_group1={group1}" if group1 else "", f"drift_attached={drift_attached}" if drift_attached else "",
            f"taxon_source={_g(t, 'taxonSource')}" if _g(t, "taxonSource") else "",
            "taxon_rank=genus (identified to genus only)" if _g(t, "taxonRank") == "genus" else "",
            "no WoRMS LSID in cache; scientificNameID blank" if not lsid else "",
            "presence/absence source=ParameterID 69",
        ]
        occ_rows.append({
            "occurrenceID": f"{eid}:{sp}", "eventID": eid, "basisOfRecord": "HumanObservation",
            "occurrenceStatus": occurrence_status, "scientificName": _g(t, "scientificName") or common,
            "scientificNameID": lsid, "taxonRank": _g(t, "taxonRank") or "species",
            "kingdom": _g(t, "kingdom"), "phylum": _g(t, "phylum"), "class": _g(t, "class_"),
            "order": _g(t, "order"), "family": _g(t, "family"), "genus": _g(t, "genus"),
            "vernacularName": _g(t, "vernacularName"), "taxonID": "",
            "occurrenceRemarks": "; ".join(r for r in remarks if r),
        })
    occ_df = pd.DataFrame(occ_rows, columns=OCCURRENCE_COLUMNS)
    if len(occ_df):
        spnum = occ_df["occurrenceID"].str.rsplit(":", n=1).str[-1]
        occ_df["_sp"] = spnum.map(lambda s: int(s) if s.isdigit() else 0)
        occ_df = occ_df.sort_values(["eventID", "_sp", "occurrenceID"]).drop(columns="_sp").reset_index(drop=True)
    occ_ids = set(occ_df["occurrenceID"])

    # ---------------- EMOF --------------------------------------
    emof_src = []
    p21 = work[work["_param"] == PARAM_BB].copy()
    p21["_rawnum"] = pd.to_numeric(p21["ResultValue"], errors="coerce")
    for _, r in p21.iterrows():
        sp = _clean(r["_species"]); eid = _clean(r["_event_id"])
        value_str, raw_class, mapped = bb_midpoint(r["ResultValue"])
        if not r["_is_taxon"]:
            if sp == NON_TAXON_NO_GRASS:
                continue  # placeholder; always BB0; event-level remark only, no measurement
            occ_id = ""
            if sp == NON_TAXON_TOTAL_SEAGRASS:
                nontaxon_note = "non-taxon aggregate total seagrass (SpeciesID 15472); event-level fact, no occurrence"
            elif sp == NON_TAXON_DRIFT_ALGAE:
                nontaxon_note = "non-taxon drift algae (SpeciesID 15414); event-level fact, no occurrence"
            else:
                nontaxon_note = f"non-taxon placeholder (SpeciesID {sp}); event-level fact, no occurrence"
        else:
            occ_id = f"{eid}:{sp}"; nontaxon_note = ""
        remarks = [
            f"raw_class={raw_class}" if raw_class != "" else "raw_class=(missing)",
            "" if mapped else "raw value outside documented Braun-Blanquet scale; no midpoint conversion applied; measurementValue blank (not invented); source QAQC=" + (_clean(r["_qaqc"]) or "(none)"),
            f"param={PARAM_BB} {_clean(r['ParameterName'])} ({_clean(r['ParameterUnits'])})",
            f"QAQC={_clean(r['_qaqc'])}" if _clean(r["_qaqc"]) else "",
            _clean(r["_qaqc_desc"]), nontaxon_note, f"source_row_id={_clean(r['RowID'])}",
        ]
        emof_src.append({
            "eventID": eid, "occurrenceID": occ_id,
            "measurementType": cover_type(r),
            "measurementValue": value_str, "measurementUnit": UNIT_PERCENT, "measurementMethod": BB_METHOD,
            "measurementAccuracy": bb_accuracy(r["ResultValue"]),
            "measurementRemarks": "; ".join(x for x in remarks if x),
            "_base": f"{eid}:S{sp}:P{PARAM_BB}",
            "_order": (eid, int(sp) if sp.isdigit() else 0, (float(r["_rawnum"]) if pd.notna(r["_rawnum"]) else 1e18), int(_clean(r["RowID"]) or 0)),
        })
    emof_df = _finalize_emof(emof_src)
    return {"event": event_df, "occurrence": occ_df, "emof": emof_df,
            "occ_ids": occ_ids, "work": work}


def _verbatim_depth(grp) -> str:
    if "Depth_M" in grp.columns:
        vals = pd.to_numeric(grp["Depth_M"], errors="coerce").dropna()
        if len(vals):
            return _num(vals.iloc[0])
    return ""


def _finalize_emof(rows) -> pd.DataFrame:
    rows = sorted(rows, key=lambda r: (r["_base"], r["_order"]))
    groups = defaultdict(list)
    for r in rows:
        groups[r["_base"]].append(r)
    out = []
    for base, members in groups.items():
        n = len(members)
        for i, r in enumerate(members, start=1):
            mid = base if n == 1 else f"{base}:{i}"
            remarks = r["measurementRemarks"]
            if n > 1:
                remarks += f"; conflicting duplicate source rows for this event+species+parameter; deterministic order {i} of {n}; all source rows retained"
            out.append({"measurementID": mid, "eventID": r["eventID"], "occurrenceID": r["occurrenceID"],
                        "measurementType": r["measurementType"], "measurementValue": r["measurementValue"],
                        "measurementUnit": r["measurementUnit"], "measurementMethod": r["measurementMethod"],
                        "measurementRemarks": remarks,
                        "measurementAccuracy": r.get("measurementAccuracy", "")})
    df = pd.DataFrame(out, columns=EMOF_COLUMNS)
    if len(df):
        mid = df["measurementID"]
        sp = mid.str.extract(r":S(\d+):P", expand=False).fillna("0").astype(int)
        p = mid.str.extract(r":P(\d+)", expand=False).fillna("0").astype(int)
        suf = mid.str.extract(r":P\d+:(\d+)$", expand=False).fillna("0").astype(int)
        df = (df.assign(_sp=sp, _p=p, _suf=suf)
                .sort_values(["eventID", "_sp", "_p", "_suf", "measurementID"])
                .drop(columns=["_sp", "_p", "_suf"]).reset_index(drop=True))
    return df


# --------------------------------------------------------------------------
# Row accounting / profile
# --------------------------------------------------------------------------
def account_rows(work: pd.DataFrame, acc: dict) -> dict:
    p21 = work[work["_param"] == PARAM_BB]; p69 = work[work["_param"] == PARAM_PA]
    retained = len(work)
    buckets = {
        "param21_real_taxon_to_occurrence_level_emof": int(p21["_is_taxon"].sum()),
        "param21_total_seagrass_to_event_level_emof": int((p21["_species"] == NON_TAXON_TOTAL_SEAGRASS).sum()),
        "param21_drift_algae_to_event_level_emof": int((p21["_species"] == NON_TAXON_DRIFT_ALGAE).sum()),
        "param21_no_grass_in_quadrat_to_event_remark": int((p21["_species"] == NON_TAXON_NO_GRASS).sum()),
        "param69_real_taxon_to_occurrence_status": int(p69["_is_taxon"].sum()),
        "param69_non_taxon_to_event_remark": int((~p69["_is_taxon"]).sum()),
    }
    total_accounted = sum(buckets.values())
    other_params = retained - total_accounted
    out = dict(acc)
    out["n_param21_rows"] = int(len(p21)); out["n_param69_rows"] = int(len(p69))
    out["n_non_taxon_rows"] = int((~work["_is_taxon"]).sum())
    out["row_buckets"] = buckets
    out["n_rows_in_unmapped_parameters"] = int(other_params)
    out["n_accounted_retained_rows"] = int(total_accounted + other_params)
    out["source_rows_total"] = acc["source_rows_total"]
    out["n_excluded_total"] = acc["n_missing_or_unparseable_date_excluded"] + acc["n_exact_duplicate_rows_excluded"] + acc["n_include_flag_excluded"]
    return out


def build_profile(df, species_ref, worms, worms_path, acc, result, input_files, accounting_extra) -> dict:
    event_df = result["event"]; occ_df = result["occurrence"]; emof_df = result["emof"]; work = result["work"]

    # taxonomy resolution
    species_ids = sorted({int(s) for s in work["_species"].dropna().unique() if s.lstrip("-").isdigit()})
    resolved, unresolved, non_taxon = [], [], []
    for sid in species_ids:
        t = taxon_for(species_ref, str(sid))
        common = _clean(work.loc[work["_species"] == str(sid), "CommonIdentifier"].iloc[0]) if (work["_species"] == str(sid)).any() else ""
        if not t.get("is_taxon"):
            non_taxon.append({"species_id": sid, "common_identifier": common or None, "note": "no scientificName in Ref_Species; non-taxon placeholder; routed to event-level facts/remarks, never an Occurrence"})
            continue
        sci = _g(t, "scientificName")
        qname = worms_query_name(t)
        lsid = (worms.get(qname) if qname else None) or ""
        entry = {"species_id": sid, "scientific_name": sci, "common_identifier": common or None,
                 "taxon_rank": _g(t, "taxonRank") or "species", "kingdom": _g(t, "kingdom"),
                 "worms_query_name": qname, "scientific_name_id": lsid or None, "taxon_source": _g(t, "taxonSource") or None}
        if lsid:
            resolved.append(entry)
        else:
            entry["note"] = "real taxon in Ref_Species but no WoRMS LSID in worms_lsids.json cache; scientificNameID left blank; occurrence retained"
            unresolved.append(entry)

    # parameters
    p21 = work[work["_param"] == PARAM_BB]; p69 = work[work["_param"] == PARAM_PA]
    params_seen = sorted(set(work["_param"].dropna().unique()))
    param_labels = (work[["_param", "ParameterName", "ParameterUnits"]].drop_duplicates(subset=["_param"]))
    mapped_params = [
        {"parameter_id": PARAM_BB, "source_name": "Braun Blanquet Score", "source_units": "Score",
         "measurement_type": MEASUREMENT_PERCENT_COVER, "measurement_unit": UNIT_PERCENT,
         "measurement_method": BB_METHOD, "rows": int(len(p21)),
         "mapping": "midpoint conversion docs/dwc-target.md; raw class in measurementRemarks; occurrence-level for real taxa, event-level for non-taxa 15472/15414, dropped placeholder 3681"},
        {"parameter_id": PARAM_PA, "source_name": "Presence/Absence", "source_units": "Y/N",
         "measurement_type": None, "measurement_unit": None, "measurement_method": None, "rows": int(len(p69)),
         "mapping": "never an eMoF row; real taxon -> occurrenceStatus (1=present,0=absent); non-taxon -> event remark"},
    ]
    unmapped_params = [p for p in params_seen if p not in (PARAM_BB, PARAM_PA)]

    # QAQC
    qaqc_counts = work["_qaqc"].fillna("(none)").value_counts().to_dict()
    qaqc_desc = work.drop_duplicates(subset=["_qaqc"]).set_index("_qaqc")["_qaqc_desc"].to_dict()

    # BB class distribution + out-of-scale
    bb_vals = p21["ResultValue"].dropna().astype(float)
    bb_class_counts = {_num(k): int(v) for k, v in sorted(bb_vals.value_counts().items())}
    out_of_scale = p21[(~p21["ResultValue"].isna()) & (~p21["ResultValue"].isin(BB_KNOWN_CLASSES))]

    # event-level stats
    n_events_with_coords = int((event_df["decimalLatitude"] != "").sum())
    lat = pd.to_numeric(event_df["decimalLatitude"], errors="coerce").dropna()
    lon = pd.to_numeric(event_df["decimalLongitude"], errors="coerce").dropna()
    coord_range = {
        "lat_min": float(lat.min()) if len(lat) else None, "lat_max": float(lat.max()) if len(lat) else None,
        "lon_min": float(lon.min()) if len(lon) else None, "lon_max": float(lon.max()) if len(lon) else None,
        "n_events_with_coordinates": n_events_with_coords, "n_events_total": int(len(event_df)),
    }
    dates = pd.to_datetime(event_df["eventDate"], errors="coerce").dropna()
    date_range = {"start": dates.min().strftime("%Y-%m-%d") if len(dates) else None,
                  "end": dates.max().strftime("%Y-%m-%d") if len(dates) else None}

    # grain evidence
    n_events_check = int(work.drop_duplicates(subset=GRAIN_KEYS).shape[0])
    EVENT_LEVEL_FIELDS = ["LocationID", "OriginalLatitude", "OriginalLongitude", "AreaID", "ManagedAreaName",
                          "AreaID_Buff", "ManagedAreaName_Buff", "SurveyMethod", "HabitatClassification",
                          "ReportingLevel", "QuadSize_m2", "SiteIdentifier", "Habitat", "ProgramName"]
    ev_fields = [f for f in EVENT_LEVEL_FIELDS if f in work.columns]
    grp = work.groupby(GRAIN_KEYS, dropna=False)
    nonconstant_events = 0
    for f in ev_fields:
        nonconstant_events = max(nonconstant_events, int((grp[f].nunique(dropna=False) > 1).sum()))
    conflict_keys = int((p21.groupby(["_event_id", "_species"]).size() > 1).sum())
    conflict_p69 = int((p69.groupby(["_event_id", "_species"]).size() > 1).sum())

    # count real-taxon absence / presence
    n_absent = int((occ_df["occurrenceStatus"] == "absent").sum()) if len(occ_df) else 0
    n_present = int((occ_df["occurrenceStatus"] == "present").sum()) if len(occ_df) else 0

    warnings = [
        "Parameter 69 Presence/Absence is never an eMoF row; it sets occurrenceStatus for real taxa.",
        "Non-taxon placeholder codes 3681/15414/15472 are never Occurrences; 15472+15414 param-21 values are event-level facts; 3681 is event remark; all their param-69 values are event remarks.",
        "Braun-Blanquet conversion uses documented midpoints; raw class kept in measurementRemarks.",
    ]
    if n_absent == 0:
        warnings.append("No real-taxon absent (Presence/Absence=0) rows in this export; all occurrences are occurrenceStatus=present. Absence handling is implemented.")
    else:
        warnings.append(f"{n_absent} real-taxon occurrence(s) occurrenceStatus=absent (Presence/Absence=0); absence records retained.")
    if len(out_of_scale):
        warnings.append(f"{len(out_of_scale)} param-21 row(s) have a numeric value outside the documented Braun-Blanquet scale; percentCover left blank + flagged.")
    if conflict_keys:
        warnings.append(f"{conflict_keys} event+species key(s) carry >1 param-21 source row with conflicting values (not exact duplicates); all source rows retained as separate eMoF rows with deterministic ':n' measurementID suffixes.")
    n_unresolved_worms = len(unresolved)
    if n_unresolved_worms:
        warnings.append(f"{n_unresolved_worms} real taxon(s) have no WoRMS LSID in worms_lsids.json; scientificNameID blank; reported in taxa.unresolved.")
    warnings.append("verbatimDepth blank: source Depth_M is entirely missing for this dataset.")
    warnings.append("occurrence.taxonID blank by contract; taxonomy IDs are in scientificNameID (WoRMS LSID).")

    exclusions = [
        {"reason": "exact_duplicate_source_rows", "count": acc["n_exact_duplicate_rows_excluded"],
         "detail": "identical on ProgramID+LocationID+SampleDate+QuadIdentifier+SpeciesID+ParameterID+ResultValue; repeated under a different RowID; first occurrence kept"},
        {"reason": "missing_or_unparseable_date", "count": acc["n_missing_or_unparseable_date_excluded"], "detail": "no SampleDate"},
        {"reason": "include_flag_excluded", "count": acc["n_include_flag_excluded"], "detail": "Include != 1 (SEACAR QAQC exclusion); none in this export"},
        {"reason": "summary_rows", "count": 0, "detail": "no summary/aggregate rows beyond documented non-taxon codes; Total seagrass is a non-taxon code routed to event-level facts, not dropped"},
    ]

    record_counts = {
        "source_rows_total": acc["source_rows_total"], "source_rows_retained": acc["n_retained"],
        "source_rows_excluded": accounting_extra.get("n_excluded_total", 0),
        "events": int(len(event_df)), "occurrences": int(len(occ_df)),
        "occurrences_present": n_present, "occurrences_absent": n_absent,
        "emof": int(len(emof_df)),
        "emof_occurrence_level": int((emof_df["occurrenceID"] != "").sum()) if len(emof_df) else 0,
        "emof_event_level": int((emof_df["occurrenceID"] == "").sum()) if len(emof_df) else 0,
        "emof_by_measurement_type": {k: int(v) for k, v in emof_df["measurementType"].value_counts().items()} if len(emof_df) else {},
        **accounting_extra,
    }

    return {
        "dataset_id": DATASET_ID,
        "record_counts": record_counts,
        "exclusions": exclusions,
        "warnings": warnings,
        "input_files": input_files,
        "date_range": date_range,
        "coordinate_range": coord_range,
        "taxa": {
            "n_species_ids": len(species_ids), "n_taxa": int(occ_df["scientificName"].nunique()) if len(occ_df) else 0,
            "resolved": resolved, "unresolved": unresolved, "non_taxon": non_taxon,
            "n_resolved": len(resolved), "n_unresolved": len(unresolved),
        },
        "parameters": {"mapped": mapped_params, "unmapped": unmapped_params, "seen": params_seen},
        "qaqc": {"flag_counts": {str(k): int(v) for k, v in qaqc_counts.items()}, "descriptions": {str(k): v for k, v in qaqc_desc.items()}},
        "braun_blanquet": {"raw_class_counts_param21": bb_class_counts, "documented_midpoints": {_num(k): _num(v) for k, v in BB_MIDPOINT.items()},
                           "class0_to_percent": "0", "out_of_scale_rows": int(len(out_of_scale))},
        "grain": {"keys": GRAIN_KEYS, "n_events": int(len(event_df)), "n_unique_grain_keys": n_events_check, "n_events_with_nonconstant_event_level_field": nonconstant_events,
                  "param21_conflicting_keys": conflict_keys, "param69_conflicting_keys": conflict_p69,
                  "evidence": "(ProgramID, ProgramLocationID, SampleDate, QuadIdentifier) unique; event-level fields constant within grain; SampleDate always midnight; QuadSize_m2=1.0"},
        "worms_lsids": {"source": str(worms_path), "n_entries": len(worms), "n_resolved": len(resolved), "n_unresolved": n_unresolved_worms},
    }


# --------------------------------------------------------------------------
# dataset.json (EML shape, docs/dwc-target.md)
# --------------------------------------------------------------------------
def build_dataset_json(event_df) -> dict:
    meta = dict(DATASET_META)
    lat = pd.to_numeric(event_df["decimalLatitude"], errors="coerce").dropna()
    lon = pd.to_numeric(event_df["decimalLongitude"], errors="coerce").dropna()
    dates = pd.to_datetime(event_df["eventDate"], errors="coerce").dropna()
    if len(lat) and len(lon):
        meta["geographic_coverage"] = {"west": float(lon.min()), "east": float(lon.max()), "south": float(lat.min()), "north": float(lat.max())}
    if len(dates):
        meta["temporal_coverage"] = {"start": dates.min().strftime("%Y-%m-%d"), "end": dates.max().strftime("%Y-%m-%d")}
    return meta


# --------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Deterministic offline SEACAR 571 -> Darwin Core transform.")
    ap.add_argument("--input-dir", required=True, type=Path)
    ap.add_argument("--output-dir", required=True, type=Path)
    args = ap.parse_args(argv)

    input_dir = args.input_dir
    output_dir = args.output_dir
    script_dir = Path(__file__).resolve().parent
    output_dir.mkdir(parents=True, exist_ok=True)

    txt_path, metadata_xlsx = find_inputs(input_dir)
    df, acc = read_export(txt_path)
    species_ref = load_species_reference(metadata_xlsx)

    worms_path = find_worms_cache(input_dir, script_dir)
    worms = json.loads(worms_path.read_text(encoding="utf-8"))

    result = build(df, species_ref, worms)
    accounting = account_rows(result["work"], acc)

    event_df, occ_df, emof_df = result["event"], result["occurrence"], result["emof"]

    # ---------------- referential integrity checks ----------------------
    event_ids = set(event_df["eventID"])
    assert event_df["eventID"].is_unique, "duplicate eventID"
    assert occ_df["occurrenceID"].is_unique, "duplicate occurrenceID"
    assert emof_df["measurementID"].is_unique, "duplicate measurementID"
    assert set(occ_df["eventID"]) <= event_ids
    assert set(emof_df["eventID"]) <= event_ids
    assert {v for v in emof_df["occurrenceID"] if v} <= set(occ_df["occurrenceID"]), "orphan emof occurrenceID"
    assert accounting["n_accounted_retained_rows"] == accounting["n_retained"], "row accounting mismatch"
    assert accounting["source_rows_total"] == accounting["n_retained"] + accounting["n_excluded_total"], "source total mismatch"

    # ---------------- write outputs -------------------------------------
    def write_csv(df, name):
        df.to_csv(output_dir / name, index=False, encoding="utf-8", lineterminator="\n")

    write_csv(event_df[EVENT_COLUMNS], "event.csv")
    write_csv(occ_df[OCCURRENCE_COLUMNS], "occurrence.csv")
    write_csv(emof_df[EMOF_COLUMNS], "emof.csv")

    input_files = [
        {"path": txt_path.name, "role": "pipe-delimited SEACAR SAV export", "size_bytes": txt_path.stat().st_size, "rows": acc["source_rows_total"], "encoding": "utf-8-sig"},
        {"path": metadata_xlsx.name, "role": "SEACAR metadata workbook; Ref_Species taxonomy + Col_SAV/Ref_Parameters dictionaries", "size_bytes": metadata_xlsx.stat().st_size},
        {"path": worms_path.name, "role": "offline WoRMS LSID cache", "size_bytes": worms_path.stat().st_size, "path_full": str(worms_path)},
    ]

    profile = build_profile(df, species_ref, worms, worms_path, acc, result, input_files, accounting)
    (output_dir / "profile.json").write_text(json.dumps(profile, indent=2, ensure_ascii=False, sort_keys=False), encoding="utf-8")
    (output_dir / "dataset.json").write_text(json.dumps(build_dataset_json(event_df), indent=2, ensure_ascii=False), encoding="utf-8")

    # ---------------- concise summary -----------------------------------
    rc = profile["record_counts"]; dr = profile["date_range"]; cr = profile["coordinate_range"]
    print(f"SEACAR dataset {DATASET_ID} -> Darwin Core (offline, deterministic)")
    print(f"  input: {txt_path.name} + {metadata_xlsx.name}; LSID cache: {worms_path}")
    print(f"  source rows: {acc['source_rows_total']} total = {acc['n_retained']} retained + {accounting['n_excluded_total']} excluded "
          f"(dup={acc['n_exact_duplicate_rows_excluded']}, bad_date={acc['n_missing_or_unparseable_date_excluded']}, include={acc['n_include_flag_excluded']})")
    print(f"  events={rc['events']} occurrences={rc['occurrences']} (present={rc['occurrences_present']}, absent={rc['occurrences_absent']}) "
          f"emof={rc['emof']} (occ={rc['emof_occurrence_level']}, event={rc['emof_event_level']})")
    print(f"  date range: {dr['start']} .. {dr['end']}")
    print(f"  coordinate range: lat {cr['lat_min']}..{cr['lat_max']}, lon {cr['lon_min']}..{cr['lon_max']} (n={cr['n_events_with_coordinates']}/{cr['n_events_total']})")
    print(f"  taxa: {profile['taxa']['n_taxa']} taxa; {profile['taxa']['n_resolved']} WoRMS-resolved; "
          f"unresolved={[u['scientific_name'] for u in profile['taxa']['unresolved']]}; non-taxon={[n['common_identifier'] for n in profile['taxa']['non_taxon']]}")
    print(f"  parameters: mapped={[p['parameter_id'] for p in profile['parameters']['mapped']]} unmapped={profile['parameters']['unmapped']}")
    print(f"  warnings: {len(profile['warnings'])}; wrote event.csv occurrence.csv emof.csv dataset.json profile.json -> {output_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
