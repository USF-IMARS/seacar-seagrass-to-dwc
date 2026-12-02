SHELL := /bin/bash
.DEFAULT_GOAL := help

PYTHON ?= python3
MODULE := seacar_seagrass_to_dwc
DATASET_ID ?=
DATASETS ?=
N ?=
SHEET ?= $(CURDIR)/FL DEP BEM Inventory & OBIS Ingestion Compilation - Final BEM.csv
FORCE ?=

export PYTHON

# dataset ids already onboarded (datasets/*/summary.md front matter)
ONBOARDED := $(shell $(PYTHON) -m $(MODULE) list 2>/dev/null)

# first N SEACAR datasets flagged Seagrass=Y in the inventory sheet, in sheet
# order (lazy: only resolved when a target actually uses N)
SHEET_IDS = $(shell $(PYTHON) -m $(MODULE) sheet --sheet "$(SHEET)" $(if $(N),--limit $(N),))

# per-stage redo flags (sentinels normally skip completed stages)
TRANSFORM_FLAG := $(if $(TRANSFORM),--force,)
ARCHIVE_FLAG := $(if $(FORCE),--force,)

.PHONY: help targets datasets programs sheet add dataset all archive archives status report preview serve deploy clean

# `make` (default) or `make help` shows every target below plus the variables.
# Annotate targets with `## <short description>` so this stays in sync.
targets: ## List make targets with short descriptions
	@echo "seacar-seagrass-to-dwc -- SEACAR seagrass datasets to reviewed Darwin Core Archives"
	@echo ""
	@echo "Targets:"
	@awk 'BEGIN {FS = ":.*## "} /^[a-zA-Z0-9_-]+([[:space:]]+[a-zA-Z0-9_-]+)*:.*## / { n=split($$1, names, /[[:space:]]+/); for (i=1; i<=n; i++) printf "  %-22s %s\n", names[i], $$2 }' $(MAKEFILE_LIST)

help: targets ## Show target list plus variable hints
	@echo ""
	@echo "Variables:"
	@echo "  DATASET_ID=\"<id> ...\"  limit targets to the given dataset(s)"
	@echo "  DATASETS=\"<id> ...\"    programs to onboard with \`make add\`"
	@echo "  N=<n>                run the first n SEACAR seagrass datasets from the inventory sheet"
	@echo "  SHEET=<path>          inventory CSV (default: the BEM sheet in the repo root)"
	@echo "  ALL=1                \`make programs\`: include non-seagrass programs"
	@echo "  REFRESH=1            \`make programs\`/\`make add\`: re-scrape the SEACAR catalog"
	@echo "  TRANSFORM=1          redo the AI transform even if valid outputs exist"
	@echo "  FETCH=1              (delete data/profile/<id>/ to re-fetch)"
	@echo "  FORCE=1              build a draft archive from an unreviewed transformation"
	@echo "  OPENCODE_MODEL=...   model for the AI stage; OPENCODE_FALLBACK_MODELS rotate on failure"

datasets: ## List onboarded datasets
	@printf '%s\n' $(ONBOARDED)

programs: ## List SEACAR programs (seagrass-only; ALL=1 for all)
	@$(PYTHON) -m $(MODULE) programs $(if $(ALL),--all,) $(if $(REFRESH),--refresh,)

# show which dataset ids N=... would select from the inventory sheet
sheet: ## Show first N datasets from the BEM inventory sheet
	@$(PYTHON) -m $(MODULE) sheet --sheet "$(SHEET)" $(if $(N),--limit $(N),)

# onboard chosen SEACAR programs: creates datasets/<id>/summary.md from the catalog
add: ## Onboard datasets by id or N from the sheet
	@if [ -n "$(DATASETS)" ] && [ -n "$(N)" ]; then \
		echo "error: use either DATASETS=... or N=..., not both" >&2; exit 2; \
	fi
	@if [ -z "$(DATASETS)$(N)" ]; then \
		echo "error: DATASETS or N is required, e.g. make add DATASETS=\"570 3014\" or make add N=3" >&2; \
		echo "hint: run 'make sheet N=3' to preview the sheet selection" >&2; exit 2; \
	fi
	$(PYTHON) -m $(MODULE) add $(if $(N),$(SHEET_IDS),$(DATASETS)) $(if $(REFRESH),--refresh,)

