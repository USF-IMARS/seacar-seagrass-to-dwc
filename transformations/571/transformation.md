---
dataset_id: "571"
generated_by: "AI transform stage, 2026-12-02"
reviewed: false
reviewed_by: null
reviewed_at: null
---

# Transformation: SEACAR dataset 571 → Darwin Core (Event + Occurrence + eMoF)

## 1. Dataset overview

- **Dataset**: `571`, **"Estero Bay Seagrass Monitoring"**, habitat
  **Submerged Aquatic Vegetation**, indicator `Percent Cover`.
- **Producer**: Florida Department of Environmental Protection (DEP), Office of
  Resilience and Coastal Protection (RCP), **Estero Bay Aquatic Preserve**.
  Contacts (from `data/profile/571/report_meta.json`): Stephanie Erickson
  (`Stephanie.Erickson@dep.state.fl.us`), Melynda Brown (Southwest Florida
  Aquatic Preserves Manager, `Melynda.A.Brown@FloridaDEP.gov`), Rebecca Cray
  (`Rebecca.Cray@floridadep.gov`). Source: SEACAR Data Discovery Interface,
  `https://data.florida-seacar.org/programs/details/571`.
- **Managed area** (1): Estero Bay Aquatic Preserve (`AreaID=14`, source name
  `14 - Estero Bay Aquatic Preserve`, buffered copy `ManagedAreaName_Buff`
  identical; `AreaID_Buff=14`; `managed_areas` upstream lists `Estero Bay AP`).
  `locality` = `Estero Bay Aquatic Preserve` (numeric `NN - ` prefix stripped).
- **What is sampled**: fixed-transect, regularly-spaced **1 m × 1 m quadrat**
  Braun-Blanquet percent-cover readings, **per species and total seagrass**,
  shore → deep edge; drift algae noted; `SurveyMethod=Fixed`,
  `HabitatClassification=Natural`, `ReportingLevel=Quadrat`, `QuadSize_m2=1`;
  `ZeroCoverReported=1`, `DA_Reported=1`, `AA_Reported=1` on parameter-21 rows
  (per `Ref_MethodMetadata`). Program narrative in `report_meta.json` says
  "regularly-spaced 1 m × 1 m quadrats along transects (n=5) from shore to
  deep edge" and "bi-annual monitoring in February and August"; **observed
  data** has variable quadrat spacing/count per transect and sampling months
  {2,3,4,5,7,8,9,10} (see Unresolved items). Water-quality measures in the
  source narrative (salinity, temperature, DO, secchi, PAR at transect
  mid/deep ends) are **not in this export** (only parameters 21/69 occur);
  blade lengths/shoot counts/epiphyte/sediment/depth narratives are **not**
  in this standardized export. `Depth_M`, `PlotSize_m2`, `Grid_n` are
  entirely `NULL`; `CoralRegion` is `NULL`.
- **Size**: **10,640 source rows → 10,640 retained**; **2,036 events**;
  **2,339 occurrences**; **5,050 eMoF**; **5 stations** (EB01–EB05);
  **9 real taxa + 3 non-taxon placeholder codes**; 189 distinct sample dates
  across 24 years; **2002-04-24 → 2025-08-15**; lat **26.3511529…26.4644**,
  lon **−81.942261…−81.84400465** (WGS84); **all events have coordinates**;
  **no duplicates; no exclusions**.

## 2. Input inventory

Read offline; only `pandas` + `openpyxl` + stdlib. Chunked read
(`chunksize=200_000`, concatenated in file order); order-stable.

| File | Role | Notes |
|---|---|---|
| `data/raw/571/SAV - 571.txt` | pipe-delimited (`\|`) SEACAR SAV export | 5,748,004 B; UTF-8 **BOM**; `NULL`=missing (also literal string `NULL`); **10,640 data rows**; 50 cols; `SampleDate` always midnight `… 00:00:00.000`, never missing; `Include=1` all rows; `ExportVersion=2026-09-03 13:15:33.273`; column dictionary = `Col_SAV`. **No `program_files/` subfolder** (checked). |
| `data/raw/571/SEACAR_Metadata.xlsx` | metadata workbook | `Ref_Species` (`skiprows=7`) taxonomy; `Ref_Parameters`; `Col_SAV`; `Ref_QAQCFlag`; `Ref_Include`; `Mthd_SpeciesGroups`; `Mthd_SpeciesCrosswalk`; `Mthd_DataAndQAProcesses`; `Mthd_RelativeDepth`; `Ref_MethodMetadata`; etc. Nothing outside `Ref_Species` adds data for this dataset. |
| `data/profile/571/worms_lsids.json` | **offline WoRMS LSID cache** | scientificName→LSID or null; **loaded**, never network; fallback copy bundled at `transformations/571/reference/worms_lsids.json`. |
| `data/profile/571/raw_data_profile.json` | fetch-stage profile | counts/date range/species/parameters/QAQC; used to ground mapping; cross-checked. |
| `data/profile/571/report_meta.json` | fetch-stage metadata | title/org/citation/methods/contacts; used for `dataset.json`. |

