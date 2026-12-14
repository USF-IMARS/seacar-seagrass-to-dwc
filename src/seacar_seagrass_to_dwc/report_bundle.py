"""Write the per-dataset report bundle the Quarto site renders from.

A bundle is a single ``archive_details.json`` under ``report/bundles/<id>/`` --
the site's only data dependency. It is computed from the completed Darwin Core
Archive on disk (tables, EML, meta.xml, zip), never from transformation CSVs,
so the site is a check on what will actually be published. The one exception is
its ``raw`` section (raw_columns.py): how the raw SEACAR export reads, shown
above the archive details so readers can trace each value to its source column.

Bundles are gitignored: the site is rendered locally where the data lives,
and only the rendered HTML ships to GitHub Pages. The JSON schema is stable so
the report pages never touch the (possibly multi-GB) archive tables.
"""
from __future__ import annotations

import json
from pathlib import Path

from . import archive_details, raw_columns

REPO_ROOT = Path(__file__).resolve().parents[2]
BUNDLES_ROOT = REPO_ROOT / "report" / "bundles"


def write_bundle(
    dataset_id: str,
    repo_root: Path | None = None,
    validation: dict | None = None,
) -> Path:
    """Regenerate ``report/bundles/<id>/archive_details.json`` from the final
    archive. If no archive exists yet, remove any stale details so the site
    only lists completed archives.
    """
    out = BUNDLES_ROOT / str(dataset_id)
    out.mkdir(parents=True, exist_ok=True)
    details_path = out / "archive_details.json"
    details = archive_details.build(str(dataset_id), repo_root or REPO_ROOT, validation=validation)
    if details is None:
        details_path.unlink(missing_ok=True)
    else:
        details["raw"] = raw_columns.raw_section(str(dataset_id), repo_root or REPO_ROOT)
        details_path.write_text(json.dumps(details, indent=2, default=str))
    return out
