---
dataset_id: "10007"
generated_by: "AI transform stage, 2026-12-02"
reviewed: false
reviewed_by: null
reviewed_at: null
---

# Transformation: SEACAR dataset 10007 → Darwin Core (Event + Occurrence + eMoF)

Deterministic, offline mapping. `transform.py` (this directory) reads only the
fetched inputs and writes `output/{event,occurrence,emof}.csv`,
`output/dataset.json`, `output/profile.json`. Contract:
`docs/dwc-target.md` (+ `src/seacar_seagrass_to_dwc/contract.py`). **Not
human-reviewed** (`reviewed: false`); see §9 review checklist.

## 1. Dataset overview

- **Dataset**: `10007`, **"Florida Keys Aquatic Preserves Seagrass
  Monitoring"**, habitat **Submerged Aquatic Vegetation**, indicator
  `Percent Cover`. SEACAR program 10007.
- **Producer**: Florida Department of Environmental Protection (DEP), Office
  of Resilience and Coastal Protection (RCP), **Florida Keys Aquatic
  Preserves**. Contacts (from `data/profile/10007/report_meta.json`):
  Nicholas Parr (Environmental Manager, Nicholas.Parr@FloridaDEP.gov), Robin
  Sarabia (FL Keys Aquatic Preserves Manager/Program Consultant,
  Robin.Sarabia@FloridaDEP.gov). Source: SEACAR Data Discovery Interface,
  `https://data.florida-seacar.org/programs/details/10007`.
- **Managed areas** (raw `ManagedAreaName`, always both on every row):
  `15 - Florida Keys National Marine Sanctuary` / `26 - Lignumvitae Key
  Aquatic Preserve`. Fetch profile `report_meta.managed_areas` short names:
  **Florida Keys NMS**, **Lignumvitae Key AP**. (Program narrative says 14
  sites in Lignumvitae Key AP + 4 in Coupon Bight AP.)
- **What is sampled** (from `report_meta.methods` + `Ref_MethodMetadata`
  program 10007 + `Col_SAV`): **10 0.5 m × 0.5 m quadrats (0.25 m²) placed
  along a fixed 50 m transect** per station, monitored **semiannually**,
  **Braun-Blanquet** methodology; meter marks randomized per season; numeric
  **percent cover** (ParameterID 24) + **Presence/Absence** (ParameterID 69)
  recorded per taxon per quadrat; seagrass **shoot counts** are taken in
  protocol but **no shoot-count parameter (52) occurs in this export**.
  `SurveyMethod=Fixed`, `HabitatClassification=Natural`,
  `ReportingLevel=Quadrat`, `QuadSize_m2=0.25`. Source records **per-quadrat
  rows** but ships **no quadrat key** (see §3). **Semiannual** sampling
  spring + summer; **16 stations** (8 paired sites `LK01`–`LK08`, site
  `01`/`02`); `SiteIdentifier` `01`/`02` constant per station.
- **Size** (ground truth `data/profile/10007/raw_data_profile.json`, verified
  on raw): **10,745 source rows** → all retained; **60 events**; **1,500
  occurrences** (**339 present / 1,161 absent**); **8,433 eMoF** (**4,876
  occurrence-level / 3,557 event-level**, all `percentCover`); **39
  SpeciesIDs** = **25 real taxa** + **14 non-taxon placeholder codes**; **3
  parameters** (21 Braun Blanquet Score 3,592; 24 Percent Cover 4,841; 69
  Presence/Absence 2,312); **2024-03-16 → 2025-08-27**; 16 stations; lat
  **24.881467…24.918924**, lon **−80.692742…−80.652732** (WGS84); **all 60
  events have coordinates**; **all 25 taxa WoRMS-resolved**;
  `unresolved_species=[]`, `unresolved` empty; no excluded rows.

## 2. Input inventory

Offline; only `pandas` + `openpyxl` + stdlib. **Chunked read**
(`chunksize=200_000`, concatenated; order-stable; multi-GB safe); UTF-8
**BOM**; `NULL`=missing. Nothing else is read; no network.

