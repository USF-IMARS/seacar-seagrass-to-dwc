# seacar-seagrass-to-dwc

Turn **FL SEACAR seagrass program datasets** into reviewed Darwin Core
Archives (**Event core + Occurrence + MeasurementOrFact extensions**, ready
for IPT), with an AI-assisted transformation stage and a **quarto review
website** as the core human-review artifact.

Merges `../seacar-to-dwc` (deterministic fetch/parse/taxonomy/archive +
review machinery) with `../seacar2dwc` (per-dataset AI-generated transforms +
the review gate). See [`plan.md`](plan.md) for the full design.

## How a dataset flows

```
datasets/<id>/summary.md   (the only file you create: program_id front matter)
        │
        ▼  make dataset DATASET_ID=<id>
   fetch  ──── deterministic: discover page, download export, parse, profile,
                pre-resolve WoRMS LSIDs (offline cache for the AI)
        │
        ▼  AI (opencode)
   transform ─ writes transformations/<id>/{transformation.md, transform.py,
                output/*.csv}, validated against the column contract before
                the stage counts as done
        │        ── human review → flip reviewed: true ──
        ▼  deterministic
   archive ──── rebuild tables, build + validate the DwC-A zip, write
                archives/<id>/archive_summary.md (no AI)
        │        ── human review → flip reviewed: true ──
        ▼
   IPT upload
```

The review site (`make preview`, published with `make deploy`) shows each stage
with ⚠️/✅ banners, validation tables, species/measurement checks, and a
Braun-Blanquet → percentCover conversion table — that's where sign-off
happens.

## Quick start

```bash
pip install -e ".[dev,report]"      # + the opencode CLI on PATH

make help                     # list every target with a short description
make programs                 # list the 40 SEACAR seagrass programs to choose from
make sheet N=3                # show the first 3 datasets flagged in the BEM sheet
make add N=3                  # onboard those (creates datasets/<id>/summary.md)

make dataset N=3              # fetch → AI transform the first 3 datasets from the sheet
make dataset DATASET_ID="570 565"   # ... or by explicit program id
# ... review transformations/570/transformation.md in `make preview`, flip reviewed: true ...
make archive DATASET_ID=570   # build + validate the DwC-A

make all        # the whole chain for every dataset under datasets/*/
make all N=5    # or just the first 5 datasets from the BEM sheet
make status     # what's done / reviewed where
```

`N=...` selects the first *n* resolved SEACAR datasets from rows flagged `Y`
in the **Seagrass** column of
`FL DEP BEM Inventory & OBIS Ingestion Compilation - Final BEM.csv`, in sheet
order, and resolves their names to SEACAR program ids. Rows outside SEACAR or
without a catalog-name match are skipped (shown by `make sheet N=...`), so the
selection is deterministic. Use `SHEET=<path>` to point at another inventory
CSV.

`make programs` scrapes SEACAR's monitoring-program catalog (cached under
`data/catalog/`, works offline afterwards) and shows only Submerged Aquatic
Vegetation programs by default — use `ALL=1` for every program, or
`python -m seacar_seagrass_to_dwc programs --habitat "Submerged Aquatic
Vegetation" --json` for machine-readable output.

Batch runs are **resumable**: completed stages are skipped via sentinels, one
dataset's failure doesn't block the rest (`run --all` collects failures and
exits nonzero at the end), and the AI stage rotates models
(`OPENCODE_FALLBACK_MODELS`) when quota runs out.

## Make targets

| Target | What it does |
|---|---|
| `make help` / `make targets` | list every target with a short description |
| `make programs` | list SEACAR programs to choose from (seagrass-only; `ALL=1` for all) |
| `make sheet N=3` | show the first 3 Seagrass datasets in the BEM inventory sheet |
| `make add DATASETS="570 565"` / `make add N=3` | onboard programs from that catalog (`datasets/<id>/summary.md`) |
| `make dataset DATASET_ID=<id>` / `make dataset N=3` | fetch + AI transform + review-gated archive, by id or first N from the sheet |
| `make all [N=3]` | the same chain for every dataset under `datasets/*/`, or the first N from the sheet |
| `make archive DATASET_ID=<id>` / `make archives` | deterministic DwC-A build + validate (`FORCE=1` for drafts) |
| `make status` | stage / counts / review status per dataset |
| `make report` / `make preview` | render the site / host it live at `http://localhost:4321` |
| `make deploy` | render locally, publish rendered HTML to GitHub Pages |
| `make clean [DATASET_ID=<id>]` | drop generated outputs, keep review docs |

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
