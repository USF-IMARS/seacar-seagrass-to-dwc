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
        ▼  AI (opencode)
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
ISO 8601 dates, eventID/parentEventID and extension IDs, and an
`Hmisc::describe`-style column summary) and two from
[DarwinCore_quickCheck](https://github.com/mathewbiddle/DarwinCore_quickCheck)
(the tables flatten into one record per measurement; every column is a current
Darwin Core term); plus file sizes, metadata, and sample
records. Shoreline and bathymetry come from the OBIS xylookup API, taxa from
WoRMS and terms from the TDWG term list, cached in `data/qc_cache/`; offline, those checks show "Not run". Build status and review status are
separate: an archive can exist while its write-ups are still unreviewed, and
review flags are not part of the QA report.

## Quick start

```bash
pip install -e ".[dev,report]"      # + the opencode CLI on PATH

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

Batch runs are **resumable**: completed stages are skipped via sentinels, one
dataset's failure doesn't block the rest, and the AI stage rotates through
opencode's free models (`opencode/*-free`) when quota runs out. It rejects
paid model ids; use `OPENCODE_MODEL` / `OPENCODE_FALLBACK_MODELS` only to
reorder or narrow the free-model rotation. Archives are built without waiting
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
