#!/usr/bin/env python3
"""Pre-render step (see _quarto.yml): emits reports/<dataset_id>.qmd for every
dataset that has a report bundle, by filling template.qmd's placeholders.

Same batch-generation pattern as ../seacar-to-dwc's report (itself adapted
from https://github.com/7yl4r/quartobatch): a template + a generate script
stamping one .qmd per item, plus listing.qmd. Runs LOCALLY where the data
lives -- nothing here touches the network or an AI. Datasets appear at
whatever stage they reached; partially-processed pages render with the later
sections marked not-yet-run.
"""
from __future__ import annotations

import json
import shutil
from datetime import date
from pathlib import Path

REPORT_DIR = Path(__file__).resolve().parent
BUNDLES_DIR = REPORT_DIR / "bundles"
REPORTS_DIR = REPORT_DIR / "reports"
TEMPLATE_PATH = REPORT_DIR / "template.qmd"


def generate() -> None:
    if REPORTS_DIR.exists():
        shutil.rmtree(REPORTS_DIR)
    REPORTS_DIR.mkdir(parents=True)

    template_text = TEMPLATE_PATH.read_text()
    today = date.today().isoformat()
    n = 0

    for bundle_dir in sorted(BUNDLES_DIR.iterdir()) if BUNDLES_DIR.is_dir() else []:
        meta_path = bundle_dir / "report_meta.json"
        if not meta_path.is_file():
            continue
        dataset_id = bundle_dir.name
        meta = json.loads(meta_path.read_text())

        title = meta.get("title") or f"SEACAR program {dataset_id}"
        description = meta.get("habitat") or meta.get("description") or title
        rendered = (
            template_text
            .replace("__PROGRAM_ID__", dataset_id)
            .replace("__TITLE__", title.replace('"', '\\"'))
            .replace("__DESCRIPTION__", description.replace('"', '\\"'))
            .replace("__DATE__", today)
        )
        (REPORTS_DIR / f"{dataset_id}.qmd").write_text(rendered)
        n += 1
        print(f"generated reports/{dataset_id}.qmd")

    if not n:
        print("no report bundles found under report/bundles -- run the pipeline first")


if __name__ == "__main__":
    generate()
