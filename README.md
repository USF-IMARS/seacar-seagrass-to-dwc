# seacar-seagrass-to-dwc

Turn **FL SEACAR seagrass program datasets** into reviewed Darwin Core
Archives (**Event core + Occurrence + MeasurementOrFact extensions**, ready
for IPT), with an AI-assisted transformation stage and a **quarto review
website** as the core human-review artifact.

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

The review site (`make preview`, published with `make deploy`) shows each stage
with ⚠️/✅ banners, validation tables, species/measurement checks, and a
Braun-Blanquet → percentCover conversion table. Build status and review status
are separate: an archive can exist while its write-ups are still unreviewed.

## Quick start

```bash
pip install -e ".[dev,report]"      # + the opencode CLI on PATH

make help                     # list every target with a short description
make status                   # what's done / reviewed so far
make preview                  # local review site at http://localhost:4321

make run N=3                  # fetch → AI transform → archive the first 3 sheet datasets
make run                      # ... or every Seagrass=Y dataset in the sheet
make run ID="570 565"         # ... or explicit program id(s)

# archives are built automatically; review them in `make preview` and flip
# reviewed: true in the write-ups when they pass sign-off
make deploy                   # render + publish the review site to GitHub Pages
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
| `make preview` / `make serve` | serve the review site at `http://localhost:4321` |
| `make deploy` | render and publish the review site to GitHub Pages |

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
report/                         quarto review site (rendered locally, deployed as HTML)
report/data/                    bundled Natural Earth coastline for offline maps
tests/                          offline pytest suite
```

## Tests

```bash
pytest    # offline; contract, review-doc parsing, prompt/contract drift, bundle aggregates
```

## Deploying the site

GitHub Pages serves only the rendered site — no data is pushed to GitHub.
First time: `git init`, push `main`, run `make deploy` once, then point
Settings → Pages at the `gh-pages` branch. After that, `make deploy` is the
only step.
