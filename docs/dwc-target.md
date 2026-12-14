# Darwin Core Archive target

This repository turns each SEACAR seagrass dataset into its own Darwin Core
Archive, using the **Event core + Occurrence extension + MeasurementOrFact
extension** shape and the GOOS Seagrass Essential Ocean Variable data model
where it applies: Duffy et al. 2026, *BioScience* 76:359,
<https://doi.org/10.1093/biosci/biaf199>, and its supplement, the GOOS
seagrass EOV data dictionary.

The AI transform stage and the deterministic archive-building stage meet at
this file and at `src/seacar_seagrass_to_dwc/contract.py` — the prompts,
build script, validator, and tests all point here instead of redefining the
target. Keep this document in sync with `contract.py`.

## Pipeline contract

```
datasets/<dataset_id>/summary.md               # identity + human-reviewed raw-data summary
data/raw/<dataset_id>/                         # fetched standardized export (deterministic)
data/profile/<dataset_id>/                     # raw_data_profile.json, report_meta.json,
                                               #   worms_lsids.json (deterministic)
transformations/<dataset_id>/
  transformation.md                            # human review document (AI-drafted)
  transform.py                                 # deterministic, offline mapping code (AI-written)
  output/
    event.csv                                  # one row per event
    occurrence.csv                             # one row per taxon occurrence
    emof.csv                                   # one row per measurement/fact
    dataset.json                               # EML/archive metadata
    profile.json                               # counts, ranges, exclusions, warnings
archives/<dataset_id>/
  archive_summary.md                           # human review document for the archive
  archive/
    event.txt, occurrence.txt, extendedmeasurementorfact.txt
    meta.xml, eml.xml, seacar-<dataset_id>-dwca.zip
```

The fetch stage creates the first two blocks. The AI transform stage creates
the third (only after its outputs pass the contract validation in
`ai.validate_outputs`). The archive stage builds the fourth as soon as the
transform outputs validate, regardless of review status. `reviewed: true` in
`transformation.md` / `archive_summary.md` tracks human sign-off; it is not a
build gate and is not part of the archive-data QA report.

## Review front matter

`transformation.md` and `archive_summary.md` both start with the same front
matter. Only a human may change `reviewed` to `true`.

```yaml
---
dataset_id: "570"
generated_by: "<model or person>, <YYYY-MM-DD>"
reviewed: false
reviewed_by: null
reviewed_at: null
---
```

## Grain

Choose the finest event grain the source data actually supports. Record the
choice and the evidence for it in `transformation.md`.

- **SEACAR quadrat data (the usual seagrass case)**: one Event = one quadrat
  read at one station on one date:
  `(ProgramID, ProgramLocationID, SampleDate, QuadIdentifier)`. Verify this
  against the dataset before relying on it; transect programs may use a
  different sample identifier.
- **Discrete water column**: one Event = one sample at one station/date/depth.
- **Continuous water column**: choose a defensible aggregation interval
  (e.g. one Event per station per day) and document it.
- **Acreage / mapping polygons**: one Event = one mapped area for one survey
  date/year. If the source has no taxon-level rows, `occurrence.csv` may be
  header-only — that is valid, say so in `transformation.md`.

Never fabricate an event grain or an occurrence just to fill a table.

## Table columns

Columns must appear in exactly this order (`contract.py` is the source of
truth). Empty values are empty strings.

### `event.csv` (Event core)

