---
program_id: "570"
habitat: "Submerged Aquatic Vegetation"
description: "Charlotte Harbor Seagrass Monitoring"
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

# Charlotte Harbor Seagrass Monitoring — raw-data summary

## What this dataset is

SEACAR **program 570**, *Charlotte Harbor Seagrass Monitoring*, habitat
**Submerged Aquatic Vegetation**, indicator `Percent Cover`. Producer: Florida
Department of Environmental Protection (DEP) Office of Resilience and Coastal
Protection (RCP), **Charlotte Harbor Aquatic Preserves** (managed areas: Cape
Haze, Gasparilla Sound-Charlotte Harbor, Lemon Bay, Matlacha Pass, Pine Island
Sound). Method (per profile/program metadata): submerged aquatic vegetation
evaluated for total cover with the **Braun-Blanquet** scale
(`0.1, 0.5, 1, 2, 3, 4, 5`) **and by species** in **regularly-spaced 1 m × 1 m
quadrats** along **fixed transects from shore to deep edge**, repeat stations;
drift algae noted; `SurveyMethod=Fixed`, `HabitatClassification=Natural`,
`ReportingLevel=Quadrat`, `QuadSize_m2=1`. Freshwater `EstuarineMarine=0`
stations occur on a minority of rows.

**Size/shape** (`data/profile/570/raw_data_profile.json`, 2026 export
`ExportVersion 2026-09-03 13:15:33.273`): **61,987 source rows** → 61,969 after
removing **18 exact duplicates**; **63 program locations/stations**; **18
SpeciesIDs** (15 real taxa + 3 non-taxon placeholders); **2 parameters**;
~62k pipe-delimited rows, 50 columns; no `program_files/`. (Note: profile
`row_count=61,969` already reflects duplicate removal; raw file has 61,987.)

## Sampling date range and stations

- **Date range: 1998-06-15 → 2025-11-25** (SampleDate; always date-only
  midnight); years ~1998–2025; no missing dates.
- **63 stations** (`ProgramLocationID`, e.g. `MP05`, `SC03`, `CR02a`, `ICW01`,
  `PIS01`, `GAS01`, `MYR01`, `PR01`, `MC05`, `PI11`…); one `LocationID` per
  station; `SiteIdentifier == ProgramLocationID`. **Transect quadrats**:
  `QuadIdentifier` raw strings (incl. negatives, `-.5`/`-0.5`, `-1`/`-1.0`,
  decimals, `0`, …; 1,482 distinct); `ReportingLevel=Quadrat`; 1 m² each.
- **Coordinates** (`OriginalLatitude/Longitude`, WGS84 decimal degrees):
  lat **26.45807…27.00527**, lon **−82.40001…−81.8297222**; constant per
  station & event; all rows have coordinates. `Depth_M`, `PlotSize_m2`,
  `Grid_n` are entirely `NULL`. `AreaID`/`ManagedAreaName` `NULL` on ~28.9% of
  rows; `ManagedAreaName` values are `"NN - <Aquatic Preserve name>"`.
- **Events** (transformation grain `ProgramID,ProgramLocationID,SampleDate,QuadIdentifier`):
  **13,601** quadrat events in the DwC transform.

## Species / parameter mix worth flagging

**Parameters (2; both mapped; none unmapped)** — counts in profile
`parameter_counts`:
- `21` **Braun Blanquet Score** (Score), **30,988** rows → `percentCover`.
  Raw classes `0.1,0.5,1,2,3,4,5` + `0`; distribution (after dedup): `1`=7,028,
  `0.5`=5,482, `0`=5,116, `2`=5,008, `3`=2,431, `5`=2,367, `4`=2,095, `0.1`=1,460,
  **`2.5`=1** (not a documented class; `7Q/15Q`). `ZeroCoverReported=1`,
  `AA_Reported=1`, `DA_Reported=1` on param-21 rows.
- `69` **Presence/Absence** (Y/N), **30,981** rows → occurrenceStatus, never
  eMoF. Real taxa always `1`; non-taxa `0`/`1`.
- No water-quality/clarity parameters in this export despite the program
  narrative; no `Shoot Count`, `Modified Braun Blanquet`, `Percent Cover`,
  `Percent Occurrence`, or `Acreage` parameter rows here.

