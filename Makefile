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

.PHONY: help datasets programs sheet add dataset all archive archives status report preview serve deploy clean

help:
	@echo "seacar-seagrass-to-dwc -- SEACAR seagrass datasets to reviewed Darwin Core Archives"
	@echo ""
	@echo "Choosing datasets:"
	@echo "  make programs                  list SEACAR programs (seagrass-only; ALL=1 for all programs)"
	@echo "  make sheet N=3                 list the first 3 datasets from the BEM inventory sheet"
	@echo "  make add DATASETS=\"570 3014\"   onboard programs by creating datasets/<id>/summary.md"
	@echo "  make datasets                  list datasets already onboarded"
	@echo ""
	@echo "Processing:"
	@echo "  make dataset DATASET_ID=<id>   fetch + AI transform one dataset (through review gate)"
	@echo "                                 (accepts several: DATASET_ID=\"570 3014 3016\")"
	@echo "  make dataset N=3               same chain for the first 3 datasets in the BEM sheet"
	@echo "  make all [N=3]                 the same chain for every onboarded dataset (or first N in sheet)"
	@echo "  make archive DATASET_ID=<id>   review-gated deterministic DwC-A build + validate"
	@echo "  make archives [N=3]            archive every reviewed dataset (or first N in sheet)"
	@echo "  make status                    stage / review-status table"
	@echo ""
	@echo "Review site:"
	@echo "  make report                    render the quarto review site locally"
	@echo "  make preview                   host the quarto review site at http://localhost:4321"
	@echo "  make deploy                    render + publish the site to GitHub Pages"
	@echo "  make clean [DATASET_ID=<id>]   drop generated outputs, keep review docs"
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

datasets:
	@printf '%s\n' $(ONBOARDED)

programs:
	@$(PYTHON) -m $(MODULE) programs $(if $(ALL),--all,) $(if $(REFRESH),--refresh,)

# show which dataset ids N=... would select from the inventory sheet
sheet:
	@$(PYTHON) -m $(MODULE) sheet --sheet "$(SHEET)" $(if $(N),--limit $(N),)

# onboard chosen SEACAR programs: creates datasets/<id>/summary.md from the catalog
add:
	@if [ -n "$(DATASETS)" ] && [ -n "$(N)" ]; then \
		echo "error: use either DATASETS=... or N=..., not both" >&2; exit 2; \
	fi
	@if [ -z "$(DATASETS)$(N)" ]; then \
		echo "error: DATASETS or N is required, e.g. make add DATASETS=\"570 3014\" or make add N=3" >&2; \
		echo "hint: run 'make sheet N=3' to preview the sheet selection" >&2; exit 2; \
	fi
	$(PYTHON) -m $(MODULE) add $(if $(N),$(SHEET_IDS),$(DATASETS)) $(if $(REFRESH),--refresh,)

# one or more datasets: fetch -> AI transform -> archive (archive respects the review gate)
dataset:
	@if [ -n "$(DATASET_ID)" ] && [ -n "$(N)" ]; then \
		echo "error: use either DATASET_ID=... or N=..., not both" >&2; exit 2; \
	fi
	@if [ -z "$(DATASET_ID)$(N)" ]; then \
		echo "error: DATASET_ID or N is required, e.g. make dataset DATASET_ID=570 or make dataset N=3" >&2; \
		echo "hint: run 'make sheet N=3' to preview the sheet selection" >&2; \
		exit 2; \
	fi
	$(PYTHON) -m $(MODULE) run $(if $(N),$(SHEET_IDS),$(DATASET_ID)) $(ARCHIVE_FLAG)

all:
	@if [ -z "$(ONBOARDED)$(N)" ]; then \
		echo "error: no datasets onboarded under datasets/*/summary.md" >&2; \
		echo "hint: run 'make add N=3' (or DATASETS=\"...\") to onboard from the BEM sheet" >&2; exit 2; \
	fi
	$(PYTHON) -m $(MODULE) run $(if $(N),$(SHEET_IDS),--all) $(ARCHIVE_FLAG)

ARCHIVE_IDS = $(if $(N),$(SHEET_IDS),$(ONBOARDED))

archives:
	@ids="$(ARCHIVE_IDS)"; \
	if [ -z "$$ids" ]; then \
		echo "error: no datasets selected (onboard with 'make add ...' or pass N=3)" >&2; exit 2; \
	fi; \
	for id in $$ids; do \
		$(PYTHON) -m $(MODULE) archive $$id $(ARCHIVE_FLAG) || exit $$?; \
	done

status:
	$(PYTHON) -m $(MODULE) status

report:
	cd report && quarto render

# live local preview: renders (running the pre-render generate_reports.py step)
# then serves _site on localhost with hot reload -- edit a write-up, flip a
# review flag, and the page updates without a manual re-render. --no-browser
# keeps it headless-friendly; open the printed URL yourself (quarto still
# prints it even with --no-browser).
PORT ?= 4321
preview serve:
	cd report && quarto preview --port "$(PORT)" --no-browser

deploy:
	cd report && quarto publish gh-pages --no-prompt

clean:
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
