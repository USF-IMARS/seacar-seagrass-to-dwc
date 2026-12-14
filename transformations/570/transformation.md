---
dataset_id: "570"
generated_by: "AI transform stage, 2026-12-02"
reviewed: false
reviewed_by: null
reviewed_at: null
---

# Transformation: SEACAR dataset 570 → Darwin Core (Event + Occurrence + eMoF)

## 1. Dataset overview

- **Dataset**: `570`, **"Charlotte Harbor Seagrass Monitoring"**, habitat
  **Submerged Aquatic Vegetation**, indicator `Percent Cover`.
- **Producer**: Florida Department of Environmental Protection (DEP), Office of
  Resilience and Coastal Protection (RCP), **Charlotte Harbor Aquatic
  Preserves**. Contacts (from `report_meta.json` / workbook): Melynda Brown
  (Southwest Florida Aquatic Preserves Manager), Arielle Taylor-Manges
  (Environmental Specialist III). Source: SEACAR Data Discovery Interface,
  `https://data.florida-seacar.org/programs/details/570`.
- **Managed areas** (5): Cape Haze AP, Gasparilla Sound-Charlotte Harbor AP,
  Lemon Bay AP, Matlacha Pass AP, Pine Island Sound AP.
- **What is sampled**: fixed-transect, regularly-spaced **1 m × 1 m quadrat**
  Braun-Blanquet percent-cover readings, **per species and total seagrass**,
  shore → deep edge; drift algae noted; `SurveyMethod=Fixed`,
  `HabitatClassification=Natural`, `ReportingLevel=Quadrat`, `QuadSize_m2=1`.
  Water-quality measures in the source narrative are **not** in this export
  (only parameters 21/69 occur); no water-column data are present.
- **Size**: 61,987 source rows → **61,969 retained**; **13,601 events**;
  **13,725 occurrences**; **28,269 eMoF**; 63 stations; 15 real taxa + 3
  non-taxon placeholder codes; **1998-06-15 → 2025-11-25**;
  lat **26.45807…27.00527**, lon **−82.40001…−81.8297222** (WGS84); all events
  have coordinates; 3,945 events with missing managed area → `locality` blank.

## 2. Input inventory

Read offline; only `pandas` + `openpyxl` + stdlib. Chunked read
(`chunksize=200_000`) then concatenated; order-stable.

| File | Role | Notes |
|---|---|---|
| `data/raw/570/SAV - 570.txt` | pipe-delimited (`\|`) SEACAR SAV export | 34,795,763 B; UTF-8 **BOM**; `NULL`=missing; 61,987 data rows; 50 cols; `SampleDate` always midnight `… 00:00:00.000`; `Include=1` all rows; `ExportVersion=2026-09-03 13:15:33.273`; column dictionary = `Col_SAV`. **No `program_files/` subfolder.** |
| `data/raw/570/SEACAR_Metadata.xlsx` | metadata workbook | `Ref_Species` (skiprows=7) taxonomy; `Ref_Parameters`; `Col_SAV`; `Ref_QAQCFlag`; `Ref_Include`; `Mthd_*`. |
| `data/profile/570/worms_lsids.json` | **offline WoRMS LSID cache** | scientificName→LSID or null; **loaded**, never network; fallback copy bundled at `transformations/570/reference/worms_lsids.json`. |
| `data/profile/570/raw_data_profile.json` | fetch-stage profile | counts/date range/species/parameters/QAQC; used to ground mapping. |
| `data/profile/570/report_meta.json` | fetch-stage metadata | title/org/citation/methods/contacts; used for `dataset.json`. |