**Taxa (18 SpeciesIDs)**: 15 real taxa + 3 non-taxa.
- **Seagrass (7; `SpeciesGroup1=Seagrass`)**: *Thalassia testudinum*,
  *Syringodium filiforme*, *Halodule wrightii*, *Halophila decipiens*,
  *Halophila engelmannii*, *Halophila sp.*, *Ruppia maritima*.
  *Halodule wrightii* dominant.
- **Macroalgae (7; `SpeciesGroup1=Macroalgae`)**: *Caulerpa mexicana*,
  *Caulerpa prolifera*, *Caulerpa sertularioides*, *Caulerpa spp.*,
  *Penicillus capitatus*, *Sargassum buxifolium*, **and** *Hydrilla
  verticillata* (a freshwater macrophyte SEACAR files as macroalgae).
  `Drift_Attached` Attached/Drift noted; `Sargassum buxifolium` kingdom
  **Chromista**. `Vallisneria americana` has `SpeciesGroup1=NULL`, kingdom
  Plantae; freshwater *Vallisneria* / *Ruppia* retained as recorded.
- **Non-taxon placeholders (3; never Occurrences)**: `15472 Total seagrass`
  (aggregate total-seagrass BB; event-level fact), `15414 Drift algae`
  (drift-algae BB; event-level fact + flag), `3681 No grass in quadrat`
  (always `0`; event remark).
- **Taxonomy**: `Ref_Species` (offline) + pre-resolved WoRMS LSID cache;
  genus-rank `Caulerpa spp.`→Caulerpa, `Halophila sp.`→Halophila; `taxonID`
  blank; `vernacularName` from `CommonName`.
- **Occurrences in transform**: 13,725, all `present` (no real-taxon absent
  rows); `occurrences.taxa`=15.

## Data-quality oddities in the profile

- **Unresolved SpeciesIDs**: profile `unresolved_species=[]` (all 18 ids exist
  in `Ref_Species`), **but** WoRMS LSID cache `worms_lsids.json` has
  `Vallisneria americana → null` → `scientificNameID` blank in output
  (`taxa.unresolved`); occurrence retained. 14/15 taxa WoRMS-resolved. The 3
  non-taxa have no scientificName.
- **Non-taxon codes**: `No grass in quadrat`, `Drift algae`, `Total seagrass`
  flagged `non_taxon_species`; routed to event-level facts/remarks.
- **Duplicates**: **18** exact-duplicate rows removed (same
  `ProgramID+LocationID+SampleDate+QuadIdentifier+SpeciesID+ParameterID+ResultValue`,
  different `RowID`; **all `Penicillus capitatus` at `CR02`**). Pipeline
  `parse.py` `DEDUPE_KEY`. `Include=1` on all rows; no `Include` exclusions.
  Separately, **7** event+species keys have **two conflicting** Braun-Blanquet
  values (not exact duplicates; e.g. `MC05 2008-08-26 q250 Halodule wrightii`
  `1`+`4`; `… Total seagrass`; `Thalassia`/`Syringodium` cases); all retained.
- **QAQC flags**: `SEACAR_QAQCFlagCode` counts `7Q`=30,987 (`7Q - No defined
  thresholds`), `1Q/7Q`=30,981 (`1Q - Calculated by SEACAR` + `7Q`),
  **`7Q/15Q`=1** (`15Q - Unexpected value: outside expected parameter values`)
  on the raw `2.5` BB row. **No rows excluded for QAQC** (`Include=1`).
- **Raw-value oddity**: one param-21 `ResultValue=2.5` (`Halodule wrightii`,
  `SC03 2016-06-23`, quadrat `0`) outside the documented BB scale → percentCover
  blank + flagged in output; not invented.
- **No-grass nuance**: 2,719 `No grass in quadrat` events; 9 also have a
  macroalgae taxon; `Total seagrass=0` (2,397) tracks no-seagrass; 12 of those
  still list a taxon. **No site-level (`ReportingLevel!=Quadrat`) or summary
  rows**; no missing dates/coords; `SampleDate` always midnight.
