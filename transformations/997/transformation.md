---
dataset_id: "997"
generated_by: "Claude Opus 5.5, 2026-12-11"
reviewed: false
reviewed_by: null
reviewed_at: null
---

# Transformation: SEACAR dataset 997 → Darwin Core (Event + Occurrence + eMoF)

`transform.py` is deterministic and offline. It is built on the shared
module `seacar_seagrass_to_dwc.sav`. It reads `data/raw/997/` and the WoRMS
cache `data/profile/997/worms_lsids.json`, and writes
`output/{event,occurrence,emof}.csv`, `output/dataset.json` and
`output/profile.json`. The contract is `docs/dwc-target.md`. This file has
**not been human-reviewed**; see §9.

## 1. Dataset overview

- **Apalachicola Bay Ephemeral SAV Monitoring** (SEACAR program 997), run by
  FDEP RCP and the Apalachicola NERR. Contact: Jenna Harper. Source:
  <https://data.florida-seacar.org/programs/details/997>.
- Runs 2003-04-21 to 2004-08-19, with 15 sampling dates. There are 4 fixed
  stations: EB1, EB2, EB3 in East Bay and AP4 in Apalachicola Bay. All are in
  Apalachicola Bay AP / Apalachicola NERR.
- The plants are a low-salinity SAV community: *Najas*, *Vallisneria*,
  *Potamogeton*, *Zannichellia*, *Ruppia*, *Chara* and others. Each taxon in
  a quadrat has a Braun-Blanquet class, a numeric percent cover and a
  presence/absence value.

## 2. Input inventory

| File | Use |
|---|---|
| `data/raw/997/SAV - 997.txt` | 1,526 rows, 50 standard SEACAR SAV columns, pipe-delimited |
| `data/raw/997/SEACAR_Metadata.xlsx` | `Ref_Species` (taxonomy), `Ref_MethodMetadata` (quadrat sizes: 1 m² at EB2/EB3, 0.25 m² at EB1/AP4) |
| `data/profile/997/worms_lsids.json` | Pre-resolved WoRMS LSIDs. No network access. |
| `data/profile/997/raw_data_profile.json` | Fetch profile. **Its `row_count` (1,315) is lower than the file (1,526)**; see §7. |

There are no `program_files/` or other subfolders.

## 3. Sampling grain (with evidence)

**One event is one quadrat, at one site of one station, on one date:**
`urn:seacar:event:997:<ProgramLocationID>:<date>:<SiteIdentifier>:<QuadIdentifier>`.

- The default SEACAR key `(ProgramLocationID, SampleDate, QuadIdentifier)`
  is **not unique** here. Quadrat numbers restart at each lettered site.
  Of the 206 station/date/quadrat keys, 121 span 2 or 3 sites. Adding
  `SiteIdentifier` gives 332 groups.
- Inside each of these groups, `QuadSize_m2` and the coordinates are
  constant. Coordinates are per station, so all sites of a station share one
  point.
- With this key, each SpeciesID × ParameterID appears once per event, with
  two exceptions (§6).
- Implementation: `add_site_quadrat()` adds `_sample = SiteIdentifier:QuadIdentifier`,
  and `sav.prepare(sample_columns=["_sample"])` uses it.

## 4. Mapping summary

### 4.1 Tables

| Output | Source | Rows |
|---|---|---|
| `event.csv` | one per grain group (§3) | 332 |
| `occurrence.csv` | one per real taxon per event | 420 (416 present, 4 absent) |
| `emof.csv` | one per parameter 21/24 value, excluding "No grass in quadrat" | 972 |

Event fields:
- `eventDate`, `year`, `month` come from `SampleDate`.
- `sampleSizeValue` is `QuadSize_m2` (1 or 0.25), with unit `square metre`.
- `habitat` is `Submerged Aquatic Vegetation`.
- Coordinates are `OriginalLatitude`/`OriginalLongitude`, with datum `WGS84`.
- `locality` is the managed-area names without their id prefixes.
- `verbatimDepth` is blank because `Depth_M` is always NULL.
- `eventRemarks` holds `station=…; site=…; quadrat=…`, then `no grass in
  quadrat` when that code is present, then the QAQC codes.

### 4.2 Parameters (every ParameterID mapped; `unmapped` is empty)

