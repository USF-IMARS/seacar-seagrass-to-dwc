---
program_id: "556"
habitat: "Submerged Aquatic Vegetation"
description: "St. Andrew Bay Aquatic Preserve Seagrass Monitoring"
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

# St. Andrew Bay Aquatic Preserve Seagrass Monitoring (SEACAR 556)

Volunteer fall seagrass monitoring (SABRMA, Gulf Coast State College) of
fixed transects in St. Andrew Bay behind Shell Island (stations S1–S10) and
West Bay (WB 1–WB 4, WB 6, WB 7). 1 m² quadrats are read at marked distances
along each transect (QuadIdentifier = metre mark, −20 to 435).

- **Size**: 8,942 rows; 16 stations; 1,180 quadrat readings (5–30 per
  station visit); 4 SpeciesIDs.
- **Dates**: 2000-09-30 to 2007-11-04, 28 sampling dates (mostly Sep–Nov,
  some Jun–Aug). Station coverage is uneven: S10 visited 10 times, S1–S3,
  WB 6 and WB 7 only once. The program page says 2000–2009, but the export
  ends in 2007.
- **Parameters**: 24 Percent Cover (4,471 rows, numeric 0–100) and 69
  Presence/Absence (4,471 rows, calculated by SEACAR from cover; agrees
  exactly).
- **Species**: *Thalassia testudinum*, *Halodule wrightii*, *Syringodium
  filiforme* (all resolve to WoRMS) and the non-taxon code *Total seagrass*
  (15472). No macroalgae; drift algae and the water-quality measurements
  named in the methods are not in the export.
- **Data quality**: no duplicates, no `Include = 0` rows, no missing dates or
  coordinates. QAQC flags are uniform (`1Q/7Q` on presence, `6Q` on cover).
  `ManagedAreaName` is NULL for 11 of 16 stations (all West Bay stations lie
  outside the preserve). `Depth_M` is NULL for 37 quadrats. *Syringodium*
  is not reported at the WB stations in 2000–2002. Total seagrass cover
  does not always match the species covers (35 quadrats with total > 0 but
  no species cover).
