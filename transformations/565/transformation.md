---
dataset_id: "565"
generated_by: "Claude Opus 5.5, 2026-12-11"
reviewed: false
reviewed_by: null
reviewed_at: null
---

# Transformation: SEACAR dataset 565 → Darwin Core (Event + Occurrence + eMoF)

## 1. Dataset overview

- **Dataset**: SEACAR program `565`, *Tampa Bay Seagrass Monitoring*, habitat
  Submerged Aquatic Vegetation, indicator `Percent Cover`.
- **Producer**: Tampa Bay Interagency Seagrass Monitoring Program; Tampa Bay
  Estuary Program (TBEP). Contacts: Ed Sherwood, Sheila Scolaro (TBEP).
  Source: <https://data.florida-seacar.org/programs/details/565>.
- **Method** (program metadata): ~1,550 1 m × 1 m quadrats every 10–25 m on ~62
  transects at 21 fixed locations, Braun-Blanquet cover per taxon; zero cover,
  drift algae and attached algae are reported (`ZeroCoverReported`,
  `DA_Reported`, `AA_Reported` = 1).
- **Size**: 114,491 source rows → 113,205 retained → **47,357 events, 40,971
  occurrences, 41,906 eMoF rows**. 71 transect stations (`S1T1`…`S4T9`), 1997-10-11
  → 2025-09-24, all events have coordinates (WGS84).

## 2. Input inventory

| File | Role |
|---|---|
| `data/raw/565/SAV - 565.txt` | pipe-delimited SEACAR SAV export, 50 columns, 114,491 rows, `ExportVersion 2026-09-03`. No `program_files/` subfolder. |
| `data/raw/565/SEACAR_Metadata.xlsx` | `Ref_Species` (taxonomy), `Ref_Parameters`, `Col_SAV`, `Mthd_SpeciesCrosswalk` (original program codes, e.g. `AA:`/`DA:`/`DR:`/`DG:` prefixes), `Ref_MethodMetadata`. |
| `data/profile/565/worms_lsids.json` | offline WoRMS LSID cache (loaded by `sav.load`). |
| `data/profile/565/raw_data_profile.json`, `report_meta.json` | fetch-stage profile and metadata (counts, citation, contacts, methods). |

Columns entirely NULL in this export: `Depth_M`, `PlotSize_m2`, `Grid_n`,
`Group2ID/SpeciesGroup2`, `CoralRegion`. `QuadSize_m2` = 1 everywhere.

## 3. Sampling grain

**One Event = one quadrat at one station on one date**:
`(ProgramID, ProgramLocationID, date(SampleDate), QuadIdentifier)` →
`urn:seacar:event:565:<ProgramLocationID>:<YYYY-MM-DD>:<QuadIdentifier>`.

Evidence:
- `QuadIdentifier` is `<station>_<metre mark>` (e.g. `S1T18_550`); its prefix
  equals `ProgramLocationID` on every row; 8,334 distinct values.
- `SampleDate` carries a time of day that differs *within* one quadrat reading
  on 640 quadrat-days (median spread 3 min; some species stamped `00:00`
  while others are `11:35`), so the time is a recording artefact and the
  **date** is the grain (`sav.prepare` uses the date part).
- Coordinates, managed area and quadrat size are constant per station.
- After deduplication, 194 (event, SpeciesID, ParameterID) keys still carry two
  readings (often the same value under two timestamps, sometimes two different
  Braun-Blanquet classes, e.g. `S1T13 2012-09-27 S1T13_670` *Halodule*
  class 1 and 2). Both are kept, numbered `:1`/`:2`, and noted
  `duplicate source row n of 2` (243 eMoF rows).

## 4. Mapping summary

`transform.py` is a short script on the shared module
`seacar_seagrass_to_dwc.sav`; it holds only the metadata (`DATASET`), the
sampling protocol, the sample column (`QuadIdentifier`), the parameter
converters and one quirk (`fill_locality`).

### Event (`event.csv`)