**Source columns** (key ones): `RowID`, `ProgramID`, `ProgramName`, `Habitat`,
`IndicatorID`, `IndicatorName`, `ParameterID`, `ParameterName`,
`ParameterUnits`, `ResultValue`, `SampleDate`, `Year`, `Month`,
`SEACAR_QAQCFlagCode`, `SEACAR_QAQC_Description`, `Include`, `LocationID`,
`ProgramLocationID`, `OriginalLatitude`, `OriginalLongitude`, `AreaID`,
`ManagedAreaName`, `AreaID_Buff`, `ManagedAreaName_Buff`, `EstuarineMarine`,
`OIMMP`, `CHIMMP`, `CoralRegion`, `SpeciesID`, `CommonIdentifier`,
`SpeciesName`, `GenusName`, `Group1ID`, `SpeciesGroup1`, `Group2ID`,
`SpeciesGroup2`, `Drift_Attached`, `SurveyMethod`, `HabitatClassification`,
`ReportingLevel`, `QuadSize_m2`, `Grid_n`, `AA_Reported`, `DA_Reported`,
`ZeroCoverReported`, `PlotSize_m2`, `Depth_M`, `QuadIdentifier`,
`SiteIdentifier`, `ExportVersion`. Constant fields in this dataset:
`ProgramID=571`, `Habitat=Submerged Aquatic Vegetation`,
`IndicatorName=Percent Cover`, `IndicatorID=1`, `SurveyMethod=Fixed`,
`HabitatClassification=Natural`, `ReportingLevel=Quadrat`, `QuadSize_m2=1`,
`AreaID=14`, `ManagedAreaName=14 - Estero Bay Aquatic Preserve`,
`EstuarineMarine=1`, `OIMMP=Southwest Florida`,
`CHIMMP=Charlotte Harbor and Estero Bay`, `SiteIdentifier==ProgramLocationID`,
`Include=1`, `QuadSize unit m²`. `Depth_M`/`PlotSize_m2`/`Grid_n`/`CoralRegion`
entirely `NULL`. `SampleDate` format `YYYY-MM-DD 00:00:00.000`; `Year`/`Month`
match parsed date. Literal string `NULL` in many non-numeric fields
(e.g. `Drift_Attached`, `SpeciesName`, `GenusName`, `Group2ID`) treated as
missing. `Drift_Attached` ∈ {NULL, `Drift`, `Attached`} (`Drift` only on
non-taxon 15414; `Attached` on macroalgae 1694/1697/5573). `QuadIdentifier`
verbatim numeric strings (incl. `0`, `0.0`, `0.5`, `-0.5`, negative offsets,
transect-distance metres like `104.1`, `448.2`; 344 distinct; no canonical
collisions). `ResultValue` 8-dp numeric (`.00000000`, `.10000000`,
`.50000000`, `1.00000000`, …). `RowID` unique; nothing else carries data.

## 3. Sampling grain (with evidence)

**One Event = one quadrat read at one station on one date**:
`(ProgramID, ProgramLocationID, SampleDate, QuadIdentifier)`.

Evidence (computed on retained rows; recorded in `profile.json.grain`):
- key is **unique**: `n_unique_grain_keys = 2,036 = n_events`;
- **no canonical collisions**: canonicalizing quadrat numeric strings
  (`8` vs `8.0`, `0` vs `0.0`, …) yields no station+date+quad duplicates;
- **event-level fields constant within grain**: `n_events_with_nonconstant_event_level_field = 0`
  (LocationID, lat/lon, AreaID, ManagedAreaName, AreaID_Buff, ManagedAreaName_Buff,
  SurveyMethod, HabitatClassification, ReportingLevel, QuadSize_m2, SiteIdentifier,
  Habitat, ProgramName);