| Column | Guidance |
|---|---|
| `eventID` | Globally unique, stable, human-readable: `urn:seacar:event:<program_id>:<location>:<date>:<sample>` (dataset id included so archives can't collide). |
| `eventDate` | ISO 8601 `YYYY-MM-DD`. Month/year-only sources use the documented first-of-month convention, recorded in `eventRemarks`. |
| `year`, `month` | Integer year/month from `eventDate`. |
| `samplingProtocol` | Method name/description (e.g. Braun-Blanquet quadrat, transect, aerial mapping). |
| `sampleSizeValue` / `sampleSizeUnit` | Quadrat area, transect length, etc. |
| `habitat` | Habitat classification from the source (e.g. `Submerged Aquatic Vegetation`). |
| `decimalLatitude` / `decimalLongitude` | Decimal degrees, WGS84. Leave blank if the source has none — never guess. |
| `geodeticDatum` | `WGS84` when coordinates are present. |
| `countryCode` / `stateProvince` | `US` / `Florida` (or a more specific source value). |
| `locality` | The managed area / water body name. Put the station/site/transect name in `eventRemarks`. |
| `verbatimDepth` | Depth in metres if known; keep the raw unit in remarks, and the vertical datum (e.g. MLLW) if the source names one -- the EOV asks for depth relative to chart datum. |
| `eventRemarks` | Short: station/site, transect, quadrat, date convention, QAQC flags. Do not copy other raw source values. |

### `occurrence.csv` (Occurrence extension)

| Column | Guidance |
|---|---|
| `occurrenceID` | Globally unique, stable; nests the taxon under its event: `<eventID>:<SpeciesID>`. |
| `eventID` | Must exist in `event.csv` (extension coreid). |
| `basisOfRecord` | `HumanObservation` for field seagrass observations. |
| `occurrenceStatus` | `present` / `absent` when the source records presence/absence; blank if unknown. **Keep absence records** for taxa that were checked for and not found. |
| `scientificName` | Full scientific name, copied from `Ref_Species`. The archive build moves a trailing `sp.`/`spp.` into `identificationQualifier` (an archive-only column), so `transform.py` need not. |
| `scientificNameID` | WoRMS LSID where resolvable, e.g. `urn:lsid:marinespecies.org:taxname:208925`. Use the pipeline's pre-resolved cache at `data/profile/<id>/worms_lsids.json`; leave blank when unresolved and report it in `profile.json`. |
| `taxonRank` | `species`, `genus`, `family`, etc. |
| `kingdom`, `phylum`, `class`, `order`, `family`, `genus` | Higher classification from `Ref_Species`. |
| `vernacularName` | Common name, if supplied. |
| `taxonID` | Leave blank — do not invent an internal `urn:...` authority id. |
| `occurrenceRemarks` | Short notes that help a reader interpret the record (e.g. `Drift` / `Attached`); blank otherwise. Do not copy raw source values or codes here: the archive does not need to preserve the original data, and the EML links to the SEACAR source. |
| `recordedBy` | *Optional.* Names of the **people** who recorded the occurrence, `\|`-separated, only when the source names them. Never an organization; the build leaves it blank otherwise. |
| `identifiedBy` | *Optional.* Names of the **people** who identified the taxon, `\|`-separated, only when the source names them. Never an organization; the build leaves it blank otherwise. |

### `emof.csv` (MeasurementOrFact extension)

| Column | Guidance |
|---|---|
| `measurementID` | Globally unique, stable; nests the parameter under its parent: `<eventID>:S<SpeciesID>:P<ParameterID>` (include the SpeciesID even for event-level facts — different non-taxon codes carry different facts). |
| `eventID` | Must exist in `event.csv` (extension coreid). |
| `occurrenceID` | Set for a taxon-level fact (must exist in `occurrence.csv`); blank for an event-level fact. |
| `measurementType` | Controlled term from the seagrass EOV vocabulary below, not a raw column header. |
| `measurementValue` | Numeric where possible; text only for a genuinely categorical fact. |
| `measurementUnit` | Unit for the value, spelled as in the seagrass EOV dictionary (`Percent`, `cm`, `Number per square metre`, `m`, `degrees C`, `PSU`); outside the dictionary, a plain unit name (`milligram per litre`). |
| `measurementMethod` | Method/provenance, e.g. `Braun-Blanquet cover-abundance scale`. |
| `measurementRemarks` | Short: the original Braun-Blanquet class, the SEACAR QAQC flag (code and description), and the `CommonIdentifier` of an event-level (non-taxon) fact. Do not copy other raw source values (row ids, parameter names, raw units). |
| `measurementAccuracy` | *Optional.* Uncertainty of the value in its unit, e.g. half the width of a Braun-Blanquet class range. Write it whenever the method states one. |
| `measurementDeterminedBy` | *Optional.* Names of the **people** who made the measurement, `\|`-separated, only when the source names them. Never an organization; the build leaves it blank otherwise. |
| `measurementDeterminedDate` | *Optional.* ISO 8601 date of the measurement; if left out or blank, the archive build uses the event's `eventDate` (right for in-situ field measurements; write the real date for lab analyses). |
| `measurementValueID` | *Optional.* A vocabulary URI for a categorical value (e.g. a NERC sediment class), blank for numeric values. |

The archive build adds `measurementTypeID` (NERC P01) and `measurementUnitID`
(NERC P06) from `measurementType` / `measurementUnit` using the tables in
`contract.py`. `transform.py` does not write them.

The *optional* columns above may be omitted from `transform.py`'s output,
but write them whenever the source supports a value: the seagrass EOV
recommends all of them.

### Seagrass EOV measurement vocabulary

Use the GOOS seagrass EOV terms (Duffy et al. 2026, supplement tab
"Extended Measurement-or-Fact") whenever the source measures one of them:

| `measurementType` | What it is | `measurementUnit` |
|---|---|---|
| `percentCover` | Seagrass cover. With an `occurrenceID`: cover of that taxon. Event-level: total seagrass cover only. | `Percent` |
| `macroalgaeCover` | Macroalgae cover (SEACAR `SpeciesGroup1` = Macroalgae: macroalgal taxa, drift algae, "Other red algae", ...). | `Percent` |
| `shootDensity` | Seagrass shoots per seabed area | `Number per square metre` |
| `shootLength` | Mean shoot length, seabed to leaf tip | `cm` |
| `canopyHeight` | Median height of the seagrass canopy | `cm` |
| `aboveGroundBiomass` / `belowGroundBiomass` | Dry mass of shoots+leaves / roots+rhizomes in the sample | `g` |
| `arealExtent` | Area of seagrass within a boundary | `km2` |
| `depth` | Water depth, relative to chart datum where known | `m` |
| `waterClarity` | Secchi depth, or a light-attenuation coefficient; say which in `measurementMethod` | `m` (Secchi depth) or `per metre` (attenuation) |
| `waterTemperature` | Water temperature | `degrees C` |
| `salinity` | Salinity | `PSU` |
| `sedimentGrainSize` | Grain size | `Wentworth or Krumbein phi` |
| `epifaunaAbundance` | Mobile epifauna per seabed area, per seagrass mass, or per leaf area | `number m-2`, `number g-1 seagrass` or `number cm-2 leaf` |
| `fishAbundance` | Fishes per seabed area | `number m-2` |
| `macroalgaeBiomass` | Macroalgal dry mass per seabed area | `g m-2` |
| `epiphyteDryMass` | Epiphytic algae dry mass per seagrass mass | `g g-1 macrophyte` |

A parameter outside this list (e.g. dissolved oxygen, pH) keeps a short
camelCase name (`dissolvedOxygen`, `pH`). The cover method (Braun-Blanquet,
point-intercept, photoquadrat) goes in `samplingProtocol` and
`measurementMethod`, since the EOV treats them as comparable only when the
method is recorded.

### Presence/absence

A Presence/Absence reading is never a MeasurementOrFact row. For a real taxon
it sets `occurrenceStatus` (`1` → `present`, `0` → `absent`). For a
non-taxon placeholder code there is no Occurrence to attach it to; document
the choice and do not invent one.

### Braun-Blanquet cover

Report `percentCover` as the midpoint of the documented range; keep the raw
class in `measurementMethod`/`measurementRemarks`, and half the class range
in `measurementAccuracy`:

| Raw class | Reported `percentCover` midpoint | `measurementAccuracy` |
|---|---|---|
| `0.1` (solitary, negligible) | `0.1` | blank (no stated range) |
| `0.5` (few, cover small) | `0.5` | blank (no stated range) |
| `1` (< 5%) | `2.5` | `2.5` |
| `2` (5–25%) | `15` | `10` |
| `3` (26–50%) | `38` | `12.5` |
| `4` (51–75%) | `63` | `12.5` |
| `5` (76–100%) | `88` | `12.5` |

If a dataset uses a different documented scale, use its own ranges and say so.

## Keys and referential integrity

- `eventID` is the core id and join key for both extensions.
- `occurrenceID` nests under an event; `measurementID` nests under whichever
  parent it belongs to.
- Keys must be stable across reruns: derive them from source fields, never
  from row order, timestamps, or random values.
- Every `eventID` in the extensions must exist in `event.csv`; every
  non-blank `occurrenceID` in `emof.csv` must exist in `occurrence.csv`.
- `eventID`, `occurrenceID`, `measurementID` must be unique in their tables.
- Account for every source row: mapped, or listed in `profile.json`'s
  `exclusions` with a reason.

## Taxonomy

- Include **every taxon** the program recorded -- seagrasses, macroalgae, other
  SAV, and any fauna -- not only seagrasses. Datasets are selected because they
  are seagrass programs; their taxa are not filtered.
- Prefer the `Ref_Species` sheet in the export's `SEACAR_Metadata.xlsx` — the
  source's own WoRMS/Florida Plant Atlas reconciliation, offline.
- `scientificNameID` comes from the pre-resolved cache
  `data/profile/<id>/worms_lsids.json` (the fetch stage queried WoRMS once so
  `transform.py` never needs the network). Leave blank when unresolved and
  name it in `profile.json`'s `warnings`.
- A code with no `ScientificName` can still be a taxon at a higher rank, and
  then it is an Occurrence (the EOV reports every observed organism with a
  WoRMS LSID). `taxonomy.load_species_reference` applies the rule and the
  profile's `non_taxon_species` already reflects it:
  - the `CommonIdentifier` is itself a classification value ("Porifera" is
    the Phylum, "Avrainvillea" the GenusName): the taxon at that rank;
  - a non-seagrass, non-macroalgae code with a classification ("Unknown
    barrel sponge", Phylum Porifera): the taxon at its lowest filled rank,
    with the `CommonIdentifier` noted in `occurrenceRemarks` (`recorded as Unknown barrel sponge`).
- What remains are seagrass and macroalgae aggregates ("Total seagrass", "No
  grass in quadrat", "Drift algae", "Other red algae"). They become
  event-level facts (`percentCover` for total seagrass, `macroalgaeCover` for
  macroalgae) or remarks, never fabricated Occurrences.

## `dataset.json`

`build_archive.py` turns this into `eml.xml`. `title`, `institution`,
`abstract`, `contacts`, and `methods` matter most; missing optional keys get
sensible fallbacks, and coverage is computed from `event.csv` when absent.

The seagrass EOV recommends several dataset-level Darwin Core terms on every
event. They are the same for every row, so they go in the EML once:

| Darwin Core term | `dataset.json` key | EML element |
|---|---|---|
| `datasetName` | `title` | `dataset/title` |
| `datasetID` | `dataset_id` (default `urn:seacar:dataset:<id>`), `doi`, `source_url` | `dataset/alternateIdentifier` |
| (source link) | `source_url` (default the SEACAR program page) | last `dataset/abstract/para`: "Original data: SEACAR Data Discovery Interface, <link>" |
| `institutionCode` / `institutionID` | `institution`, `institution_url`, `institution_id` (a ROR id) | `dataset/creator` |
| `rightsHolder` | `rights_holder` (default `institution`) | `dataset/associatedParty` with role `owner` |
| `license` | `license`, `license_url`, `license_name` | `dataset/intellectualRights` |
| `bibliographicCitation` | `citation` | `additionalMetadata/.../gbif/citation` |

Put the data-use licence in `license` / `license_url` when the source states
one. SEACAR's standard text is a no-warranty disclaimer, not a licence; OBIS
expects a licence (CC0, CC-BY or CC-BY-NC), so record a missing licence under
"Unresolved items" rather than choosing one.

```json
{
  "title": "Charlotte Harbor Seagrass Monitoring",
  "institution": "Florida Department of Environmental Protection (DEP)",
  "citation": "Full citation...",
  "abstract": "Short dataset description...",
  "source_url": "https://data.florida-seacar.org/programs/details/570",
  "contacts": [{"name": "Jane Doe", "role": "Point of contact", "email": "jane@example.org"}],
  "methods": "Sampling and processing methods...",
  "habitat": "Submerged Aquatic Vegetation",
  "keywords": ["seagrass", "Charlotte Harbor"],
  "license": "Data use statement...",
  "geographic_coverage": {"west": -82.2, "east": -81.8, "south": 26.4, "north": 26.7},
  "temporal_coverage": {"start": "2010-02-01", "end": "2025-09-01"}
}
```

## `profile.json`

Required keys: `record_counts`, `exclusions`, `warnings` (the AI stage's
validation loop enforces these), plus `input_files` and `parameters`
(`mapped`: ParameterID, measurementType, unit and how it is mapped, shown in
the report; `unmapped`: row counts of parameters left out). This is the
reviewer's quick check that the transformation saw the whole input and did not
silently drop rows. `sav.write` (`src/seacar_seagrass_to_dwc/sav.py`) writes it.

## Archive validation

`build_archive.py` refuses to build when referential-integrity checks fail;
`validate.py` additionally checks `meta.xml`, `eml.xml`, and the zip
contents. A build that fails validation is not ready to review.
