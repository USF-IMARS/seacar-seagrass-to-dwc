---
dataset_id: "10001"
generated_by: "claude-opus-5-5, 2026-12-11"
reviewed: false
reviewed_by: null
reviewed_at: null
---

# Transformation: SEACAR dataset 10001 → Darwin Core (Event + Occurrence + eMoF)

**Loxahatchee River District Landscape-Scale Seagrass Mapping Area**: Loxahatchee
River District (LRD), Wildpine Ecological Laboratory. The contract is in
`docs/dwc-target.md`, the shared steps in `src/seacar_seagrass_to_dwc/sav.py`, and
this dataset's choices in `transform.py` (this directory). **Not human-reviewed.**

## 1. Dataset overview

This is a landscape-scale random-point survey of the Loxahatchee River estuary,
done while snorkeling. At each point a 9 m² collapsible quadrat, a 3 × 3 grid of
1 m² cells, was read for seagrass presence or absence in each cell. SEACAR
reports two values per taxon per point: **Percent Occurrence** (ParameterID 70,
the % of the 9 cells occupied, so values are k/9 × 100) and **Presence/Absence**
(ParameterID 69).

- The export has 19,632 source rows and 1,636 `ProgramLocationID`s, with one
  date each over 23 dates from 2007-04-10 to 2007-10-08. **Only the 2007 survey is
  in the export.** The program text also mentions 2010, 2018 and 2022 surveys
  (density classes, depth, Modified Braun-Blanquet).
- There are 6 SpeciesIDs: *Halodule wrightii*, *Halophila decipiens*,
  *H. johnsonii*, *Syringodium filiforme*, *Thalassia testudinum*, and the
  non-taxon code Total seagrass (15472).
- Output: **1,077 events, 5,385 occurrences (1,528 present / 3,857 absent),
  6,462 eMoF rows** (5,385 occurrence-level and 1,077 event-level Total seagrass).

## 2. Input inventory

| File | Use |
|---|---|
| `data/raw/10001/SAV - 10001.txt` | pipe-delimited SEACAR export with 50 columns and 19,632 rows (13 MB, read whole) |
| `data/raw/10001/SEACAR_Metadata.xlsx` | `Ref_Species` (taxonomy), `Col_SAV` |
| `data/profile/10001/worms_lsids.json` | offline WoRMS LSID cache; all five taxa resolve |
| `data/profile/10001/raw_data_profile.json`, `report_meta.json` | counts, parameters, QAQC, and citation/contacts/methods |

There is no `program_files/` folder.

## 3. Sampling grain

One Event is one sampling point (`ProgramLocationID`) on one date:
`urn:seacar:event:10001:<ProgramLocationID>:<SampleDate>`.

Evidence:

- `QuadIdentifier`, `SiteIdentifier` and `Depth_M` are NULL in every row.
- Each `ProgramLocationID` has exactly one date and exactly 12 rows (6 codes × 2
  parameters).
- (point, date, SpeciesID, ParameterID) is unique.
- `QuadSize_m2` = 9 and `Grid_n` = 9 throughout.

The usual quadrat key has no sample part here, so `transform.py` strips the
trailing `:` from the eventID.

**Relabelled copies.** Station IDs encode area and survey year
(`CB2007-0547`, `CB2018-0266`, `SWF2022-0020`), but every row is dated 2007.
All 560 points labelled 2018/2022 sit at the exact coordinates of a 2007-labelled
point with the same number, on the same date. For 559 of them every one of the
12 readings is identical to the 2007 point. These look like later-survey station
lists joined to the 2007 data, not real observations. `drop_relabelled_copies`
removes them (6,708 rows) and keeps the 2007 point. The one exception,
**NWF2018-0122**, differs from NWF2007-0122 for *H. wrightii* and Total seagrass
(100 vs 0). Both are kept as separate events, and this is warned in `profile.json`.
Result: 1,076 points labelled 2007 + NWF2018-0122 = 1,077 events.

## 4. Mapping summary

### Event (`sav.events`)

| DwC | Source / value |
|---|---|
| eventDate, year, month | `SampleDate` |
| samplingProtocol | fixed text: random point survey, 9 m² quadrat of nine 1 m² cells, percent occurrence + presence/absence |
| sampleSizeValue / Unit | `QuadSize_m2` = 9 / `square metre` |
| habitat | `Submerged Aquatic Vegetation` |
| decimalLatitude/Longitude, geodeticDatum | `OriginalLatitude/Longitude` and `WGS84` on all events (26.943–26.970 N, 80.125–80.078 W) |
| locality | `ManagedAreaName` without its id prefix (Loxahatchee River-Lake Worth Creek Aquatic Preserve); **blank for 15 events** where the source has NULL |
| verbatimDepth | blank (no `Depth_M`) |
| eventRemarks | `station=<ProgramLocationID>; QAQC=1Q/7Q,6Q` |

### Occurrence (`sav.occurrences`)

