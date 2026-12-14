---
dataset_id: "559"
generated_by: "claude-opus-5-5, 2026-12-11"
reviewed: false
reviewed_by: null
reviewed_at: null
---

# Transformation: SEACAR dataset 559 → Darwin Core (Event + Occurrence + eMoF)

## 1. Dataset overview

- **Dataset** `559`, *Northern Big Bend Seagrass Monitoring*, habitat
  Submerged Aquatic Vegetation, indicator Percent Cover.
- **Producer**: Florida Fish and Wildlife Conservation Commission (FWC), Fish
  and Wildlife Research Institute (FWRI). Contacts (from `report_meta.json`):
  Laura Yarbro (listed there as "Laura Yarbo"; spelling taken from the email
  address), Paul Carlson Jr. Source:
  <https://data.florida-seacar.org/programs/details/559>.
- **Managed area**: Big Bend Seagrasses Aquatic Preserve (single area).
- **Method** (SEACAR program description): 10 × 0.25 m² quadrats per station
  scored with a modified Braun-Blanquet technique (FWRI methods); "Reported
  Seagrass and Macroalgal Cover Data are mean Braun Blanquet scores".
- **Size**: 1,336 source rows → 1,336 retained → **195 events**,
  **588 occurrences**, **668 eMoF rows**. 2012-06-30 … 2018-06-30 (7 survey
  years, 27–30 stations each), 34 site codes, lat 29.556–30.077,
  lon −84.141…−83.409.

## 2. Input inventory

| File | Role |
|---|---|
| `data/raw/559/SAV - 559.txt` | pipe-delimited SEACAR SAV export, 1,336 rows, 50 columns, UTF-8 BOM, `NULL` = missing. No `program_files/` folder. |
| `data/raw/559/SEACAR_Metadata.xlsx` | `Ref_Species` (taxonomy), `Ref_Parameters`, `Col_SAV`. |
| `data/profile/559/worms_lsids.json` | offline WoRMS LSID cache (all 25 taxa resolved). |
| `data/profile/559/raw_data_profile.json`, `report_meta.json` | fetch-stage profile and program metadata (used for `dataset.json`). |

Only two parameters occur: **22 Modified Braun Blanquet Score** (unit
`Score`, 668 rows) and **69 Presence/Absence** (668 rows, all `1`).

## 3. Sampling grain

**One Event = one station (`ProgramLocationID`) on its `SampleDate`.**

Evidence:
- `QuadIdentifier`, `Depth_M`, `Grid_n`, `PlotSize_m2` are entirely `NULL`;
  individual quadrats are not in the export.
- `ProgramLocationID` already includes the survey year (`MK03-2013`); every
  ProgramLocationID has exactly one SampleDate and one coordinate pair.
  `SiteIdentifier` (`MK03`) is the fixed-station code across years.
- Within (ProgramLocationID, SampleDate) every (SpeciesID, ParameterID) occurs
  exactly once (1,336 rows, no repeats) — the rows are per-taxon station
  summaries.
- Score rows say `ReportingLevel = Site`, presence rows say `Quadrat`, but
  neither carries a quadrat id, so both resolve to the station-year.

eventID: `urn:seacar:event:559:<ProgramLocationID>:<date>` (the empty sample
part is dropped, as in dataset 10001).

## 4. Mapping summary

### Event (`event.csv`, 195 rows) — via `sav.events`

| Column | Source / value |
|---|---|
| eventDate, year, month | `SampleDate` (always 30 June; see Unresolved) |
| samplingProtocol | modified Braun-Blanquet scoring in ten 0.25 m² quadrats per station; mean score reported |
| sampleSizeValue / Unit | `QuadSize_m2` = 0.25 / `square metre` (one quadrat — stated in samplingProtocol) |
| habitat | `Habitat` |
| decimalLatitude/Longitude | `OriginalLatitude/Longitude`, `WGS84` |
| locality | `Big Bend Seagrasses Aquatic Preserve` (ManagedAreaName without id prefix) |
| verbatimDepth | blank (`Depth_M` all NULL) |
| eventRemarks | `station=…; site=…; QAQC=<flags>; date nominal (30 June of survey year)` |

### Occurrence (`occurrence.csv`, 588 rows) — via `sav.occurrences`

One row per real taxon per event, 25 taxa (5 seagrasses: *Syringodium
filiforme*, *Thalassia testudinum*, *Halodule wrightii*, *Halophila
engelmannii*, *Ruppia maritima*; 20 macroalgal taxa incl. *Caulerpa*,
*Halimeda*, *Penicillus*, *Laurencia*, *Gracilaria*, *Sargassum*).
Taxonomy from `Ref_Species`, LSID from the cache — every taxon has a WoRMS
LSID. `occurrenceStatus` from parameter 69: all values are `1`, so every
occurrence is `present` (the program reports only taxa found; no absence
records exist). `occurrenceRemarks` blank (no taxon is flagged Drift/Attached).