**Source columns** (key ones): `RowID`, `ProgramID`, `ProgramLocationID`,
`LocationID`, `SampleDate`, `QuadIdentifier`, `SiteIdentifier`, `ParameterID`,
`ResultValue`, `SpeciesID`, `CommonIdentifier`, `SpeciesName`, `GenusName`,
`Drift_Attached`, `SEACAR_QAQCFlagCode`, `SEACAR_QAQC_Description`, `Include`,
`OriginalLatitude`, `OriginalLongitude`, `AreaID`, `ManagedAreaName`, `Habitat`,
`SurveyMethod`, `HabitatClassification`, `ReportingLevel`, `QuadSize_m2`,
`Depth_M`, `Grid_n`. `Depth_M`, `PlotSize_m2`, `Grid_n` are entirely `NULL`;
`AreaID`/`ManagedAreaName` are `NULL` on ~28.9% of rows.

## 3. Sampling grain (with evidence)

**One Event = one quadrat read at one station on one date**:
`(ProgramID, ProgramLocationID, SampleDate, QuadIdentifier)`.

Evidence (computed on retained rows):
- key is **unique**: `n_unique_grain_keys = 13,601 = n_events`;
- **event-level fields constant within grain**: `n_events_with_nonconstant_event_level_field = 0`
  (LocationID, lat/lon, AreaID, ManagedAreaName, SurveyMethod, HabitatClassification,
  ReportingLevel, QuadSize_m2, SiteIdentifier, Habitat, ProgramName);
- `SampleDate` always date-only midnight; no missing dates; no missing coords;
- `QuadSize_m2 = 1.0` everywhere → `sampleSizeValue=1`, `sampleSizeUnit="square metre"`;
- `QuadIdentifier` kept **verbatim** (raw strings; e.g. `0`,`-1`,`-1.0`,`-.5`,`-0.5`,
  `21.6`,`250` are distinct quadrats; no normalization); negatives occur (shore-side offsets).
- This matches the repo's documented SEACAR grain (`keys.py`). No aggregation; no
  synthetic events; `ReportingLevel=Quadrat` (no site-level rows); no summary rows.

Per event we still carry many rows (per-parameter × per-species); grain is
**event**, not row. `SiteIdentifier == ProgramLocationID`.

## 4. Mapping summary

### 4.1 Source → output tables

- **Event** ← event-level source fields (constant within grain); one row per grain.
- **Occurrence** ← real-taxon rows; one per `(event, SpeciesID)`; union of
  parameter-21 and parameter-69 rows for that key. Non-taxa excluded.
- **eMoF** ← parameter-level measurements; see §4.3. Presence/Absence (69) is
  **never** an eMoF row. Non-taxon measurements are event-level (blank
  `occurrenceID`). Nothing invented; unmapped → empty string.

### 4.2 Event columns (`event.csv`, exact order)

| DwC field | Source / rule |
|---|---|
| `eventID` | `urn:seacar:event:570:<ProgramLocationID>:<YYYY-MM-DD>:<QuadIdentifier>` |
| `eventDate` | `SampleDate` date part, ISO `YYYY-MM-DD` |
| `year`,`month` | integers from `eventDate` (match source `Year`/`Month`) |
| `samplingProtocol` | "Braun-Blanquet percent-cover quadrat; fixed 1 m x 1 m quadrat; regularly-spaced quadrats along shore-to-deep-edge transects; percent cover by species plus total seagrass" |
| `sampleSizeValue` | `QuadSize_m2` = `1` |
| `sampleSizeUnit` | `square metre` |
| `habitat` | source `Habitat` = `Submerged Aquatic Vegetation` |
| `decimalLatitude`,`decimalLongitude` | `OriginalLatitude`/`OriginalLongitude`, decimal degrees |
| `geodeticDatum` | `WGS84` when coordinates present |
| `countryCode` | `US` |
| `stateProvince` | `Florida` |
| `locality` | `ManagedAreaName`, leading `"NN - "` area-id prefix stripped; **blank** when source `NULL` (3,945 events). Not fabricated. |
| `verbatimDepth` | **blank**: `Depth_M` entirely `NULL` |
| `eventRemarks` | `station`, `site`, `quadrat`, `location_id`, `managed_area_id`, `survey_method`, `habitat_classification`, `reporting_level`, event-level `QAQC` union, `n_real_taxa`, `no grass in quadrat`, `drift algae present`, `total seagrass cover=0`, grain restatement |

