# Plan: seacar-seagrass-to-dwc

Turn **SEACAR seagrass program datasets** into reviewed Darwin Core Archives
(Event core + Occurrence + MeasurementOrFact extensions, ready for IPT), with an
AI-assisted transformation stage and a **quarto archive QA website** that
reports the final archive's data details for human checking.

This merges two parent projects, taking the best of each:

| Parent | What it got right | What we drop |
|---|---|---|
| `../seacar-to-dwc` | fully deterministic pipeline: auto-discover/fetch/parse from `data.florida-seacar.org`, `Ref_Species` taxonomy, WoRMS LSID cache, review front-matter machinery, quarto report with ⚠️/✅ banners | the single hardcoded transform (only ever worked for program 570) |
| `../seacar2dwc` | per-dataset AI-generated `transform.py` + `transformation.md` via opencode, shared column contract, deterministic archive build + validation, `reviewed: true` sign-off tracking, batch run report | manual multi-GB `data/input/` placement, AI having to explore raw files blind, the redundant AI archive stage, non-seagrass datasets |

## Scope

Every dataset flagged `Y` in the **Seagrass** column of the BEM inventory
sheet (`FL DEP BEM Inventory & OBIS Ingestion Compilation - Final BEM.csv`)
whose repository is SEACAR -- 31 programs as of 2026-12-04 (the one non-SEACAR
row, FWC's SIMM program, is skipped). The sheet is the only selection rule: no
program is added or excluded by hand.

Within a selected program, **all recorded taxa are included** (macroalgae,
other SAV, fauna), not only seagrasses. Programs with little or no observation
data (e.g. mapping/acreage programs, 911) still run; an empty occurrence table
is an expected outcome that the review site shows, not a reason to skip.

## Architecture

```
                     ┌─ deterministic ────────┐   ┌──── AI (agent CLI) ───┐   ┌── deterministic ───────┐
  SEACAR program id ▶│ discover → fetch →     │──▶│ generate transform.py │──▶│ build + validate DwC-A │──▶ reports
   (datasets/<id>/   │ parse → profile →      │   │ + transformation.md   │   │ + EML + archive_       │    (quarto site,
    summary.md)      │ WoRMS pre-resolve      │   │ run + validate loop   │   │   summary.md           │    local render)
                     └────────────────────────┘   └───────────────────────┘   └────────────────────────┘
```

- **Simple transforms, verified archives.** Keeping each transformation short
  and checking data quality on the final archive (the review site's OBIS checks)
  matters more than carrying every source intricacy into the archive. Leave a
  quirk out and document it rather than add special-case mapping logic.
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
- **Review is tracking, not a gate:** the archive is built once the transform
  outputs validate, even if the write-ups are still unreviewed. Review flags
  live in the write-ups; the quarto archive QA report shows only final-archive
  data details.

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

- `sav.py` — shared SAV transform steps every `transform.py` calls: read the
  export, taxonomy/LSIDs, events, occurrences, measurements (converters per
  ParameterID: Braun-Blanquet, percent cover), `profile.json`/`dataset.json`.
- `discover.py` `fetch.py` `parse.py` `taxonomy.py` `worms.py`
  `profile.py` — ported near-verbatim from `seacar-to-dwc`.
- `contract.py` — from `seacar2dwc`'s `dwc_common.py`: the single source of
  truth for table columns, term URIs, key/integrity checks.
- `build_archive.py` `validate.py` — from `seacar2dwc`'s scripts, as an
  importable library (run via `python -m seacar_seagrass_to_dwc archive <id>`).
- `reviewable_docs.py` — front matter parsing (one
  implementation of "what does reviewed mean").
- `docs_scaffold.py` — scaffolds `datasets/<id>/summary.md` (identity +
  AI-drafting instructions) and `archives/<id>/archive_summary.md`.
- `ai.py` — agent runner: renders the prompt, runs the backend `AI_BACKEND`
  names (`opencode run --auto` by default, or headless Claude Code
  `claude -p` with `AI_BACKEND=claude`) in a fresh session, nudges on missing outputs, **validates the output
  contract and feeds failures back to the same session** (bounded retries,
  rotation across the backend's models: opencode free models, or
  `CLAUDE_MODEL` / `CLAUDE_FALLBACK_MODELS`).
- `report_bundle.py` — once an archive exists, writes the small per-dataset
  `report/bundles/<id>/archive_details.json` the site renders from (gitignored;
  see below); `archive_details.py` computes it from the final DwC-A tables,
  EML, `meta.xml`, and zip.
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
and runs the AI backend (opencode by default; `AI_BACKEND=claude` for Claude
Code). The prompt requires:
- `transform.py` — deterministic, offline, CLI: `--input-dir/--output-dir`;
  built on the shared `sav.py` steps, holding only the dataset's choices
- `transformation.md` — human review doc with `reviewed: false` front matter
- `output/{event,occurrence,emof}.csv` with the exact contract columns,
  `dataset.json`, `profile.json` (row-accounting: every source row mapped or
  listed as excluded with a reason)

After the model finishes, the runner validates outputs against
`contract.py` (column order, key uniqueness, referential integrity, required
`profile.json` keys) and feeds any failure back into the same session for a
bounded number of retries, rotating through the backend's models if one is
exhausted/failing.
Sentinel: `output/event.csv` exists *and* validation passed. Failure after
retries is recorded in `transformations/<id>/error.log` and does not abort a
batch.

### 3. `archive` (deterministic)
Runs once the transform outputs validate, regardless of review status.
Rebuilds the tables from `transform.py`, assembles the DwC-A via
`build_archive.py` (contract columns → TSVs → `meta.xml` → `eml.xml` from
`dataset.json` → zip), validates via `validate.py`, and writes
`archives/<id>/archive_summary.md` deterministically (counts, coverage,
validation results, warnings, review checklist). The archive summary starts
with `reviewed: false`; human sign-off is tracked by the front matter rather
than blocking the build, and is not part of the archive QA report.

### 4. Reports (quarto site, rendered locally)
The site is an **archive QA surface**, structured so a program manager who
knows the field data can check the final archive without opening its tables.
A page is generated only for a completed archive, and everything on it is
computed from `report/bundles/<id>/archive_details.json` (gitignored,
regenerated from the final archive by `report_bundle.py` /
`archive_details.py`):

- **`index.qmd`** — what the archive QA site shows and which final-archive
  details each page covers.
- **`listing.qmd`** — grid gallery of completed-archive pages.
- **`reports/<id>.qmd`** — per-archive data page: archive overview and counts ·
  spatial extent, zoomable station map over tile basemaps, localities · temporal
  extent and events per year · taxonomic extent, occurrence status, unresolved
  WoRMS LSIDs, classification completeness · measurement types, units, methods,
  and ranges · validation, table relationships, blank fields, controlled values
  · archive files, EML metadata, and sample records.
- **`across.qmd`** — cross-archive page: totals, one summary/QA table per
  archive, and a single zoomable map of all archived stations, one layer per dataset.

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
make run N=3                  # pipeline for the first 3 Seagrass=Y datasets in the BEM sheet
make run                      # ... or every dataset in the BEM sheet
make run ID="570 3014"        # ... or explicit dataset id(s)
make status                   # stage/counts/validation/review table
make preview                  # host the site at http://localhost:4321 for reviewing
make deploy                   # render + publish _site to gh-pages
```

- Fetch/transform stages skip via sentinels so `make run` is **resumable**
  after crashes or quota exhaustion. A dataset that already has an archive is
  skipped; `REBUILD=1` rebuilds archives (re-runs `transform.py`, no AI) and
  `FORCE=1` also redoes the AI transform.
- One dataset's failure never aborts a batch; failures are summarized at the
  end and exit nonzero. The default is sequential — parallel AI runs just burn
  quota faster.
- Dataset discovery: the BEM inventory's `Seagrass=Y` rows resolve to SEACAR
  program ids in sheet order. `make run ID=...` is the explicit-id escape
  hatch; fetching also auto-scaffolds a missing
  `datasets/<id>/summary.md`.

## Review workflow

1. `make run ID=<id>` builds the archive as soon as the transform validates;
   then `make preview` and open the dataset's archive-data page to check
   spatial, temporal, taxonomic, and measurement extent.
2. Findings go back into the artifacts, never the report: edit
   `transformation.md` wording, fix `transform.py`, or add notes for the next
   AI run; rerun the same command.
3. Sign-off: flip `reviewed: true` (+ `reviewed_by`/`reviewed_at`) in
   `transformation.md` front matter. Review flags are tracking only; they are
   not rendered on the archive QA page.
4. Review `archive_summary.md` the same way; when both are reviewed, the
   archive is IPT-ready. Re-render/deploy to update the site.

## Key design rules (from `docs/dwc-target.md`)

- Event grain: one Event = one quadrat read at one station on one date
  (`ProgramID, ProgramLocationID, SampleDate, QuadIdentifier`), verified per
  dataset; mapping/acreage programs document their own grain.
- Natural readable keys (`urn:seacar:event:570:MP05:2021-03-15:450`,
  occurrence/eMoF nested under their parents); dataset id included so
  archives can't collide.
- Not every SpeciesID is a taxon: SEACAR seagrass/macroalgae aggregates
  ("Total seagrass", "No grass in quadrat", "Drift algae") become event-level
  facts/remarks, never fabricated Occurrences. Higher-rank codes with no
  ScientificName (Porifera, "Unknown barrel sponge") are Occurrences at that
  rank.
- measurementType follows the GOOS seagrass EOV dictionary (Duffy et al.
  2026): `percentCover` (seagrass), `macroalgaeCover`, `shootDensity`,
  `waterClarity`, ...; the archive build adds NERC `measurementTypeID` /
  `measurementUnitID`.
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
- Site renders from archive-derived report bundles, never raw CSVs or
  transformation outputs.

**Deferred (v1 out)**
- Per-dataset portable `README.md` assembly (the archive QA page covers data
  checks; a later `case_study.py` port can add the build-free copy).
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
3. **Batch**: `make run` over the SAV corpus; triage failures; distribute
   reviews.
4. **Site polish + deploy**: across-page refinements, `make deploy`, review
   queue driven from the dashboard.
