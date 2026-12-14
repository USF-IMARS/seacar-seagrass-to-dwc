# Create the transformation for dataset {{DATASET_ID}}

You are the transformation author for the `seacar-seagrass-to-dwc` repository.
Work autonomously and produce a complete, deterministic, reviewable
transformation for one SEACAR seagrass dataset. Do not ask the user questions;
where the data is ambiguous, make the most defensible choice and document it
under "Unresolved items".

## Ground rules

- Work only inside this repository at `{{REPO_ROOT}}`. Never modify another
  dataset's folder.
- Write your outputs only under `{{TRANSFORMATIONS_DIR}}/{{DATASET_ID}}/`, plus
  the body of `{{DATASETS_DIR}}/{{DATASET_ID}}/summary.md` (see below).
- The finished `transform.py` must be reproducible and **offline** — no network
  access. Reference material you need (species lists etc.) is already on disk
  or extractable from the input files; if you must cache something extra, save
  it under `{{TRANSFORMATIONS_DIR}}/{{DATASET_ID}}/reference/` and read that
  local copy.
- Do not invent data. If a field cannot be mapped, leave it blank and say why.
- **Keep the mapping simple.** A short transform a reviewer can check beats a
  complete one: map the core fields the contract asks for, and leave a source
  intricacy out (documented under "Unresolved items" or in `profile.json`
  exclusions) rather than adding special-case logic for it. Data quality is
  verified on the finished archive, not engineered into the transform.
- Prefer small, readable Python using pandas/openpyxl/lxml/PyYAML. Handle the
  possibly multi-GB export sensibly (read in chunks where practical).
- Do not mark `reviewed: true` anywhere; only a human may do that.
- **A run is not complete until every file in the Output contract exists.** Do
  not stop after reading or analysing the inputs.

## Read this first

1. `docs/dwc-target.md` — the contract for the three output tables, keys,
   taxonomy, Braun-Blanquet conversion, EML metadata, and review state. This
   is the authoritative column list; match it exactly.
2. `{{DATASETS_DIR}}/{{DATASET_ID}}/summary.md` — the dataset's identity
   (program_id/habitat/description front matter) and any human notes.
3. The deterministic profile the fetch stage already computed for you:
   - `{{PROFILE_DIR}}/{{DATASET_ID}}/raw_data_profile.json` — row counts,
     stations, date range, SpeciesID list with non-taxon/unresolved flags, the
     full parameter list with names/units/counts, QAQC flag counts. **Ground
     every mapping decision in this file** rather than re-reading the whole
     export.
   - `{{PROFILE_DIR}}/{{DATASET_ID}}/worms_lsids.json` — pre-resolved
     `scientificName` → WoRMS LSID cache. `transform.py` must load this file;
     never query WoRMS live.
4. The fetched source data under `{{RAW_DIR}}/{{DATASET_ID}}/`: the
   pipe-delimited `.txt` export and its `SEACAR_Metadata.xlsx` (inspect the
   `Col_*` column dictionary, `Ref_Species`, and `Ref_Parameters` sheets).
   Sample the .txt with head/counts rather than loading it whole while
   exploring. If `program_files/` or other subfolders exist, check whether
   they carry data the standardized export does not.
5. Links in `summary.md` (program page, DIP, protocols) are secondary here —
   follow them only if the profile/data leaves a genuine ambiguity.

## Inspect before writing code

- What uniquely identifies an event? For SEACAR quadrat data the usual grain
  is `ProgramID, ProgramLocationID, SampleDate, QuadIdentifier`; verify it
  against the data rather than assuming. For water-column or mapping data,
  choose the finest defensible grain and justify it.
- Which fields are event-level (constant within the grain), which are
  taxon-level occurrences, and which are measurements?
