"""Scaffold the human-review write-ups for a dataset.

datasets/<id>/summary.md is the one file a human creates to onboard a dataset
(its front matter carries program_id/habitat/description); its *body* is
drafted by the AI transform stage (see ai.py / prompts/transformation.md) and
then edited + signed off by a human.

archives/<id>/archive_summary.md is written by the deterministic archive
stage (pipeline.run_archive) -- no AI. Its body is regenerated on every
rebuild; its instructions and the human's sign-off are preserved.

Every write-up's front matter carries its own drafting `instructions` plus the
reviewed/generated_by fields (parsed by reviewable_docs.py).

summary.md is only ever created when missing -- never overwritten, since a
human may have customized instructions, identity fields, or started writing.
"""
from __future__ import annotations

import json
from pathlib import Path

from .reviewable_docs import read_reviewable_doc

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
    if value is None:
        return "null"
    if isinstance(value, bool):
        return str(value).lower()
    # str() first so YAML-parsed dates (reviewed_at: 2026-12-02) round-trip
    return json.dumps(str(value))


def _front_matter(
    instructions: str,
    fields: dict | None = None,
    generated_by: str | None = None,
    review: dict | None = None,
) -> str:
    """Front matter: ``fields``, the instructions block, then the review state
    (``review`` carries an existing reviewed/reviewed_by/reviewed_at to keep)."""
    review = review or {}
    lines = ["---"]
    lines += [f"{key}: {_yaml_scalar(value)}" for key, value in (fields or {}).items()]
    lines.append("instructions: |-")
    lines += [f"  {line}" if line else "" for line in instructions.splitlines()]
    lines += [
        f"generated_by: {_yaml_scalar(generated_by)}",
        f"reviewed: {_yaml_scalar(bool(review.get('reviewed')))}",
        f"reviewed_by: {_yaml_scalar(review.get('reviewed_by'))}",
        f"reviewed_at: {_yaml_scalar(review.get('reviewed_at'))}",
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


def fill_archive_summary(
    archive_root: Path, dataset_id: str, generated_at: str, body_lines: list[str]
) -> Path:
    """Write archive_summary.md with deterministic body content, creating it if
    missing and preserving the human's instructions and sign-off
    (reviewed/reviewed_by/reviewed_at) across rebuilds."""
    archive_root.mkdir(parents=True, exist_ok=True)
    path = archive_root / "archive_summary.md"
    front_matter, _ = read_reviewable_doc(path)
    path.write_text(
        _front_matter(
            front_matter.get("instructions") or DEFAULT_ARCHIVE_SUMMARY_INSTRUCTIONS,
            {"dataset_id": dataset_id, "generated_at": generated_at},
            generated_by=f"seacar-seagrass-to-dwc archive stage, {generated_at}",
            review=front_matter,
        )
        + "\n".join(body_lines)
    )
    return path
