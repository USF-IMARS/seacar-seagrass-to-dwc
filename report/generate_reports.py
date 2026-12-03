#!/usr/bin/env python3
"""Pre-render step (see _quarto.yml): emit one data-detail page per completed
Darwin Core Archive.

A page is generated only when ``report/bundles/<id>/archive_details.json``
exists and the archive it describes is still on disk. Everything rendered comes
from that final archive: the event / occurrence / eMoF tables, EML metadata,
``meta.xml``, and the zip package. Raw SEACAR profiles and transformation
write-ups are deliberately not part of this report.
"""
from __future__ import annotations

import json
import shutil
from datetime import date
from pathlib import Path

REPORT_DIR = Path(__file__).resolve().parent
REPO_ROOT = REPORT_DIR.parent
BUNDLES_DIR = REPORT_DIR / "bundles"
REPORTS_DIR = REPORT_DIR / "reports"
TEMPLATE_PATH = REPORT_DIR / "template.qmd"


def _quote(value: str) -> str:
    return str(value).replace("\\", "\\\\").replace('"', '\\"')


def generate() -> None:
    if REPORTS_DIR.exists():
        shutil.rmtree(REPORTS_DIR)
    REPORTS_DIR.mkdir(parents=True)

    template_text = TEMPLATE_PATH.read_text()
    today = date.today().isoformat()
    n = 0

    for bundle_dir in sorted(BUNDLES_DIR.iterdir()) if BUNDLES_DIR.is_dir() else []:
        details_path = bundle_dir / "archive_details.json"
        if not details_path.is_file():
            continue

        details = json.loads(details_path.read_text())
        dataset_id = str(details.get("dataset_id") or bundle_dir.name)
        archive = details.get("archive") or {}
        archive_dir = REPO_ROOT / str(archive.get("path") or "")
        if not (archive_dir / "meta.xml").is_file():
            continue

        summary = details.get("summary") or {}
        eml = details.get("eml") or {}
        title = summary.get("title") or eml.get("title") or f"SEACAR archive {dataset_id}"
        description = (
            summary.get("description")
            or eml.get("geographic_description")
            or "Darwin Core Archive data details"
        )
        built = str(archive.get("built_at") or "")[:10] or today

        rendered = (
            template_text
            .replace("__PROGRAM_ID__", dataset_id)
            .replace("__TITLE__", _quote(title))
            .replace("__DESCRIPTION__", _quote(description))
            .replace("__DATE__", _quote(built))
        )
        (REPORTS_DIR / f"{dataset_id}.qmd").write_text(rendered)
        n += 1
        print(f"generated reports/{dataset_id}.qmd")

    if not n:
        print("no completed archives found under report/bundles -- build an archive first")


if __name__ == "__main__":
    generate()
