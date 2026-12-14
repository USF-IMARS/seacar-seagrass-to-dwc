---
dataset_id: "556"
generated_by: "claude-opus-5-5, 2026-12-11"
reviewed: false
reviewed_by: null
reviewed_at: null
---

# Transformation: SEACAR dataset 556 → Darwin Core (Event + Occurrence + eMoF)

## 1. Dataset overview

- **Dataset** `556`, *St. Andrew Bay Aquatic Preserve Seagrass Monitoring*,
  habitat Submerged Aquatic Vegetation, indicator Percent Cover.
- **Producer**: St. Andrew Bay Resource Management Association (SABRMA). The
  SEACAR program description says Linda Fitzhugh (Gulf Coast State College),
  SABRMA and community volunteers monitored "almost every fall" in St. Andrew
  Bay behind Shell Island and in West Bay (Bowl and Arm), 2000–2009.
  `report_meta.json` lists no contacts. Source:
  <https://data.florida-seacar.org/programs/details/556>.
- **Method** (program description): percent cover by seagrass species and
  drift algae in 1 m² quadrats along fixed transects.
- **Size**: 8,942 source rows → 8,942 retained → **1,180 events**,
  **3,291 occurrences**, **4,471 eMoF rows**. 2000-09-30 … 2007-11-04
  (28 sampling dates), 16 stations, lat 30.079–30.270, lon −85.850…−85.644.

## 2. Input inventory

| File | Role |
|---|---|
| `data/raw/556/SAV - 556.txt` | pipe-delimited SEACAR SAV export, 8,942 rows, 50 columns, UTF-8 BOM, `NULL` = missing. No `program_files/` folder. |
| `data/raw/556/SEACAR_Metadata.xlsx` | `Ref_Species` (taxonomy), `Ref_Parameters`, `Col_SAV`, `Ref_MethodMetadata` (program 556: QuadSize 1 m², Fixed, Quadrat level, ZeroCoverReported 1, DA_Reported 0). |
| `data/profile/556/worms_lsids.json` | offline WoRMS LSID cache (all 3 taxa resolved). |
| `data/profile/556/raw_data_profile.json`, `report_meta.json` | fetch-stage profile and program metadata (used for `dataset.json`). |

Two parameters: **24 Percent Cover** (`%`, 4,471 rows) and **69
Presence/Absence** (`Y/N`, 4,471 rows). Four SpeciesIDs: 4963 *Thalassia
testudinum*, 2795 *Halodule wrightii*, 4938 *Syringodium filiforme*, and the
non-taxon 15472 *Total seagrass*.

## 3. Sampling grain

**One Event = one quadrat (`QuadIdentifier`) on a station's transect
(`ProgramLocationID`) on a `SampleDate`.**

Evidence:
- `(ProgramLocationID, SampleDate, QuadIdentifier, SpeciesID, ParameterID)`
  is unique across all 8,942 rows — no repeats, so no `:n` measurementID
  suffixes.
- `QuadIdentifier` takes 53 values from −20 to 435 in steps of 5/10/15 m:
  distance marks along the transect, not ids unique on their own. 5–30
  quadrats per station-date (median 13.5).
- `Depth_M` is constant within each event (1 distinct value per event).
- `SiteIdentifier` equals `ProgramLocationID` everywhere; `QuadSize_m2` = 1
  everywhere; each station has one coordinate pair (transect origin).

eventID: `urn:seacar:event:556:<ProgramLocationID>:<YYYY-MM-DD>:<QuadIdentifier>`.

## 4. Mapping summary

### Event (`event.csv`, 1,180 rows) — `sav.events`

| Column | Source / value |
|---|---|
| eventDate, year, month | `SampleDate` (real field dates, Jun–Nov) |
| samplingProtocol | percent-cover quadrat; 1 m × 1 m quadrats at marked distances along fixed transects |
| sampleSizeValue / Unit | `QuadSize_m2` = 1 / `square metre` |
| habitat | `Habitat` |
| decimalLatitude/Longitude | `OriginalLatitude/Longitude` (station, not quadrat), `WGS84` |
| locality | `ManagedAreaName` without the id prefix; **when NULL** (see below) `ManagedAreaName_Buff`, else `West Bay, St. Andrew Bay` |
| verbatimDepth | `Depth_M` (m); blank for 37 events where it is NULL |
| eventRemarks | `station=…; quadrat=<metre mark>; QAQC=1Q/7Q,6Q` |

**Locality quirk** (`fill_locality` in `transform.py`): `ManagedAreaName` is
NULL for stations S1, S2, S3, S4, S9 and all six WB stations. S1–S4/S9 lie in
SEACAR's buffered St. Andrews Aquatic Preserve (`ManagedAreaName_Buff`), so
they get `St. Andrews Aquatic Preserve`; the WB stations are outside even the
buffer, and the program description places them in West Bay, so they get
`West Bay, St. Andrew Bay`. Result: 545 events St. Andrews Aquatic Preserve,
635 West Bay.

### Occurrence (`occurrence.csv`, 3,291 rows) — `sav.occurrences`

