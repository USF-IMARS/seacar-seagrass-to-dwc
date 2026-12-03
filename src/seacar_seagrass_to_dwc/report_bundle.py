"""Write the per-dataset report bundle the Quarto site renders from.

A bundle is a single ``archive_details.json`` under ``report/bundles/<id>/`` --
the site's only data dependency. It is computed from the completed Darwin Core
Archive on disk (tables, EML, meta.xml, zip), never from raw SEACAR exports or
transformation CSVs, so the site is a check on what will actually be published.

Bundles are gitignored: the site is rendered locally where the data lives,
and only the rendered HTML ships to GitHub Pages. The JSON schema is stable so
the report pages never touch the (possibly multi-GB) archive tables.
"""
from __future__ import annotations

import json
from pathlib import Path

from . import archive_details

REPORT_ROOT = Path(__file__).resolve().parents[2] / "report"
BUNDLES_ROOT = REPORT_ROOT / "bundles"

STAGES = ("fetched", "transformed", "archived")

# Files written by the earlier, workflow-oriented report. Remove them so a
# regenerated bundle cannot accidentally be rendered by an outdated page.
LEGACY_BUNDLE_FILES = (
    "aggregates.json",
    "raw_data_profile.json",
    "transform_profile.json",
    "report_meta.json",
    "review_state.json",
    "validation.json",
)


def _bundle_dir(dataset_id: str) -> Path:
    d = BUNDLES_ROOT / str(dataset_id)
    d.mkdir(parents=True, exist_ok=True)
    return d


def _write_json(path: Path, data) -> None:
    path.write_text(json.dumps(data, indent=2, default=str))


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _stage(dataset_id: str, repo_root: Path | None = None) -> str | None:
    """The furthest stage a dataset has reached, from artifacts on disk."""
    repo_root = repo_root or _repo_root()
    profile = repo_root / "data" / "profile" / dataset_id / "raw_data_profile.json"
    outputs = repo_root / "transformations" / dataset_id / "output" / "event.csv"
    archive = repo_root / "archives" / dataset_id / "archive"
    if archive.is_dir() and (archive / "meta.xml").is_file():
        return "archived"
    if outputs.is_file():
        return "transformed"
    if profile.is_file():
        return "fetched"
    return None


def write_bundle(
    dataset_id: str,
    repo_root: Path | None = None,
    validation: dict | None = None,
) -> Path:
    """Regenerate ``report/bundles/<id>/archive_details.json`` from the final
    archive. If no archive exists yet, remove any stale details so the site
    only lists completed archives.
    """
    repo = repo_root or _repo_root()
    out = _bundle_dir(dataset_id)

    for name in LEGACY_BUNDLE_FILES:
        (out / name).unlink(missing_ok=True)

    details_path = out / "archive_details.json"
    details = archive_details.build(str(dataset_id), repo, validation=validation)
    if details is None:
        details_path.unlink(missing_ok=True)
        return out

    _write_json(details_path, details)
    return out
