---
program_id: "997"
habitat: "Submerged Aquatic Vegetation, Water Column"
description: "Apalachicola Bay Ephemeral SAV Monitoring"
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

# Apalachicola Bay Ephemeral SAV Monitoring (SEACAR program 997)

## What it is

A short (2003-04-21 to 2004-08-19) quadrat survey of ephemeral, mostly
low-salinity submerged aquatic vegetation run by the Apalachicola NERR in
East Bay and Apalachicola Bay. Every row is in Apalachicola Bay Aquatic
Preserve / Apalachicola National Estuarine Research Reserve.

- **Size**: the export `SAV - 997.txt` has **1,526 rows**. The fetch profile
  `raw_data_profile.json` reports `row_count` 1,315 and smaller per-parameter
  counts (24: 485, 21: 435, 69: 395), but the file on disk has
  24: 516, 21: 496, 69: 514. The transform counts the file. The profile may
  come from an earlier export; check this.
- **Stations**: 4 (`EB1`, `EB2`, `EB3` in East Bay; `AP4` in
  Apalachicola Bay), one coordinate pair each. Each station has lettered
  sites (`EB1_A`-`EB1_E`, `EB2_A`-`C`, `EB3_A`-`B`, `AP4_A`-`B`), and
  numbered quadrats (1-16) restart at each site.
- **Dates**: 15 sampling dates (16 station-visits). Year 2003: April, June,
  September, October. Year 2004: May, July, August.
- **Quadrat size**: 1 m² at EB2/EB3, 0.25 m² at EB1/AP4 (`QuadSize_m2`;
  SEACAR method metadata gives this as a program exception).
- **Grain**: 332 quadrat readings (station, date, site, quadrat).

## Species and parameters

- **Parameters**: three, on every taxon in a quadrat: Braun-Blanquet
  score (21), numeric percent cover (24) and Presence/Absence (69).
  Bare substrate, Juncus and one Typhaceae row have percent cover but no
  Braun-Blanquet score.
- **Taxa (11 real)**: *Najas guadalupensis* (most frequent), *Vallisneria
  americana*, *Potamogeton pusillus*, *Zannichellia palustris*, *Ruppia
  maritima*, *Chara* spp., *Ceratophyllum demersum*, *Hydrilla
  verticillata*, *Salvinia* spp., *Juncus* spp., Typhaceae. This is a
  freshwater/oligohaline community; *Ruppia* is the only one SEACAR groups as
  "Seagrass". SEACAR's `SpeciesGroup1` puts *Chara* and also *Hydrilla*
  (a vascular plant) under "Macroalgae". *Juncus* and Typhaceae are emergent
  marsh plants.
- **Non-taxon codes (5)**: `No grass in quadrat` (3681), `Bare substrate`
  (5114), `Brown algae` (15396), `Drift algae` (15414), `Filamentous algae`
  (15419). There is no "Total seagrass" code.

## Data-quality notes

- `unresolved_species` is empty. The WoRMS cache has no LSID for *Najas
  guadalupensis* or *Vallisneria americana*.
- No exact duplicates. Every row has `Include = 1`, and no row lacks a date
  or coordinates. `Depth_M` is NULL on every row.
- Two quadrat/taxon keys have two **conflicting** readings on the same day:
  AP4 2003-06-13 AP4_A q11 *Vallisneria* (BB 1 and 3; 5% and 40%), and
  EB2 2003-06-12 EB2_B q3 Drift algae (BB 4 and 5; 75% and 80%).
- QAQC flags are uniform by parameter: `6Q` (within threshold) on percent
  cover, `7Q` (no thresholds) on Braun-Blanquet, `1Q/7Q` (calculated by
  SEACAR) on Presence/Absence. Presence/Absence was derived by SEACAR from
  cover.
- `SiteIdentifier` has one value with a trailing space (`EB2_A `, 4 rows),
  which is cleaned to `EB2_A`.
- The two cover parameters do not always agree on the Braun-Blanquet
  midpoint. For example, *Chara* BB 5 (88%) is recorded as 100%.