- `SampleDate` always date-only midnight; no missing dates; no missing coords;
- `QuadSize_m2 = 1.0` everywhere → `sampleSizeValue=1`, `sampleSizeUnit="square metre"`;
- `QuadIdentifier` kept **verbatim** (raw strings; no normalization; negatives occur);
- per event, rows = (#params × #species) ∪ non-taxa; every real-taxon
  event+species key carries **exactly one param-21 + one param-69** row
  (`('21','69')` pattern, n=2,339); no `ReportingLevel=Site` rows; no summary rows.

Per station event counts: EB01=325, EB02=409, EB03=511, EB04=502, EB05=289.
This matches the repo's documented SEACAR grain. No aggregation; no synthetic events.

## 4. Mapping summary

### 4.1 Source → output tables

- **Event** ← event-level source fields (constant within grain); one row per grain.
- **Occurrence** ← real-taxon rows; one per `(event, SpeciesID)`; union of
  parameter-21 and parameter-69 rows for that key (here always both).
  Non-taxa excluded. `occurrenceStatus` from parameter 69.
- **eMoF** ← parameter-level measurements; see §4.3. Presence/Absence (69) is
  **never** an eMoF row. Non-taxon measurements are event-level (blank
  `occurrenceID`). Nothing invented; unmapped → empty string.

### 4.2 Event columns (`event.csv`, exact order)

| DwC field | Source / rule |
|---|---|
| `eventID` | `urn:seacar:event:571:<ProgramLocationID>:<YYYY-MM-DD>:<QuadIdentifier>` |
| `eventDate` | `SampleDate` date part, ISO `YYYY-MM-DD` |
| `year`,`month` | integers from `eventDate` (match source `Year`/`Month`) |
| `samplingProtocol` | "Braun-Blanquet percent-cover quadrat; fixed 1 m x 1 m quadrat; regularly-spaced quadrats along shore-to-deep-edge transects; percent cover by species plus total seagrass" |
| `sampleSizeValue` | `QuadSize_m2` = `1` |
| `sampleSizeUnit` | `square metre` |
| `habitat` | source `Habitat` = `Submerged Aquatic Vegetation` |
| `decimalLatitude`,`decimalLongitude` | `OriginalLatitude`/`OriginalLongitude`, decimal degrees (WGS84); all events have both |
| `geodeticDatum` | `WGS84` when coordinates present |
| `countryCode` | `US` |
| `stateProvince` | `Florida` |
| `locality` | `ManagedAreaName`, leading `"NN - "` area-id prefix stripped → `Estero Bay Aquatic Preserve` |
| `verbatimDepth` | **blank**: `Depth_M` entirely `NULL` |
| `eventRemarks` | `station`, `site`, `quadrat`, `location_id`, `managed_area_id`, `survey_method`, `habitat_classification`, `reporting_level`, event-level `QAQC` union, `n_real_taxa`, `no grass in quadrat (non-taxon 3681)`, `drift algae present (non-taxon 15414)`, `total seagrass cover=0 (non-taxon 15472)`, grain restatement |

### 4.3 Parameter table (`Ref_Parameters` + profile; every ParameterID mapped)

This export contains exactly **2** parameters; both mapped; `unmapped` empty.

| ParameterID | Source name / units | → eMoF | measurementType | measurementUnit | measurementMethod | rows |
|---|---|---|---|---|---|---|
| **21** | Braun Blanquet Score / Score | percentCover | `percentCover` | `percent` | `Braun-Blanquet cover-abundance scale; midpoint percentCover conversion (raw class kept in measurementRemarks)` | 5,320 |
| **69** | Presence/Absence / Y/N | **not eMoF** → `occurrenceStatus` | — | — | — | 5,320 |

**Parameter 21 — Braun-Blanquet → percentCover** (`docs/dwc-target.md` midpoint table; class in `measurementRemarks` `Braun-Blanquet class …`, plus the SEACAR QAQC flag):

| raw class | percentCover | raw class | percentCover |
|---|---|---|---|
| `0` (no seagrass; non-taxa) | `0` | `3` | `38` |
| `0.1` | `0.1` | `4` | `63` |
| `0.5` | `0.5` | `5` | `88` |
| `1` | `2.5` | | |
| `2` | `15` | | |

Raw numeric strings `.10000000`/`.50000000`/`1.00000000`/… parse to these
classes. **No documented-scale violations in this export** (no raw `2.5`, no
unknown classes; `out_of_scale_rows=0`); the out-of-scale → blank + remark
path exists. **No conflicting duplicate readings** (`param21_conflicting_keys=0`,
`param69_conflicting_keys=0`); the `:n` conflict-suffix mechanism exists.
Occurrence-level (`occurrenceID` set) for real taxa; **event-level** (blank
`occurrenceID`) for non-taxa. Real taxa have no BB=0 rows (occurrence-level
percentCover ∈ {0.1,0.5,2.5,15,38,63,88}).

- **Parameter 69**: `1`→`occurrenceStatus=present`, `0`→`absent`, never eMoF.
  In this export **every real-taxon row has Presence=1 → all occurrences
  `present`; 0 real-taxon absent rows**. Absence handling is implemented
  (real taxon with param-69=0 → `occurrenceStatus=absent`, kept). Non-taxon
  param-69 rows (e.g. `No grass in quadrat`=0, `Total seagrass`=0/1,
  `Drift algae`=1) → event remark; no Occurrence invented. (`Mthd_DataAndQAProcesses`
  notes param-69 "Presence" is added when not originally in source; here it
  is present in source for every row.)

### 4.4 Non-taxon placeholder codes (never Occurrences)

| SpeciesID | CommonIdentifier | Routing |
|---|---|---|
| **15472** | Total seagrass | param-21 → **event-level `percentCover`** (aggregate total-seagrass cover; `:S15472:P21`); param-69 → event remark; `total seagrass cover=0` remark when BB=0 (**202 events**); no Occurrence |
| **15414** | Drift algae | param-21 → **event-level `percentCover`** (drift-algae cover; `:S15414:P21`); param-69 → event remark + `drift algae present` (**1,004 events**); no Occurrence (attached macroalgae is recorded separately as real taxa with `drift_attached=Attached`) |
| **3681** | No grass in quadrat | always BB=0; **no measurement**; **event remark** `no grass in quadrat` (**270 events**); param-69=0 → event remark; no Occurrence; no eMoF |

### 4.5 Taxonomy (`Ref_Species` + offline WoRMS LSID cache)

- Source `SpeciesID` (12 ids) → `Ref_Species`; **9 real taxa** + 3 non-taxa.
- `scientificName` verbatim from `Ref_Species.ScientificName` (= source
  `CommonIdentifier` here); classification `kingdom/phylum/class/order/family/genus`
  from `Ref_Species`; `taxonSource=WORMS`; `vernacularName`=`CommonName`;
  `taxonID` **blank**; `basisOfRecord=HumanObservation`.
- `scientificNameID` = WoRMS LSID from `worms_lsids.json`. **Genus-rank**
  taxa (`Caulerpa spp.` 5573, `Halophila sp.` 5574; `taxonRank=genus`) match
  on **genus** name in cache → `…:taxname:143816` / `…:taxname:468368`.
- **9 real taxa, all 9 WoRMS-resolved, `taxa.unresolved` empty**;
  `n_species_ids=12`.

| SpeciesID | scientificName | taxonRank | WoRMS LSID | group | occurrences |
|---|---|---|---|---|---|
| 1694 | *Caulerpa prolifera* | species | `urn:lsid:marinespecies.org:taxname:144471` | Macroalgae | 25 |
| 1697 | *Caulerpa sertularioides* | species | `urn:lsid:marinespecies.org:taxname:144474` | Macroalgae | 2 |
| 2795 | *Halodule wrightii* | species | `urn:lsid:marinespecies.org:taxname:208925` | Seagrass | 1,605 |
| 2796 | *Halophila decipiens* | species | `urn:lsid:marinespecies.org:taxname:145713` | Seagrass | 25 |
| 2797 | *Halophila engelmannii* | species | `urn:lsid:marinespecies.org:taxname:374722` | Seagrass | 32 |
| 4938 | *Syringodium filiforme* | species | `urn:lsid:marinespecies.org:taxname:374715` | Seagrass | 27 |
| 4963 | *Thalassia testudinum* | species | `urn:lsid:marinespecies.org:taxname:374720` | Seagrass | 574 |
| 5573 | *Caulerpa spp.* | genus | `urn:lsid:marinespecies.org:taxname:143816` | Macroalgae | 30 |
| 5574 | *Halophila sp.* | genus | `urn:lsid:marinespecies.org:taxname:468368` | Seagrass | 19 |

Classification: seagrasses Plantae/Tracheophyta/Magnoliopsida/Alismatales;
family Cymodoceaceae for *Halodule wrightii* + *Syringodium filiforme*,
family Hydrocharitaceae for *Halophila* + *Thalassia testudinum*; macroalgae
Plantae/Chlorophyta/Ulvophyceae/Bryopsidales/Caulerpaceae. `occurrenceRemarks`: `Drift_Attached` when filled, else blank.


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

- `eventID` = `urn:seacar:event:571:<ProgramLocationID>:<YYYY-MM-DD>:<QuadIdentifier>`; unique.
- `occurrenceID` = `<eventID>:<SpeciesID>`; unique; nests under event.
- `measurementID` = `<eventID>:S<SpeciesID>:P<ParameterID>`; unique; `S<SpeciesID>`
  retained even for event-level facts (non-taxon codes carry different facts).
  Only `P21`. **No conflicting-duplicate suffixes occur** in this export;
  deterministic `:1`/`:2` suffix mechanism (ordered by raw value then `RowID`)
  exists. (Note `S<SpeciesID>` numeric and `P<ParameterID>` numeric.)
- **Referential integrity**: every extension `eventID` ∈ event.csv; every
  non-blank eMoF `occurrenceID` ∈ occurrence.csv; keys unique; checked in-code
  (asserts) and by `contract.validate_tables`.
- **Stable ordering**: events by `eventID`; occurrences by `(eventID, SpeciesID-num, occurrenceID)`;
  eMoF by `(eventID, SpeciesID-num, ParameterID-num, conflict-suffix, measurementID)`.
  No row-order/timestamp/random keys. **Reruns byte-identical** (verified).

## 6. Exclusions & QAQC — every source row accounted for

**Total: 10,640 source rows = 10,640 retained + 0 excluded.** No silent
drops. Retained rows fully partitioned (`profile.json.record_counts.row_buckets`; sum=10,640):

| Bucket | Count |
|---|---|
| param21 real taxon → occurrence-level eMoF | 2,339 |
| param21 Total seagrass (15472) → event-level eMoF | 1,707 |
| param21 Drift algae (15414) → event-level eMoF | 1,004 |
| param21 No grass in quadrat (3681) → event remark | 270 |
| param69 real taxon → `occurrenceStatus` | 2,339 |
| param69 non-taxon → event remark | 2,981 |
| rows in unmapped parameters | 0 |
| **accounted retained** | **10,640** |

**Exclusions** (`profile.json.exclusions`; all counts 0 in this export):
| Reason | Count |
|---|---|
| exact duplicate source rows (`ProgramID+LocationID+SampleDate+QuadIdentifier+SpeciesID+ParameterID+ResultValue`; repeated under different `RowID`; first kept) | **0** |
| missing/unparseable `SampleDate` | **0** |
| `Include != 1` (SEACAR QAQC exclusion) | **0** (all `Include=1`) |
| summary/aggregate rows | **0** (none; `Total seagrass` is a documented non-taxon, not dropped) |

**QAQC**: no QAQC rows excluded; `SEACAR_QAQCFlagCode` preserved in
`eventRemarks`, `measurementRemarks`. Counts:
**`1Q/7Q`=5,320** (all parameter-69 rows), **`7Q`=5,320** (all parameter-21
rows); `1Q`=calculated by SEACAR; `7Q`=no defined thresholds for this
parameter; no `15Q`/other codes. `SEACAR_QAQC_Description` carried through.
No missing `ResultValue`. **No exact duplicates; no conflicting readings.**

Cross-checks vs `raw_data_profile.json`: `row_count=10,640`;
`parameter_counts 21=5,320 / 69=5,320`; `n_program_locations=5`;
`n_species_ids=12`; date range 2002-04-24→2025-08-15; `non_taxon_species`
{3681,15414,15472}; `unresolved_species=[]`.

**Non-taxon routing counts**: no-grass remark events=270; drift-algae
event-level facts=1,004; drift-algae-present remark events=1,004;
total-seagrass event-level facts=1,707; total-seagrass=0 remark events=202;
no-grass param-69=0 events=270; total-seagrass param-69=0 events=202.

## 7. Unresolved items / known limitations

1. **No real-taxon absences**: every real-taxon key has Presence=1;
   `occurrenceStatus=absent` never occurs in output. Absence support
   (param-69=0 → `absent`, kept) is implemented. "No grass in quadrat"
   (non-taxon 3681, param-69=0) is **not** a taxon absence — it is an
   event-level fact; no Occurrence is fabricated.
2. **No-grass + taxon events**: events can carry `no grass in quadrat`
   (no seagrass) **and** a macroalgae taxon (e.g. drift algae / *Caulerpa*);
   "no grass" means no seagrass. `n_real_taxa=0` events=261; 260 of those carry the no-grass remark;
   total no-grass remark events=270 (10 also carry a macroalgae taxon). Both facts kept.
3. **`total seagrass cover=0` + taxon events**: `Total seagrass` BB=0
   (param-69=0) co-occurs with real taxa in some events; event-level fact +
   remark kept; real-taxon occurrences kept.
4. **`verbatimDepth` blank**: `Depth_M` entirely `NULL`. Program narrative
   mentions water depth recorded in cm historically; none in this export.
   `PlotSize_m2`, `Grid_n`, `CoralRegion` entirely `NULL`.
5. **`sampleSizeValue=1`** uniform; `sampleSizeUnit="square metre"`;
   `sampleSize` from `QuadSize_m2`; no `PlotSize_m2`/`Grid_n`.
6. **`taxonID` blank** by contract; only WoRMS `scientificNameID`.
7. **`vernacularName`** sparse in `Ref_Species`; source `CommonIdentifier`
   not repeated. No names invented.
8. **`QuadIdentifier` verbatim**: numeric strings incl. `0`/`0.0`, `8`/`8.0`,
   `0.5`, `-0.5`, negative shore-side offsets, transect-distance metres; no
   normalization; no canonical collisions. `program n=5` narrative not
   reflected in data (variable quadrat count per transect); see §8.
9. **`locality`** managed-area `14 - Estero Bay Aquatic Preserve` → stripped
   → `Estero Bay Aquatic Preserve`; upstream `managed_areas` lists `Estero Bay AP`
   (short name) — raw source value used. `AreaID_Buff`/`ManagedAreaName_Buff`
   not propagated.
10. **`geodeticDatum=WGS84`** per `Col_SAV`; coordinates are per-station
    fixed (each station one lat/lon); nothing geocoded; nothing guessed.
11. **QAQC only `1Q/7Q`+`7Q`**: no exclusion; `Include=1`; no out-of-range
    values; `1Q` = calculated by SEACAR (param-69), `7Q` = no defined
    thresholds. `profile.json.qaqc` records counts + descriptions.
12. **Macroalgae attached/drift**: real-taxon macroalgae
    (*Caulerpa prolifera*, *Caulerpa sertularioides*, *Caulerpa spp.*)
    `drift_attached=Attached` (57 occurrences); non-taxon `Drift algae`
    `drift_attached=Drift` → event-level; `SpeciesGroup1=Macroalgae` vs
    `Seagrass` chooses `macroalgaeCover` vs `percentCover`.
13. **No `program_files/`** subfolder; standardized export is complete for
    this dataset. Water-quality measures in program narrative are not in
    this export. `OIMMP`/`CHIMMP`/`EstuarineMarine` not propagated.

## 8. Known ambiguities resolved (defensible choices)

- **Grain**: used `(ProgramID, ProgramLocationID, SampleDate, QuadIdentifier)`
  verbatim; verified unique + event-level constancy rather than assumed.
- **Quadrat key**: kept `QuadIdentifier` verbatim (no numeric canonicalization);
  verified no canonical collisions.
- **Braun-Blanquet class `1`** maps to midpoint **2.5** (not `1`); class `0`→`0`.
- **Non-taxon `Total seagrass`**: BB=0 → event-level `percentCover=0` fact +
  remark; param-69 → remark; never an Occurrence. (`docs/dwc-target.md`.)
- **`No grass in quadrat`**: remark only; no measurement (always BB=0); no Occurrence.
- **`Drift algae`**: event-level percentCover + remark; no Occurrence; attached
  macroalgae are separate real taxa.
- **`locality`**: strip `NN - ` prefix; managed area vs short `*AP` upstream name.
- **`samplingProtocol`** string fixed; **n=5 transect** narrative not encoded;
  observed quadrat counts vary. Program bi-annual Feb/Aug narrative not encoded;
  observed months vary.
- **`eventDate`**: source always midnight; ISO date; no first-of-month convention
  needed (no month/year-only records).
- **`occurrenceStatus`**: real taxon default `present`; `absent` only on
  param-69=0; non-taxa never occurrences.

## 9. Reproduction

```bash
python transform.py \
  --input-dir data/raw/571 \
  --output-dir transformations/571/output
```

Offline; deterministic; no network. Requires `pandas`, `openpyxl` (+stdlib);
reads `data/raw/571/SAV - 571.txt`, `data/raw/571/SEACAR_Metadata.xlsx`, and
`worms_lsids.json`, searched in order: `<input-dir>/worms_lsids.json`,
then pipeline `data/profile/571/worms_lsids.json`, else bundled
`transformations/571/reference/worms_lsids.json`.
Writes `event.csv`, `occurrence.csv`, `emof.csv`, `dataset.json`, `profile.json`.
Prints concise summary. Re-runs are byte-identical.

**dataset.json (EML)**: title=Estero Bay Seagrass Monitoring;
institution=Florida DEP RCP Estero Bay Aquatic Preserve; citation + contacts
(from `report_meta.json`); abstract; methods (Braun-Blanquet scale + 1m×1m
quadrats + transects + bi-annual); habitat; keywords; Florida DEP data-use
license; managed_areas; `geographic_coverage` + `temporal_coverage` computed
from `event.csv`; `source_url`. No fields invented.

**profile.json**: `record_counts` (+`row_buckets`, counts, retained/excluded),
`exclusions`, `warnings`, `input_files`, `date_range`, `coordinate_range`,
`taxa` (`resolved`/`unresolved`/`non_taxon`), `parameters`
(`mapped`/`unmapped`/`seen`), `qaqc`, `braun_blanquet`, `grain`, `worms_lsids`.

## 10. Review checklist (for the human who will set `reviewed: true`)

- [ ] Column lists/order match `docs/dwc-target.md` / `contract.py` exactly; `validate_outputs` passes.
- [ ] Grain `(ProgramID, ProgramLocationID, SampleDate, QuadIdentifier)` correct; evidence in `profile.json.grain`.
- [ ] Event `eventID` format; `QuadIdentifier` verbatim; `sampleSize=1 square metre`; `habitat`, `US/Florida`, `WGS84`.
- [ ] `locality` = `Estero Bay Aquatic Preserve` (prefix stripped); station in `eventRemarks`; `verbatimDepth` blank justified.
- [ ] `eventDate` ISO; `year`/`month`; date range 2002-04-24→2025-08-15; coordinate range; WGS84; nothing invented.
- [ ] Occurrence: 9 taxa; `scientificName` verbatim; `taxonRank` species/genus; classification from `Ref_Species`; `HumanObservation`; `present`.
- [ ] **WoRMS LSIDs** from offline cache; genus-rank match (`Caulerpa spp.`→Caulerpa, `Halophila sp.`→Halophila); `taxa.unresolved` empty; `taxonID` blank.
- [ ] **Parameter mapping**: 21→percentCover midpoints; raw class kept; 69→occurrenceStatus, **never eMoF**; unmapped empty.
- [ ] **Braun-Blanquet** table exactly `0.1→0.1,0.5→0.5,1→2.5,2→15,3→38,4→63,5→88`, class0→0; `percentCover`/`percent`.
- [ ] **Non-taxon routing**: 15472/15414 event-level facts; 3681 remark; never Occurrences; no param-69 eMoF for non-taxa; `total seagrass cover=0`.
- [ ] **Presence/Absence**: never eMoF; `present`/`absent`; absence support; no real-taxon absent in source; `Drift_Attached`.
- [ ] **No duplicates / no conflicts**: 0 exact dupes; 0 conflicting keys; verified.
- [ ] **Keys** stable/unique; referential integrity; no row-order/timestamp keys; byte-identical rerun.
- [ ] **Row accounting**: 10,640 = 10,640 + 0; buckets sum; `profile.json` required keys `record_counts`,`exclusions`,`warnings`; taxa/parameters resolved+unmapped.
- [ ] QAQC `1Q/7Q`+`7Q` noted; `Include=1`; nothing silently dropped; descriptions carried.
- [ ] **dataset.json** EML: title/institution/citation/abstract/contacts/methods/license/habitat/keywords; coverage; no invented fields.
- [ ] `profile.json` ranges match raw (`raw_data_profile.json`); counts match; cross-check `n=5`/bi-annual narrative vs observed (see §8).
- [ ] Confirm any §7/§8 "Unresolved items" are acceptable; then flip `reviewed: true`, set `reviewed_by`/`reviewed_at`.
