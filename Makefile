SHELL := /bin/bash
.DEFAULT_GOAL := help

PYTHON ?= python3
MODULE := seacar_seagrass_to_dwc
N ?=
ID ?=
SHEET ?= $(CURDIR)/FL DEP BEM Inventory & OBIS Ingestion Compilation - Final BEM.csv
FORCE ?=
REBUILD ?=
PORT ?= 4321

export PYTHON

# First N SEACAR datasets flagged Seagrass=Y in the inventory sheet, in sheet
# order. No N means every resolved dataset. Lazy: only resolved when `run` uses it.
SHEET_IDS = $(shell $(PYTHON) -m $(MODULE) sheet --sheet "$(SHEET)" $(if $(N),--limit $(N),))

FORCE_FLAG := $(if $(FORCE),--force,) $(if $(REBUILD),--rebuild,)

.PHONY: help targets run preview serve deploy status

targets: ## List make targets with short descriptions
	@echo "seacar-seagrass-to-dwc -- SEACAR seagrass datasets to validated Darwin Core Archives"
	@echo ""
	@echo "Targets:"
	@awk 'BEGIN {FS = ":.*## "} /^[a-zA-Z0-9_-]+([[:space:]]+[a-zA-Z0-9_-]+)*:.*## / { n=split($$1, names, /[[:space:]]+/); for (i=1; i<=n; i++) printf "  %-22s %s\n", names[i], $$2 }' $(MAKEFILE_LIST)

help: targets ## Show target list plus variable hints
	@echo ""
	@echo "Variables:"
	@echo "  N=<n>             run the first n SEACAR datasets from the inventory sheet"
	@echo "  ID=\"<id> ...\"     run specific dataset id(s) instead of the sheet selection"
	@echo "  SHEET=<path>      inventory CSV (default: the BEM sheet in the repo root)"
	@echo "  REBUILD=1         rebuild archives that already exist (re-run transform.py; no AI)"
	@echo "  FORCE=1           redo the AI transform too (default: skip archived datasets)"
	@echo "  AI_BACKEND=claude    use Claude Code for the AI stage (default: opencode)"
	@echo "  OPENCODE_MODEL=<id>  prefer an opencode/*-free model (paid ids rejected)"
	@echo "  CLAUDE_MODEL=<id>    Claude Code model (default: the CLI's default)"
	@echo "  PORT=<port>       preview port (default 4321)"

run: ## Run the pipeline for N datasets, ID=..., or every dataset in the sheet
	@if [ -n "$(ID)" ] && [ -n "$(N)" ]; then \
		echo "error: use either ID=... or N=..., not both" >&2; exit 2; \
	fi
	@ids="$(if $(ID),$(ID),$(SHEET_IDS))"; \
	if [ -z "$$ids" ]; then \
		echo "error: no datasets selected; check SHEET or the inventory CSV" >&2; exit 2; \
	fi; \
	echo "running dataset(s): $$ids"; \
	$(PYTHON) -m $(MODULE) run $$ids $(FORCE_FLAG)

preview serve: ## Serve the Quarto archive QA site at http://localhost:4321
	cd report && quarto preview --port "$(PORT)" --no-browser

deploy: ## Render + publish the archive QA site to GitHub Pages
	@# The first publish has to be interactive: quarto asks before creating the
	@# gh-pages branch on origin, and refuses to with --no-prompt.
	@if git ls-remote --exit-code --heads origin gh-pages >/dev/null 2>&1; then \
		cd report && quarto publish gh-pages --no-prompt; \
	else \
		echo "origin has no gh-pages branch yet; quarto will ask to create it"; \
		cd report && quarto publish gh-pages; \
	fi

status: ## Show stage/counts/review status per dataset
	$(PYTHON) -m $(MODULE) status
