"""Read a human-editable write-up (summary.md, transformation.md,
archive_summary.md -- see docs_scaffold.py).

Each starts with a YAML front matter block
(`instructions`/`generated_by`/`reviewed`/`reviewed_by`/`reviewed_at`)
followed by free-text markdown -- the instructions for what to write live in
the file itself, so a newcomer opening datasets/<id>/ only sees the files they
need to read or edit. This module is the one place that convention is parsed.
"""
from __future__ import annotations

from pathlib import Path

import yaml


def read_reviewable_doc(path: Path) -> tuple[dict, str]:
    """Split a write-up into (front matter, body). Returns ({}, "") if the
    file doesn't exist yet."""
    if not path.exists():
        return {}, ""
    text = path.read_text()
    parts = text.split("---\n", 2) if text.startswith("---\n") else [text]
    if len(parts) != 3:
        return {}, text  # malformed front matter -- show the raw file rather than crash
    _, fm_text, body = parts
    return yaml.safe_load(fm_text) or {}, body.strip()