# one or more datasets: fetch -> AI transform -> archive (archive respects the review gate)
dataset: ## Fetch + AI transform one or more datasets
	@if [ -n "$(DATASET_ID)" ] && [ -n "$(N)" ]; then \
		echo "error: use either DATASET_ID=... or N=..., not both" >&2; exit 2; \
	fi
	@if [ -z "$(DATASET_ID)$(N)" ]; then \
		echo "error: DATASET_ID or N is required, e.g. make dataset DATASET_ID=570 or make dataset N=3" >&2; \
		echo "hint: run 'make sheet N=3' to preview the sheet selection" >&2; \
		exit 2; \
	fi
	$(PYTHON) -m $(MODULE) run $(if $(N),$(SHEET_IDS),$(DATASET_ID)) $(ARCHIVE_FLAG)

all: ## Run every onboarded dataset (or first N from the sheet)
	@if [ -z "$(ONBOARDED)$(N)" ]; then \
		echo "error: no datasets onboarded under datasets/*/summary.md" >&2; \
		echo "hint: run 'make add N=3' (or DATASETS=\"...\") to onboard from the BEM sheet" >&2; exit 2; \
	fi
	$(PYTHON) -m $(MODULE) run $(if $(N),$(SHEET_IDS),--all) $(ARCHIVE_FLAG)

ARCHIVE_IDS = $(if $(N),$(SHEET_IDS),$(ONBOARDED))

archive: ## Build + validate one reviewed Darwin Core Archive
	@if [ -z "$(DATASET_ID)" ]; then \
		echo "error: DATASET_ID is required, e.g. make archive DATASET_ID=570" >&2; \
		echo "hint: run 'make archives' to archive every onboarded dataset" >&2; exit 2; \
	fi
	@for id in $(DATASET_ID); do \
		$(PYTHON) -m $(MODULE) archive $$id $(ARCHIVE_FLAG) || exit $$?; \
	done

archives: ## Archive every reviewed dataset (or first N from the sheet)
	@ids="$(ARCHIVE_IDS)"; \
	if [ -z "$$ids" ]; then \
		echo "error: no datasets selected (onboard with 'make add ...' or pass N=3)" >&2; exit 2; \
	fi; \
	for id in $$ids; do \
		$(PYTHON) -m $(MODULE) archive $$id $(ARCHIVE_FLAG) || exit $$?; \
	done

status: ## Show stage/counts/review status per dataset
	$(PYTHON) -m $(MODULE) status

report: ## Render the Quarto review site locally
	cd report && quarto render

# live local preview: renders (running the pre-render generate_reports.py step)
# then serves _site on localhost with hot reload -- edit a write-up, flip a
# review flag, and the page updates without a manual re-render. --no-browser
# keeps it headless-friendly; open the printed URL yourself (quarto still
# prints it even with --no-browser).
PORT ?= 4321
preview serve: ## Serve the Quarto site at http://localhost:4321
	cd report && quarto preview --port "$(PORT)" --no-browser

deploy: ## Render + publish the site to GitHub Pages
	cd report && quarto publish gh-pages --no-prompt

clean: ## Drop generated outputs, keep review docs
	@if [ -n "$(DATASET_ID)" ]; then \
		for id in $(DATASET_ID); do \
			rm -rf "data/raw/$$id" "data/profile/$$id" \
			       "transformations/$$id/output" "archives/$$id/archive" \
			       "report/bundles/$$id"; \
		done; \
	else \
		rm -rf data/raw data/profile data/taxonomy_cache data/catalog \
		       transformations/*/output archives/*/archive report/bundles \
		       report/reports report/_site; \
	fi