| Field | Source / rule |
|---|---|
| `eventID` | see §3 |
| `eventDate`, `year`, `month` | date part of `SampleDate` |
| `samplingProtocol` | "Braun-Blanquet percent-cover quadrat; fixed 1 m x 1 m quadrats every 10-25 m along fixed transects; ..." |
| `sampleSizeValue` / `Unit` | `QuadSize_m2` = `1` / `square metre` |
| `habitat` | `Submerged Aquatic Vegetation` |
| `decimalLatitude/Longitude`, `geodeticDatum` | `OriginalLatitude/Longitude`, `WGS84` |
| `countryCode`, `stateProvince` | `US`, `Florida` |
| `locality` | `ManagedAreaName` (id prefix stripped); **quirk**: NULL on 47% of rows (transects outside preserve polygons), so `fill_locality` falls back to `ManagedAreaName_Buff`, then to SEACAR region `CHIMMP` (`Tampa Bay` / `Sarasota Bay`). Result: Tampa Bay 19,344; Pinellas County AP 16,735; Terra Ceia AP 4,536; Cockroach Bay AP 3,333; Boca Ciega Bay AP/Pinellas County AP 2,775; Cockroach Bay AP/Terra Ceia AP 588; Sarasota Bay 46 events. |
| `verbatimDepth` | blank (`Depth_M` all NULL) |
| `eventRemarks` | `station=…; quadrat=…; [no grass in quadrat;] QAQC=…` |

### Occurrence (`occurrence.csv`)

One row per real taxon per event (18 taxa), `basisOfRecord=HumanObservation`.
`occurrenceStatus` from Presence/Absence (69): **36,838 present, 4,133 absent**
(absent = taxon scored P/A 0 and Braun-Blanquet 0). Taxonomy from `Ref_Species`,
LSIDs from the cache — all 18 taxa resolved:

| Group | Taxa (occurrences) |
|---|---|
| Seagrass | *Halodule wrightii* 19,986; *Thalassia testudinum* 8,991; *Syringodium filiforme* 6,953; *Ruppia maritima* 802; *Halophila* sp. 267 |
| Macroalgae | *Caulerpa prolifera* 2,120; *Acanthophora* sp. 781; *Gracilaria* sp. 409; *Caulerpa* spp. 277; *Hypnea* 94; *Vaucheria* 63; *Caulerpa mexicana* 28; *C. sertularioides* 7; *Ulva* sp. 6; *Halymenia* sp. 2; *Halimeda incrassata* 1 |
| Cyanobacteria | *Lyngbya* sp. 161; Cyanobacteria (phylum) 23 |

`occurrenceRemarks`: `Attached` for *Vaucheria* (from `Drift_Attached`), else blank.

### MeasurementOrFact (`emof.csv`)

| ParameterID | Source | → | measurementType | Unit | Rows |
|---|---|---|---|---|---|
| 21 | Braun Blanquet Score (Score) | `sav.braun_blanquet`: midpoint cover, class + QAQC in remarks, half class range in `measurementAccuracy` | `percentCover` (seagrass, cyanobacteria) / `macroalgaeCover` (SpeciesGroup1 Macroalgae) | `Percent` | 56,637 rows → 41,906 eMoF (14,731 "No grass in quadrat" rows → event remark) |
| 69 | Presence/Absence (Y/N) | never eMoF; sets `occurrenceStatus` | — | — | 56,568 |

Braun-Blanquet conversion (verified on output, every class maps 1:1):
`0→0` (4,148), `0.1→0.1` (1,350), `0.5→0.5` (3,639), `1→2.5` (5,448),
`2→15` (9,151), `3→38` (5,873), `4→63` (4,715), `5→88` (7,582). No off-scale
values.

**Non-taxon codes** (never Occurrences):

| SpeciesID | CommonIdentifier (program code) | Routing |
|---|---|---|
| 15414 | Drift algae (`DA: Drift Macroalgae`) | event-level `macroalgaeCover`, 456 rows |
| 15413 | Drift red algae (`DR: Drift Red`) | event-level `macroalgaeCover`, 326 rows |
| 15391 | Attached algae (`AA: Attached algae`) | event-level `macroalgaeCover`, 36 rows |
| 15420 | Other green algae (`DG: Drift Green`) | event-level `macroalgaeCover`, 9 rows |
| 3681 | No grass in quadrat (`No Cover`) | event remark `no grass in quadrat` (14,721 events); no eMoF |

Their P/A (69) rows carry no extra information and produce no output row.

## 5. Keys

- `eventID` as in §3; `occurrenceID` = `<eventID>:<SpeciesID>`;
  `measurementID` = `<eventID>:S<SpeciesID>:P21`, suffixed `:n` for the
  repeated readings (§3).
