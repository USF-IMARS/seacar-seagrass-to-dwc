# seacar-seagrass-to-dwc

Turn **FL SEACAR seagrass program datasets** into reviewed Darwin Core
Archives (**Event core + Occurrence + MeasurementOrFact extensions**, ready
for IPT), with an AI-assisted transformation stage and a **quarto archive QA
site** that reports the final archive's data details.

Merges `../seacar-to-dwc` (deterministic fetch/parse/taxonomy/archive +
review machinery) with `../seacar2dwc` (per-dataset AI-generated transforms +
review front matter). See [`plan.md`](plan.md) for the full design.

## How a dataset flows

```
datasets/<id>/summary.md   (the only file you create: program_id front matter)
        │
        ▼  make run ID=<id>
   fetch  ──── deterministic: discover page, download export, parse, profile,
                pre-resolve WoRMS LSIDs (offline cache for the AI)
        │
        ▼  AI (opencode, or Claude Code)
   transform ─ writes transformations/<id>/{transformation.md, transform.py,
                output/*.csv}, validated against the column contract before
                the stage counts as done
        │        ── human review → flip reviewed: true (tracking only) ──
        ▼  deterministic
   archive ──── rebuild tables, build + validate the DwC-A zip, write
                archives/<id>/archive_summary.md (no AI; built even before
                the transformation is reviewed)
        │        ── human review → flip reviewed: true ──
        ▼
   IPT upload
```

