---
program_id: "571"
habitat: "Submerged Aquatic Vegetation"
description: "Estero Bay Seagrass Monitoring"
instructions: |-
  Drafted by the AI transform stage from data/profile/<program_id>/raw_data_profile.json;
  edit freely, then flip reviewed to true (with reviewed_by/reviewed_at) once you've
  checked it against what you know about the field program.

  What the body should cover, briefly:
  - what this dataset is and its rough size/shape
  - the sampling date range and number of stations
  - anything about the species/parameter mix worth flagging
  - data-quality oddities in the profile (unresolved SpeciesIDs, non-taxon codes,
    unusual QAQC flag rates, duplicates)
generated_by: "AI transform stage, 2026-12-02"
reviewed: false
reviewed_by: null
reviewed_at: null
---

**Estero Bay Seagrass Monitoring** (SEACAR program 571, Florida DEP RCP
Estero Bay Aquatic Preserve; habitat Submerged Aquatic Vegetation;
managed area 14 - Estero Bay Aquatic Preserve). Fixed-transect, regularly
spaced **1 m × 1 m quadrat** Braun-Blanquet percent-cover sampling, per
species plus total seagrass, shore to deep edge, at 5 stations; bi-annual
program (February/August narrative; observed months vary). Program narrative
also lists drift algae, water quality, blade lengths, shoot counts, epiphyte
cover, sediment type, water depth, and salinity/temperature/DO/secchi/PAR at
transect ends — **this standardized SAV export contains only the two
parameters below; none of those other measurements are present**.

**Size/shape** (`data/profile/571/raw_data_profile.json`): **10,640 source
rows**; `n_program_locations=5`; `n_species_ids=12`; one pipe-delimited
`.txt` export + `SEACAR_Metadata.xlsx`. Roughly 2,036 quadrat-events in the
Darwin Core transform; per source row, `ProgramLocationID`, `SampleDate`,
`QuadIdentifier`, coordinates, area, method fields are event-level; `SpeciesID`
+ `ResultValue` are per-row.

**Sampling date range**: **2002-04-24 → 2025-08-15** (`sample_date_range`),
189 distinct dates across 24 years. **Stations**: 5 — **EB01, EB02, EB03,
EB04, EB05** (`n_program_locations=5`); `SiteIdentifier==ProgramLocationID`;
all events have WGS84 coordinates (per-station fixed lat/lon; `Depth_M`,
`PlotSize_m2`, `Grid_n` all NULL).

**Species / parameter mix** worth flagging:
- **Parameters** (full list in profile): **ParameterID 21 "Braun Blanquet
  Score" (Score) 5,320 rows**; **ParameterID 69 "Presence/Absence" (Y/N)
  5,320 rows**. Only these two occur; parameter-69 is never a measurement in
  DwC output; parameter-21 maps to `percentCover` midpoints. Observed
  Braun-Blanquet classes: 0, 0.1, 0.5, 1, 2, 3, 4, 5 (no out-of-scale values).
- **9 real taxa**: *Thalassia testudinum*, *Halodule wrightii*, *Halophila
  engelmannii*, *Halophila decipiens*, *Halophila sp.*, *Syringodium
  filiforme*, *Caulerpa prolifera*, *Caulerpa sertularioides*, *Caulerpa
  spp.*. Dominant is *Halodule wrightii*; two genus-rank ids (`Caulerpa spp.`
  5573, `Halophila sp.` 5574); macroalgae *Caulerpa* spp. + non-taxon drift
  algae. `SpeciesGroup1` Seagrass/Macroalgae.
- **No real-taxon absences**: every real-taxon key has Presence=1; absence
  is expressed via non-taxon `No grass in quadrat`, not param-69=0 on taxa.
- **3 non-taxon placeholder codes** (`non_taxon_species`): **15472 "Total
  seagrass"** (event-level aggregate cover + remark; param-69; never a taxon),
  **15414 "Drift algae"** (event-level drift-algae cover + remark; never a
  taxon; 1,004 events), **3681 "No grass in quadrat"** (always BB=0; event
  remark; 270 events; param-69=0; note some such events still carry macroalgae).
  None become occurrences.

**Data-quality oddities** in the profile:
- **No unresolved SpeciesIDs**: `unresolved_species=[]`; all 9 real taxa are
  WoRMS-reconciled in `Ref_Species` + the offline `worms_lsids.json` cache;
  scientificNameID present for all occurrences in output.
- **No duplicates**: no exact duplicate rows; no conflicting repeat readings
  on `(event, species, parameter)`.
- **QAQC flag rates**: `qaqc_flag_counts` — **1Q/7Q=5,320** (all
  parameter-69; `1Q` calculated by SEACAR + `7Q` no defined thresholds) and
  **7Q=5,320** (all parameter-21; no defined thresholds). No `2Q/4Q/15Q` or
  exclusion codes; **`Include=1` on all 10,640 rows**; no QAQC rows dropped;
  nothing flagged unexpected.
- **Literal `NULL`** strings for missing in many fields (e.g. `Drift_Attached`,
  `SpeciesName`, `GenusName`, `Group2ID`, `CoralRegion`); `Depth_M`,
  `PlotSize_m2`, `Grid_n` entirely NULL; `verbatimDepth` therefore blank.
- **`QuadIdentifier` quirks**: verbatim numeric strings incl. `0`/`0.0`,
  `8`/`8.0`, `0.5`, `-0.5`, negatives, transect-distance metres; no
  normalization; no collisions. `QuadSize_m2=1` everywhere; `SurveyMethod=
  Fixed`; `HabitatClassification=Natural`; `ReportingLevel=Quadrat`.
- Program narrative `n=5` quadrats and bi-annual timing are not fully
  reflected in observed data (variable quadrat counts; months 2,3,4,5,7,8,9,10).
