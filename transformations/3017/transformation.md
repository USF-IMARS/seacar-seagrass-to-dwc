---
dataset_id: "3017"
generated_by: "claude-opus-5-5, 2026-12-11"
reviewed: false
reviewed_by: null
reviewed_at: null
---

# Transformation: SEACAR dataset 3017 → Darwin Core (Event + Occurrence + eMoF)

**Loxahatchee River District Bi-Monthly Seagrass Monitoring** — Loxahatchee
River District (LRD), Wildpine Ecological Laboratory. Contract:
`docs/dwc-target.md`; shared steps: `src/seacar_seagrass_to_dwc/sav.py`;
dataset choices: `transform.py` (this directory). **Not human-reviewed.**

## 1. Dataset overview

Bi-monthly seagrass monitoring in the Loxahatchee River estuary and a
reference site in the southern Indian River Lagoon. Haphazardly placed
1 m × 1 m quadrats within pre-selected seagrass beds; each quadrat is a grid
of **25 cells (2007–2020)** or **100 cells (2021–2025)** (`Grid_n`, verified:
25-cell values are all multiples of 4, 100-cell values all integers). Per
taxon the program reports **Percent Occurrence** (ParameterID 70: % of grid
cells occupied) and **Presence/Absence** (ParameterID 69).

- 190,845 source rows; 6 stations (HS, INL, NB, NWF, PP, SB; one fixed
  coordinate each); 255 sampling dates, 2007-10-22 → 2025-10-24.
- 8 SpeciesIDs: five seagrasses (*Halodule wrightii*, *Halophila decipiens*,
  *H. johnsonii*, *Syringodium filiforme*, *Thalassia testudinum*) and three
  non-taxon codes: Total seagrass (15472), Total macroalgae (15473), Bare
  substrate (5114).
- Output: **12,438 events, 58,116 occurrences (15,823 present / 42,293
  absent), 95,424 eMoF rows** (58,118 occurrence-level, 37,306 event-level).

The program also measured shoot density, canopy height and biomass; those
are **not** in the SEACAR export, so they are not in this archive.

## 2. Input inventory