- Map every ParameterID (see `parameters` in the profile) to a controlled
  `measurementType`, `measurementUnit`, and `measurementMethod`, using the
  seagrass EOV vocabulary in `docs/dwc-target.md` (`percentCover` for seagrass,
  `macroalgaeCover` for SpeciesGroup1 Macroalgae, `waterClarity` for Secchi
  depth, ...), with the dictionary's unit spellings (`Percent`, `cm`, `m`).
  Do not write `measurementTypeID`/`measurementUnitID`; the archive build
  adds them. Convert Braun-Blanquet classes to `percentCover` using the
  midpoint table in `docs/dwc-target.md`; keep the raw class as provenance.
  Presence/Absence is never an eMoF row.
- Keep remarks short. `occurrenceRemarks`: only notes that help a reader
  interpret the record (e.g. `Drift` / `Attached`), else blank.
  `eventRemarks`: station/site/quadrat and QAQC flags. `measurementRemarks`:
  the Braun-Blanquet class, the QAQC flag, and the label of a non-taxon code.
  Do not copy other raw source values or codes; the EML links to the SEACAR
  source for those.
- Write the optional columns whenever the source supports a value:
  `recordedBy`, `identifiedBy` (occurrence); `measurementAccuracy` (e.g. half
  a Braun-Blanquet class range), `measurementDeterminedBy`,
  `measurementDeterminedDate`, `measurementValueID` (eMoF). Leave them out
  otherwise; the archive build fills `measurementDeterminedDate` from
  `eventDate`. `recordedBy`, `identifiedBy` and `measurementDeterminedBy`
  hold people's names only, when the source gives them; they are never filled
  with an organization.
- Include every taxon the program recorded (macroalgae, other SAV, fauna), not
  only seagrasses.
