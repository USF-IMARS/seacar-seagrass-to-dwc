#!/usr/bin/env python3
"""Validate a Darwin Core Archive produced by build_archive.py.

Checks:
  - event.txt / occurrence.txt / extendedmeasurementorfact.txt / meta.xml / eml.xml exist
  - meta.xml is well-formed and declares the expected core + extensions
  - table headers have the expected number of fields
  - eventID / occurrenceID / measurementID are unique, and joins are valid
  - eml.xml is well-formed and carries a title
  - the zip exists and contains the five required files
"""
from __future__ import annotations

import argparse
import sys
import zipfile
from pathlib import Path

import pandas as pd
from lxml import etree

from .contract import (
    EMOF_COLUMNS,
    EMOF_ROW_TYPE,
    EVENT_COLUMNS,
    EVENT_ROW_TYPE,
    META_XMLNS,
    OCCURRENCE_COLUMNS,
    OCCURRENCE_ROW_TYPE,
    read_table,
    validate_tables,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_ARCHIVES = REPO_ROOT / "archives"
REQUIRED_FILES = [
    "event.txt",
    "occurrence.txt",
    "extendedmeasurementorfact.txt",
    "meta.xml",
    "eml.xml",
]


def check_meta_xml(path: Path) -> list[str]:
    errors: list[str] = []
    try:
        root = etree.parse(str(path)).getroot()
    except (OSError, etree.XMLSyntaxError) as exc:
        return [f"meta.xml: cannot parse: {exc}"]

    expected = {
        "core": EVENT_ROW_TYPE,
        "extension": None,
    }
    core = root.find(f"{{{META_XMLNS}}}core")
    if core is None:
        core = root.find("core")
    if core is None:
        errors.append("meta.xml: no <core> element")
    elif core.get("rowType") != expected["core"]:
        errors.append(f"meta.xml: core rowType is {core.get('rowType')!r}")

    extension_types = [
        el.get("rowType")
        for el in root.findall(f"{{{META_XMLNS}}}extension") + root.findall("extension")
    ]
    for row_type in (OCCURRENCE_ROW_TYPE, EMOF_ROW_TYPE):
        if row_type not in extension_types:
            errors.append(f"meta.xml: missing extension rowType {row_type!r}")
    return errors


def check_eml(path: Path) -> list[str]:
    try:
        root = etree.parse(str(path)).getroot()
    except (OSError, etree.XMLSyntaxError) as exc:
        return [f"eml.xml: cannot parse: {exc}"]
    title = root.find(".//{*}title")
    if title is None or not (title.text or "").strip():
        return ["eml.xml: missing a non-empty <title>"]
    return []


def validate_archive(dataset_id: str, archive_dir: Path) -> tuple[list[str], list[str], dict | None]:
    """Run every structural + integrity check. Returns (errors, warnings, counts)."""
    errors: list[str] = []
    warnings: list[str] = []
    counts: dict | None = None

    if not archive_dir.is_dir():
        return [f"archive directory not found: {archive_dir}"], warnings, counts

    for name in REQUIRED_FILES:
        if not (archive_dir / name).is_file():
            errors.append(f"missing file: {archive_dir / name}")

    if not errors:
        errors.extend(check_meta_xml(archive_dir / "meta.xml"))
        errors.extend(check_eml(archive_dir / "eml.xml"))

        try:
            event = read_table(archive_dir / "event.txt", EVENT_COLUMNS, sep="\t")
            occurrence = read_table(
                archive_dir / "occurrence.txt", OCCURRENCE_COLUMNS, sep="\t"
            )
            emof = read_table(
                archive_dir / "extendedmeasurementorfact.txt", EMOF_COLUMNS, sep="\t"
            )
        except (OSError, ValueError) as exc:
            errors.append(str(exc))
        else:
            table_errors, table_warnings = validate_tables(event, occurrence, emof)
            errors.extend(table_errors)
            warnings.extend(table_warnings)
            counts = {
                "events": len(event),
                "occurrences": len(occurrence),
                "measurementOrFacts": len(emof),
            }

    zip_path = archive_dir / f"seacar-{dataset_id}-dwca.zip"
    if not zip_path.is_file():
        errors.append(f"missing zip: {zip_path}")
    else:
        try:
            with zipfile.ZipFile(zip_path) as zf:
                names = set(zf.namelist())
        except zipfile.BadZipFile as exc:
            errors.append(f"invalid zip {zip_path}: {exc}")
        else:
            missing = set(REQUIRED_FILES) - names
            if missing:
                errors.append(f"zip missing: {', '.join(sorted(missing))}")

    return errors, warnings, counts


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dataset-id", required=True)
    ap.add_argument("--archive-dir", type=Path)
    args = ap.parse_args()

    dataset_id = str(args.dataset_id)
    archive_dir = (
        args.archive_dir
        if args.archive_dir
        else DEFAULT_ARCHIVES / dataset_id / "archive"
    )

    errors, warnings, counts = validate_archive(dataset_id, archive_dir)
    for warning in warnings:
        print(f"warning: {warning}")
    if counts:
        print(
            f"records: {counts['events']} events, {counts['occurrences']} occurrences, "
            f"{counts['measurementOrFacts']} measurements"
        )

    if errors:
        for error in errors:
            print(f"error: {error}", file=sys.stderr)
        print(f"FAILED: {archive_dir}", file=sys.stderr)
        return 1

    print(f"OK: {archive_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