### eMoF (`emof.csv`, 668 rows)

| ParameterID | measurementType | Unit | Mapping |
|---|---|---|---|
| 22 Modified Braun Blanquet Score | `braunBlanquetScore` | `dimensionless` | Station-mean score passed through as reported (`mean_braun_blanquet` in `transform.py`). Occurrence-level for the 25 taxa (588 rows), event-level for *Drift red algae* (80 rows, `measurementRemarks` names it). |
| 69 Presence/Absence | — | — | Never eMoF; sets `occurrenceStatus`. |

**Why not `percentCover`/`macroalgaeCover`?** The values are means of an
ordinal 0–5 class scale over ~10 quadrats (86 distinct values like 1.13,
2.57, 4.43; fractions in sevenths/eighths/ninths show the quadrat count
varies). The Braun-Blanquet midpoint table applies to single class readings;
applying it to a mean (or interpolating) would invent a conversion. The
score scale is spelled out in `measurementMethod`. `measurementAccuracy` is
blank (no stated uncertainty for a mean score). `braunBlanquetScore` is not
in the EOV list, so the archive build will give it no `measurementTypeID`.

`measurementRemarks`: the non-taxon label (Drift red algae) and the SEACAR
QAQC flag (`7Q` or `7Q/15Q`).

## 5. Keys

- `eventID` = `urn:seacar:event:559:<ProgramLocationID>:<YYYY-MM-DD>`
- `occurrenceID` = `<eventID>:<SpeciesID>`
- `measurementID` = `<eventID>:S<SpeciesID>:P22` (no repeats, so no `:n` suffix)

All unique; all extension eventIDs exist in `event.csv`; every non-blank eMoF
occurrenceID exists in `occurrence.csv` (checked after the run).

## 6. Exclusions and QAQC

| Step | Rows |
|---|---|
| Source rows | 1,336 |
| Missing/unparseable date | 0 |
| Exact duplicates | 0 |
| `Include != 1` | 0 |
| Retained | 1,336 |

Every retained row is represented: 668 score rows → 668 eMoF rows; 668
presence rows → 588 occurrences (real taxa) + 80 Drift red algae presence
rows that create no occurrence (non-taxon; its score row carries the fact).

QAQC flags: `1Q/7Q` on all presence rows; `7Q` (321) and `7Q/15Q` (347,
"Unexpected value: outside expected parameter values") on score rows.
SEACAR's 15Q check most likely expects integer/standard class values, which a
mean never is; rows are kept as reported with the flag in remarks. One mean
of **5.3** exceeds the 0–5 scale (flagged 15Q), kept as reported.

## 7. Unresolved items

1. **Score not converted to percent cover.** Users wanting EOV `percentCover`
   must decide how (if at all) to convert a mean class score. A reviewer may
   prefer a different `measurementType` name or unit (`Score` instead of
   `dimensionless`).
2. **Nominal dates.** Every SampleDate is 30 June. The program samples in
   summer; 30 June looks like a SEACAR-assigned survey-year date, not the
   field date. Kept as `eventDate` and noted in `eventRemarks`; the true
   field dates would need FWRI's original data.
3. **Event sample size.** `sampleSizeValue` is one quadrat (0.25 m²), not the
   station total (~2.5 m²), because the per-station quadrat count varies and
   is not in the export.
4. **Mean score 5.3** above the scale maximum (one row) — likely a source
   error; left as is.
5. **Contact name** "Laura Yarbo" in SEACAR metadata written as "Laura
   Yarbro" (matches the email address). Confirm.
6. **Licence**: SEACAR's text is a no-warranty disclaimer, not a CC licence;
   OBIS needs one — to be chosen by the data owner.
7. Scallop, urchin and water-quality data mentioned in the program summary
   are not in this export.
8. `recordedBy`/`identifiedBy`/`measurementDeterminedBy`: no people named per
   record in the source; omitted.

## 8. Reproduce

```bash
python transformations/559/transform.py \
  --input-dir data/raw/559 \
  --output-dir transformations/559/output
```

Offline; deterministic; uses `seacar_seagrass_to_dwc.sav`.

## 9. Review checklist

- [ ] Station-year grain (no quadrat ids) is acceptable.
- [ ] Passing mean Modified Braun-Blanquet scores through as
      `braunBlanquetScore` / `dimensionless` (no percent conversion) is acceptable.
- [ ] The score scale text in `measurementMethod` matches FWRI's modified
      Braun-Blanquet definition.
- [ ] 30 June dates: accept as nominal, or replace with field dates.
- [ ] Drift red algae as event-level fact only (no occurrence).
- [ ] Contacts/citation in `output/dataset.json`; licence decision.
- [ ] Counts: 195 events / 588 occurrences / 668 eMoF; 0 exclusions.
