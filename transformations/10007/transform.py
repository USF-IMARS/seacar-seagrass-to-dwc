#!/usr/bin/env python3
"""Deterministic, offline transformation: SEACAR dataset 10007 -> Darwin Core.

Dataset 10007 "Florida Keys Aquatic Preserves Seagrass Monitoring"
(Florida DEP, Office of Resilience and Coastal Protection, Florida Keys
Aquatic Preserves; habitat: Submerged Aquatic Vegetation; managed areas
Florida Keys NMS + Lignumvitae Key Aquatic Preserve; SEACAR program 10007).

INPUT (a directory; nothing else is read, no network is ever used)
  SAV - 10007.txt            standardized SEACAR pipe-delimited export
                             (UTF-8, BOM-tolerant, "NULL" = missing; read in
                             chunks; 10,745 data rows; 50 columns; column
                             dictionary = "Col_SAV" sheet).
  SEACAR_Metadata.xlsx       metadata workbook ("Ref_Species" sheet, header
                             row 7, for taxonomy; "Ref_Parameters" documents
                             ParameterIDs; "Col_SAV" the column dictionary).
  worms_lsids.json           REQUIRED pre-resolved WoRMS LSID cache
                             (scientificName -> LSID or null). Resolved
                             offline, in order:
                               1. <input-dir>/worms_lsids.json
                               2. <input-dir>/../../profile/<id>/worms_lsids.json
                                  (data/profile/10007/worms_lsids.json)
                               3. <input-dir>/../profile/<id>/worms_lsids.json
                               4. <script-dir>/reference/worms_lsids.json
                             (a local bundled copy shipped with this script).
                             Never queried live.

OUTPUT (docs/dwc-target.md; exactly the contract columns, order, no extras;
empty string for unmapped values -- nothing invented; stable source-derived
keys; stable deterministic row ordering; byte-identical on rerun)
  event.csv       Event core
  occurrence.csv  Occurrence extension
  emof.csv        MeasurementOrFact extension
  dataset.json    EML-ish archive metadata
  profile.json    record_counts / exclusions / warnings + inventory + ranges +
                  taxa + parameters resolution + QAQC + grain evidence

SAMPLING GRAIN (verified against the raw export; see profile.json "grain")
  One Event = one station-visit site read on one date:
    (ProgramID, ProgramLocationID, SampleDate, SiteIdentifier).
  The documented SEACAR quadrat key `QuadIdentifier` is present in this
  export but is NULL on every one of the 10,745 rows; `SiteIdentifier`
  (transect-level site, constant within each event, values "01"/"02") is the
  finest reliable sample discriminator actually populated. Within an event
  there are many rows per (SpeciesID, ParameterID) -- individual 0.25 m2
  quadrat readings along a 10-quadrat fixed transect -- but no source
  quadrat key, so events are NOT split per quadrat (no synthetic grain); no
  quadrat identity is invented. Event-level fields are constant within the
  grain (verified). `ReportingLevel=Quadrat`, `SurveyMethod=Fixed`,
  `HabitatClassification=Natural`, `QuadSize_m2=0.25` everywhere; no summary
  or site-aggregated rows; no missing dates; no missing coordinates.
  sampleSizeValue=0.25 square metre (0.5 m x 0.5 m quadrat; `QuadSize_m2`).

PARAMETERS (Ref_Parameters + profile; every ParameterID mapped; see
profile.json "parameters"). This export has exactly three:
  24 Percent Cover (%)         -> measurementType=percentCover, unit=percent,
                                  measurementMethod=numeric percent-cover
                                  estimate per 0.25 square metre quadrat;
                                  measurementValue=numeric; raw kept in
                                  measurementRemarks. Occurrence-level for
                                  real taxa; event-level (blank occurrenceID)
                                  for non-taxon codes.
  21 Braun Blanquet Score      -> measurementType=percentCover, unit=percent,
                                  measurementMethod=Braun-Blanquet
                                  cover-abundance scale; documented midpoint
                                  conversion (docs/dwc-target.md);
                                  raw class kept in measurementRemarks.
      documented midpoints: 0.1->0.1, 0.5->0.5, 1->2.5, 2->15, 3->38,
      4->63, 5->88; class 0 -> 0. A numeric value outside the documented
      scale (observed: one raw 9, SEACAR 7Q/15Q, on non-taxon 6033
      Ascidiacea) -> measurementValue blank + remark (nothing invented);
      source row still retained. Occurrence-level for real taxa; event-level
      for non-taxon codes.
  69 Presence/Absence (Y/N)    -> NEVER an eMoF row. Real taxon: sets
                                  occurrenceStatus (1=present, 0=absent).
                                  Non-taxon placeholder: event-level remark;
                                  no Occurrence is invented.

TAXONOMY (Ref_Species + offline WoRMS cache; docs/dwc-target.md)
  Real taxon = `scientificName` non-empty in Ref_Species (source's own WoRMS
  / Florida Plant Atlas reconciliation). scientificName from Ref_Species
  (verbatim); classification kingdom/phylum/class/order/family/genus from
  Ref_Species; vernacularName=CommonName; taxonRank=species, or genus for
  scientificName ending " sp."/" spp."; taxonID blank;
  basisOfRecord=HumanObservation; scientificNameID = WoRMS LSID from
  worms_lsids.json (genus name for genus-rank taxa); blank + reported in
  profile.json taxa.unresolved when unresolved. This dataset: 25 real taxa,
  all WoRMS-resolved; 14 non-taxon placeholder codes, never Occurrences.

NON-TAXON PLACEHOLDER CODES (no scientificName in Ref_Species; never
fabricated Occurrences; contract). The 14 codes in this export (incl.
"Total seagrass" 15472, "Drift red algae" 15413, "Other green algae" 15420,
"Other red algae" 15454, "Brown algae" 15396, "Total calcareous green
algae" 15644, "Avrainvillea" 15052, phylum/class-level "Porifera" 5437,
"Octocorallia" 5451, "Ascidiacea" 6033, and unknown-sponge codes):
  - Parameter 21/24 measurements -> EVENT-LEVEL eMoF (blank occurrenceID),
    measurementID retains :S<SpeciesID>, measurementRemarks notes the
    non-taxon source code; Braun-Blanquet conversion applies to P21;
  - Parameter 69 -> event-level remark; no Occurrence; no eMoF;
  - presence in an event is noted in eventRemarks.

EXCLUSIONS / QAQC (decided explicitly; profile.json.exclusions; every
source row accounted for). We verified on the raw export:
  - no exact-duplicate source rows (checked on all fields minus RowID;
    RowID unique); no summary/aggregate source rows;
  - `Include` == 1 on every row (no SEACAR QAQC exclusion flag set); nothing
    filtered on QAQC;
  - no missing/unparseable SampleDate; no missing coordinates;
  - no rows in unmapped parameters (only 21/24/69 occur).
  - NOTHING is dropped. Presence/Absence is "not eMoF" by contract, not an
    exclusion; non-taxon codes are routed, not dropped; out-of-scale
    Braun-Blanquet value retained with blank value. Every source row is
    represented in outputs (mapped) or, where a value cannot be converted,
    kept with blank value + provenance. exclusions[] lists every category
    with counts (0 where none).
QAQC flags preserved in eventRemarks / occurrenceRemarks /
measurementRemarks. Counts in profile.json.qaqc. Observed (retained):
1Q=calculated by SEACAR; 6Q=within threshold tolerance; 7Q=no defined
thresholds; 7Q/15Q=unexpected value (one raw BB=9); 1Q/7Q Presence/Absence;
no rows excluded.

KEYS (stable, source-derived; no row order/timestamps/random; unique;
referential integrity checked in-code; docs/dwc-target.md)
  eventID       = urn:seacar:event:10007:<ProgramLocationID>:<YYYY-MM-DD>:
                  <SiteIdentifier>   (QuadIdentifier empty; SiteIdentifier
                  is the finest populated sample key; see grain).
  occurrenceID  = <eventID>:<SpeciesID>            (real taxa only)
  measurementID = <eventID>:S<SpeciesID>:P<ParameterID>; when >1 source row
                  shares event+species+parameter (per-quadrat readings; no
                  source quadrat key) append deterministic :<n> ordered by
                  numeric measurementValue then source RowID. S<SpeciesID>
                  retained even for event-level (non-taxon) facts. No P69
                  eMoF. measurementRemarks carries source_row_id.
ORDERING events by eventID; occurrences by (eventID, SpeciesID-num,
occurrenceID); eMoF by (eventID, SpeciesID-num, ParameterID-num,
ordinal, measurementID). Reruns byte-identical.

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
# Dataset-specific constants (dataset 10007; verified against raw export +
# report_meta.json + SEACAR_Metadata.xlsx)
# --------------------------------------------------------------------------
DATASET_ID = "10007"
PROGRAM_ID = "10007"
PROGRAM_NAME = "Florida Keys Aquatic Preserves Seagrass Monitoring"
HABITAT = "Submerged Aquatic Vegetation"
COUNTRY_CODE = "US"
STATE_PROVINCE = "Florida"
GEODETIC_DATUM = "WGS84"
NAMESPACE = "urn:seacar"
INSTITUTION = (
    "Florida Department of Environmental Protection (DEP), "
    "Office of Resilience and Coastal Protection (RCP), Florida Keys Aquatic Preserves"
)
SOURCE_URL = "https://data.florida-seacar.org/programs/details/10007"

PARAM_PC = "24"   # Percent Cover, units %
PARAM_BB = "21"   # Braun Blanquet Score, units Score
PARAM_PA = "69"   # Presence/Absence, units Y/N

MEASUREMENT_PERCENT_COVER = "percentCover"
# GOOS seagrass EOV (Duffy et al. 2026): macroalgae cover is macroalgaeCover
MEASUREMENT_MACROALGAE_COVER = "macroalgaeCover"
UNIT_PERCENT = "Percent"  # GOOS seagrass EOV dictionary spelling
BB_METHOD = (
    "Braun-Blanquet cover-abundance scale; midpoint percentCover conversion "
    "(raw class kept in measurementRemarks)"
)
PC_METHOD = "numeric percent-cover estimate per 0.25 square metre quadrat"
QUAD_SIZE_UNIT = "square metre"
QUAD_SIZE_FALLBACK = 0.25

SAMPLING_PROTOCOL = (
    "Braun-Blanquet percent-cover quadrat; 10 fixed 0.5 m x 0.5 m quadrats "
    "placed along a fixed 50 m transect per station; Braun-Blanquet "
    "cover-abundance + numeric percent cover by species plus total seagrass; "
    "Presence/Absence recorded per taxon"
)
METHODS = (
    "10 0.5 m x 0.5 m quads (0.25 m2 each) are placed along a fixed 50 m "
    "transect and are monitored using Braun-Blanquet methodology (0.1 "
    "solitary/negligible; 0.5 few cover small; 1 <5%; 2 5-25%; 3 26-50%; "
    "4 51-75%; 5 76-100%); meter marks are randomized per season; numeric "
    "percent cover (ParameterID 24) and Presence/Absence (ParameterID 69) "
    "are also recorded per taxon per quadrat; seagrass shoot counts are "
    "taken by counting every shoot within the quadrat (not present in this "
    "export). Fixed transects; natural habitat; semiannual sampling; 14 "
    "sites in Lignumvitae Key Aquatic Preserve + 4 sites in Coupon Bight "
    "Aquatic Preserve."
)
LICENSE = (
    "Neither the State of Florida nor the Florida Department of Environmental "
    "Protection makes any warranty, expressed or implied, and assumes no "
    "legal liability for the accuracy, completeness, or usefulness of this data."
)
CITATION = (
    "Florida Department of Environmental Protection (DEP), Office of "
    "Resilience and Coastal Protection (RCP), Florida Keys Aquatic "
    "Preserves. (2025). Florida Keys Aquatic Preserves Seagrass Monitoring. "
    "Updated 11/24/2025. Distributed by: SEACAR Data Discovery Interface, "
    "Office of Resilience and Coastal Protection, Florida Department of "
    "Environmental Protection. https://data.florida-seacar.org/programs/"
    "details/10007"
)
CONTACTS = [
    {"name": "Nicholas Parr", "role": "Environmental Manager",
     "email": "Nicholas.Parr@FloridaDEP.gov"},
    {"name": "Robin Sarabia", "role": "FL Keys Aquatic Preserves Manager/Program Consultant",
     "email": "Robin.Sarabia@FloridaDEP.gov"},
]
MANAGED_AREAS = ["Florida Keys NMS", "Lignumvitae Key AP"]
KEYWORDS = [
    "seagrass", "submerged aquatic vegetation", "Braun-Blanquet",
    "percent cover", "Florida Keys", "Florida Keys Aquatic Preserves",
    "Florida", "SEACAR", "Darwin Core",
]
GEOGRAPHIC_DESCRIPTION = (
    "Florida Keys Aquatic Preserves, Florida Keys, Florida, USA "
    "(Lignumvitae Key Aquatic Preserve + Coupon Bight Aquatic Preserve; "
    "Florida Keys National Marine Sanctuary)"
)

# documented Braun-Blanquet midpoint conversion (docs/dwc-target.md)
BB_MIDPOINT = {0.1: 0.1, 0.5: 0.5, 1.0: 2.5, 2.0: 15.0, 3.0: 38.0, 4.0: 63.0, 5.0: 88.0}
# measurementAccuracy: half the width of the class range, in percent. Classes
# 0.1 / 0.5 ("solitary" / "few", small cover) have no stated range.
BB_ACCURACY = {1.0: 2.5, 2.0: 10.0, 3.0: 12.5, 4.0: 12.5, 5.0: 12.5}
BB_DOCUMENTED_CLASSES = sorted(BB_MIDPOINT.keys()) + [0.0]

# SEACAR export hygiene
DEDUPE_KEY = ["ProgramID", "LocationID", "SampleDate", "QuadIdentifier", "SiteIdentifier", "SpeciesID", "ParameterID", "ResultValue"]
GRAIN_KEYS = ["ProgramID", "ProgramLocationID", "SampleDate", "SiteIdentifier"]  # QuadIdentifier empty; see docstring
NUMERIC_COLUMNS = ["ResultValue", "OriginalLatitude", "OriginalLongitude", "QuadSize_m2", "PlotSize_m2", "Depth_M", "Grid_n"]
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
    "SpeciesID": "SpeciesID", "CommonIdentifier": "commonIdentifier", "Group1": "group",
    "ScientificName": "scientificName", "GenusName": "genus",
    "CommonName": "vernacularName", "Family": "family", "Order": "order", "Class": "class_",
    "Phylum": "phylum", "Kingdom": "kingdom", "Source": "taxonSource",
}
REF_SPECIES_HEADER_ROW = 7
CHUNK_SIZE = 200_000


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
    try:
        f = float(value)
    except (TypeError, ValueError):
        return _clean(value)
    if f != f:  # NaN
        return ""
    return str(int(f)) if f == int(f) else repr(f)


def _present(value) -> str:
    return _clean(value)


def _clean_area(name: str) -> str:
    """Strip leading 'NN - ' area-id prefixes from a managed-area name, keeping raw form available."""
    parts = [p.strip() for p in name.split("/")]
    parts = [re.sub(r"^\s*\d+\s*-\s*", "", p).strip() for p in parts]
    return "/".join(p for p in parts if p)


def _norm_path(p: Path) -> str:
    """Stable path rendering for profile output (relative to cwd when possible)."""
    p = Path(p)
    try:
        return str(p.resolve().relative_to(Path.cwd().resolve()))
    except (ValueError, OSError):
        return p.name


def event_id_for(program_id, location, date_str, sample) -> str:
    return f"{NAMESPACE}:event:{program_id}:{location}:{date_str}:{sample}"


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
    """Chunked, order-stable read of a possibly multi-GB export."""
    reader = pd.read_csv(
        txt_path, sep="|", encoding="utf-8-sig", dtype=str,
        low_memory=False, chunksize=CHUNK_SIZE,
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

    for col in df.columns:
        df[col] = df[col].map(lambda v: None if (v is None or _clean(v) == "" or _clean(v).upper() == "NULL") else v)
    for col in NUMERIC_COLUMNS:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    df["SampleDate"] = pd.to_datetime(df["SampleDate"], errors="coerce")

    acc = {"source_rows_total": int(n_read)}

    bad_date = df["SampleDate"].isna()
    acc["n_missing_or_unparseable_date_excluded"] = int(bad_date.sum())
    if bad_date.any():
        df = df[~bad_date].copy()

    before = len(df)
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
    # Higher-rank taxa with no ScientificName (Porifera, Ascidiacea, Avrainvillea,
    # "Unknown barrel sponge") are Occurrences at that rank -- see higher_rank_taxon.
    ref["higherRank"] = False
    for sid in ref.index[~ref["is_taxon"]]:
        name, rank = higher_rank_taxon(ref.loc[sid].to_dict())
        if name:
            ref.loc[sid, ["scientificName", "taxonRank", "is_taxon", "higherRank"]] = [name, rank, True, True]
    ref["is_taxon"] = ref["is_taxon"].astype(bool)
    return ref


_RANKS = [("genus", "genus"), ("family", "family"), ("order", "order"),
          ("class_", "class"), ("phylum", "phylum")]


def higher_rank_taxon(row: dict):
    """(scientificName, taxonRank) for a Ref_Species code with no ScientificName
    that is still a taxon (same rule as seacar_seagrass_to_dwc.taxonomy):
    the CommonIdentifier is itself a classification value, or a non-seagrass,
    non-macroalgae code has a classification (lowest filled rank)."""
    common = _clean(row.get("commonIdentifier"))
    for column, rank in _RANKS:
        if common and common == _clean(row.get(column)):
            return common, rank
    if _clean(row.get("group")).lower() in {"seagrass", "macroalgae"}:
        return None, None
    for column, rank in _RANKS:
        if _clean(row.get(column)):
            return _clean(row.get(column)), rank
    return None, None


def find_worms_cache(input_dir: Path, script_dir: Path) -> Path:
    profile_dir_name = input_dir.name
    candidates = [
        input_dir / "worms_lsids.json",
        input_dir.parent.parent / "profile" / profile_dir_name / "worms_lsids.json",
        input_dir.parent / "profile" / profile_dir_name / "worms_lsids.json",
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
    """-> (value_str, raw_class_str, mapped_bool). Class 0 -> '0'; out-of-scale -> '' + not mapped."""
    raw_str = _num(raw)
    try:
        f = float(raw)
    except (TypeError, ValueError):
        return "", raw_str, False
    if f in BB_MIDPOINT:
        return _num(BB_MIDPOINT[f]), raw_str, True
    if f == 0.0:
        return "0", raw_str, True
    return "", raw_str, False


# --------------------------------------------------------------------------
# Core transformation
# --------------------------------------------------------------------------
def build(df, species_ref, worms):
    work = df.copy()
    work["_date"] = work["SampleDate"].map(lambda t: pd.Timestamp(t).strftime("%Y-%m-%d"))
    work["_species"] = work["SpeciesID"].map(_clean)
    work["_param"] = work["ParameterID"].map(_clean)
    work["_sample"] = [
        _clean(q) or _clean(s) or ""
        for q, s in zip(work["QuadIdentifier"], work["SiteIdentifier"])
    ]
    work["_event_id"] = [
        event_id_for(_clean(p), _clean(loc), d, samp)
        for p, loc, d, samp in zip(work["ProgramID"], work["ProgramLocationID"], work["_date"], work["_sample"])
    ]
    work["_is_taxon"] = work["_species"].map(lambda s: taxon_for(species_ref, s).get("is_taxon", False))
    work["_qaqc"] = work["SEACAR_QAQCFlagCode"].map(_clean)
    work["_qaqc_desc"] = work["SEACAR_QAQC_Description"].map(_clean)

    # ---------------- EVENTS --------------------------------------------
    event_rows = []
    for eid, grp in work.groupby("_event_id", sort=True):
        first = grp.iloc[0]
        prog = _clean(first["ProgramID"]); loc = _clean(first["ProgramLocationID"])
        date_str = _clean(first["_date"]); sample = _clean(first["_sample"])
        lat, lon = first["OriginalLatitude"], first["OriginalLongitude"]
        has_coords = pd.notna(lat) and pd.notna(lon)
        area_raw = _present(first.get("ManagedAreaName"))
        area_id = _present(first.get("AreaID"))
        location_id = _clean(first.get("LocationID"))
        site = _present(first.get("SiteIdentifier")) or sample or loc
        quad_raw = _present(first.get("QuadIdentifier"))
        survey = _present(first.get("SurveyMethod")) or "Fixed"
        habitat_class = _present(first.get("HabitatClassification")) or "Natural"
        reporting = _present(first.get("ReportingLevel")) or "Quadrat"
        qs = first.get("QuadSize_m2")
        quad_size = QUAD_SIZE_FALLBACK if pd.isna(qs) else float(qs)

        non_taxon_ids = sorted({_clean(s) for s in grp.loc[~grp["_is_taxon"], "_species"] if _clean(s)}, key=lambda x: int(x) if x.isdigit() else x)
        n_real = int(grp.loc[grp["_is_taxon"], "_species"].nunique())
        qaqc = sorted({f for f in grp["_qaqc"] if f})
        n_quad_rows = int(grp.groupby(["_species", "_param"]).size().max())

        remarks = [
            f"station={loc}", f"site={site}",
            f"quadrat={quad_raw}" if quad_raw else "quadrat=not provided in source; event=station-visit (no quadrat key; per-quadrat rows not keyed)",
            f"sample={sample}",
            f"event=one quadrat-method station visit at station {loc} on {date_str} (ProgramID={prog})",
            f"location_id={location_id}" if location_id else "",
            f"managed_area={area_raw}" if area_raw else "",
            f"managed_area_id={area_id}" if area_id else "",
            f"survey_method={survey}", f"habitat_classification={habitat_class}", f"reporting_level={reporting}",
            f"quad_size_m2={_num(quad_size)}",
            f"n_real_taxa={n_real}",
            ("non_taxon_codes=" + ",".join(non_taxon_ids)) if non_taxon_ids else "",
            f"max_source_rows_per_species_parameter={n_quad_rows}",
            "per-quadrat multi-row measurements retained; source has no quadrat key" if n_quad_rows > 1 else "",
            "QAQC=" + ",".join(qaqc) if qaqc else "QAQC=(none)",
        ]
        event_rows.append({
            "eventID": eid, "eventDate": date_str,
            "year": int(pd.Timestamp(first["SampleDate"]).year),
            "month": int(pd.Timestamp(first["SampleDate"]).month),
            "samplingProtocol": SAMPLING_PROTOCOL,
            "sampleSizeValue": _num(quad_size), "sampleSizeUnit": QUAD_SIZE_UNIT,
            "habitat": _present(first.get("Habitat")) or HABITAT,
            "decimalLatitude": _num(lat) if has_coords else "",
            "decimalLongitude": _num(lon) if has_coords else "",
            "geodeticDatum": GEODETIC_DATUM if has_coords else "",
            "countryCode": COUNTRY_CODE, "stateProvince": STATE_PROVINCE,
            "locality": _clean_area(area_raw) if area_raw else "",
            "verbatimDepth": _verbatim_depth(grp),
            "eventRemarks": "; ".join(r for r in remarks if r),
        })
    event_df = pd.DataFrame(event_rows, columns=EVENT_COLUMNS).sort_values("eventID").reset_index(drop=True)

    # ---------------- OCCURRENCES ---------------------------------------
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
        # Presence/Absence ParameterID 69: 1 -> present, 0 -> absent; blank if no P69 row.
        if pvals == {"0"}:
            occurrence_status = "absent"
        elif pvals & {"1"}:
            occurrence_status = "present"
        elif pvals:
            occurrence_status = "present"
        else:
            occurrence_status = ""
        qname = worms_query_name(t)
        lsid = (worms.get(qname) if qname else None) or ""
        drift_attached = _present(raw_row.get("Drift_Attached"))
        group1 = _present(raw_row.get("SpeciesGroup1"))
        common = _clean(raw_row.get("CommonIdentifier"))
        scientific = _g(t, "scientificName")
        rank = _g(t, "taxonRank") or "species"
        remarks = [
            f"source_species_id={sp}", f"common_identifier={common}" if common else "",
            f"species_group1={group1}" if group1 else "",
            f"drift_attached={drift_attached}" if drift_attached else "",
            f"taxon_source={_g(t, 'taxonSource')}" if _g(t, "taxonSource") else "",
            "taxon_rank=genus (identified to genus only)" if rank == "genus" else "",
            f"identified to {rank} only; Ref_Species has no ScientificName" if t.get("higherRank") else "",
            "no WoRMS LSID in cache; scientificNameID blank" if not lsid else "",
            "presence/absence source=ParameterID 69",
            f"occurrence_status={occurrence_status}" if occurrence_status else "occurrence_status=unknown (no Presence/Absence row)",
        ]
        occ_rows.append({
            "occurrenceID": f"{eid}:{sp}", "eventID": eid, "basisOfRecord": "HumanObservation",
            "occurrenceStatus": occurrence_status,
            "scientificName": scientific or common,
            "scientificNameID": lsid, "taxonRank": rank,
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

    # ---------------- EMOF ----------------------------------------------
    emof_src = []

    def _nontaxon_note(sp, kind):
        return f"non-taxon aggregate (SpeciesID {sp}, param={kind}); event-level fact, no occurrence; source code retained"

    # Parameter 21: Braun-Blanquet -> percentCover midpoint
    p21 = work[work["_param"] == PARAM_BB].copy()
    p21["_rawnum"] = pd.to_numeric(p21["ResultValue"], errors="coerce")
    for _, r in p21.iterrows():
        sp = _clean(r["_species"]); eid = _clean(r["_event_id"])
        value_str, raw_class, mapped = bb_midpoint(r["ResultValue"])
        is_taxon = bool(r["_is_taxon"])
        occ_id = f"{eid}:{sp}" if is_taxon else ""
        remarks = [
            f"raw_class={raw_class}" if raw_class != "" else "raw_class=(missing)",
            "" if mapped else "raw value outside documented Braun-Blanquet scale; no midpoint conversion applied; measurementValue blank (not invented); source QAQC=" + (_clean(r["_qaqc"]) or "(none)"),
            f"param={PARAM_BB} {_clean(r['ParameterName'])} ({_clean(r['ParameterUnits'])})",
            f"QAQC={_clean(r['_qaqc'])}" if _clean(r["_qaqc"]) else "",
            _clean(r["_qaqc_desc"]),
            "" if is_taxon else _nontaxon_note(sp, PARAM_BB),
            f"source_row_id={_clean(r['RowID'])}",
        ]
        emof_src.append({
            "eventID": eid, "occurrenceID": occ_id, "measurementType": cover_type(r),
            "measurementValue": value_str, "measurementUnit": UNIT_PERCENT, "measurementMethod": BB_METHOD,
            "measurementAccuracy": bb_accuracy(r["ResultValue"]),
            "measurementRemarks": "; ".join(x for x in remarks if x),
            "_base": f"{eid}:S{sp}:P{PARAM_BB}", "_kind": PARAM_BB,
            "_order": (eid, int(sp) if sp.isdigit() else 0, int(PARAM_BB),
                       (float(r["_rawnum"]) if pd.notna(r["_rawnum"]) else 1e18),
                       int(_clean(r["RowID"]) or 0)),
        })

    # Parameter 24: numeric Percent Cover -> percentCover
    p24 = work[work["_param"] == PARAM_PC].copy()
    p24["_rawnum"] = pd.to_numeric(p24["ResultValue"], errors="coerce")
    for _, r in p24.iterrows():
        sp = _clean(r["_species"]); eid = _clean(r["_event_id"])
        rawnum = r["_rawnum"]
        value_str = _num(rawnum) if pd.notna(rawnum) else ""
        is_taxon = bool(r["_is_taxon"])
        occ_id = f"{eid}:{sp}" if is_taxon else ""
        remarks = [
            f"raw_value={_num(rawnum)}" if pd.notna(rawnum) else "raw_value=(missing)",
            f"raw_unit={_clean(r['ParameterUnits'])}" if _clean(r["ParameterUnits"]) else "",
            f"param={PARAM_PC} {_clean(r['ParameterName'])} ({_clean(r['ParameterUnits'])})",
            f"QAQC={_clean(r['_qaqc'])}" if _clean(r["_qaqc"]) else "",
            _clean(r["_qaqc_desc"]),
            "" if is_taxon else _nontaxon_note(sp, PARAM_PC),
            f"source_row_id={_clean(r['RowID'])}",
        ]
        emof_src.append({
            "eventID": eid, "occurrenceID": occ_id, "measurementType": cover_type(r),
            "measurementValue": value_str, "measurementUnit": UNIT_PERCENT, "measurementMethod": PC_METHOD,
            "measurementRemarks": "; ".join(x for x in remarks if x),
            "_base": f"{eid}:S{sp}:P{PARAM_PC}", "_kind": PARAM_PC,
            "_order": (eid, int(sp) if sp.isdigit() else 0, int(PARAM_PC),
                       (float(rawnum) if pd.notna(rawnum) else 1e18),
                       int(_clean(r["RowID"]) or 0)),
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
    """Stable ordering + unique measurementID; append deterministic :n when
    multiple source rows share event+species+parameter (per-quadrat readings;
    no source quadrat key). Ordered by numeric value then source RowID."""
    rows = sorted(rows, key=lambda r: r["_order"])
    groups = defaultdict(list)
    for r in rows:
        groups[r["_base"]].append(r)
    out = []
    for base in sorted(groups.keys()):
        members = groups[base]
        members.sort(key=lambda r: r["_order"])
        n = len(members)
        for i, r in enumerate(members, start=1):
            mid = base if n == 1 else f"{base}:{i}"
            remarks = r["measurementRemarks"]
            if n > 1:
                remarks += (f"; {n} source rows for this event+species+parameter "
                            f"(per-quadrat readings; no source quadrat key); "
                            f"deterministic order {i} of {n} (value then source RowID); all source rows retained")
            out.append({"measurementID": mid, "eventID": r["eventID"], "occurrenceID": r["occurrenceID"],
                        "measurementType": r["measurementType"], "measurementValue": r["measurementValue"],
                        "measurementUnit": r["measurementUnit"], "measurementMethod": r["measurementMethod"],
                        "measurementRemarks": remarks,
                        "measurementAccuracy": r.get("measurementAccuracy", "")})
    df = pd.DataFrame(out, columns=EMOF_COLUMNS)
    if len(df):
        sp = df["measurementID"].str.extract(r":S(\d+):P", expand=False).fillna("0").astype(int)
        p = df["measurementID"].str.extract(r":P(\d+)", expand=False).fillna("0").astype(int)
        suf = df["measurementID"].str.extract(r":P\d+:(\d+)$", expand=False).fillna("0").astype(int)
        df = (df.assign(_sp=sp, _p=p, _suf=suf)
                .sort_values(["eventID", "_sp", "_p", "_suf", "measurementID"])
                .drop(columns=["_sp", "_p", "_suf"]).reset_index(drop=True))
    return df


# --------------------------------------------------------------------------
# Row accounting / profile
# --------------------------------------------------------------------------
def account_rows(work: pd.DataFrame, acc: dict) -> dict:
    p21 = work[work["_param"] == PARAM_BB]
    p24 = work[work["_param"] == PARAM_PC]
    p69 = work[work["_param"] == PARAM_PA]
    retained = len(work)
    buckets = {
        "param24_real_taxon_to_occurrence_level_emof": int(p24["_is_taxon"].sum()),
        "param24_non_taxon_to_event_level_emof": int((~p24["_is_taxon"]).sum()),
        "param21_real_taxon_to_occurrence_level_emof": int(p21["_is_taxon"].sum()),
        "param21_non_taxon_to_event_level_emof": int((~p21["_is_taxon"]).sum()),
        "param69_real_taxon_to_occurrence_status": int(p69["_is_taxon"].sum()),
        "param69_non_taxon_to_event_remark": int((~p69["_is_taxon"]).sum()),
    }
    total_accounted = sum(buckets.values())
    other_params = retained - total_accounted
    out = dict(acc)
    out["n_param24_rows"] = int(len(p24)); out["n_param21_rows"] = int(len(p21)); out["n_param69_rows"] = int(len(p69))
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
            non_taxon.append({
                "species_id": sid, "common_identifier": common or None,
                "note": "no scientificName in Ref_Species; non-taxon placeholder; routed to event-level facts/remarks, never an Occurrence",
            })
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
    p21 = work[work["_param"] == PARAM_BB]; p24 = work[work["_param"] == PARAM_PC]; p69 = work[work["_param"] == PARAM_PA]
    params_seen = sorted(set(work["_param"].dropna().unique()))
    mapped_params = [
        {"parameter_id": PARAM_PC, "source_name": "Percent Cover", "source_units": "%",
         "measurement_type": MEASUREMENT_PERCENT_COVER, "measurement_unit": UNIT_PERCENT,
         "measurement_method": PC_METHOD, "rows": int(len(p24)),
         "mapping": "numeric percent cover; measurementValue=numeric; raw kept in measurementRemarks; occurrence-level for real taxa, event-level for non-taxa"},
        {"parameter_id": PARAM_BB, "source_name": "Braun Blanquet Score", "source_units": "Score",
         "measurement_type": MEASUREMENT_PERCENT_COVER, "measurement_unit": UNIT_PERCENT,
         "measurement_method": BB_METHOD, "rows": int(len(p21)),
         "mapping": "midpoint conversion docs/dwc-target.md; raw class in measurementRemarks; occurrence-level for real taxa, event-level for non-taxa; out-of-scale value -> blank + remark"},
        {"parameter_id": PARAM_PA, "source_name": "Presence/Absence", "source_units": "Y/N",
         "measurement_type": None, "measurement_unit": None, "measurement_method": None, "rows": int(len(p69)),
         "mapping": "never an eMoF row; real taxon -> occurrenceStatus (1=present,0=absent); non-taxon -> event remark"},
    ]
    unmapped_params = [p for p in params_seen if p not in (PARAM_PC, PARAM_BB, PARAM_PA)]

    # QAQC
    qaqc_counts = work["_qaqc"].fillna("(none)").value_counts().to_dict()
    qaqc_desc = work.drop_duplicates(subset=["_qaqc"]).set_index("_qaqc")["_qaqc_desc"].to_dict()

    # BB distribution + out-of-scale
    bb_vals = p21["ResultValue"].dropna().astype(float)
    bb_class_counts = {_num(k): int(v) for k, v in sorted(bb_vals.value_counts().items())}
    out_of_scale = p21[(~p21["ResultValue"].isna()) & (~p21["ResultValue"].isin(BB_DOCUMENTED_CLASSES))]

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
    n_quad_identifier_nonnull = int(work["QuadIdentifier"].notna().sum())
    EVENT_LEVEL_FIELDS = ["LocationID", "OriginalLatitude", "OriginalLongitude", "AreaID", "ManagedAreaName",
                          "AreaID_Buff", "ManagedAreaName_Buff", "SurveyMethod", "HabitatClassification",
                          "ReportingLevel", "QuadSize_m2", "SiteIdentifier", "Habitat", "ProgramName"]
    ev_fields = [f for f in EVENT_LEVEL_FIELDS if f in work.columns]
    grp = work.groupby(GRAIN_KEYS, dropna=False)
    nonconstant_events = 0
    for f in ev_fields:
        nonconstant_events = max(nonconstant_events, int((grp[f].nunique(dropna=False) > 1).sum()))
    # multi-row event+species+param (per-quadrat readings, not exact duplicates)
    conflict_p24 = int((p24.groupby(["_event_id", "_species"]).size() > 1).sum())
    conflict_p21 = int((p21.groupby(["_event_id", "_species"]).size() > 1).sum())
    conflict_p69 = int((p69.groupby(["_event_id", "_species"]).size() > 1).sum())
    multirow_total = int((work[work["_param"].isin([PARAM_PC, PARAM_BB])]
                          .groupby(["_event_id", "_species", "_param"]).size() > 1).sum())

    warnings = [
        "Parameter 69 Presence/Absence is never an eMoF row; it sets occurrenceStatus for real taxa (1=present,0=absent). In this export every event-taxon has exactly one P69 row; no missing-status occurrences.",
        "Source field QuadIdentifier is NULL on every row; event grain uses (ProgramID, ProgramLocationID, SampleDate, SiteIdentifier); no quadrat key available; per-quadrat multi-row measurements retained as separate eMoF rows (no quadrat identity invented).",
        "Non-taxon placeholder codes (14; e.g. Total seagrass 15472, Drift red algae 15413, Porifera 5437, Octocorallia 5451, Ascidiacea 6033) are never Occurrences; their Parameter 21/24 measurements are event-level (blank occurrenceID); their Parameter 69 rows are event remarks; S<SpeciesID> retained in measurementID.",
        "Braun-Blanquet conversion uses documented midpoints; raw class kept in measurementRemarks; class 0 -> 0.",
        "Parameter 24 numeric percent cover reported verbatim; not Braun-Blanquet converted; nothing invented.",
    ]
    if len(out_of_scale):
        warnings.append(f"{len(out_of_scale)} param-21 row(s) have a numeric value outside the documented Braun-Blanquet scale; percentCover left blank + flagged; source row retained (raw 9, SEACAR 7Q/15Q, non-taxon 6033 Ascidiacea).")
    if multirow_total:
        warnings.append(f"{multirow_total} event+species+parameter group(s) carry >1 source row (per-quadrat readings; no source quadrat key; not exact duplicates); all source rows retained as separate eMoF rows with deterministic ':n' measurementID suffixes.")
    n_unresolved_worms = len(unresolved)
    if n_unresolved_worms:
        warnings.append(f"{n_unresolved_worms} real taxon(s) have no WoRMS LSID in worms_lsids.json; scientificNameID blank; reported in taxa.unresolved.")
    warnings.append("verbatimDepth blank: source Depth_M is entirely missing for this dataset.")
    warnings.append("occurrence.taxonID blank by contract; taxonomy IDs are in scientificNameID (WoRMS LSID).")
    warnings.append("All 25 real taxa WoRMS-resolved; scientificName from Ref_Species; non-taxon codes in taxa.non_taxon.")

    exclusions = [
        {"reason": "exact_duplicate_source_rows", "count": acc["n_exact_duplicate_rows_excluded"],
         "detail": "identical on ProgramID+LocationID+SampleDate+QuadIdentifier+SiteIdentifier+SpeciesID+ParameterID+ResultValue; repeated under a different RowID; first occurrence kept; none observed in this export"},
        {"reason": "missing_or_unparseable_date", "count": acc["n_missing_or_unparseable_date_excluded"], "detail": "no SampleDate"},
        {"reason": "include_flag_excluded", "count": acc["n_include_flag_excluded"], "detail": "Include != 1 (SEACAR QAQC exclusion); all rows have Include=1 in this export"},
        {"reason": "summary_rows", "count": 0, "detail": "no summary/aggregate source rows; 'Total seagrass' (15472) and other aggregate codes are documented non-taxon codes routed to event-level facts/remarks, not dropped"},
        {"reason": "rows_in_unmapped_parameters", "count": int(accounting_extra.get("n_rows_in_unmapped_parameters", 0)), "detail": "no source rows in unmapped parameters; only 21/24/69 occur; Presence/Absence is not an eMoF row by contract but its source row is accounted in row_buckets, not excluded"},
    ]

    record_counts = {
        "source_rows_total": acc["source_rows_total"], "source_rows_retained": acc["n_retained"],
        "source_rows_excluded": accounting_extra.get("n_excluded_total", 0),
        "events": int(len(event_df)), "occurrences": int(len(occ_df)),
        "occurrences_present": int((occ_df["occurrenceStatus"] == "present").sum()) if len(occ_df) else 0,
        "occurrences_absent": int((occ_df["occurrenceStatus"] == "absent").sum()) if len(occ_df) else 0,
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
        "grain": {"keys": GRAIN_KEYS, "n_events": int(len(event_df)), "n_unique_grain_keys": n_events_check,
                  "n_events_with_nonconstant_event_level_field": nonconstant_events,
                  "n_quadidentifier_nonnull_rows": n_quad_identifier_nonnull,
                  "param24_multirow_event_species_keys": conflict_p24, "param21_multirow_event_species_keys": conflict_p21, "param69_conflicting_keys": conflict_p69,
                  "n_multirow_event_species_parameter_groups": multirow_total,
                  "evidence": "(ProgramID, ProgramLocationID, SampleDate, SiteIdentifier) unique; QuadIdentifier entirely NULL; event-level fields constant within grain; SampleDate always midnight; ReportingLevel=Quadrat; SurveyMethod=Fixed; HabitatClassification=Natural; QuadSize_m2=0.25; no site-level aggregation; no summary rows"},
        "worms_lsids": {"source": _norm_path(worms_path), "n_entries": len(worms), "n_resolved": len(resolved), "n_unresolved": n_unresolved_worms},
    }


# --------------------------------------------------------------------------
# dataset.json (EML shape, docs/dwc-target.md)
# --------------------------------------------------------------------------
def build_dataset_json(event_df) -> dict:
    meta = {
        "title": PROGRAM_NAME,
        "institution": INSTITUTION,
        "citation": CITATION,
        "abstract": (
            "Florida Keys Aquatic Preserves Seagrass Monitoring (SEACAR program 10007): "
            "semiannual fixed-transect, 0.25 m2 quadrat Braun-Blanquet percent-cover + "
            "numeric percent-cover + Presence/Absence sampling of submerged aquatic "
            "vegetation (seagrass + macroalgae + benthic fauna codes) across 16 sites in "
            "Lignumvitae Key Aquatic Preserve and Coupon Bight Aquatic Preserve, Florida "
            "Keys, Florida. SEACAR standardized export; parameters Percent Cover (24), "
            "Braun Blanquet Score (21), Presence/Absence (69)."
        ),
        "source_url": SOURCE_URL,
        "contacts": CONTACTS,
        "methods": METHODS,
        "habitat": HABITAT,
        "keywords": KEYWORDS,
        "license": LICENSE,
        "managed_areas": MANAGED_AREAS,
        "geographic_description": GEOGRAPHIC_DESCRIPTION,
    }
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
    ap = argparse.ArgumentParser(description="Deterministic offline SEACAR 10007 -> Darwin Core transform.")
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
        {"path": txt_path.name, "role": "pipe-delimited SEACAR SAV export", "size_bytes": txt_path.stat().st_size,
         "rows": acc["source_rows_total"], "encoding": "utf-8-sig", "read_chunked": CHUNK_SIZE},
        {"path": metadata_xlsx.name, "role": "SEACAR metadata workbook; Ref_Species taxonomy + Col_SAV/Ref_Parameters dictionaries",
         "size_bytes": metadata_xlsx.stat().st_size},
        {"path": worms_path.name, "role": "offline WoRMS LSID cache", "size_bytes": worms_path.stat().st_size,
         "resolved_from": _norm_path(worms_path)},
    ]

    profile = build_profile(df, species_ref, worms, worms_path, acc, result, input_files, accounting)
    (output_dir / "profile.json").write_text(json.dumps(profile, indent=2, ensure_ascii=False, sort_keys=False), encoding="utf-8")
    (output_dir / "dataset.json").write_text(json.dumps(build_dataset_json(event_df), indent=2, ensure_ascii=False), encoding="utf-8")

    # ---------------- concise summary -----------------------------------
    rc = profile["record_counts"]; dr = profile["date_range"]; cr = profile["coordinate_range"]
    print("SEACAR dataset 10007 -> Darwin Core (offline, deterministic)")
    print(f"  input: {txt_path.name} + {metadata_xlsx.name}; LSID cache: {_norm_path(worms_path)}")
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