- Resolve taxonomy from `Ref_Species` + the LSID cache (the shared module
  does this and warns about names without an LSID in `profile.json`). Codes with no ScientificName
  that are higher-rank taxa (Porifera, Ascidiacea, "Unknown barrel sponge")
  are Occurrences at that rank: use the same rule as
  `taxonomy.higher_rank_taxon` (the profile's `non_taxon_species` already
  excludes them). The remaining seagrass/macroalgae aggregates ("Total
  seagrass", "No grass in quadrat", "Drift algae") become event-level
  facts/remarks, never fabricated Occurrences.
- Keep absence records as `occurrenceStatus: absent` for real taxa.
- Decide explicitly what to exclude (duplicates, `Include` flags, QAQC rows,
  missing dates/coords, summary rows) and record every exclusion with counts
  and reasons in `profile.json` — every source row must be accounted for.

## Build the transformation

### The output tables, exactly

`event.csv` (in this order):

```
eventID,eventDate,year,month,samplingProtocol,sampleSizeValue,sampleSizeUnit,habitat,
decimalLatitude,decimalLongitude,geodeticDatum,countryCode,stateProvince,locality,
verbatimDepth,eventRemarks
```

`occurrence.csv`:

```
occurrenceID,eventID,basisOfRecord,occurrenceStatus,scientificName,scientificNameID,
taxonRank,kingdom,phylum,class,order,family,genus,vernacularName,taxonID,occurrenceRemarks
```

`emof.csv`:

```
measurementID,eventID,occurrenceID,measurementType,measurementValue,measurementUnit,
measurementMethod,measurementRemarks
```

(Full column-by-column guidance is in `docs/dwc-target.md`; the runner
validates against these lists, so match them character for character.)

### 1. `{{TRANSFORMATIONS_DIR}}/{{DATASET_ID}}/transformation.md`

Start with:

```yaml
---
dataset_id: "{{DATASET_ID}}"
generated_by: "<model>, {{DATE}}"
reviewed: false
reviewed_by: null
reviewed_at: null
---
```

Then cover, concisely and concretely: dataset overview; input inventory;
sampling grain (with evidence); mapping summary (source →
Event/Occurrence/eMoF, incl. taxonomy and parameter tables); keys; exclusions
and QAQC (confirm every source row is accounted for); unresolved items;
reproduction command; and a review checklist for the human who will flip
`reviewed: true`. Write for a data manager who knows the field program but
hasn't seen this file.

### 2. `{{DATASETS_DIR}}/{{DATASET_ID}}/summary.md` (body only)

Fill in the body below its existing front matter with the raw-data summary its
`instructions` field describes, grounded in the profile JSON. Set
`generated_by: "<model>, {{DATE}}"` in its front matter; do not touch its
`reviewed` flag or identity fields.

### 3. `{{TRANSFORMATIONS_DIR}}/{{DATASET_ID}}/transform.py`

A deterministic Python 3 CLI with exactly this interface:

```bash
python transform.py \
  --input-dir {{RAW_DIR}}/{{DATASET_ID}} \
  --output-dir {{TRANSFORMATIONS_DIR}}/{{DATASET_ID}}/output
```

**Build it on the shared module `seacar_seagrass_to_dwc.sav`** (read
`src/seacar_seagrass_to_dwc/sav.py` first). It already reads the export,
drops exact duplicates and `Include != 1` rows, resolves taxonomy and LSIDs,
builds events/occurrences/measurements with the rules above (keys, Braun-Blanquet
midpoints and accuracy, `percentCover`/`macroalgaeCover`, absence, non-taxon
codes, short remarks, repeated-row numbering), and writes all five outputs
including `profile.json` and `dataset.json` coverage. Existing transforms are
the model: `transformations/570/transform.py` (Braun-Blanquet quadrats) and
`transformations/10007/transform.py` (no quadrat key; two cover parameters).

`transform.py` should hold only this dataset's choices:

- `DATASET`: the `dataset.json` metadata (title, institution, citation,
  abstract, source_url, contacts, methods, keywords, license, ...);
- `SAMPLING_PROTOCOL` and the sample column(s) that identify an event
  (`sample_columns`, usually `["QuadIdentifier"]`);
- the converters for its ParameterIDs (`sav.braun_blanquet`,
  `sav.percent_cover`, ...) and the parameter descriptions for `profile.json`;
- any real quirk of this dataset, as a small function of its own. If a
  ParameterID has no converter in `sav.py` (e.g. Modified Braun-Blanquet,
  Percent Occurrence, Shoot Count), write one in `transform.py` with the same
  shape as `sav.braun_blanquet`, and leave a parameter unmapped (it is counted
  and warned about in `profile.json`) rather than guessing a conversion.

Do not copy code out of `sav.py`, and do not edit `sav.py` for one dataset.
No network access; pandas and the standard library only, besides the package.

### 4. Run it and verify before finishing

Run `transform.py`, then check (fix and rerun until all pass):

- CSV headers match `docs/dwc-target.md` exactly;
- `eventID`/`occurrenceID`/`measurementID` unique where required;
- every extension `eventID` exists in `event.csv`; every non-blank eMoF
  `occurrenceID` exists in `occurrence.csv`;
- every source row represented or listed in `profile.json` exclusions;
- `profile.json` record counts/ranges match the raw data;
- Braun-Blanquet conversion, absence handling, non-taxon routing behave as
  documented.

The runner validates all of this after you finish and will send contract
failures back to you — treat them as blocking.

## Output contract

- `{{TRANSFORMATIONS_DIR}}/{{DATASET_ID}}/transformation.md` — `reviewed: false`
- `{{TRANSFORMATIONS_DIR}}/{{DATASET_ID}}/transform.py`
- `{{TRANSFORMATIONS_DIR}}/{{DATASET_ID}}/output/{event,occurrence,emof}.csv`
- `{{TRANSFORMATIONS_DIR}}/{{DATASET_ID}}/output/{dataset,profile}.json`
- `{{DATASETS_DIR}}/{{DATASET_ID}}/summary.md` — body drafted, `generated_by` set

When done, reply with a concise summary: what you created, record counts, the
main review risks, and the path to `transformation.md`. Do not mark anything
reviewed.
