---
program_id: "564"
habitat: "Submerged Aquatic Vegetation"
description: "Western Pinellas County Seagrass Monitoring"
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

# Western Pinellas County Seagrass Monitoring — raw-data summary

## What this dataset is

SEACAR **program 564**, habitat Submerged Aquatic Vegetation, indicator
Percent Cover, from Pinellas County Department of Environmental Management
and the Tampa Bay Estuary Program. 30 m transects with a 0.25 m² quadrat read
for visual percent cover every 5 m (metre marks 0–30), in Clearwater Harbor,
St. Joseph Sound, Boca Ciega Bay and Feather Sound (Pinellas County and Boca
Ciega Bay Aquatic Preserves).

Size (`data/profile/564/raw_data_profile.json`): **20,194 rows**, 50
columns, export version 2026-09-03; no duplicates, `Include = 1` everywhere;
no `program_files/`.

## Dates and stations

- **2011-09-28 → 2019-12-31**, mostly August–October; 2013 is the largest
  year (8,512 rows), 2014 the smallest (242). The program dates from 1998, but
  earlier years are not in this export.
- **508 stations** (`ProgramLocationID`), essentially one transect per
  station-year (names like `W1-18-16`, `SG-W2-03-13`, `FD-01-19`); 505 are
  sampled on a single date. All rows have coordinates.
- About 3,125 quadrat events (station × date × QuadIdentifier).

## Species and parameters

- **2 parameters**: Percent Cover (24, 10,128 rows, %) and Presence/Absence
  (69, 10,066 rows, calculated by SEACAR from cover).
- **10 SpeciesIDs**: six taxa — *Halodule wrightii*, *Syringodium
  filiforme*, *Thalassia testudinum*, *Ruppia maritima* (never present),
  *Halophila* sp., *Caulerpa* — and four non-taxon codes: Total SAV, Drift
  algae, Attached algae, Rhizophytic algae. All taxa resolve in WoRMS
  (`unresolved_species` is empty).

## Data-quality notes

- `Depth_M` values (0–400, median 145) are clearly **centimetres**, despite
  the column name; depth is missing on 8,990 rows (almost all of 2013).
- QAQC: `6Q` 10,084, `1Q/7Q` 10,066 (the Presence/Absence rows), `6Q/17Q` 44
  — percent cover above 100 % (Total SAV up to 180, one Drift algae value of
  590).
- 89 cover rows repeat a station/date/quadrat/species key: station `W3`
  (2019) merges several transects, and the Feather Sound `FD-0x-19`
  transects use the station number as QuadIdentifier.
- Some 2019 dates look odd (2019-03-10, 2019-11-10, 2019-12-31); they may be
  day/month swaps or placeholders.
- 20 rows (station `W1-07-16`) fall outside any managed area.