There is one row per real taxon per event, with `basisOfRecord` `HumanObservation`.
`occurrenceStatus` comes from Presence/Absence (1 → present, 0 → absent). Every
taxon has a P/A value per event, and P/A agrees with Percent Occurrence in all
9,816 source pairs (P = 1 ⇔ PO > 0). Taxonomy comes from `Ref_Species` and LSIDs
from the cache.

| SpeciesID | scientificName | LSID | present / absent |
|---|---|---|---|
| 2795 | Halodule wrightii | taxname:208925 | 546 / 531 |
| 2796 | Halophila decipiens | taxname:145713 | 122 / 955 |
| 5263 | Halophila johnsonii | taxname:374724 | 771 / 306 |
| 4938 | Syringodium filiforme | taxname:374715 | 47 / 1,030 |
| 4963 | Thalassia testudinum | taxname:374720 | 42 / 1,035 |

Total seagrass (15472) is a non-taxon code and creates no occurrence. Its P/A
rows (1,077) add no record.

### eMoF (`sav.measurements` + `percent_occurrence` in `transform.py`)

| ParameterID | Name (units) | measurementType | Unit | Method / remarks |
|---|---|---|---|---|
| 70 | Percent Occurrence (%) | `percentOccurrence` | `Percent` | "percent occurrence: percentage of the 9 grid cells (1 m2 each) of a 9 m2 quadrat in which the taxon occurs; value as reported". Remarks hold the QAQC flag, plus `Total seagrass` for the event-level fact |
| 69 | Presence/Absence (Y/N) | — | — | never eMoF; sets `occurrenceStatus` |

Values are passed through as reported (e.g. `55.55555555` = 5/9). Total
seagrass is > 0 in 850 events and 0 in 227. There is no `measurementAccuracy`,
and no `recordedBy`/`identifiedBy`/`measurementDeterminedBy` because the source
names no people.

## 5. Keys

- `eventID` is as in §3. `occurrenceID` = `<eventID>:<SpeciesID>`.
  `measurementID` = `<eventID>:S<SpeciesID>:P70`. All are derived from source
  fields, so they stay stable across reruns. No numbered repeats occur.
- Verified: all three IDs are unique. Every extension `eventID` is in
  `event.csv`, every non-blank eMoF `occurrenceID` is in `occurrence.csv`, and
  the headers match `contract.py`.

## 6. Exclusions and QAQC

| Reason | Rows |
|---|---|
| missing/unparseable date | 0 |
| exact duplicate source rows | 0 |
| `Include != 1` | 0 |
| relabelled copy of a 2007 point (559 IDs: 278 labelled 2018, 281 labelled 2022) | 6,708 |

19,632 = 12,924 retained + 6,708 excluded. The 6,462 retained parameter-70 rows
become 6,462 eMoF rows (1:1). The 6,462 retained parameter-69 rows give the
occurrenceStatus of 5,385 occurrences, plus 1,077 Total seagrass rows that add
no record. QAQC: every P/A row is `1Q/7Q` (calculated by SEACAR, no thresholds)
and every PO row is `6Q` (within tolerance). The flags are in `eventRemarks` and
`measurementRemarks`.

## 7. Unresolved items

1. **Relabelled copies.** Dropping the 2018/2022-labelled points assumes they
   are SEACAR join artefacts. If LRD confirms they are real later surveys whose
   dates and values were lost, the export itself is wrong and only the provider
   can fix it. NWF2018-0122 vs NWF2007-0122 (same place and date, conflicting
   values) needs the provider's answer.
2. **percentOccurrence vs percentCover.** Cell frequency in a 9-cell grid is not
   areal cover. It is kept as `percentOccurrence`, which is outside the GOOS EOV
   vocabulary and has no NERC P01 id, matching LRD dataset 3017 and dataset 3015.
3. **Total seagrass < the highest single species** in 3 events (CB2007-0571,
   ERR2007-0020, SWF2007-0035; e.g. 55.6 vs 100). This is kept as reported.
4. **Locality** is blank for 15 events (no managed area in the source). There is
   no depth.
5. **Licence**: SEACAR's text is a no-warranty disclaimer, not a CC licence, and
   OBIS needs one. This has to be settled with LRD.
6. The 2010/2018/2022 surveys (density classes, depth, Modified Braun-Blanquet)
   in the program description are not in the export.

## 8. Reproduce

```bash
python transformations/10001/transform.py \
  --input-dir data/raw/10001 \
  --output-dir transformations/10001/output
```

The run is offline and deterministic and takes a few seconds.

## 9. Review checklist

- [ ] Agree that 2018/2022-labelled points are copies and can be dropped (§3, §7.1).
- [ ] Decide on NWF2018-0122.
- [ ] Agree with `percentOccurrence` (not `percentCover`) for parameter 70.
- [ ] Grain (one event per point and date, no quadrat id) is acceptable.
- [ ] Blank locality for 15 events is acceptable.
- [ ] Licence chosen with the data provider.
- [ ] Spot-check a few points in `output/*.csv` against the raw export.