| File | Role | Notes |
|---|---|---|
| `data/raw/10007/SAV - 10007.txt` | pipe-delimited (`\|`) SEACAR SAV export | 6,959,960 B; **10,745 data rows**; 50 cols; `SampleDate` always midnight `… 00:00:00.000`, standardized EST ~ UTC-5 (`Col_SAV`); `Include=1` all rows; `RowID` unique; `ExportVersion=2026-09-03 13:17:52.330`; `QuadIdentifier` **NULL all rows**; `Depth_M`/`PlotSize_m2`/`Grid_n`/`Drift_Attached` **NULL all rows**; `QuadSize_m2=0.25`; `ReportingLevel=Quadrat`; `SurveyMethod=Fixed`; `HabitatClassification=Natural`; `EstuarineMarine=1`; `AreaID=AreaID_Buff=15/26`; `ProgramID=10007`; no extra fields; column dictionary = `Col_SAV`. **No `program_files/` or other subfolders.** |
| `data/raw/10007/SEACAR_Metadata.xlsx` | metadata workbook | `Col_SAV` column dictionary; `Ref_Parameters` (SAV P21/22/24/52/69/70; this export uses 21/24/69); `Ref_Species` (`skiprows=7`; `ScientificName`,`GenusName`,`SpeciesName`,`CommonName`,`Family`,`Order`,`Class`,`Phylum`,`Kingdom`,`Source`,`Group1`; source's own WoRMS/Florida-Plant-Atlas reconciliation); `Ref_QAQCFlag`; `Ref_Include`; `Ref_MethodMetadata` (program 10007); `Mthd_DataAndQAProcesses`; `Mthd_SpeciesGroups`; `Mthd_SpeciesCrosswalk`. |
| `data/profile/10007/worms_lsids.json` | **offline WoRMS LSID cache** | scientificName→LSID or null; **loaded**, never network. Resolution order: `<input-dir>/worms_lsids.json` → `data/profile/10007/worms_lsids.json` → bundled `transformations/10007/reference/worms_lsids.json`. **34 entries**; all 25 taxa here resolve; `Vallisneria americana:null` in cache (not in this dataset); fallback copy committed. |
| `data/profile/10007/raw_data_profile.json` | fetch-stage profile | counts/date range/species/parameters/QAQC; grounding (verified, not re-derived). |
| `data/profile/10007/report_meta.json` | fetch-stage metadata | title/org/citation/methods/contacts/source_url; `dataset.json`. |

**Source columns** (key ones; `Col_SAV`): `RowID`, `ProgramID`,
`ProgramName`, `Habitat`, `IndicatorID=1`, `IndicatorName=Percent Cover`,
`ParameterID`, `ParameterName`, `ParameterUnits`, `ResultValue`,
`SampleDate`, `Year`, `Month`, `SEACAR_QAQCFlagCode`,
`SEACAR_QAQC_Description`, `Include`, `LocationID`, `ProgramLocationID`,
`OriginalLatitude`, `OriginalLongitude`, `AreaID`, `ManagedAreaName`,
`AreaID_Buff`, `ManagedAreaName_Buff`, `EstuarineMarine`, `OIMMP`, `CHIMMP`,
`CoralRegion`, `SpeciesID`, `CommonIdentifier`, `SpeciesName`, `GenusName`,
`Group1ID`, `SpeciesGroup1`, `Group2ID`, `SpeciesGroup2`, `Drift_Attached`,
`SurveyMethod`, `HabitatClassification`, `ReportingLevel`, `QuadSize_m2`,
`Grid_n`, `AA_Reported`, `DA_Reported`, `ZeroCoverReported`, `PlotSize_m2`,
`Depth_M`, `QuadIdentifier`, `SiteIdentifier`, `ExportVersion`.

## 3. Sampling grain (with evidence)

**One Event = one station-visit site read on one date**:
`(ProgramID, ProgramLocationID, SampleDate, SiteIdentifier)`. This is the
finest grain the source actually supports. **The documented SEACAR quadrat
key `QuadIdentifier` is present but NULL on all 10,745 rows** (verified
`n_quadidentifier_nonnull_rows=0`); `SiteIdentifier` (`Col_SAV`: "Unique ID
corresponding with the sampling area (i.e., transect-level) location";
values `01`/`02`, constant per station; redundant with `ProgramLocationID`
here) is the finest *populated* sample discriminator. We do **not** invent a
quadrat key (see §7).

**Per-quadrat rows retained, not re-keyed.** Within an event there are many
source rows per `(SpeciesID, ParameterID)` — individual 0.25 m² quadrat
readings along the 10-quadrat transect (`ReportingLevel=Quadrat`); source
gives no per-quadrat key. We **keep every source row** (no aggregation; no
data invented) and emit one eMoF row per source row; `measurementID` gets a
deterministic `:n` suffix when >1 source row shares
event+species+parameter. `Presence/Absence` (69) is exactly 1 row per
event-taxon. **No synthetic events; no site-level aggregation; no summary
rows.**

Evidence (computed on retained rows; `profile.json.grain`):
- key **unique**: `n_unique_grain_keys=60 = n_events=60`;
- **event-level fields constant within grain**:
  `n_events_with_nonconstant_event_level_field=0` (`LocationID`, lat/lon,
  `AreaID`, `ManagedAreaName`, `AreaID_Buff`, `ManagedAreaName_Buff`,
  `SurveyMethod`, `HabitatClassification`, `ReportingLevel`, `QuadSize_m2`,
  `SiteIdentifier`, `Habitat`, `ProgramName`);
- `SampleDate` always date-only midnight; **no missing dates**; **no missing
  coordinates** (60/60); `SampleDate` order within source not relied upon;
- `QuadSize_m2=0.25` everywhere → `sampleSizeValue=0.25`,
  `sampleSizeUnit="square metre"`; `PlotSize_m2`/`Grid_n` NULL; `Depth_M`
  NULL → `verbatimDepth` blank; `ReportingLevel=Quadrat`;
- **not quadrat grain** because no quadrat key; multi-row event+species+param
  groups: **1,362** total (P24 685 + P21 677 event-species keys), P69 0;
- `SiteIdentifier == station suffix`; no `QuadIdentifier`; `SiteIdentifier`
  constant within event.

Event-level fields → `event.csv`; taxon-level rows → `occurrence.csv`;
Parameter 21/24 → `emof.csv`; Parameter 69 → `occurrenceStatus`; non-taxon
codes → event-level facts/remarks (§4.4).

## 4. Mapping summary

### 4.1 Source → output tables

- **Event** ← event-level source fields (constant within grain); one row per
  grain (60). Per-quadrat structure recorded in `eventRemarks`
  (`max_source_rows_per_species_parameter`, `quadrat=not provided…`,
  `n_real_taxa`, `non_taxon_codes`, QAQC union, `station/site/location_id`,
  `managed_area[_id]`, `survey_method`, `habitat_classification`,
  `reporting_level`, `quad_size_m2`, `sample`).
- **Occurrence** ← real-taxon rows; **one per `(event, SpeciesID)`**; taxon
  universe = any source row for that key. **`occurrenceStatus`** from
  Parameter 69 (`1→present`, `0→absent`, blank if no P69; here always
  present). **Non-taxon codes excluded** (§4.4). **Absence records kept**.
- **eMoF** ← Parameter 21 + Parameter 24 measurements; see §4.3.
  **Presence/Absence (69) is never an eMoF row.** Non-taxon measurements are
  **event-level** (blank `occurrenceID`). **Nothing invented; unmapped →
  empty string; nothing silently dropped.**

### 4.2 Event columns (`event.csv`, exact order)

| DwC field | Source / rule |
|---|---|
| `eventID` | `urn:seacar:event:10007:<ProgramLocationID>:<YYYY-MM-DD>:<SiteIdentifier>` (stable, source-derived; `QuadIdentifier` empty; `SiteIdentifier` used as `<sample>`; see §3/§7) |
| `eventDate` | `SampleDate` date part, ISO `YYYY-MM-DD` (midnight; no convention needed) |
| `year`,`month` | integers from `eventDate` (match source `Year`/`Month`) |
| `samplingProtocol` | `Braun-Blanquet percent-cover quadrat; 10 fixed 0.5 m x 0.5 m quadrats placed along a fixed 50 m transect per station; Braun-Blanquet cover-abundance + numeric percent cover by species plus total seagrass; Presence/Absence recorded per taxon` |
| `sampleSizeValue` | `QuadSize_m2` = `0.25` |
| `sampleSizeUnit` | `square metre` |
| `habitat` | source `Habitat` = `Submerged Aquatic Vegetation` |
| `decimalLatitude`,`decimalLongitude` | `OriginalLatitude`/`OriginalLongitude`, decimal degrees, WGS84; never blank here |
| `geodeticDatum` | `WGS84` (`Col_SAV` states WGS84) |
| `countryCode` | `US` |
| `stateProvince` | `Florida` |
| `locality` | `ManagedAreaName`, `"NN - "` area-id prefixes stripped, `/`-joined → `Florida Keys National Marine Sanctuary/Lignumvitae Key Aquatic Preserve`; raw value + `AreaID` in `eventRemarks`. Station in `eventRemarks`. (Not fabricated.) |
| `verbatimDepth` | **blank**: `Depth_M` entirely NULL |
| `eventRemarks` | see §4.1; station/site/quadrat note; `n_real_taxa`; non-taxon codes; QAQC |

### 4.3 Parameter table (`Ref_Parameters` + profile; **every** ParameterID mapped; `unmapped` empty)

Only **3** parameters occur. All produce **`percentCover` / `percent`**.

| ParameterID | Source name / units | Rows | → output | measurementType | measurementUnit | measurementMethod |
|---|---|---|---|---|---|---|
| **24** | Percent Cover / % | **4,841** | eMoF, **occurrence-level** for real taxa; **event-level** for non-taxa | `percentCover` | `percent` | `numeric percent-cover estimate per 0.25 square metre quadrat` |
| **21** | Braun Blanquet Score / Score | **3,592** | eMoF, **occurrence-level** for real taxa; **event-level** for non-taxa; BB→midpoint | `percentCover` | `percent` | `Braun-Blanquet cover-abundance scale; midpoint percentCover conversion (raw class kept in measurementRemarks)` |
| **69** | Presence/Absence / Y/N | **2,312** | **NOT eMoF.** Real taxon → `occurrenceStatus` `1→present`/`0→absent`; non-taxon → event remark | — | — | — |

**Parameter 24 — numeric percent cover.** `measurementValue`=numeric verbatim
(`_num`; e.g. `0`,`0.1`,`3`,`18.5`,`28.1`,`96`); reported value;
nothing converted; nothing invented. Range 0…96.

**Parameter 21 — Braun-Blanquet → percentCover** (`docs/dwc-target.md`
midpoint table; class in `measurementRemarks` (`Braun-Blanquet class …`);
QAQC flag; method string). Source `ParameterUnits=Score`.

| raw class | percentCover | raw class | percentCover |
|---|---|---|---|
| `0` (no cover; class not in doc table but logical) | `0` | `3` | `38` |
| `0.1` | `0.1` | `4` | `63` |
| `0.5` | `0.5` | `5` | `88` |
| `1` | `2.5` | **`9` (1 row; SEACAR `7Q/15Q`; non-taxon 6033 Ascidiacea)** | **blank + remark** |
| `2` | `15` | | |

- **Observed raw classes** (`profile.json.braun_blanquet.raw_class_counts_param21`):
  `0`=2149, `0.1`=369, `0.5`=329, `1`=235, `2`=320, `3`=121, `4`=49, `5`=19,
  `9`=1. (`0`→`0%`; not in doc table but unambiguous; documented.) The single
  `9` is numeric-but-outside-scale → `measurementValue` blank + remark; source
  row **retained**; not invented. (Not an "exclusion".)
- **Per-quadrat multi-row**: P24 events-species keys with >1 row=**685**; P21
  =**677**; total multi-row event+species+param groups=**1,362**; all rows
  kept; ordered by numeric value then `RowID`; `:n` suffix; **not**
  "conflicting duplicates" (no exact duplicates in source; values differ
  because they are separate quadrats). `measurementRemarks` says `quadrat reading i of n`.
- **`measurementRemarks`**: non-taxon `CommonIdentifier`, Braun-Blanquet
  class (P21), SEACAR QAQC flag and description, `quadrat reading i of n`.

**Parameter 69 — Presence/Absence.** Never eMoF. `1→present`, `0→absent`;
every event-taxon has exactly 1 P69 row → occurrenceStatus always known.
Real taxa → `occurrenceStatus`; non-taxa → event remark; no Occurrence
invented. Source P69 not added as eMoF. (SEACAR itself "adds a Presence
parameter" internally; here it's already present as 69.)

### 4.4 Non-taxon placeholder codes (never Occurrences; `Ref_Species` no `ScientificName`; repo `taxonomy.is_taxon=False`; contract; `raw_data_profile.non_taxon_species`)

14 codes in this dataset. **All** their 21/24 measurements → **event-level
eMoF** (blank `occurrenceID`; `measurementID` retains `:S<SpeciesID>`;
"different non-taxon codes carry different facts"); Braun-Blanquet conversion
applies to their P21; **P69 → event remark; no Occurrence; no `scientificName`
fabricated.** Also noted in `eventRemarks`. **Routing** (`taxa.non_taxon`):

| SpeciesID | CommonIdentifier | `SpeciesGroup1` | Notes |
|---|---|---|---|
| **15472** | **Total seagrass** | Seagrass | **aggregate total-seagrass** (sum across taxa per quadrat); P24 multi-row per event (8–10 quads) + P21 + P69; **event-level facts**, not an Occurrence |
| **15413** | **Drift red algae** | Macroalgae | **drift** (unidentified drift red algae); event-level facts; no `Drift_Attached` value in source |
| **15420** | **Other green algae** | Macroalgae | unidentified green algae; event-level facts |
| **15454** | **Other red algae** | Macroalgae | unidentified red algae; event-level facts |
| **15396** | **Brown algae** | Macroalgae | unidentified brown algae; event-level facts |
| **15644** | **Total calcareous green algae** | Macroalgae | **aggregate** calcareous green algae; event-level facts |
| **15052** | **Avrainvillea** | Macroalgae | `Ref_Species.ScientificName` NULL though genus-level info present; **non-taxon per repo `is_taxon` rule**; event-level facts; **not** `Avrainvillea` LSID (cache has no entry; no WoRMS query offline). See §7. |
| **5437** | **Porifera** | Porifera | phylum-level; `ScientificName` NULL; event-level facts |
| **5451** | **Octocorallia** | Octocorals | class-level; `ScientificName` NULL; event-level facts |
| **6033** | **Ascidiacea** | (null) | class-level; `ScientificName` NULL; event-level facts; **carries the single out-of-scale BB=9 + `7Q/15Q`** |
| **14689** | **Unknown barrel sponge** | Porifera | unknown taxon; event-level facts |
| **14692** | **Unknown finger/branching sponge** | Porifera | unknown taxon; event-level facts |
| **15623** | **Unknown encrusting sponge** | Porifera | unknown taxon; event-level facts |
| **15652** | **Unknown tube sponge** | Porifera | unknown taxon; event-level facts |

(Contract's examples "No grass in quadrat" (`3681`) and "Drift algae"
(`15414`, raw `15413` here) are not SpeciesIDs in this export; "Drift red
algae" `15413` routed as above.) No real-taxon non-seagrass is dropped:
macroalgae + cnidarians + sponges that ARE real taxa remain Occurrences.

### 4.5 Taxonomy (`Ref_Species` + offline WoRMS cache; `taxonomy.py`; contract)

- `SpeciesID` → `Ref_Species` (`skiprows=7`; `is_taxon = ScientificName`
  non-empty; source's own WoRMS/FL Plant Atlas accepted-name reconciliation).
- **scientificName** = `Ref_Species.ScientificName` **verbatim** (not raw
  `CommonIdentifier`); `CommonIdentifier` is not repeated.
- `taxonRank` = `species`, or **`genus`** when scientificName ends ` sp.` /
  ` spp.` (**13 genus-rank**: `Acanthophora sp.`, `Acetabularia spp.`,
  `Batophora spp.`, `Caulerpa spp.`, `Chondria spp.`, `Dictyota spp.`,
  `Halimeda spp.`, `Jania spp.`, `Laurencia spp.`, `Penicillus spp.`,
  `Rhipocephalus spp.`, `Sargassum spp.`, `Udotea spp.`; see
  `profile.json`). `Hexacorallia` (class-level) is recorded `species` by
  repo rule but flagged here (§7).
- classification `kingdom/phylum/class/order/family/genus` from `Ref_Species`
  (blank where source blank; e.g. `Hexacorallia` no family/genus; genus-rank
  no species epithet). **kingdoms**: Plantae / Animalia / Chromista
  (`Dictyota spp.`,`Sargassum spp.` = Chromista). **`vernacularName`** =
  `Ref_Species.CommonName` where supplied. **`taxonID` blank** (contract).
- **`scientificNameID`** = WoRMS LSID `urn:lsid:marinespecies.org:taxname:N`
  from `worms_lsids.json`. **Genus-rank** taxa match cache on **genus**
  name (`worms_query_name`; e.g. `Caulerpa spp.`→`Caulerpa`→`…:143816`).
  **All 25 taxa resolved; `taxa.unresolved` empty.** Blank-when-unresolved +
  `taxa.unresolved` implemented.
- **`basisOfRecord=HumanObservation`.** Non-seagrass incidental taxa retained
  as recorded (cnidarians, sponges, `Ruppia`, `Hydrilla`-style…; here
  `Ruppia maritima`, `Porites*`, `Siderastrea*`, `Oceanapia`, `Hexacorallia`;
  **not restricted to marine**; `EstuarineMarine` not propagated).
- `occurrenceRemarks`: `Drift_Attached` when filled (empty here), and
  `recorded as <CommonIdentifier>` for a higher-rank taxon; else blank.

**25 real taxa** (`profile.json.taxa.resolved`; scientificName / rank /
kingdom / LSID): *Halodule wrightii* 208925; *Halophila engelmannii* 374722;
*Syringodium filiforme* 374715; *Thalassia testudinum* 374720; *Ruppia
maritima* 234031; *Acanthophora sp.* 143900; *Acetabularia spp.* 144059;
*Avrainvillea*…(non-taxon); *Batophora spp.* 144056; *Caulerpa spp.* 143816;
*Chondria spp.* 143906; *Dictyota spp.* 144086 (Chromista); *Halimeda
spp.* 143820; *Jania spp.* 144012; *Laurencia spp.* 143914; *Penicillus
spp.* 143821; *Rhipocephalus spp.* 370153; *Sargassum spp.* 144132
(Chromista); *Udotea spp.* 204078; *Porites divaricata* 411268; *Porites
furcata* 288902; *Porites porites* 207238; *Siderastrea radians* 207517;
*Siderastrea siderea* 207516; *Oceanapia peltata* 166984; *Hexacorallia*
1340. (Full list + classification in `profile.json`.)


### Shared transform module (Claude Opus 5.5, 2026-12-11)

`transform.py` is now a short script on `seacar_seagrass_to_dwc.sav`, which
holds the steps every SEACAR SAV dataset shares (reading the export, taxonomy
and LSIDs, events, occurrences, measurements, outputs). This script keeps only
the dataset's metadata, sampling protocol, sample columns (`QuadIdentifier`, then `SiteIdentifier`) and parameter
converters. The rewrite reproduces the previous `event.csv`, `occurrence.csv`,
`emof.csv` and `dataset.json` exactly. `profile.json` is now the shared, shorter
form (record counts, exclusions, warnings, input files, parameters); taxa
without an LSID are named in its warnings.

### Shorter remarks (Claude Opus 5.5, 2026-12-10)

Raw source values (`source_species_id`, `common_identifier`, `taxon_source`, ...) are no longer copied into `occurrenceRemarks`; it now holds only `Drift_Attached` when filled, and `recorded as <CommonIdentifier>` for a higher-rank taxon whose source label differs from its name. `eventRemarks` keeps only station, site, quadrat and the QAQC flags; `measurementRemarks` keeps the non-taxon label, the Braun-Blanquet class, the SEACAR QAQC flag and description, and a duplicate/reading number. The EML abstract links to the SEACAR program page for the original data.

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
- Codes with no `ScientificName` that are higher-rank taxa are now
  Occurrences at that rank (`higher_rank_taxon()`, same rule as
  `seacar_seagrass_to_dwc.taxonomy`): Porifera (5437) and the four "Unknown
  ... sponge" codes become *Porifera*, Octocorallia (5451) becomes *Anthozoa*,
  Ascidiacea (6033) becomes *Ascidiacea*, and 15052 becomes *Avrainvillea*,
  each with a WoRMS LSID. Occurrences rose from 1,500 to 1,952; measurement
  rows are unchanged (8,433). The §4.4 table above predates this change.
  Only the 7 seagrass/macroalgae aggregates stay event-level.

## 5. Keys (stable, source-derived; `docs/dwc-target.md`)

- `eventID` = `urn:seacar:event:10007:<ProgramLocationID>:<YYYY-MM-DD>:<SiteIdentifier>`; unique; **no `QuadIdentifier`** (empty); `SiteIdentifier` as `<sample>`. Nothing from row order/timestamps/random.
- `occurrenceID` = `<eventID>:<SpeciesID>`; unique; nests under event; real taxa only.
- `measurementID` = `<eventID>:S<SpeciesID>:P<ParameterID>`; unique; `S<SpeciesID>` retained even for **event-level** facts (non-taxon codes); `P24`/`P21` only; **no `P69` eMoF**; **`:n` appended when >1 source row shares event+species+parameter** (ordered numeric value then `RowID`, deterministic; `n=1…k`); `measurementRemarks` `quadrat reading i of n`.
- **Referential integrity** (checked in-code, asserts): every `eventID` in extensions ∈ `event.csv`; every non-blank `occurrenceID` ∈ `occurrence.csv`; keys unique; event occurrence eventIDs valid. **Row accounting** asserted (§6).
- **Ordering** (deterministic; reruns byte-identical; verified): events by `eventID`; occurrences by `(eventID, SpeciesID-num, occurrenceID)`; eMoF by `(eventID, SpeciesID-num, ParameterID-num, ordinal, measurementID)`; source read chunked + `drop_duplicates(keep=first)` stable; no timestamps.

## 6. Exclusions & QAQC — every source row accounted for

**Total: 10,745 source rows = 10,745 retained + 0 excluded. Nothing dropped.**
(Fetch profile `row_count=10745`; `n_species_ids=39`; `n_program_locations=16`;
`parameter_counts {21:3592,24:4841,69:2312}`; `qaqc_flag_counts
{1Q/7Q:2312,6Q:4841,7Q:3591,7Q/15Q:1}`; `non_taxon_species`=14;
`unresolved_species=[]`; `sample_date_range 2024-03-16→2025-08-27`.)

Retained rows fully partitioned (`profile.json.record_counts.row_buckets`; sum=10,745):

| Bucket | Count |
|---|---|
| param24 real taxon → occurrence-level eMoF | 2,734 |
| param24 non-taxon → event-level eMoF | 2,107 |
| param21 real taxon → occurrence-level eMoF | 2,142 |
| param21 non-taxon → event-level eMoF | 1,450 |
| param69 real taxon → `occurrenceStatus` | 1,500 |
| param69 non-taxon → event remark | 812 |
| **accounted retained** | **10,745** |

eMoF total **8,433** = P24 4,841 + P21 3,592; occurrence-level 4,876 +
event-level 3,557. **`n_rows_in_unmapped_parameters=0`.** (Presence/Absence
not eMoF by contract ≠ exclusion; its source rows are accounted above.)
`occurrences_present=339`, `occurrences_absent=1161`.

**Exclusions** (`profile.json.exclusions`; every category recorded; counts 0):

| Reason | Count | Detail |
|---|---|---|
| `exact_duplicate_source_rows` | **0** | verified no exact duplicate (all fields minus `RowID`; `RowID` unique); no `De-Duplication` removals needed |
| `missing_or_unparseable_date` | **0** | all `SampleDate` parse; none missing |
| `include_flag_excluded` | **0** | `Include=1` all rows; no SEACAR QAQC exclusion (`Ref_Include`) |
| `summary_rows` | **0** | no summary/aggregate source rows; `Total seagrass` etc are documented non-taxa, not dropped |
| `rows_in_unmapped_parameters` | **0** | only 21/24/69 occur |

**Explicit decisions**: no duplicate filtering needed; no `Include` filtering
needed; **no QAQC rows removed**; missing dates/coords none; summary rows
none; unmapped params none. Not an exclusion but flagged: **1 param-21
out-of-scale `9` (`7Q/15Q`)** → `measurementValue` blank + remark; source
row retained; **not invented**. **No `verbatimDepth`** (`Depth_M` NULL).
**No `taxonID`.**

**QAQC** (`SEACAR_QAQCFlagCode` preserved in `eventRemarks` /
`measurementRemarks`; `Ref_QAQCFlag`; counts
`profile.json.qaqc`; retained):
`6Q` **4,841** (within threshold tolerance; P24) + `7Q` **3,591** (no defined
thresholds; P21) + `1Q/7Q` **2,312** (1Q calculated by SEACAR / 7Q no defined
thresholds; P69) + `7Q/15Q` **1** (7Q + 15Q unexpected value outside expected
parameter values; param-21 `9`; `Include=1` still; retained, blank value).
No rows excluded by QAQC. `Include=1` everywhere.

## 7. Unresolved items / known limitations

1. **`QuadIdentifier` NULL on every row** → cannot key individual quadrats;
   event grain uses `(ProgramID,ProgramLocationID,SampleDate,SiteIdentifier)`.
   Per-quadrat readings are kept as separate eMoF but **cannot be assigned a
   quadrat id**; `measurementID` `:n` is a deterministic ordering suffix, not
   a recovered quadrat key. `SiteIdentifier` `01`/`02` is transect-level, not
   quadrat-level. If a human has the program's quadrat keying, re-key.
   (Repo's default SEACAR grain `(…,QuadIdentifier)` is **not satisfiable**
   here; documented adaptation, not silent.)
2. **Per-quadrat multi-row not a "conflict."** 1,362 event+species+param
   groups have >1 source row (no exact duplicates; values differ because
   separate quadrats). All retained. Not aggregated (no invented mean).
3. **Single out-of-scale Braun-Blanquet `9`** (1 row; `RowID 15118946`;
   `LK0502` `2025-03-14` site `02`; **Ascidiacea** non-taxon 6033; param-21;
   SEACAR `7Q/15Q`; `Include=1`): no documented midpoint; `measurementValue`
   blank + remark; source retained; not invented; not excluded. (Doc scale
   0.1/0.5/1/2/3/4/5 + class0.)
4. **`Avrainvillea` (15052)** flagged **non-taxon** by repo rule
   (`Ref_Species.ScientificName` NULL) though it is a real genus and
   `Ref_Species` supplies family/order/class/phylum/kingdom; **no WoRMS LSID
   in cache**; routed event-level, **no Occurrence**. If a human considers it
   a taxon, add `ScientificName` + cache LSID and re-run. (Profile lists it
   in `non_taxon_species`.)
5. **`Hexacorallia` (15698)** class-level taxon recorded `taxonRank=species`
   per repo rule (`scientificName='Hexacorallia'`, no species epithet;
   LSID `…:taxname:1340`; no family/genus); not a non-taxon per repo; noted.
6. **`Porifera` (5437), `Octocorallia` (5451), `Ascidiacea` (6033)**
   phylum/class-level codes are **non-taxa** per repo (no `ScientificName`),
   despite being real clades; routed event-level, not Occurrences. (Profile
   `non_taxon_species`.) Higher classification of non-taxa not propagated to
   DwC (no Occurrence); raw `SpeciesGroup1` kept in remarks.
7. **`Drift_Attached` entirely NULL**; drift/attached not recorded in this
   export; non-taxon `Drift red algae` (`15413`) retained as event-level
   facts; not fabricated. `AA_Reported/DA_Reported/ZeroCoverReported`
   partially populated on P21 non-taxa; not mapped to DwC fields.
8. **`verbatimDepth` blank**: `Depth_M` NULL; no `PlotSize_m2`; no `Grid_n`;
   `QuadSize_m2=0.25`. Program narrative mentions historical depth cm but
   none in this export; not invented.
9. **`locality`** = managed area stripped of `NN - ` prefixes vs raw
   `ManagedAreaName`; `AreaID=15/26`; upstream short names `Florida Keys
   NMS`/`Lignumvitae Key AP`; station kept in `eventRemarks`. `locality`
   always populated here. `CoralRegion`/`OIMMP`/`CHIMMP` not propagated.
10. **`occurrenceStatus` always known** (1 P69/event-taxon); `absent` kept;
    absent taxa still have P24=0/P21=0 measurements (retained); contract
    absence logic implemented; `taxonID` blank.
11. **Non-taxon `occurrenceStatus`/P69** not represented as occurrences;
    counted; event remarks; `profile.json`. No invented occurrence.
12. **`EstuarineMarine=1`** all rows; not a DwC field; noted. `AreaID_Buff`
    `ManagedAreaName_Buff` identical; not used for `locality`. `ExportVersion`
    `2026-09-03 13:17:52.330`; not propagated. `RowID` not
    propagated. `SampleDate` timezone
    `EST ~ UTC-5` per `Col_SAV`; date part used; no time component in output.
13. **No shoot-count (52)** in export despite protocol; not invented.
    `seagrass shoot counts` retained in `samplingProtocol`/`methods` text
    only. (No extra `program_files/`.)
14. **eventID `<sample>` = `SiteIdentifier`** since `QuadIdentifier` empty;
    `QuadIdentifier` fallback used if populated in other re-exports (code
    `_clean(QuadIdentifier) or _clean(SiteIdentifier)`); stable. `SiteIdentifier`
    here constant per station; `eventRemarks` records both.
15. **Remarks** are short: station/site/QAQC flags in `eventRemarks`;
    class + QAQC flag in `measurementRemarks`.
16. Sample `Year`/`Month` recomputed from `eventDate`; matches source.
    No first-of-month convention needed (all `SampleDate` day-precision
    midnight).
17. **Citation/license** from `report_meta` + SEACAR standard FL license
    text; contacts from `report_meta`. No invented contact. No `reviewed`
    flip (`reviewed:false`).

## 8. Reproduction

```bash
python transform.py \
  --input-dir data/raw/10007 \
  --output-dir transformations/10007/output
```

(Run from repo root; `transform.py` in `transformations/10007/`.) **Offline;
deterministic; no network.** Requires `pandas`, `openpyxl` + stdlib.
Reads `data/raw/10007/SAV - 10007.txt` (chunked 200k), `data/raw/10007/
SEACAR_Metadata.xlsx` (`Ref_Species`), and `worms_lsids.json` (order:
`<input-dir>/worms_lsids.json` → `data/profile/10007/worms_lsids.json` →
`transformations/10007/reference/worms_lsids.json` bundled). Writes
`event.csv`, `occurrence.csv`, `emof.csv`, `dataset.json`, `profile.json`.
Referential-integrity + row-accounting asserts; prints concise summary
(counts, date/coordinate range, unresolved, mapped params). Byte-identical
reruns (no order/timestamp/random keys). Contract check:
`seacar_seagrass_to_dwc.ai.validate_outputs("10007", Path("transformations/10007"))`.

## 9. Review checklist (for the human who will set `reviewed: true`)

- [ ] Column lists/order match `docs/dwc-target.md` / `contract.py` exactly; `validate_outputs` passes; header check.
- [ ] **Grain** `(ProgramID,ProgramLocationID,SampleDate,SiteIdentifier)`; evidence `profile.json.grain`; **`QuadIdentifier` NULL** acknowledged; per-quadrat multi-row retained; no synthetic keys.
- [ ] `eventID` format; `sample=SiteIdentifier`; `sampleSize=0.25 square metre`; `ReportingLevel=Quadrat`; `Fixed`; `Natural`; `habitat`; `US/Florida`; `WGS84`.
- [ ] `eventDate` ISO; `year`/`month`; **2024-03-16→2025-08-27**; 60 events; 16 stations; coordinate range; no missing coords; `verbatimDepth` blank justified; `locality`; QAQC in `eventRemarks`.
- [ ] **Occurrence**: 1,500; 25 taxa; `scientificName` verbatim from `Ref_Species`; `taxonRank` species/genus; classification; `HumanObservation`; **present 339 / absent 1,161**; absence kept; `taxonID` blank; `vernacularName`.
- [ ] **WoRMS LSIDs** offline cache; genus-rank match; **all 25 resolved; `taxa.unresolved` empty**; `Vallisneria americana` cache `null` noted (not in dataset); no live WoRMS.
- [ ] **Parameter mapping**: 24→percentCover numeric; 21→percentCover **midpoint**; raw kept; 69→occurrenceStatus **never eMoF**; `unmapped` empty; `profile.json.parameters`.
- [ ] **Braun-Blanquet** exactly `0.1→0.1,0.5→0.5,1→2.5,2→15,3→38,4→63,5→88`, `0→0`; raw class retained; **1 `9`→blank+remark+`7Q/15Q`**; percentCover/percent.
- [ ] **Percent Cover (24)** numeric verbatim; raw `%`; no conversion; range 0…96.
- [ ] **Non-taxon routing**: 14 codes; never Occurrences; 21/24→event-level; 69→remark; `:S<SpeciesID>`; table §4.4; **`Total seagrass`**; **`Drift red algae`**; **`Avrainvillea`** flag.
- [ ] **Multi-row / no quadrat key**: `:n` deterministic; ordered; not "conflicting duplicate"; **no aggregation**; counts `param24/21_multirow…`; `n_multirow…=1362`.
- [ ] **Presence/Absence**: never eMoF; present/absent; every event-taxon 1 P69; non-taxon P69→remark.
- [ ] **Keys** stable/unique; referential integrity; no row-order/timestamp; byte-identical.
- [ ] **Row accounting**: 10,745=10,745+0; buckets sum; `n_accounted_retained_rows`; `n_rows_in_unmapped_parameters=0`; `exclusions` all categories counts; `profile.json` `record_counts/exclusions/warnings`.
- [ ] **QAQC**: `6Q/7Q/1Q/7Q/7Q/15Q` counts; `Include=1`; single `15Q`; nothing silently dropped; `Ref_QAQCFlag` semantics.
- [ ] **dataset.json** EML: title/institution/citation/abstract/contacts/methods/license/habitat/keywords/managed_areas/source_url; coverage; no invented.
- [ ] **profile.json** ranges match raw + `raw_data_profile.json`; `taxa` resolved/unresolved/non_taxon; `parameters` mapped/unmapped; `qaqc`; `grain`; `worms_lsids`.
- [ ] Review §7 unresolved items; **then flip `reviewed: true`, set `reviewed_by`/`reviewed_at`.**