One row per real taxon per event (3 seagrasses). Taxonomy from `Ref_Species`,
LSIDs from the cache (all resolved: 374720, 208925, 374715). `occurrenceStatus`
from parameter 69: `present` 1,208, `absent` 2,083. Parameter 69 is SEACAR
calculated (flag 1Q) and agrees exactly with cover (> 0 ⇔ 1) in all 4,471
pairs. `occurrenceRemarks` blank (`Drift_Attached` all NULL).

| Taxon | present | absent |
|---|---|---|
| *Thalassia testudinum* | 612 | 568 |
| *Halodule wrightii* | 540 | 640 |
| *Syringodium filiforme* | 56 | 875 |

*Total seagrass* (15472) is non-taxon: no Occurrence; its 1,180 presence rows
create nothing (its cover row carries the fact).

### eMoF (`emof.csv`, 4,471 rows)

| ParameterID | measurementType | Unit | Mapping |
|---|---|---|---|
| 24 Percent Cover | `percentCover` | `Percent` | `sav.percent_cover`, value as reported (0–100). Occurrence-level for the 3 taxa (3,291 rows); event-level for *Total seagrass* (1,180 rows, `measurementRemarks` starts `Total seagrass`). measurementMethod `numeric percent-cover estimate per 1 square metre quadrat`; no `measurementAccuracy` (none stated). |
| 69 Presence/Absence | — | — | Never eMoF; sets `occurrenceStatus`. |

No Braun-Blanquet data and no macroalgae in this export, so no midpoint
conversion and no `macroalgaeCover`. `measurementRemarks` holds the QAQC flag
(`6Q - Within threshold tolerance` on every cover row).

## 5. Keys

- `eventID` = `urn:seacar:event:556:<ProgramLocationID>:<date>:<QuadIdentifier>`
- `occurrenceID` = `<eventID>:<SpeciesID>`
- `measurementID` = `<eventID>:S<SpeciesID>:P24`

Checked after the run: all three unique; every extension eventID is in
`event.csv`; every non-blank eMoF occurrenceID is in `occurrence.csv`.

## 6. Exclusions and QAQC

| Step | Rows |
|---|---|
| Source rows | 8,942 |
| Missing/unparseable date | 0 |
| Exact duplicates | 0 |
| `Include != 1` | 0 |
| Retained | 8,942 |

Every retained row is represented: 4,471 cover rows → 4,471 eMoF rows;
4,471 presence rows → 3,291 occurrences + 1,180 *Total seagrass* presence rows
that by design create no record. `profile.json` shows no unmapped parameters
and no warnings.

QAQC: `1Q/7Q` (calculated by SEACAR / no thresholds) on all presence rows,
`6Q` (within tolerance) on all cover rows. Both appear in `eventRemarks`.

## 7. Unresolved items

1. **Total vs species cover.** Species covers are independent estimates (sum
   > 100 in 148 quadrats). In 35 quadrats total seagrass > 0 while all
   species are 0, and in 3 the reverse. Published as reported; check in QC
   or with the program.
2. **Syringodium not recorded** at the WB stations on 2000-10-28, 2001-11-03
   and 2002-10-12 (249 quadrats). No rows exist, so no Occurrence (neither
   present nor absent) is written for it there.
3. **Locality fill** for NULL `ManagedAreaName` (section 4) — the West Bay
   name comes from the program description, not a SEACAR column.
4. **Coordinates** are per station (transect origin); quadrats lie up to
   ~435 m along the transect, but no bearing is given, so no
   `coordinateUncertaintyInMeters` is set.
5. **`Grid_n` = 100** appears only on the presence/absence rows (NULL on
   cover rows) and is not in `Ref_MethodMetadata`; not used. If quadrats were
   subdivided into 100 cells, the method could be stated more precisely.
6. **People.** The program names Linda Fitzhugh and volunteers, but not per
   record, so `recordedBy`/`measurementDeterminedBy` stay blank. She is put
   in `dataset.json` contacts without email (report_meta has no contacts).
7. **Organization name**: `report_meta` says "Resource *Management*
   Association", the program summary "Resource *Monitoring* Association";
   the citation's spelling (Management) is used.
8. **Date range**: summary says 2000–2009, the export ends 2007-11-04.
9. **Licence**: SEACAR's no-warranty statement only; no CC licence stated.
   OBIS needs one — choose with the data owner.
10. Drift algae, DO, pH and salinity mentioned in the program methods are not
   in the export.

## 8. Reproduction

```bash
python transformations/556/transform.py \
  --input-dir data/raw/556 \
  --output-dir transformations/556/output
```

Offline; deterministic (keys from source fields, sorted output).

## 9. Review checklist

- [ ] Event grain (station × date × transect metre mark) matches the field protocol.
- [ ] Locality fill for the 11 stations with NULL ManagedAreaName is acceptable.
- [ ] Percent cover is a numeric estimate per 1 m² quadrat (not a grid count) — method text ok.
- [ ] Total-vs-species inconsistencies (item 1) acceptable to publish as reported.
- [ ] Contact (Linda Fitzhugh) and organization spelling are right.
- [ ] Licence decided with the data owner.
- [ ] `profile.json`: 8,942 rows retained, no exclusions, no warnings.