| File | Use |
|---|---|
| `data/raw/3017/SAV - 3017.txt` | pipe-delimited SEACAR export, 50 columns, 190,845 rows (read whole; ~120 MB) |
| `data/raw/3017/SEACAR_Metadata.xlsx` | `Ref_Species` (taxonomy), `Ref_Parameters` (69, 70), `Ref_QAThresholds` (70: 0–100, grid#/100 intervals), `Col_SAV` |
| `data/profile/3017/worms_lsids.json` | offline WoRMS LSID cache — all five taxa resolve |
| `data/profile/3017/raw_data_profile.json`, `report_meta.json` | counts, parameters, QAQC, citation/contacts/methods |

No `program_files/` folder exists.

## 3. Sampling grain

One Event = one quadrat at one station on one date:
`urn:seacar:event:3017:<ProgramLocationID>:<SampleDate>:<QuadIdentifier>`.

Evidence: `QuadIdentifier` is never blank and encodes month/station/quad
(`200710_HS01`, `202106_INL-282`); 12,316 distinct identifiers over 12,438
(station, date, quad) groups — some identifiers recur on two dates of the same
survey month, so the date stays in the key. Within an event, coordinates,
quad size and grid are constant; `Depth_M` varies in only one event (below).
`SiteIdentifier` = `ProgramLocationID` everywhere. The key (station, date,
quad, SpeciesID, ParameterID) is unique except for 3 keys in quadrat
`201204_NB32` (NB, 2012-04-25), which carries two readings (with two depths)
for *H. wrightii*, *H. johnsonii* and Total macroalgae — apparently two
quadrats sharing one identifier. They are kept and numbered `:1`/`:2`
("repeated reading n of 2").

## 4. Mapping summary

### Event (`sav.events`)

| DwC | Source / value |
|---|---|
| eventDate, year, month | `SampleDate` |
| samplingProtocol | fixed text: gridded 1 m² quadrats, 25 cells 2007–2020 / 100 cells 2021+, percent occurrence + presence/absence, bi-monthly |
| sampleSizeValue / Unit | `QuadSize_m2` = 1 / `square metre` |
| habitat | `Submerged Aquatic Vegetation` |
| decimalLatitude/Longitude, geodeticDatum | `OriginalLatitude/Longitude`, `WGS84` (all events) |
| locality | `ManagedAreaName` without id prefix; **blank for station INL** (1,699 events; NULL in source) |
| verbatimDepth | first `Depth_M` of the event (m); blank in 4,241 events; `0` in 252 events (as reported) |
| eventRemarks | `station=…; quadrat=…; QAQC=1Q/7Q,6Q` |

### Occurrence (`sav.occurrences`)

One row per real taxon per event (5 seagrass SpeciesIDs), `HumanObservation`.
`occurrenceStatus` from Presence/Absence (1 → present, 0 → absent); every
taxon row has a P/A value, and P/A agrees with Percent Occurrence in every
case (P=1 ⇔ PO>0). Taxonomy from `Ref_Species`; LSIDs from the cache:

| SpeciesID | scientificName | LSID | present / absent |
|---|---|---|---|
| 2795 | Halodule wrightii | taxname:208925 | 7,499 / 4,230 |
| 2796 | Halophila decipiens | taxname:145713 | 290 / 11,255 |
| 5263 | Halophila johnsonii | taxname:374724 | 5,642 / 6,080 |
| 4938 | Syringodium filiforme | taxname:374715 | 2,174 / 9,400 |
| 4963 | Thalassia testudinum | taxname:374720 | 218 / 11,328 |

Non-taxon codes 15472 Total seagrass, 15473 Total macroalgae, 5114 Bare
substrate create **no** occurrence; their P/A rows (37,305) are used only
implicitly (P/A always matches the percent-occurrence value).

### eMoF (`sav.measurements` + `percent_occurrence` in `transform.py`)

| ParameterID | Name (units) | measurementType | Unit | Method / remarks |
|---|---|---|---|---|
| 70 | Percent Occurrence (%) | `percentOccurrence` | `Percent` | "percentage of the {25,100} grid cells of a 1 m x 1 m quadrat in which the taxon occurs; value as reported" (grid size from `Grid_n`); remarks: QAQC flag, plus the CommonIdentifier for event-level codes |
| 69 | Presence/Absence (Y/N) | — | — | never eMoF; sets `occurrenceStatus` |

Occurrence-level for the five taxa; event-level for Total seagrass, Total
macroalgae, Bare substrate (named in `measurementRemarks`). Values are passed
through (0–100, all within range). No `measurementAccuracy`,
`recordedBy`/`identifiedBy`/`measurementDeterminedBy` (no names in source).

## 5. Keys

- `eventID` as in §3; `occurrenceID` = `<eventID>:<SpeciesID>`;
  `measurementID` = `<eventID>:S<SpeciesID>:P70` (+ `:1`/`:2` for the three
  repeated readings). All derived from source fields; stable across reruns.
- Verified: all three IDs unique; every extension `eventID` is in
  `event.csv`; every non-blank eMoF `occurrenceID` is in `occurrence.csv`;
  headers match `contract.py`.

## 6. Exclusions and QAQC

| Reason | Rows |
|---|---|
| missing/unparseable date | 0 |
| exact duplicate source rows | 0 |
| `Include != 1` | 0 |

All 190,845 rows are retained: 95,424 parameter-70 rows → 95,424 eMoF rows
(1:1); 95,421 parameter-69 rows → occurrenceStatus of 58,116 occurrences
(58,116 taxon rows) plus 37,305 non-taxon P/A rows that add no record (warned
in `profile.json`). QAQC: every P/A row is `1Q/7Q` (calculated by SEACAR, no
thresholds) and every PO row `6Q` (within tolerance); flags are in
`eventRemarks` and `measurementRemarks`. Three events (INL 2021-06-28 quad
INL-174, NB 2018-08-16 quad NB219, SB 2020-08-31 quad SB-271) have only a few
taxon rows (all 0) and no total codes; kept as reported.

## 7. Unresolved items

1. **percentOccurrence vs percentCover.** The program describes the value as
   "percent cover … estimated as percent presence/absence" in a gridded
   quadrat. Grid-cell frequency is not areal cover (per-quadrat taxon sums
   reach 312 %), so it is kept as `percentOccurrence` (outside the GOOS EOV
   vocabulary, no NERC P01 id), matching dataset 3015. A reviewer may prefer
   `percentCover` for EOV interoperability.
2. **Grid change 2021.** 25-cell (4 % resolution) vs 100-cell (1 %) grids are
   not directly comparable at low values; recorded per row in
   `measurementMethod`, not harmonised.
3. **Quadrat `201204_NB32`** holds two sets of readings/depths; kept as
   numbered repeats in one event rather than split into invented quadrats.
4. **Station INL** has no managed area in the source → `locality` blank.
5. **Depth**: `Depth_M` 0 in 252 events and blank in 4,241; vertical datum
   not stated.
6. **Licence**: SEACAR's text is a no-warranty disclaimer, not a CC licence;
   OBIS needs one — to be settled with LRD.
7. Shoot density, canopy height and biomass are described by the program
   but absent from the export.

## 8. Reproduce

```bash
python transformations/3017/transform.py \
  --input-dir data/raw/3017 \
  --output-dir transformations/3017/output
```

Offline, deterministic, ~20 s.

## 9. Review checklist

- [ ] Station list, dates and coordinates match the LRD program.
- [ ] Agree with `percentOccurrence` (not `percentCover`) for parameter 70.
- [ ] Grain (one event per quadrat) and the handling of `201204_NB32`.
- [ ] INL locality and depth gaps acceptable.
- [ ] Event-level Total seagrass / Total macroalgae / Bare substrate facts look right.
- [ ] Licence chosen with the data provider.
- [ ] Spot-check a few quadrats in `output/*.csv` against the raw export.