### 4.3 Parameter table (`Ref_Parameters` + profile; every ParameterID mapped)

This export contains exactly **2** parameters; both mapped; `unmapped` empty.

| ParameterID | Source name / units | → eMoF | measurementType | measurementUnit | measurementMethod | rows |
|---|---|---|---|---|---|---|
| **21** | Braun Blanquet Score / Score | percentCover | `percentCover` | `percent` | `Braun-Blanquet cover-abundance scale; midpoint percentCover conversion (raw class kept in measurementRemarks)` | 30,988 |
| **69** | Presence/Absence / Y/N | **not eMoF** → `occurrenceStatus` | — | — | — | 30,981 |

**Parameter 21 — Braun-Blanquet → percentCover** (`docs/dwc-target.md` midpoint table; class in `measurementRemarks` `Braun-Blanquet class …`, plus the SEACAR QAQC flag):

| raw class | percentCover | raw class | percentCover |
|---|---|---|---|
| `0` (no seagrass; non-taxa) | `0` | `3` | `38` |
| `0.1` | `0.1` | `4` | `63` |
| `0.5` | `0.5` | `5` | `88` |
| `1` | `2.5` | **`2.5` (not a documented class; 1 row; SEACAR `7Q/15Q`)** | **blank + remark** |
| `2` | `15` | | |

- occurrence-level (`occurrenceID` set) for real taxa; **event-level** (blank `occurrenceID`) for non-taxa.
- **Parameter 69**: `1`→`occurrenceStatus=present`, `0`→`absent`, never eMoF. In this
  export every listed real taxon has Presence=1 → **all occurrences `present`; 0 absent**
  (code retains `absent` for `0`). On non-taxa → event remark; no Occurrence invented.

### 4.4 Non-taxon placeholder codes (never Occurrences)

| SpeciesID | CommonIdentifier | Routing |
|---|---|---|
| **15472** | Total seagrass | param-21 → **event-level `percentCover`** (aggregate total-seagrass cover; `:S15472:P21`); param-69 → event remark; `total seagrass cover=0` remark when BB=0; no Occurrence |
| **15414** | Drift algae | param-21 → **event-level `percentCover`** (drift-algae cover; `:S15414:P21`); param-69 → event remark + `drift algae present`; no Occurrence (real-taxon `Drift_Attached=Drift` noted on occurrences separately) |
| **3681** | No grass in quadrat | no measurement (always BB0/`0`); **event remark** `no grass in quadrat`; no Occurrence; no eMoF. (9 events have both no-grass **and** a macroalgae taxon; "no grass" means no *seagrass*.) |

### 4.5 Taxonomy (`Ref_Species` + offline WoRMS LSID cache)

- Source `SpeciesID` (18 ids) → `Ref_Species`; real taxa keep `scientificName`
  verbatim; classification `kingdom/phylum/class/order/family/genus` from
  `Ref_Species`; `vernacularName`=`CommonName`; `taxonID` **blank**;
  `basisOfRecord=HumanObservation`.
- `scientificNameID` = WoRMS LSID from `worms_lsids.json`. **Genus-rank** taxa
  (`Caulerpa spp.` 5573, `Halophila sp.` 5574; `taxonRank=genus`) match on
  **genus** name in cache → `…:taxname:143816` / `…:taxname:468368`.
