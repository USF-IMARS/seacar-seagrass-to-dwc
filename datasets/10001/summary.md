---
program_id: "10001"
habitat: "Submerged Aquatic Vegetation"
description: "Loxahatchee River District Landscape-Scale Seagrass Mapping Area"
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

# Loxahatchee River District Landscape-Scale Seagrass Mapping Area (SEACAR 10001)

**What it is.** LRD's landscape-scale seagrass survey of the Loxahatchee River
estuary. Snorkelers read a 9 m² quadrat, a 3 × 3 grid of 1 m² cells, at randomly
located points. The SEACAR export has **19,632 rows**: 1,636 sampling points × 6
species codes × 2 parameters, all with `Include = 1`.

**Dates and stations.** The export covers only **2007**: 23 sampling dates from
2007-04-10 to 2007-10-08, mostly June and August. There are 1,636
`ProgramLocationID`s, each sampled once, across five areas (CB, NWF, NF, SWF,
ERR). Every point has coordinates. 24 points have no managed area (NULL); the
rest are in the Loxahatchee River-Lake Worth Creek AP. There is no depth, quadrat
or site identifier. The program description also mentions 2010, 2018 and 2022
surveys, which are not in this export.

**Species and parameters.** There are five seagrasses (*Halodule wrightii*,
*Halophila decipiens*, *H. johnsonii*, *Syringodium filiforme*, *Thalassia
testudinum*) plus the non-taxon code **Total seagrass**. All five resolve to
WoRMS, and none are unresolved. There are two parameters, with 9,816 rows each:
**Presence/Absence** (69) and **Percent Occurrence** (70). Percent Occurrence is
the % of the 9 cells occupied, so values step in 11.1 % increments.
Presence/Absence agrees with Percent Occurrence everywhere.

**Oddities.**
- QAQC flags are uniform: `1Q/7Q` on every P/A row and `6Q` on every PO row.
- Station IDs carry a survey year (`CB2007-…`, `CB2018-…`, `CB2022-…`), but all
  rows are dated 2007. **560 points labelled 2018/2022** share coordinates and
  date with a 2007-labelled point. 559 of them repeat its values exactly, which
  makes them apparent duplicates (6,708 rows). NWF2018-0122 conflicts with
  NWF2007-0122. The transform keeps the 2007 points only, giving 1,077 events.
- In 3 points Total seagrass is lower than the highest single-species value.
- There are no exact duplicate rows and no missing dates.
