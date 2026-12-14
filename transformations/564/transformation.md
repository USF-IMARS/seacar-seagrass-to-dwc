---
dataset_id: "564"
generated_by: "claude-opus-5-5, 2026-12-11"
reviewed: false
reviewed_by: null
reviewed_at: null
---

# Transformation: SEACAR dataset 564 → Darwin Core (Event + Occurrence + eMoF)

Deterministic, offline mapping built on `seacar_seagrass_to_dwc.sav`.
`transform.py` reads only `data/raw/564/` and the WoRMS cache
`data/profile/564/worms_lsids.json`, and writes
`output/{event,occurrence,emof}.csv`, `output/dataset.json` and
`output/profile.json`. Contract: `docs/dwc-target.md`. **Not human-reviewed.**

## 1. Dataset overview

- **Western Pinellas County Seagrass Monitoring**, SEACAR program 564, habitat
  Submerged Aquatic Vegetation, indicator Percent Cover.
- **Producer**: Pinellas County, Department of Environmental Management; Tampa
  Bay Estuary Program (TBEP). Contacts: Sarah Nappier, Nicole Bradshaw
  (Pinellas County). Source: <https://data.florida-seacar.org/programs/details/564>.
- **Method** (program metadata): 30 m transects laid roughly north–south; at
  0, 5, 10, 15, 20, 25 and 30 m a 0.25 m² quadrat is read for species present
  and visual % cover (plus depth, epiphytes, sediment — only cover and depth
  are in the export). Randomized transects in Clearwater Harbor / St. Joseph
  Sound since 2006; fixed transects in Boca Ciega Bay and Feather Sound.
  Shoot counts, blade lengths, Hydrolab and Secchi data are **not** in this
  export.
- **Size**: 20,194 source rows (all retained) → **3,125 events**, **5,598
  occurrences** (2,639 present / 2,959 absent), **10,128 eMoF rows** (5,646
  occurrence-level, 4,482 event-level). 508 stations, 2011-09-28 → 2019-12-31.

## 2. Input inventory

| File | Use |
|---|---|
| `data/raw/564/SAV - 564.txt` | Pipe-delimited SEACAR SAV export, 50 columns, 20,194 rows, `ExportVersion 2026-09-03`. All rows read. |
| `data/raw/564/SEACAR_Metadata.xlsx` | `Ref_Species` (taxonomy via `taxonomy.load_species_reference`); `Col_SAV`, `Ref_MethodMetadata` (program 564: QuadSize 0.25, SurveyMethod "Exception" — fixed/random by area & era) consulted. |
| `data/profile/564/worms_lsids.json` | Pre-resolved name → WoRMS LSID cache (offline). |
| `data/profile/564/raw_data_profile.json` | Ground truth for counts, species and parameter lists. |

No `program_files/` subfolder exists.

## 3. Sampling grain

**One event = one quadrat (`QuadIdentifier`) at one station
(`ProgramLocationID`) on one date** — the standard SEACAR grain.

Evidence:
- Each `ProgramLocationID` is one transect: 505 of 508 stations are visited on
  a single date (station names embed the year, e.g. `W1-18-16`,
  `SG-W2-03-13`); `SiteIdentifier == ProgramLocationID` always.
- `QuadIdentifier` is the transect metre mark `0,5,10,15,20,25,30` on 99.8 %
  of rows; `QuadSize_m2 = 0.25`, `ReportingLevel = Quadrat` throughout.
- On this grain each (SpeciesID, ParameterID) occurs once, **except 89
  percent-cover rows** in two 2019 groups (see §6): those keep one event and
  their readings are numbered `:1`, `:2`, … in `measurementID`.
- Depth is constant within 3,106 of 3,125 events; the first non-null value is
  used.

## 4. Mapping summary

### Event (`event.csv`, `sav.events` + one quirk)