| ParameterID | Name | Rows | → | Unit | Method / notes |
|---|---|---|---|---|---|
| 21 | Braun Blanquet Score | 496 | `percentCover` / `macroalgaeCover` | Percent | `sav.braun_blanquet`. The class midpoint, with the raw class in `measurementRemarks` and half the class range in `measurementAccuracy`. The values (0, 0.5, 1–5) are all on the scale, so no value is left blank. |
| 24 | Percent Cover | 516 | `percentCover` / `macroalgaeCover` / `bareSubstrateCover` | Percent | Numeric percent cover as reported (`numeric percent-cover estimate per quadrat`). |
| 69 | Presence/Absence | 514 | not an eMoF row | — | Sets `occurrenceStatus` (`0` → absent, `1` → present). Ignored for non-taxon codes. |

`macroalgaeCover` is used when SEACAR `SpeciesGroup1` = Macroalgae. That
covers *Chara*, *Hydrilla*, Drift/Brown/Filamentous algae. Everything else is
`percentCover`.

**Dataset quirk:** `Bare substrate` (5114, group "Substrate") has a percent
cover. An event-level `percentCover` would read as total seagrass cover, so
the small `percent_cover()` wrapper in `transform.py` gives it the camelCase
type `bareSubstrateCover`. That gives 15 rows. The archive build has no NERC
id for this type, so its `measurementTypeID` will be blank.

Both cover parameters are kept for every taxon. Each occurrence usually has
two cover facts, one per parameter (`…:P21` and `…:P24`), and the two
methods appear in `measurementMethod`. They do not always agree. For example,
BB 5 has a midpoint of 88%, while the numeric value is 100%.

### 4.3 Taxonomy

Names and ranks come from `Ref_Species`; `scientificNameID` comes from
the cache (`sav.occurrences`).

| SpeciesID | Name | Occ. | LSID |
|---|---|---|---|
| 3631 | *Najas guadalupensis* | 149 | **none in cache** |
| 5157 | *Vallisneria americana* | 87 | **none in cache** |
| 15229 | *Potamogeton pusillus* | 59 | 593116 |
| 5242 | *Zannichellia palustris* | 51 | 416222 |
| 1798 | *Chara* spp. (genus) | 34 | 394626 |
| 4439 | *Ruppia maritima* | 26 | 234031 |
| 1750 | *Ceratophyllum demersum* | 4 | 416204 |
| 2921 | *Hydrilla verticillata* | 3 | 594785 |
| 15230 | *Salvinia* spp. (genus) | 3 | 1492472 |
| 15228 | *Juncus* spp. (genus) | 2 | 394965 |
| 14364 | Typhaceae (family; higher-rank code) | 2 | 1415741 |

**Non-taxon codes are never Occurrences:**

| Code | Rows | Routing |
|---|---|---|
| 3681 No grass in quadrat | 60 | Becomes `no grass in quadrat` in `eventRemarks` (20 events). Its 21/24/69 rows (all 0) do not become eMoF. |
| 15414 Drift algae | 104 | Event-level `macroalgaeCover` (70), with remark `Drift algae` |
| 15396 Brown algae | 54 | Event-level `macroalgaeCover` (36), with remark `Brown algae` |
| 15419 Filamentous algae | 21 | Event-level `macroalgaeCover` (14), with remark `Filamentous algae` |
| 5114 Bare substrate | 30 | Event-level `bareSubstrateCover` (15) |

Presence/Absence rows for non-taxon codes are counted as retained but do
not produce output, because there is no Occurrence to carry them.

## 5. Keys

- `eventID`: `urn:seacar:event:997:<station>:<YYYY-MM-DD>:<site>:<quadrat>`
- `occurrenceID`: `<eventID>:<SpeciesID>`
- `measurementID`: `<eventID>:S<SpeciesID>:P<ParameterID>`. Repeats get a
  suffix `:1`/`:2`, ordered by value and then RowID.

All keys come from source fields, so they are stable across reruns. I
verified that they are unique and that every extension `eventID` and every
non-blank eMoF `occurrenceID` resolves.

## 6. Exclusions and QAQC: all 1,526 rows accounted for

