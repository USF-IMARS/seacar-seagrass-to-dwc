"""Validate a Darwin Core Archive produced by build_archive.py.

Checks:
  - event.txt / occurrence.txt / extendedmeasurementorfact.txt / meta.xml / eml.xml exist
  - meta.xml is well-formed and declares the expected core + extensions
  - the tables carry the contract columns
  - eventID / occurrenceID / measurementID are unique, and joins are valid
  - eml.xml is well-formed and carries a title
  - the zip exists and contains the five required files
"""
from __future__ import annotations

import zipfile
from pathlib import Path

from lxml import etree

from .contract import (
    ARCHIVE_FILES,
    ARCHIVE_TABLES,
    EMOF_ROW_TYPE,
    EVENT_ROW_TYPE,
    META_XMLNS,
    OCCURRENCE_ROW_TYPE,
    archive_zip_name,
    read_table,
    validate_tables,
)


def check_meta_xml(path: Path) -> list[str]:
    try:
        root = etree.parse(str(path)).getroot()
    except (OSError, etree.XMLSyntaxError) as exc:
        return [f"meta.xml: cannot parse: {exc}"]

    errors: list[str] = []
    core = root.find(f"{{{META_XMLNS}}}core")
    if core is None:
        errors.append("meta.xml: no <core> element")
    elif core.get("rowType") != EVENT_ROW_TYPE:
        errors.append(f"meta.xml: core rowType is {core.get('rowType')!r}")

    extension_types = [el.get("rowType") for el in root.findall(f"{{{META_XMLNS}}}extension")]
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

    for name in ARCHIVE_FILES:
        if not (archive_dir / name).is_file():
            errors.append(f"missing file: {archive_dir / name}")

    if not errors:
        errors.extend(check_meta_xml(archive_dir / "meta.xml"))
        errors.extend(check_eml(archive_dir / "eml.xml"))

        try:
            tables = {
                key: read_table(archive_dir / filename, columns, sep="\t")
                for key, (filename, columns) in ARCHIVE_TABLES.items()
            }
        except (OSError, ValueError) as exc:
            errors.append(str(exc))
        else:
            table_errors, table_warnings = validate_tables(
                tables["event"], tables["occurrence"], tables["emof"]
            )
            errors.extend(table_errors)
            warnings.extend(table_warnings)
            counts = {
                "events": len(tables["event"]),
                "occurrences": len(tables["occurrence"]),
                "measurementOrFacts": len(tables["emof"]),
            }

    zip_path = archive_dir / archive_zip_name(dataset_id)
    if not zip_path.is_file():
        errors.append(f"missing zip: {zip_path}")
    else:
        try:
            with zipfile.ZipFile(zip_path) as zf:
                names = set(zf.namelist())
        except zipfile.BadZipFile as exc:
            errors.append(f"invalid zip {zip_path}: {exc}")
        else:
            missing = set(ARCHIVE_FILES) - names
            if missing:
                errors.append(f"zip missing: {', '.join(sorted(missing))}")

    return errors, warnings, counts
