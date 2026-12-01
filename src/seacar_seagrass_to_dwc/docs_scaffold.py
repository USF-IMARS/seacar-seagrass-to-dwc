"""Scaffold the human-review write-ups for a dataset.

datasets/<id>/summary.md is the one file a human creates to onboard a dataset
(its front matter carries program_id/habitat/description); its *body* is
drafted by the AI transform stage (see ai.py / prompts/transformation.md) and
then edited + signed off by a human.

archives/<id>/archive_summary.md is scaffolded AND body-filled by the
deterministic archive stage (pipeline.archive) -- no AI. A human still flips
its reviewed flag after checking it against the archive.

Every write-up's front matter carries its own drafting `instructions` plus the
reviewed/generated_by fields (see reviewable_docs.py -- the one parser shared
by the report and anything else that cares what "reviewed" means).

This module only ever creates files that are missing -- it never overwrites,
since a human may have customized instructions, identity fields, or already
started writing.
"""
from __future__ import annotations

import json
from pathlib import Path

DEFAULT_SUMMARY_INSTRUCTIONS = """\
Drafted by the AI transform stage from data/profile/<program_id>/raw_data_profile.json;
edit freely, then flip reviewed to true (with reviewed_by/reviewed_at) once you've
checked it against what you know about the field program.

What the body should cover, briefly:
- what this dataset is and its rough size/shape
- the sampling date range and number of stations
- anything about the species/parameter mix worth flagging
- data-quality oddities in the profile (unresolved SpeciesIDs, non-taxon codes,
  unusual QAQC flag rates, duplicates)"""

DEFAULT_ARCHIVE_SUMMARY_INSTRUCTIONS = """\
Written deterministically by the archive stage from the build result and
validation report -- no AI. Check the counts/coverage against what you know
about the program, then flip reviewed to true (with reviewed_by/reviewed_at)
once the archive is ready for IPT.

(This front-matter instructions field is editable; the body is regenerated on
every archive rebuild.)"""

SUMMARY_IDENTITY_KEYS = ["program_id", "habitat", "description"]


def _yaml_scalar(value) -> str:
    return "null" if value is None else json.dumps(value)


def _front_matter(instructions: str, identity: dict | None = None) -> str:
    lines = ["---"]
    for key, value in (identity or {}).items():
        lines.append(f"{key}: {_yaml_scalar(value)}")
    indented = "\n".join(f"  {line}" if line else "" for line in instructions.splitlines())
    lines += [
        "instructions: |-",
        indented,
        "generated_by: null",
        "reviewed: false",
        "reviewed_by: null",
        "reviewed_at: null",
        "---\n",
    ]
    return "\n".join(lines)


def ensure_summary(program_id: str, datasets_root: Path, identity: dict | None = None) -> Path:
    """Create datasets/<program_id>/summary.md (identity front matter, empty
    body) if missing. `identity` can carry habitat/description from the SEACAR
    catalog. Returns the dataset directory."""
    dataset_dir = datasets_root / str(program_id)
    dataset_dir.mkdir(parents=True, exist_ok=True)
    path = dataset_dir / "summary.md"
    if not path.exists():
        merged = {key: (str(program_id) if key == "program_id" else None) for key in SUMMARY_IDENTITY_KEYS}
        merged.update({k: v for k, v in (identity or {}).items() if k in SUMMARY_IDENTITY_KEYS and v})
        path.write_text(_front_matter(DEFAULT_SUMMARY_INSTRUCTIONS, merged))
    return dataset_dir


def ensure_archive_summary(program_id: str, archives_root: Path) -> Path:
    """Create archives/<program_id>/archive_summary.md (front matter only) if
    missing. Returns the archives/<program_id> directory."""
    archive_root = archives_root / str(program_id)
    archive_root.mkdir(parents=True, exist_ok=True)
    path = archive_root / "archive_summary.md"
    if not path.exists():
        path.write_text(_front_matter(DEFAULT_ARCHIVE_SUMMARY_INSTRUCTIONS))
    return archive_root


def fill_archive_summary(
    archive_root: Path, dataset_id: str, generated_at: str, body_lines: list[str]
) -> Path:
    """Rewrite archive_summary.md's body with deterministic content, preserving
    the human's front-matter review state (reviewed/reviewed_by/reviewed_at)."""
    from .reviewable_docs import read_reviewable_doc

    archive_root.mkdir(parents=True, exist_ok=True)
    path = archive_root / "archive_summary.md"
    front_matter, _ = read_reviewable_doc(path) if path.exists() else ({}, "")
    instructions = front_matter.get("instructions") or DEFAULT_ARCHIVE_SUMMARY_INSTRUCTIONS
    reviewed_by = front_matter.get("reviewed_by")
    reviewed_at = front_matter.get("reviewed_at")
    reviewed = bool(front_matter.get("reviewed"))

    lines = ["---", f'dataset_id: "{dataset_id}"', f'generated_at: "{generated_at}"']
    indented = "\n".join(f"  {line}" if line else "" for line in instructions.splitlines())
    lines += [
        "instructions: |-",
        indented,
        f"generated_by: \"seacar-seagrass-to-dwc archive stage, {generated_at}\"",
        # preserve the human's sign-off across rebuilds; a fresh scaffold is false
        f"reviewed: {str(reviewed).lower()}",
        f"reviewed_by: {reviewed_by!r}" if reviewed_by else "reviewed_by: null",
        f"reviewed_at: {reviewed_at!r}" if reviewed_at else "reviewed_at: null",
        "---",
        "",
    ]
    lines += body_lines
    path.write_text("\n".join(lines))
    return path