| Step | Rows |
|---|---|
| Missing/unparseable date | 0 |
| Exact duplicates (`sav.DEDUPE_KEY`) | 0 |
| `Include != 1` | 0 |
| **Retained** | **1,526** (24: 516, 21: 496, 69: 514) |

The retained rows all appear in the output:

- **Parameters 21/24**: 1,012 rows. 40 are "No grass" rows, which become an
  event remark, and the other 972 become eMoF rows.
- **Parameter 69**: 514 rows. 420 set the status of a real-taxon
  occurrence. 94 are non-taxon rows with no output.

Every occurrence has a P/A row, so no status is blank. The 4 `absent`
occurrences all have cover 0.

- **Conflicting repeats**, kept and numbered with the note "duplicate source
  row n of 2":
  - AP4 2003-06-13 AP4_A q11 *Vallisneria*: BB 1/3 and 5%/40%.
  - EB2 2003-06-12 EB2_B q3 Drift algae: BB 4/5 and 75%/80%.
- **QAQC**: no rows are excluded. The flag goes in `measurementRemarks`, and
  the event's codes go in `eventRemarks`:
  - `6Q`: within threshold (on parameter 24)
  - `7Q`: no thresholds (on parameter 21)
  - `1Q/7Q`: calculated by SEACAR (on parameter 69)

## 7. Unresolved items

1. **Profile vs file row count.** `raw_data_profile.json` says 1,315 rows
   (24: 485, 21: 435, 69: 395), but `SAV - 997.txt` has 1,526 rows
   (516/496/514). The date range, stations and species match. Re-run the
   fetch profile, or confirm that the export on disk is the intended one.
2. **No WoRMS LSID** for *Najas guadalupensis* and *Vallisneria americana*
   (cache value `null`), so `scientificNameID` is blank on 236 occurrences.
   Both are freshwater plants that may not be in WoRMS. Consider adding
   another authority in the shared pipeline.
3. **SEACAR species groups drive `measurementType`.** *Hydrilla verticillata*
   (a vascular plant) is grouped as Macroalgae, so it gets
   `macroalgaeCover`. *Najas*, *Vallisneria*, *Potamogeton*, *Zannichellia*,
   *Ceratophyllum*, *Salvinia*, and the emergent *Juncus* and Typhaceae all
   get `percentCover`, which the EOV defines as seagrass cover. I left this
   as SEACAR has it rather than reclassifying.
4. **Two cover parameters per taxon.** Both are kept as separate eMoF rows
   with distinct methods, and I did not reconcile them. A consumer that sums
   `percentCover` per occurrence would count cover twice. The method field
   tells the two apart.
5. **`bareSubstrateCover`** is a local type with no NERC P01 id.
6. **No licence.** SEACAR gives a no-warranty disclaimer, not a CC licence.
   The publisher must choose CC0, CC-BY or CC-BY-NC before OBIS/GBIF
   publication.
7. **Program methods** list "transects, quadrats, cores, YSI meters", but
   the export has only quadrat cover. Transect layout, cores and water
   quality are not in this export.
8. Coordinates are one point per station. Sites (A–E) share that point and
   have no coordinate uncertainty given.
9. No observer names in the source, so `recordedBy`, `identifiedBy` and
   `measurementDeterminedBy` are omitted.

## 8. Reproduction

```bash
python transformations/997/transform.py \
  --input-dir data/raw/997 \
  --output-dir transformations/997/output
# 1526 source rows -> 332 events, 420 occurrences, 972 measurements; 1 warning(s)
```

## 9. Review checklist

- [ ] Confirm that the site+quadrat grain matches the field design: quadrats
      are numbered within each lettered site.
- [ ] Resolve the 1,315 vs 1,526 row discrepancy with the fetch profile.
- [ ] Decide whether to keep both cover parameters, or publish only one.
- [ ] Accept or change the `bareSubstrateCover` type and the SEACAR-group
      `macroalgaeCover` for *Hydrilla*.
- [ ] Check the two conflicting-repeat quadrats (§6) against the field
      sheets, if available.
- [ ] Check the LSID gaps (*Najas guadalupensis*, *Vallisneria americana*).
- [ ] Choose a data licence.
- [ ] Spot-check a few events in `event.csv`/`emof.csv` against the raw export.