| Field | Source |
|---|---|
| `eventID` | `urn:seacar:event:564:<ProgramLocationID>:<SampleDate>:<QuadIdentifier>` |
| `eventDate`/`year`/`month` | `SampleDate` (date only) |
| `samplingProtocol` | Constant: visual percent-cover 0.25 m² quadrat at 5 m intervals on a 30 m transect |
| `sampleSizeValue`/`Unit` | `QuadSize_m2` = 0.25 / `square metre` |
| `habitat` | `Habitat` |
| `decimalLatitude/Longitude`, `geodeticDatum` | `OriginalLatitude/Longitude`, WGS84 (all events have coordinates) |
| `locality` | `ManagedAreaName` without `NN - ` prefixes (blank for 7 events at station `W1-07-16`, which SEACAR places outside any managed area) |
| `verbatimDepth` | **`Depth_M / 100`** (see quirk below); blank for 566 events with no depth |
| `eventRemarks` | `station=…; quadrat=…; QAQC=<flags>; depth converted from cm` |

**Quirk — depth units.** `Col_SAV` defines `Depth_M` as metres, but the values
are plainly centimetres (median 145, max 400, e.g. 124 at a seagrass quadrat
in Clearwater Harbor). `depth_in_metres()` divides by 100 and notes it in
`eventRemarks`. No vertical datum is stated.

### Occurrence (`occurrence.csv`, `sav.occurrences`)

One row per real taxon per event; `occurrenceStatus` from Presence/Absence
(ParameterID 69). All occurrences have a status (no blanks).

| SpeciesID | Taxon | Rank | LSID | present / absent |
|---|---|---|---|---|
| 2795 | *Halodule wrightii* | species | 208925 | 810 / 570 |
| 4439 | *Ruppia maritima* | species | 234031 | 0 / 429 |
| 4938 | *Syringodium filiforme* | species | 374715 | 925 / 541 |
| 4963 | *Thalassia testudinum* | species | 374720 | 878 / 565 |
| 5574 | *Halophila sp.* | genus | 468368 | 14 / 426 |
| 15045 | *Caulerpa* | genus | 143816 | 12 / 428 |

All six taxa resolve to a WoRMS LSID; classification and vernacular names come
from `Ref_Species`. `occurrenceRemarks` is blank (no Drift/Attached values on
real taxa).

### Non-taxon codes (event-level facts, never Occurrences)

| SpeciesID | CommonIdentifier | SpeciesGroup1 | eMoF |
|---|---|---|---|
| 15474 | Total SAV | Total SAV | `percentCover` (3,118) |
| 15414 | Drift algae | Macroalgae | `macroalgaeCover` (499) |
| 15391 | Attached algae | Macroalgae | `macroalgaeCover` (430) |
| 15456 | Rhizophytic algae | Macroalgae | `macroalgaeCover` (435) |

The CommonIdentifier is the first item of `measurementRemarks`. Their
Presence/Absence rows set nothing (there is no Occurrence to attach them to).
None of these codes is a higher-rank taxon by the `taxonomy.higher_rank_taxon`
rule (profile `non_taxon_species` lists exactly these four).

### Parameters

| ParameterID | Name (units) | Rows | Mapping |
|---|---|---|---|
| 24 | Percent Cover (%) | 10,128 | `percentCover` (seagrass taxa, Total SAV) / `macroalgaeCover` (Caulerpa, algae codes), unit `Percent`, value as reported, `measurementMethod` "visual numeric percent-cover estimate per 0.25 square metre quadrat"; QAQC flag in `measurementRemarks`. No `measurementAccuracy` (none stated). |
| 69 | Presence/Absence (Y/N) | 10,066 | Not an eMoF row; `1` → present, `0` → absent on real taxa. SEACAR computed it from cover (QAQC `1Q`). |

`recordedBy`, `identifiedBy`, `measurementDeterminedBy` are omitted — the
export names no observers. `measurementDeterminedDate` is left to the archive
build (= `eventDate`).

## 5. Keys

