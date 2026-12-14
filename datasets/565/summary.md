---
program_id: "565"
habitat: "Submerged Aquatic Vegetation"
description: "Tampa Bay Seagrass Monitoring"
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
generated_by: "Claude Opus 5.5, 2026-12-11"
reviewed: false
reviewed_by: null
reviewed_at: null
---

# Tampa Bay Seagrass Monitoring — raw-data summary

## What this dataset is

SEACAR **program 565**, *Tampa Bay Seagrass Monitoring*, run by the Tampa Bay
Interagency Seagrass Monitoring Program / Tampa Bay Estuary Program (TBEP).
Fixed-transect Braun-Blanquet quadrat survey: ~1,550 1 m × 1 m quadrats every
10–25 m on ~62 transects at 21 fixed locations, sampled annually (mostly
September–November). Managed areas: Boca Ciega Bay, Cockroach Bay, Pinellas
County and Terra Ceia Aquatic Preserves; many transects lie outside those
preserves.

**Size/shape** (`data/profile/565/raw_data_profile.json`): 114,491 rows in the
pipe-delimited export; **113,205** after removing 1,286 exact duplicates (the
profile's `row_count`); 50 columns; **71 stations** (`ProgramLocationID`
`S1T1`…`S4T9`, = `SiteIdentifier`); **23 SpeciesIDs**; **2 parameters**. No
`program_files/` folder.

## Dates and stations

- **1997-10-11 → 2025-09-24**, 29 sampling years; about 450–2,800 quadrat
  readings a year (peak 2003–2006).
- 71 stations, each with one coordinate pair (WGS84); 8,334 quadrat ids
  (`<station>_<metre mark>`, e.g. `S1T18_550`); 47,357 quadrat-date events.
- `SampleDate` has a time of day that is not consistent within one quadrat
  reading (some species at `00:00`, others minutes apart), so the date is the
  meaningful sampling unit.
- `ManagedAreaName` is NULL on 53,714 rows (32 stations); `Depth_M`,
  `PlotSize_m2`, `Grid_n` are entirely NULL; `QuadSize_m2` = 1 throughout.

## Species and parameters

- **Parameters**: `21` Braun Blanquet Score (56,637 rows; classes 0, 0.1,
  0.5, 1–5, all on-scale) and `69` Presence/Absence (56,568 rows, 0/1). No
  water-quality, depth or clarity parameters despite the program's "water
  quality, water clarity" summary.
- **Seagrass** (5): *Halodule wrightii* (dominant), *Thalassia testudinum*,
  *Syringodium filiforme*, *Ruppia maritima*, *Halophila* sp.
- **Macroalgae** (11): *Caulerpa prolifera*, *C. mexicana*,
  *C. sertularioides*, *Caulerpa* spp., *Acanthophora* sp., *Gracilaria* sp.,
  *Halymenia* sp., *Hypnea*, *Ulva* sp., *Vaucheria*, *Halimeda incrassata*.
- **Cyanobacteria** (2): *Lyngbya* sp., Cyanobacteria.
- **Non-taxon codes** (5): No grass in quadrat (3681; 29,462 rows, always 0),
  Drift algae, Drift red algae, Other green algae, Attached algae.
- Absences are recorded: taxa scored P/A 0 with BB 0 (about 4,100 quadrat ×
  taxon records).

## Data-quality notes

- **Unresolved SpeciesIDs**: none; all 18 real taxa have a WoRMS LSID in the
  cache.
- **Duplicates**: 1,286 exact duplicate rows. After removing them, 194
  quadrat × species × parameter keys still have two readings, usually the same
  class under two timestamps but sometimes different classes.
- **QAQC flags**: only `7Q` (no defined thresholds; all BB rows) and `1Q/7Q`
  (calculated by SEACAR; all P/A rows); `Include = 1` on every row.
- 82 quadrat-dates flagged "No grass in quadrat" also list a seagrass as
  present.
- `Ref_Species` gives *Vaucheria* (a genus) `taxonRank = species`.
