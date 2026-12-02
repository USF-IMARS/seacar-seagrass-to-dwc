# Plan: seacar-seagrass-to-dwc

Turn **SEACAR seagrass program datasets** into reviewed Darwin Core Archives
(Event core + Occurrence + MeasurementOrFact extensions, ready for IPT), with an
AI-assisted transformation stage and a **quarto review website** as the core
human-review artifact.

This merges two parent projects, taking the best of each:

| Parent | What it got right | What we drop |
|---|---|---|
| `../seacar-to-dwc` | fully deterministic pipeline: auto-discover/fetch/parse from `data.florida-seacar.org`, `Ref_Species` taxonomy, WoRMS LSID cache, review front-matter machinery, quarto report with ⚠️/✅ banners | the single hardcoded transform (only ever worked for program 570) |
| `../seacar2dwc` | per-dataset AI-generated `transform.py` + `transformation.md` via opencode, shared column contract, deterministic archive build + validation, `reviewed: true` gate, batch run report | manual multi-GB `data/input/` placement, AI having to explore raw files blind, the redundant AI archive stage, non-seagrass datasets |

## Scope

SEACAR programs with **Submerged Aquatic Vegetation** habitat (the ~25 SAV
programs from `seacar2dwc`'s corpus). Water-column-adjacent SAV programs
(tagged "SAV Water Column") are included; pure wetland (71), fish/fauna
(965-fauna), and no-data (911) programs are out. Mapping/acreage programs
(3014, 3016, 566, 4045) are in with the documented "occurrence table may be
empty" expectation.

## Architecture

```
                     ┌─ deterministic ────────┐   ┌──── AI (opencode) ────┐   ┌── deterministic ───────┐
  SEACAR program id ▶│ discover → fetch →     │──▶│ generate transform.py │──▶│ build + validate DwC-A │──▶ reports
   (datasets/<id>/   │ parse → profile →      │   │ + transformation.md   │   │ + EML + archive_       │    (quarto site,
    summary.md)      │ WoRMS pre-resolve      │   │ run + validate loop   │   │   summary.md           │    local render)
                     └────────────────────────┘   └───────────────────────┘   └────────────────────────┘
                                                              ▲ human review: reviewed: true gates stage 4
```

- **Deterministic everything that can be deterministic.** Fetch, profiling,
  WoRMS pre-resolution, archive assembly, validation, EML, and the
  deterministic parts of the review docs never touch a model.
- **AI only where judgment is needed:** how *this* dataset's quirks map into
  the shared contract. One prompt writes `transformation.md` (human review
  doc) and `transform.py` (deterministic, offline mapping code), runs it, and
  must satisfy the contract validation before the stage is "done."
- **No AI in the archive stage** (a `seacar2dwc` lesson): the build script
  assembles the zip from the contract tables and writes `archive_summary.md`
  from profile facts + validation results.

## Repo layout

```
seacar-seagrass-to-dwc/
  plan.md  README.md  pyproject.toml  Makefile  .gitignore
  docs/dwc-target.md              # the DwC target contract (columns, keys, taxonomy, EML)
  prompts/transformation.md       # the one AI prompt template
  datasets/<id>/                  # summary.md  ← the only file you create to onboard a dataset
  data/
    raw/<id>/                     # fetched standardized export (gitignored)
    profile/<id>/                 # raw_data_profile.json, report_meta.json (gitignored)
    taxonomy_cache/               # worms_lsids.json (gitignored)
  transformations/<id>/           # transform.py, transformation.md, output/ (code+docs tracked)
  archives/<id>/archive/          # DwC-A + archive_summary.md (gitignored except summary doc)
  src/seacar_seagrass_to_dwc/     # the package (below)
  report/                         # quarto review site (below)
  tests/                          # offline, fixture-based
```

Package modules (mostly ported from the parents):

- `discover.py` `fetch.py` `parse.py` `taxonomy.py` `worms.py` `keys.py`
  `profile.py` — ported near-verbatim from `seacar-to-dwc`.
- `contract.py` — from `seacar2dwc`'s `dwc_common.py`: the single source of
  truth for table columns, term URIs, key/integrity checks.
- `build_archive.py` `validate.py` — from `seacar2dwc`'s scripts, as an
  importable library + CLI.
- `reviewable_docs.py` — front matter + `reviewed` badge machinery (one
  implementation of "what does reviewed mean").
- `docs_scaffold.py` — scaffolds `datasets/<id>/summary.md` (identity +
  AI-drafting instructions) and `archives/<id>/archive_summary.md`.
- `ai.py` — opencode runner: renders the prompt, runs `opencode run --auto`
  with a titled session, nudges on missing outputs, **validates the output
  contract and feeds failures back to the same session** (bounded retries,
  model rotation for quota exhaustion).
- `report_bundle.py` — after every stage, writes the small per-dataset
  `report/bundles/<id>/` data the site renders from (gitignored; see below).
- `pipeline.py` — the CLI orchestrating stages: `fetch`, `transform`,
  `archive`, `run` (all three), `list`, `status`.

## Pipeline stages

### 1. `fetch` (deterministic)
Discover the program page → download + extract the standardized export to
`data/raw/<id>/` → parse (dedupe, `Include` filter) → write
`data/profile/<id>/raw_data_profile.json` (rows, stations, SpeciesIDs, QAQC
flags, non-taxon/unresolved species) → pre-resolve `Ref_Species` names to
WoRMS LSIDs into `data/taxonomy_cache/worms_lsids.json` (best-effort, cached,
so the AI stage never needs the network) → scaffold `datasets/<id>/summary.md`
if missing → write the report bundle skeleton. Sentinel: profile JSON exists.

### 2. `transform` (AI)
`ai.py` renders `prompts/transformation.md` for the dataset (pointing at the
fetched files, the profile JSON, the WoRMS cache, and `docs/dwc-target.md`)
and runs opencode. The prompt requires:
- `transform.py` — deterministic, offline, CLI: `--input-dir/--output-dir`
- `transformation.md` — human review doc with `reviewed: false` front matter
- `output/{event,occurrence,emof}.csv` with the exact contract columns,
  `dataset.json`, `profile.json` (row-accounting: every source row mapped or
  listed as excluded with a reason)

After the model finishes, the runner validates outputs against
`contract.py` (column order, key uniqueness, referential integrity, required
`profile.json` keys) and feeds any failure back into the same session for a
bounded number of retries, rotating models if one is exhausted/failing.
Sentinel: `output/event.csv` exists *and* validation passed. Failure after
retries is recorded in `transformations/<id>/error.log` and does not abort a
batch.

### 3. `archive` (deterministic, review-gated)
Refuses to run unless `transformation.md` has `reviewed: true` (`FORCE=1` for
drafts). Rebuilds the tables from `transform.py`, assembles the DwC-A via
`build_archive.py` (contract columns → TSVs → `meta.xml` → `eml.xml` from
`dataset.json` → zip), validates via `validate.py`, and writes
`archives/<id>/archive_summary.md` deterministically (counts, coverage,
validation results, warnings, review checklist; `reviewed: false`).

### 4. Reports (quarto site, rendered locally)
The site is the **review surface**, structured so a program manager who knows
the field data can check each step without opening a CSV. It renders only
from `report/bundles/<id>/` (small JSON files with a fixed schema, gitignored,
regenerated by `report_bundle.py` after every stage) plus the human-editable
write-ups:

- **`index.qmd`** — basic index: what the project is, pipeline in three lines,
  review-badge explainer.
- **`listing.qmd`** — grid gallery of dataset pages with review-status badges.
- **`reports/<id>.qmd`** — per-dataset review page, same sections every time,
  each labeled with who produced it: status header (stage badges + sign-off
  table) · program identity · raw-data summary (`summary.md` + badge) · raw
  data profile · coverage map + date histogram · transformation
  (`transformation.md` + badge) · applied mapping table (what each
  ParameterID/SpeciesID became) · validation results (pass/fail table) ·
  species table (incl. WoRMS resolution) · measurement checks (per-type
  distributions; **Braun-Blanquet → percentCover midpoint table**) · archive
  summary + link to the SEACAR source page.
- **`across.qmd`** — cross-dataset page: totals, per-program table (links to
  pages, doubles as status dashboard), all-station map colored by program,
  events/year stacked by program, Braun-Blanquet class distributions across
  programs, measurement-type inventory, unresolved-taxa burden.

Chart guards: heavy datasets are aggregated before plotting (value-count
caps, map downsampling) so rendering ~25 pages stays fast.

### Deployment (GitHub Pages)

Render happens **locally where the data is**; only the rendered `_site/` ships:

```make
deploy:
	cd report && quarto publish gh-pages --no-prompt
```

- No CI render workflow (no data on GitHub). No GitHub Releases required —
  download links point at the SEACAR program source page.
- Only text is tracked on GitHub: package, Makefile, prompts, docs, and the
  human write-ups. `report/bundles/`, `reports/`, `_site/`, raw data,
  archives are gitignored.
- First-time setup: `git init`, push `main`, `make deploy` once, point
  Settings → Pages at the `gh-pages` branch.

## Make targets

```make
make help / make targets      # list every target with a short description
make programs                 # list SEACAR programs to choose from (seagrass-only)
make sheet N=3                # show the first 3 Seagrass=Y datasets in the BEM sheet
make add DATASETS="570 3014"  # onboard chosen programs (creates datasets/<id>/summary.md)
make add N=3                  # ... or the first N from the BEM sheet
make dataset DATASET_ID=570   # fetch → profile → AI transform (one program; accepts several)
make dataset N=3              # ... or the first N from the BEM sheet
make all [N=3]                # the same chain for every onboarded dataset (or first N in sheet)
make archive DATASET_ID=570   # review-gated deterministic DwC-A build+validate (FORCE=1)
make archives                 # archive every reviewed dataset
make status                   # stage/counts/validation/review table
make report                   # quarto render (no publish)
make preview                  # host the site at http://localhost:4321 for reviewing
make deploy                   # render + publish _site to gh-pages
make clean [DATASET_ID=<id>]  # drop generated outputs, keep review docs
```

- Stages skip via sentinels so `make all` is **resumable** after crashes or
  quota exhaustion; `TRANSFORM=1` / `FETCH=1` forces a redo.
- One dataset's failure never aborts a batch; failures are summarized at the
  end and exit nonzero. `make -j` works (targets independent) but the default
  is sequential — parallel AI runs just burn quota faster.
- Dataset discovery: `python -m seacar_seagrass_to_dwc list` globs
  `datasets/*/summary.md` (skipping `_template`). Onboarding = create
  `datasets/<id>/summary.md` with `program_id` front matter.

## Review workflow

1. `make dataset DATASET_ID=<id>` → `make preview` → open the dataset's page.
2. Findings go back into the artifacts, never the report: edit
   `transformation.md` wording, fix `transform.py`, or add notes for the next
   AI run; rerun the stage.
3. Sign-off: flip `reviewed: true` (+ `reviewed_by`/`reviewed_at`) in
   `transformation.md` front matter → `make archive` unblocks.
4. Review `archive_summary.md` the same way; when both are reviewed, the
   archive is IPT-ready. Re-render/deploy to update the site.

## Key design rules (from `docs/dwc-target.md`)

- Event grain: one Event = one quadrat read at one station on one date
  (`ProgramID, ProgramLocationID, SampleDate, QuadIdentifier`), verified per
  dataset; mapping/acreage programs document their own grain.
- Natural readable keys (`urn:seacar:event:570:MP05:2021-03-15:450`,
  occurrence/eMoF nested under their parents); dataset id included so
  archives can't collide.
- Not every SpeciesID is a taxon: SEACAR placeholder codes ("Total seagrass",
  "No grass in quadrat", "Drift algae") become event-level facts/remarks,
  never fabricated Occurrences.
- Presence/Absence is `occurrenceStatus`, never a duplicate eMoF row; absence
  records are kept for real taxa.
- Braun-Blanquet classes → `percentCover` midpoints (0.1/0.5/2.5/15/38/63/88),
  raw class kept as provenance in `measurementMethod`/`measurementRemarks`.
- Taxonomy from `Ref_Species` (offline, SEACAR's own reconciliation) +
  `scientificNameID` as WoRMS LSIDs from the pipeline's pre-resolved cache.
- Every source row accounted for: mapped or excluded with a reason in
  `profile.json`.

## Plan review (risks, simplifications, deferrals)

**Risks & mitigations**
- *AI mapping can be semantically wrong while contract-valid.* Mitigation:
  validation catches structure; the human review page is the real backstop —
  that's why the report is the core artifact.
- *Prompt/contract drift.* Mitigation: `contract.py` is the single source;
  the prompt points at it rather than restating columns. A test asserts the
  prompt and `docs/dwc-target.md` list the same columns.
- *WoRMS/network flakiness.* Pre-resolution is best-effort and cached;
  unresolved names degrade to blank `scientificNameID` + a profile warning,
  never a failure.
- *Quarto/jupyter environment quirks.* Kernel pinned (`jupyter: python3`),
  documented, matching the parent repo's fix.
- *Free-tier quota exhaustion mid-batch.* Model rotation + per-dataset retry +
  resumable sentinels.

**Simplifications decided during planning**
- One EML builder (from `dataset.json`), not two — drops `seacar-to-dwc`'s
  scrape-based `eml.py`.
- No AI archive stage; `archive_summary.md` is deterministic.
- No CI render; `make deploy` ships rendered HTML only.
- Site renders from report bundles, never raw CSVs.

**Deferred (v1 out)**
- Per-dataset portable `README.md` assembly (the quarto page covers review;
  a later `case_study.py` port can add the build-free copy).
- Shared `measurement_vocab.yaml` — per-dataset AI mapping replaces it;
  a curated vocabulary can be extracted from reviewed transforms later.
- SeagrassNet/PANGAEA as a second source (the adapter question).
- Bulk porting `seacar2dwc`'s 31 unreviewed `transform.py` drafts as seeds —
  an operational step to do per-dataset when running each one.

## Milestones

1. **Scaffold** (this work): package ports, contract, build/validate, AI
   runner, pipeline CLI, Makefile, prompt, docs, quarto site, tests.
2. **First dataset end-to-end**: run program 570 through all stages; review
   page renders with real data.
3. **Batch**: `make all` over the SAV corpus; triage failures; distribute
   reviews.
4. **Site polish + deploy**: across-page refinements, `make deploy`, review
   queue driven from the dashboard.