- `eventID` as above; `occurrenceID = <eventID>:<SpeciesID>`;
  `measurementID = <eventID>:S<SpeciesID>:P24`, with `:n` appended when several
  source rows share it (89 rows in 27 IDs; numbered by value then RowID and
  remarked `repeated quadrat reading n of N`).
- All derived from source fields; verified unique, and every extension
  `eventID` / eMoF `occurrenceID` resolves.

## 6. Exclusions and QAQC

All 20,194 source rows are accounted for: 10,128 percent-cover rows → 10,128
eMoF rows; 10,066 Presence/Absence rows → `occurrenceStatus` (real taxa) or
unused (non-taxon codes). `profile.json` exclusions are all zero: no missing
dates, no exact duplicates, `Include = 1` on every row.

QAQC flags: `6Q` (within tolerance) 10,084; `1Q/7Q` (calculated by SEACAR, no
thresholds; = the Presence/Absence rows) 10,066; `6Q/17Q` (above the 99.9 %
quantile) 44 — Total SAV 101–180 % (43 rows) and one Drift algae 590 %. These
are kept **as reported** with the flag in `measurementRemarks`.

Repeated readings within one quadrat key (89 cover rows, kept and numbered):
- Station `W3`, 2019-03-10 and 2019-09-10 — readings from several transects
  appear collapsed onto a single station name (different depths per row).
- Feather Sound `FD-01-19`…`FD-08-19`, Oct 2019 — `QuadIdentifier` equals the
  station number (1–8) instead of a metre mark, so all quadrats of the
  transect share one event.

## 7. Unresolved items

1. **Depth unit**: converted cm → m on the evidence of the values; the
   column dictionary says metres. Confirm with Pinellas County.
2. **Cover > 100 %** (44 rows, flag 17Q): kept as reported. Total SAV may be
   summed over species (canopy overlap); Drift algae 590 is likely a typo
   for 59 or 90 — not corrected.
3. **Collapsed quadrats** at `W3` (2019) and `FD-0x-19`: quadrat positions
   cannot be recovered; readings sit under one event and are numbered.
4. **Suspicious 2019 dates**: `2019-03-10`, `2019-11-10` and `2019-12-31`
   (730 rows, 30 stations) fall outside the program's Aug–Oct season and may
   be day/month swaps or placeholders. Left as given.
5. **Coverage gap**: the export holds 2011–2019 only, while the program runs
   from 1998; 2014 has just 60 events and 2013 stations carry an `SG-` prefix
   with depth almost always missing. Boca Ciega Bay fixed transects are nearly
   absent (only 7 events in Boca Ciega Bay AP).
6. **Licence**: SEACAR's text is a no-warranty disclaimer, not a CC licence;
   a licence must be chosen with the data provider before OBIS publication.
7. **Contact roles** are not given in the source; recorded as "Point of
   contact".

## 8. Reproduction

```bash
python transformations/564/transform.py \
  --input-dir data/raw/564 \
  --output-dir transformations/564/output
```

Prints `20194 source rows -> 3125 events, 5598 occurrences, 10128 measurements; 3 warning(s)`.

## 9. Review checklist

- [ ] Grain (station × date × quadrat metre mark) matches the field protocol.
- [ ] Depth really is centimetres (§7.1); `verbatimDepth` values 0–4 m look right.
- [ ] Decide whether cover > 100 % rows (§7.2) should be kept, flagged or dropped downstream.
- [ ] Accept numbered repeated readings for `W3` and `FD-0x-19` (§7.3).
- [ ] Check the suspicious 2019 dates (§7.4).
- [ ] Total SAV → event-level `percentCover`; Drift/Attached/Rhizophytic algae → event-level `macroalgaeCover`; Caulerpa → occurrence-level `macroalgaeCover`.
- [ ] Ruppia maritima is absent in all 429 quadrats where it was checked — plausible?
- [ ] Contacts, citation and licence in `output/dataset.json`.
- [ ] Spot-check a few events against the raw export.
