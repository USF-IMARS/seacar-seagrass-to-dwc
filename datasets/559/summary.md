---
program_id: "559"
habitat: "Submerged Aquatic Vegetation"
description: "Northern Big Bend Seagrass Monitoring"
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

# Northern Big Bend Seagrass Monitoring (SEACAR 559)

FWC/FWRI annual summer seagrass survey of fixed stations in the Big Bend
Seagrasses Aquatic Preserve. Each station has ten 0.25 m² quadrats scored on a
modified Braun-Blanquet scale; SEACAR publishes only the **per-taxon mean
score per station**, plus presence/absence.

- **Size**: 1,336 rows; 195 ProgramLocationIDs (station-year codes such as
  `MK03-2013`, 34 fixed site codes); 26 SpeciesIDs.
- **Dates**: 2012-06-30 to 2018-06-30, 7 survey years, 27–30 stations a year.
  Every SampleDate is 30 June, likely a nominal survey-year date.
- **Parameters**: 22 Modified Braun Blanquet Score (668 rows; 86 distinct
  mean values, 0.1–5.3) and 69 Presence/Absence (668 rows, all `1` — no
  absences recorded).
- **Species**: 5 seagrasses (*Syringodium filiforme*, *Thalassia testudinum*,
  *Halodule wrightii*, *Halophila engelmannii*, *Ruppia maritima*) and 20
  macroalgal taxa (mostly *Caulerpa*, *Halimeda*, *Penicillus*, red algae).
  All resolve to WoRMS LSIDs; no unresolved SpeciesIDs.
- **Non-taxon code**: 15413 *Drift red algae* (80 stations).
- **Data quality**: no duplicates, no `Include = 0` rows, no missing dates or
  coordinates. `Depth_M` and `QuadIdentifier` entirely NULL. QAQC: all score
  rows flagged 7Q (no thresholds); 347 of them also 15Q (unexpected value),
  probably because means are not whole classes. One mean of 5.3 is above the
  0–5 scale.
- The program summary also mentions bay scallops, urchins and water quality;
  none of those are in this export.