- All three unique; every extension `eventID` is in `event.csv`; every
  non-blank eMoF `occurrenceID` is in `occurrence.csv` (checked).
- Keys come from source fields only; two runs give byte-identical outputs
  (checked by md5).

## 6. Exclusions and QAQC — every source row accounted for

| | Rows |
|---|---|
| Source rows | 114,491 |
| Exact duplicates removed (identical on ProgramID, LocationID, SampleDate incl. time, QuadIdentifier, SiteIdentifier, SpeciesID, ParameterID, ResultValue; first kept) | 1,286 |
| Missing/unparseable date | 0 |
| `Include != 1` | 0 |
| **Retained** (= profile `row_count`) | **113,205** |

Retained rows: parameter 21 → 41,906 eMoF + 14,731 "No grass" rows (event
remark); parameter 69 → occurrenceStatus (taxon rows) or nothing (non-taxon
rows). Matches `raw_data_profile.json`: 113,205 rows, 71 stations, 23
SpeciesIDs, 21 = 56,637 / 69 = 56,568, 1997-10-11 → 2025-09-24.

QAQC: all rows are `7Q` (BB, "no defined thresholds") or `1Q/7Q` (P/A,
"calculated by SEACAR"); informational, none excluded; kept in
`eventRemarks`/`measurementRemarks`.

## 7. Unresolved items

1. **Repeated readings**: 194 event×species×parameter keys have two readings
   that are not exact duplicates (different timestamps and/or different BB
   class). Both kept and numbered; a reviewer may want one dropped.
2. **"No grass in quadrat" vs seagrass present**: 82 no-grass events also list a
   present seagrass occurrence; 10 present occurrences have cover 0. Kept as
   recorded.
3. **14,557 events carry only the "no grass in quadrat" remark** (no
   occurrence, no eMoF). Zero seagrass cover is implied but there is no
   "Total seagrass" code, so no event-level `percentCover = 0` is fabricated.
4. **Cyanobacteria cover** (*Lyngbya*, Cyanobacteria; 184 rows) is typed
   `percentCover` by the shared rule (only SpeciesGroup1 Macroalgae becomes
   `macroalgaeCover`); `percentCover` in the EOV means seagrass cover.
5. **`Vaucheria` has `taxonRank=species`** in `Ref_Species` although it is a
   genus name; passed through as given.
6. **Drift red/green taxa**: the crosswalk shows *Acanthophora*, *Gracilaria*,
   *Halymenia*, *Hypnea* came from `DR:` (drift red) and *Ulva* from `DG:`
   codes, but `Drift_Attached` is NULL for them, so no `Drift` remark is written.
7. **`locality` fallback**: 19,390 events get a region name (Tampa Bay /
   Sarasota Bay) and 3,645 a buffered preserve name rather than a strict
   managed area (32 of 71 stations have no ManagedAreaName; 25 of those
   no buffered area either).
8. **No licence**: SEACAR's text is a no-warranty disclaimer; OBIS expects
   CC0/CC-BY/CC-BY-NC — needs a decision by the data owner.
9. **Depth / water clarity**: the program summary mentions water quality and
   clarity, but this export has only parameters 21 and 69; `verbatimDepth`
   blank.
10. Contact role for Ed Sherwood is blank in the source; set to "Point of
    contact".

## 8. Reproduction

```bash
python transformations/565/transform.py \
  --input-dir data/raw/565 \
  --output-dir transformations/565/output
```

Offline; pandas + openpyxl + the repo package; ~20 s.

## 9. Review checklist

- [ ] Grain `(station, date, QuadIdentifier)` and use of date (not time) are right for this program.
- [ ] Decide on the 194 repeated readings (§7.1) and the no-grass/seagrass conflicts (§7.2).
- [ ] `locality` fallback to buffered area / Tampa Bay / Sarasota Bay acceptable.
- [ ] Braun-Blanquet midpoints and accuracy; drift/attached algae as event-level `macroalgaeCover`.
- [ ] 4,133 absent occurrences (P/A 0) look right.
- [ ] Cyanobacteria typed `percentCover` acceptable (§7.4).
- [ ] `dataset.json`: title, institution, citation, contacts, methods; licence (§7.8).
- [ ] `profile.json`: 114,491 = 113,205 + 1,286; no warnings; no unmapped parameters.
- [ ] Then set `reviewed: true`, `reviewed_by`, `reviewed_at`.