The archive QA site (`make preview`, published with `make deploy`) shows one
page per completed archive, computed from the final archive tables, EML,
`meta.xml`, and zip package. Pages cover spatial, temporal, taxonomic, and
measurement extent; the OBIS data-quality checks
([OBIS manual](https://manual.obis.org/data_qc.html), in obistools order: WoRMS
taxon match, required fields, expected area, on land, depth vs bathymetry,
ISO 8601 dates, measurementID/parentEventID and extension IDs); a
[DarwinCore_quickCheck](https://mathewbiddle.github.io/DarwinCore_quickCheck/)
section laid out like that checker's output (required columns, duplicate IDs,
blank values, coordinate bounds, depth consistency, WoRMS names, table merge,
Darwin Core terms, and a summary of each table); plus file sizes, metadata,
and sample records. Shoreline and bathymetry come from the OBIS xylookup API, taxa from
WoRMS and terms from the TDWG term list, cached in `data/qc_cache/`; offline, those checks show "Not run". Build status and review status are
separate: an archive can exist while its write-ups are still unreviewed, and
review flags are not part of the QA report.

## Quick start

```bash
pip install -e ".[dev,report]"      # + the opencode (or claude) CLI on PATH

make help                     # list every target with a short description
make status                   # what's done / reviewed so far
make preview                  # local archive QA site at http://localhost:4321

make run N=3                  # fetch → AI transform → archive the first 3 sheet datasets
make run                      # ... or every Seagrass=Y dataset in the sheet
make run ID="570 565"         # ... or explicit program id(s)

# archives are built automatically; inspect the final archive data in
# `make preview` and flip reviewed: true in the write-ups when they pass sign-off
make deploy                   # render + publish the archive QA site to GitHub Pages
```

`N=...` selects the first *n* resolved SEACAR datasets from rows flagged `Y`
in the **Seagrass** column of
`FL DEP BEM Inventory & OBIS Ingestion Compilation - Final BEM.csv`, in sheet
order, and resolves their names to SEACAR program ids. Rows outside SEACAR or
without a catalog-name match are skipped (reported while resolving the
selection). Use `SHEET=<path>` to point at another inventory CSV. With no `N`
or `ID`, `make run` runs every resolved dataset in the sheet.

Batch runs are **resumable**: datasets that already have an archive are
skipped (`REBUILD=1` rebuilds them from `transform.py` without the AI;
`FORCE=1` redoes the AI transform too), completed stages are skipped via sentinels, one
dataset's failure doesn't block the rest, and the AI stage rotates through
opencode's free models (`opencode/*-free`) when quota runs out. It rejects
paid model ids; use `OPENCODE_MODEL` / `OPENCODE_FALLBACK_MODELS` only to
reorder or narrow the free-model rotation.

The AI backend is a one-variable switch: `AI_BACKEND=claude make run ...`
runs headless Claude Code (`claude -p`) instead of opencode, with the CLI's
default model unless `CLAUDE_MODEL` / `CLAUDE_FALLBACK_MODELS` name others.
Leave it unset (or `AI_BACKEND=opencode`) for opencode, the default. Archives are built without waiting
for review; review flags only change the status shown on the site.

The Python CLI remains available for finer control, e.g.
`python -m seacar_seagrass_to_dwc programs`,
`python -m seacar_seagrass_to_dwc sheet --limit 3`, or
`python -m seacar_seagrass_to_dwc archive 570`.

## Make targets

| Target | What it does |
|---|---|
| `make help` / `make targets` | list every target with a short description |
| `make run N=<n>` | run the pipeline for the first N datasets in the BEM sheet |
| `make run` | run the pipeline for every dataset in the BEM sheet |
| `make run ID="570 565"` | run the pipeline for explicit dataset id(s) |
| `make status` | stage / counts / review status per dataset |
| `make preview` / `make serve` | serve the archive QA site at `http://localhost:4321` |
| `make deploy` | render and publish the archive QA site to GitHub Pages |

## Layout

```
FL DEP BEM ... Final BEM.csv   inventory sheet: Seagrass=Y rows select datasets
docs/dwc-target.md              the DwC target contract (columns, keys, taxonomy)
prompts/transformation.md       the one AI prompt template
datasets/<id>/summary.md        dataset identity + AI-drafted, human-reviewed summary
transformations/<id>/           transform.py + transformation.md (tracked)
data/                           fetched exports, profiles, WoRMS cache (gitignored)
archives/<id>/                  archive_summary.md (tracked) + archive/ (gitignored)
src/seacar_seagrass_to_dwc/     the pipeline package
report/                         quarto archive QA site (rendered locally, deployed as HTML)
report/leaflet/                 vendored Leaflet assets for the zoomable station maps
tests/                          offline pytest suite
```

## Tests

```bash
pytest    # offline; contract, review-doc parsing, prompt drift, archive details/bundle
```

## Deploying the site

GitHub Pages serves only the rendered site — no data is pushed to GitHub.
First time: `git init`, push `main`, run `make deploy` once, then point
Settings → Pages at the `gh-pages` branch. After that, `make deploy` is the
only step.

## Related tools

### Quality-control tools

- [OBIS manual: data quality control](https://manual.obis.org/data_qc.html):
  the checklist the review site's quality section follows, run here on the
  final archive and shown as a report rather than as steps a person runs by hand.
- [obistools](https://github.com/iobis/obistools) (R): the source of most of
  our checks (`check_fields`, `check_onland`, `check_depth`, `check_eventdate`,
  `check_eventids`, `check_extension_eventids`), reimplemented in Python here
  against the same OBIS xylookup service, with each check's details charted.
- [pyobistools](https://github.com/cioos-siooc/pyobistools) (Python): a Python
  port of obistools that could replace our own implementations; we kept ours
  small so each check can return the per-station and per-taxon detail the report
  displays.
- [DarwinCore_quickCheck](https://github.com/mathewbiddle/DarwinCore_quickCheck)
  (Python): a quick pass/fail check of uploaded Event, Occurrence and eMoF CSVs;
  the report reproduces its checks and output layout in its own section, with
  the table merge adjusted for event-level measurements.
- [EMODnetBiocheck](https://github.com/EMODnet/EMODnetBiocheck) (R): checks IPT
  resources or archives against the OBIS guidelines; it covers similar ground
  but runs after publishing to an IPT, while we check before upload.
- [eDNAQC](https://github.com/Minderoo-OceanOmics-Centre-UWA/eDNAQC) (R):
  scores eDNA species detections with BLAST, AquaMaps, FishBase and the
  Australian Faunal Directory (AFD); we considered its AquaMaps range check but
  left it out, because the AquaMaps download now blocks scripted access and many
  of our taxa are recorded only to genus.
- [GBIF data validator](https://www.gbif.org/tools/data-validator) (web): a
  general Darwin Core Archive validator for GBIF publishing; it doesn't run
  OBIS-specific checks such as marine status, shoreline and bathymetry.
- [WoRMS taxon match](https://www.marinespecies.org/aphia.php?p=match) (web):
  an interactive name matcher; the pipeline resolves names through the same
  WoRMS REST API, and the report re-checks every archived scientificNameID
  against WoRMS.

### Automatic conversion tools

- [galaxias](https://github.com/AtlasOfLivingAustralia/galaxias) (R): builds
  Darwin Core Archives from tidy data that a person has already mapped to
  Darwin Core; here an AI transform stage writes each dataset's mapping script,
  and a person reviews it.
- [ChatIPT](https://chatipt.svc.gbif.no/) ([source](https://github.com/gbif-norway/chatipt))
  (web): a chatbot that cleans uploaded files through conversation, builds a
  Darwin Core Data Package and derives a Darwin Core Archive for GBIF; it is
  interactive, one dataset at a time, whereas here AI writes a reviewable
  transform script per dataset against a fixed contract, run in batch.
- [corella](https://github.com/AtlasOfLivingAustralia/corella) (R): helper
  functions (`use_*`) for renaming and checking columns as Darwin Core terms;
  our equivalent is one fixed column contract (`contract.py`) that every
  transform must produce.
- [dwcahandler](https://github.com/AtlasOfLivingAustralia/dwcahandler)
  (Python): a general library for creating and editing Darwin Core Archives;
  we write `meta.xml`, `eml.xml` and the zip ourselves for one fixed
  Event + Occurrence + eMoF layout.
- [GBIF IPT](https://www.gbif.org/ipt) (web): maps uploaded tables to Darwin
  Core and publishes them; our pipeline produces the finished archive that is
  uploaded to the IPT, so mapping happens before upload.
- [IOOS Standardizing Marine Biological Data guide](https://ioos.github.io/bio_data_guide/):
  worked examples of converting individual marine datasets to Darwin Core by
  hand; we follow the same Event core + Occurrence + eMoF pattern, but each
  SEACAR program's transform script is generated by AI rather than written by
  hand.
