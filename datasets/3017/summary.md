---
program_id: "3017"
habitat: "Submerged Aquatic Vegetation"
description: "Loxahatchee River District Bi-Monthly Seagrass Monitoring"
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
generated_by: "claude-opus-5-5, 2026-12-11"
reviewed: false
reviewed_by: null
reviewed_at: null
---

# Loxahatchee River District Bi-Monthly Seagrass Monitoring (SEACAR 3017)

**Shape.** 190,845 rows in the SEACAR SAV export, two parameters in near-equal
halves: Percent Occurrence (ParameterID 70, %, 95,424 rows) and
Presence/Absence (ParameterID 69, Y/N, 95,421 rows). Rows are per taxon per
gridded 1 m x 1 m quadrat; about 12,400 quadrats in total.

**Time and space.** 2007-10-22 to 2025-10-24 (255 sampling dates, roughly
bi-monthly; fewer samples 2015-2018 and in 2024). Six stations with one fixed
coordinate each: HS (Jensen Beach to Jupiter Inlet AP), NB, NWF, PP, SB
(Loxahatchee River-Lake Worth Creek AP) and INL (no managed area in the source;
data from 2012-12 on).

**Species / parameters.** Five seagrasses (*Halodule wrightii*, *Halophila
decipiens*, *H. johnsonii*, *Syringodium filiforme*, *Thalassia testudinum*),
all resolved to WoRMS, plus three non-taxon codes: Total seagrass, Total
macroalgae and Bare substrate. No unresolved SpeciesIDs. Percent occurrence is
the share of grid cells occupied: a 25-cell grid 2007-2020 and a 100-cell grid
2021-2025 (`Grid_n`), so the resolution changes from 4 % to 1 %. Shoot density,
canopy height and biomass, described in the program metadata, are not in the
export.

**Quality notes.** All rows `Include = 1`; no exact duplicates; no missing
dates. QAQC flags are uniform: `6Q` (within tolerance) on every percent
occurrence row, `1Q/7Q` (calculated by SEACAR) on every presence/absence row.
Presence/absence agrees with percent occurrence everywhere. One quadrat
(`201204_NB32`, 2012-04-25) carries two readings and two depths for three
codes. `Depth_M` is NULL on about a third of rows and 0 in some quadrats.