- **15 real taxa**: Caulerpa mexicana, Caulerpa prolifera, Caulerpa sertularioides,
  Caulerpa spp., Halodule wrightii, Halophila decipiens, Halophila engelmannii,
  Halophila sp., Hydrilla verticillata, Penicillus capitatus, Ruppia maritima,
  Sargassum buxifolium, Syringodium filiforme, Thalassia testudinum,
  Vallisneria americana. 14 WoRMS-resolved. `Sargassum buxifolium` kingdom
  **Chromista**. Freshwater taxa `Hydrilla verticillata`, `Vallisneria americana`,
  `Ruppia maritima` retained as recorded (source doesn't restrict to marine).
- `occurrenceRemarks`: `Drift_Attached` (Attached/Drift; macroalgae) when filled, else blank.


### Shared transform module (Claude Opus 5.5, 2026-12-11)

`transform.py` is now a short script on `seacar_seagrass_to_dwc.sav`, which
holds the steps every SEACAR SAV dataset shares (reading the export, taxonomy
and LSIDs, events, occurrences, measurements, outputs). This script keeps only
the dataset's metadata, sampling protocol, sample column and parameter
converters. The rewrite reproduces the previous `event.csv`, `occurrence.csv`,
`emof.csv` and `dataset.json` exactly. `profile.json` is now the shared, shorter
form (record counts, exclusions, warnings, input files, parameters); taxa
without an LSID are named in its warnings.

### Shorter remarks (Claude Opus 5.5, 2026-12-10)

Raw source values (`source_species_id`, `common_identifier`, `taxon_source`, ...) are no longer copied into `occurrenceRemarks`; it now holds only `Drift_Attached` when filled. `eventRemarks` keeps only station, site, quadrat and the QAQC flags (plus `no grass in quadrat`); `measurementRemarks` keeps the non-taxon label, the Braun-Blanquet class, the SEACAR QAQC flag and description, and a duplicate/reading number. The EML abstract links to the SEACAR program page for the original data.

### Seagrass EOV alignment (Claude Opus 5.5, 2026-12-07)

Edited by hand against Duffy et al. 2026 and its GOOS seagrass EOV data
dictionary (`docs/dwc-target.md`):

- Cover of SEACAR `SpeciesGroup1` = Macroalgae (macroalgal taxa and drift
  algae) is now `measurementType` `macroalgaeCover`; `percentCover` is kept
  for seagrass, including the event-level "Total seagrass" fact
  (`cover_type()` in `transform.py`).
- The archive build (not this script) now adds NERC `measurementTypeID` /
  `measurementUnitID` and moves a trailing `sp.`/`spp.` from `scientificName`
  into `identificationQualifier`.

## 5. Keys (stable, source-derived; `docs/dwc-target.md`)

- `eventID` = `urn:seacar:event:570:<ProgramLocationID>:<YYYY-MM-DD>:<QuadIdentifier>`; unique.
- `occurrenceID` = `<eventID>:<SpeciesID>`; unique; nests under event.
- `measurementID` = `<eventID>:S<SpeciesID>:P<ParameterID>`; unique; `S<SpeciesID>`
  retained even for event-level facts (non-taxon codes carry different facts).
  `P21` only (no `P69` eMoF). **Conflicting duplicate source rows**: 7
  event+species keys have 2 param-21 rows with different BB classes (not exact
  duplicates; e.g. `MC05 2008-08-26 quad 250` Halodule wrightii `1`+`4`; plus
  `15472 Total seagrass`). Both retained; deterministic `:1`/`:2` suffix
  (ordered by source value then `RowID`); `profile.json` `grain.param21_conflicting_keys=7`.
- **Referential integrity**: every extension `eventID` ∈ event.csv; every
  non-blank eMoF `occurrenceID` ∈ occurrence.csv; keys unique; checked in-code (asserts).
- **Stable ordering**: events by `eventID`; occurrences by `(eventID, SpeciesID-num, occurrenceID)`;
  eMoF by `(eventID, SpeciesID-num, ParameterID-num, conflict-suffix, measurementID)`.
  No row-order/timestamp/random keys. Reruns are byte-identical (verified).

## 6. Exclusions & QAQC — every source row accounted for

**Total: 61,987 source rows = 61,969 retained + 18 excluded.** Retained rows
are fully partitioned (`profile.json` `record_counts.row_buckets`; sum=61,969):

| Bucket | Count |
|---|---|
| param21 real taxon → occurrence-level eMoF | 13,731 |
| param21 Total seagrass (15472) → event-level eMoF | 11,956 |
| param21 Drift algae (15414) → event-level eMoF | 2,582 |
| param21 No grass in quadrat (3681) → event remark | 2,719 |
| param69 real taxon → `occurrenceStatus` | 13,725 |
| param69 non-taxon → event remark | 17,256 |
| rows in unmapped parameters | 0 |
| **accounted retained** | **61,969** |

**Exclusions** (`profile.json.exclusions`):
| Reason | Count |
|---|---|
| exact duplicate source rows (`ProgramID+LocationID+SampleDate+QuadIdentifier+SpeciesID+ParameterID+ResultValue`; repeated under different `RowID`; first kept; **all `Penicillus capitatus` at CR02**, e.g. `RowID 2047254↔2047154`, `2243447↔2044527`…) | **18** |
| missing/unparseable `SampleDate` | 0 |
| `Include != 1` (SEACAR QAQC exclusion) | 0 (all `Include=1`) |
| summary/aggregate rows | 0 (none; `Total seagrass` is a documented non-taxon, not dropped) |

Cross-checks vs fetch profile `raw_data_profile.json`: `row_count=61,969`
(61987−18); `parameter_counts 21=30,988 / 69=30,981`; `n_program_locations=63`;
`n_species_ids=18`; date range 1998-06-15→2025-11-25; `non_taxon_species`
{3681,15414,15472}; `unresolved_species=[]` (Ref_Species-level); `n_*_species=18`.

**QAQC**: no QAQC rows excluded; `SEACAR_QAQCFlagCode` preserved in
`eventRemarks`, `measurementRemarks`. Counts (retained):
`7Q=30,987`, `1Q/7Q=30,981`, `7Q/15Q=1`. `7Q`=no defined thresholds;
`1Q`=calculated by SEACAR; `15Q`=unexpected value. The **single `7Q/15Q`** row
(`RowID 2194860`, `Halodule wrightii`, `SC03 2016-06-23` quadrat `0`, param-21
**raw value `2.5`, not a documented Braun-Blanquet class**) → `percentCover`
**blank** + remark; occurrence still `present`. Nothing silently dropped;
`Include=1` everywhere.

## 7. Unresolved items / known limitations

1. **`Vallisneria americana` (SpeciesID 5157)**: real taxon in `Ref_Species`
   but **no WoRMS LSID** in `worms_lsids.json` (cache value `null`) →
   `scientificNameID` blank; occurrence retained; `taxa.unresolved`. Not a
   non-taxon; `profile.json` upstream `unresolved_species=[]` reflects only
   Ref_Species presence.
2. **Raw Braun-Blanquet `2.5` (1 row, `7Q/15Q`)**: not a documented class;
   no midpoint; `percentCover` blank + remark (not invented). Source flags it.
3. **`verbatimDepth` blank**: `Depth_M` entirely `NULL`. (Program narrative
   mentions water depth recorded in cm historically, but none is in this export.)
4. **`locality` blank** for 3,945 events with `ManagedAreaName=NULL`; station
   in `eventRemarks`. No `AreaID_Buff` used. `locality` prefix `"NN - "` stripped.
5. **No absence rows**: no real-taxon `Presence/Absence=0` in source; all
   occurrences `present`. Absence logic implemented + contract-conformant.
6. **Conflicting duplicate param-21 readings**: 7 event+species keys (not exact
   dupes) carry two BB classes; both kept with `:n` suffix; human review which
   (if any) to reconcile. (18 *exact* dupes removed.)
7. **`taxonID` blank** by contract; only WoRMS `scientificNameID`.
8. **`vernacularName`** sparse in `Ref_Species`; source `CommonIdentifier` in remarks.
9. **"No grass in quadrat" + taxon** (9 events) and **`Total seagrass=0` +
   taxon** (12 events): no-seagrass flag ≠ no macroalgae; both kept.
10. Non-taxon param-69 rows on `15472` (`0`/`1`) and `15414`/`3681` (`1`/`0`)
    carry no Occurrence; remarks only; counts in `profile.json`.
11. **`sampleSizeValue=1`** uniform; `sampleSizeUnit="square metre"`; no
    `PlotSize_m2`/`Grid_n`. `verbatimDepth` blank. `geodeticDatum=WGS84`.
12. `locality` managed-area name vs upstream short `*AP` names differ; raw
    `ManagedAreaName` (minus numeric prefix) used.
13. Freshwater taxa in an SAV export retained as recorded; `EstuarineMarine`
    mostly `1` (68 `0` rows) not propagated to DwC fields.

## 8. Reproduction

```bash
python transform.py \
  --input-dir data/raw/570 \
  --output-dir transformations/570/output
```

Offline; deterministic; no network. Requires `pandas`, `openpyxl` (+stdlib);
reads `data/raw/570/SAV - 570.txt`, `data/raw/570/SEACAR_Metadata.xlsx`, and
`worms_lsids.json` (pipeline `data/profile/570/worms_lsids.json`, else bundled
`transformations/570/reference/worms_lsids.json`). Writes `event.csv`,
`occurrence.csv`, `emof.csv`, `dataset.json`, `profile.json`. Prints summary.

## 9. Review checklist (for the human who will set `reviewed: true`)

- [ ] Column lists/order match `docs/dwc-target.md` / `contract.py` exactly; `validate_outputs` passes.
- [ ] Grain `(ProgramID, ProgramLocationID, SampleDate, QuadIdentifier)` correct; evidence in `profile.json.grain`.
- [ ] Event `eventID` format; `QuadIdentifier` verbatim; `sampleSize=1 square metre`; `habitat`, `US/Florida`, `WGS84`.
- [ ] `locality` = managed area (prefix stripped) / blank; station in `eventRemarks`; `verbatimDepth` blank justified.
- [ ] `eventDate` ISO; `year`/`month`; date range 1998-06-15→2025-11-25; coordinate range; WGS84; nothing invented.
- [ ] Occurrence: 15 taxa; `scientificName` verbatim; `taxonRank` species/genus; classification from `Ref_Species`; `HumanObservation`; `present`.
- [ ] **WoRMS LSIDs** from offline cache; genus-rank match; `Vallisneria americana` blank + `taxa.unresolved`; `taxonID` blank.
- [ ] **Parameter mapping**: 21→percentCover midpoints; raw class kept; 69→occurrenceStatus, **never eMoF**; unmapped empty.
- [ ] **Braun-Blanquet** table exactly `0.1→0.1,0.5→0.5,1→2.5,2→15,3→38,4→63,5→88`, class0→0; raw `2.5`→blank+flag; `percentCover`/`percent`.
- [ ] **Non-taxon routing**: 15472/15414 event-level facts; 3681 remark; never Occurrences; no param-69 eMoF for non-taxa.
- [ ] **Presence/Absence**: never eMoF; `present`/`absent`; absence support; real-taxon `Drift_Attached`.
- [ ] **Conflicting duplicates**: 7 keys, both kept, `:n`; 18 exact dupes excluded.
- [ ] **Keys** stable/unique; referential integrity; no `row order`/timestamp keys; byte-identical rerun.
- [ ] **Row accounting**: 61,987 = 61,969 + 18; buckets sum; `profile.json` required keys `record_counts`,`exclusions`,`warnings`; taxa/parameters resolved+unmapped.
- [ ] QAQC `7Q/1Q/15Q` noted; `Include=1`; single `15Q` `2.5` reviewed; nothing silently dropped.
- [ ] **dataset.json** EML: title/institution/citation/abstract/contacts/methods/license/habitat/keywords; coverage; no invented fields.
- [ ] `profile.json` ranges match raw (`raw_data_profile.json`); counts match.
- [ ] Confirm any §7 "Unresolved items" are acceptable; then flip `reviewed: true`, set `reviewed_by`/`reviewed_at`.
