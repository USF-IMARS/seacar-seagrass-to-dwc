#!/usr/bin/env python3
"""Assemble a Darwin Core Archive from a reviewed transformation.

Input (written by the transformation stage):

    data/transformations/<dataset_id>/output/
        event.csv
        occurrence.csv
        emof.csv
        dataset.json
        profile.json

Output:

    data/dwc/<dataset_id>/archive/
        event.txt
        occurrence.txt
        extendedmeasurementorfact.txt
        meta.xml
        eml.xml
        seacar-<dataset_id>-dwca.zip

The transformation is responsible for mapping the source data. This script is
deliberately generic: it enforces the column contract in docs/dwc-target.md,
converts CSV to the tab-delimited files a DwC-A expects, writes meta.xml/eml.xml,
zips the result, and checks referential integrity.
"""
from __future__ import annotations

import argparse
import json
import sys
import zipfile
from datetime import date
from pathlib import Path

from lxml import etree

from .contract import (
    DC_NS,
    EMOF_COLUMNS,
    EMOF_FIELDS,
    EMOF_ROW_TYPE,
    EML_NS,
    EVENT_COLUMNS,
    EVENT_FIELDS,
    EVENT_ROW_TYPE,
    META_XMLNS,
    OCCURRENCE_COLUMNS,
    OCCURRENCE_FIELDS,
    OCCURRENCE_ROW_TYPE,
    XSI_NS,
    clean_table,
    event_coverage,
    read_dataset_json,
    read_table,
    validate_tables,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_TRANSFORMATIONS = REPO_ROOT / "transformations"
DEFAULT_ARCHIVES = REPO_ROOT / "archives"

NSMAP = {"eml": EML_NS, "dc": DC_NS, "xsi": XSI_NS}


def _core_or_extension(
    tag: str,
    row_type: str,
    filename: str,
    fields: list[tuple[str, str]],
    id_tag: str,
    id_column: str,
) -> etree._Element:
    el = etree.Element(
        tag,
        encoding="UTF-8",
        fieldsTerminatedBy="\\t",
        linesTerminatedBy="\\n",
        fieldsEnclosedBy="",
        ignoreHeaderLines="1",
        rowType=row_type,
    )
    files = etree.SubElement(el, "files")
    etree.SubElement(files, "location").text = filename

    id_index = next(i for i, (name, _) in enumerate(fields) if name == id_column)
    etree.SubElement(el, id_tag, index=str(id_index))
    for index, (_, term) in enumerate(fields):
        etree.SubElement(el, "field", index=str(index), term=term)
    return el


def build_meta_xml() -> bytes:
    root = etree.Element("archive", nsmap={None: META_XMLNS}, metadata="eml.xml")
    root.append(
        _core_or_extension(
            "core", EVENT_ROW_TYPE, "event.txt", EVENT_FIELDS, "id", "eventID"
        )
    )
    root.append(
        _core_or_extension(
            "extension",
            OCCURRENCE_ROW_TYPE,
            "occurrence.txt",
            OCCURRENCE_FIELDS,
            "coreid",
            "eventID",
        )
    )
    root.append(
        _core_or_extension(
            "extension",
            EMOF_ROW_TYPE,
            "extendedmeasurementorfact.txt",
            EMOF_FIELDS,
            "coreid",
            "eventID",
        )
    )
    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", pretty_print=True)


def _add_text(parent: etree._Element, tag: str, text) -> None:
    if text is None:
        return
    text = str(text).strip()
    if text:
        etree.SubElement(parent, tag).text = text


def _add_person(parent: etree._Element, contact: dict) -> None:
    name = str(contact.get("name") or contact.get("organization") or "").strip()
    if not name:
        return
    individual = etree.SubElement(parent, "individualName")
    parts = name.rsplit(" ", 1)
    if len(parts) == 2:
        etree.SubElement(individual, "givenName").text = parts[0]
        etree.SubElement(individual, "surName").text = parts[1]
    else:
        etree.SubElement(individual, "surName").text = name
    _add_text(parent, "positionName", contact.get("role"))
    _add_text(parent, "electronicMailAddress", contact.get("email"))
    _add_text(parent, "phone", contact.get("phone"))


def build_eml(
    dataset_id: str,
    dataset: dict,
    record_counts: dict,
    bbox: dict | None,
    date_range: dict | None,
) -> bytes:
    package_id = f"urn:seacar:dataset:{dataset_id}:{date.today():%Y%m%d}"
    root = etree.Element(
        f"{{{EML_NS}}}eml",
        nsmap=NSMAP,
        attrib={
            f"{{{XSI_NS}}}schemaLocation": (
                f"{EML_NS} http://rs.gbif.org/schema/eml-gbif-profile/1.2/eml.xsd"
            ),
            "packageId": package_id,
            "system": "seacar-seagrass-to-dwc",
            "scope": "system",
        },
    )
    dataset_el = etree.SubElement(root, "dataset")

    title = dataset.get("title") or f"SEACAR dataset {dataset_id}"
    _add_text(dataset_el, "title", title)

    organization = dataset.get("institution") or dataset.get("organization") or title
    creator = etree.SubElement(dataset_el, "creator")
    _add_text(creator, "organizationName", organization)

    metadata_provider = etree.SubElement(dataset_el, "metadataProvider")
    _add_text(metadata_provider, "organizationName", "Florida SEACAR Data Discovery Interface")
    _add_text(metadata_provider, "onlineUrl", dataset.get("source_url"))

    contacts = dataset.get("contacts") or []
    if not contacts:
        contacts = [{"name": organization}]
    for contact in contacts:
        if not isinstance(contact, dict):
            contact = {"name": str(contact)}
        party = etree.SubElement(dataset_el, "associatedParty")
        _add_person(party, contact)
        etree.SubElement(party, "role").text = "pointOfContact"

    etree.SubElement(dataset_el, "pubDate").text = date.today().isoformat()
    etree.SubElement(dataset_el, "language").text = "en"

    abstract = dataset.get("abstract") or dataset.get("summary")
    if abstract:
        abstract_el = etree.SubElement(dataset_el, "abstract")
        _add_text(abstract_el, "para", abstract)

    keywords = []
    for key in ["keywords", "habitat", "managed_areas"]:
        value = dataset.get(key)
        if isinstance(value, list):
            keywords.extend(str(v) for v in value if v)
        elif value:
            keywords.append(str(value))
    keywords.extend(["Darwin Core", "SEACAR", "seagrass"])
    keyword_set = etree.SubElement(dataset_el, "keywordSet")
    seen = set()
    for keyword in keywords:
        if keyword.lower() in seen:
            continue
        seen.add(keyword.lower())
        etree.SubElement(keyword_set, "keyword").text = keyword

    rights = dataset.get("license") or dataset.get("intellectual_rights") or (
        "Neither the State of Florida nor the Florida Department of Environmental "
        "Protection makes any warranty, expressed or implied, and assumes no legal "
        "liability for the accuracy, completeness, or usefulness of this data."
    )
    rights_el = etree.SubElement(dataset_el, "intellectualRights")
    _add_text(rights_el, "para", rights)

    coverage = etree.SubElement(dataset_el, "coverage")
    if bbox:
        geo = etree.SubElement(coverage, "geographicCoverage")
        description = dataset.get("geographic_description") or dataset.get("locality") or title
        _add_text(geo, "geographicDescription", description)
        bc = etree.SubElement(geo, "boundingCoordinates")
        for key in ["west", "east", "north", "south"]:
            _add_text(bc, f"{key}BoundingCoordinate", bbox[key])
    if date_range:
        temporal = etree.SubElement(coverage, "temporalCoverage")
        rod = etree.SubElement(temporal, "rangeOfDates")
        begin = etree.SubElement(rod, "beginDate")
        _add_text(begin, "calendarDate", date_range["start"])
        end = etree.SubElement(rod, "endDate")
        _add_text(end, "calendarDate", date_range["end"])

    contact_el = etree.SubElement(dataset_el, "contact")
    if contacts:
        _add_person(contact_el, contacts[0])
    if not len(contact_el):
        _add_text(contact_el, "organizationName", organization)

    methods = dataset.get("methods")
    if methods:
        methods_el = etree.SubElement(dataset_el, "methods")
        step = etree.SubElement(methods_el, "methodStep")
        description = etree.SubElement(step, "description")
        _add_text(description, "para", methods)

    additional = etree.SubElement(root, "additionalMetadata")
    metadata = etree.SubElement(additional, "metadata")
    gbif = etree.SubElement(metadata, "gbif")
    _add_text(gbif, "citation", dataset.get("citation"))
    _add_text(gbif, "datasetID", dataset_id)
    for label, value in record_counts.items():
        additional.append(etree.Comment(f" {label}: {value} "))

    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", pretty_print=True)


def write_tsv(df, path: Path) -> None:
    clean_table(df).to_csv(path, sep="\t", index=False, lineterminator="\n")


class ArchiveBuildError(Exception):
    """Contract/referential-integrity failure while building an archive."""

    def __init__(self, dataset_id: str, errors: list[str], warnings: list[str]):
        self.dataset_id = dataset_id
        self.errors = errors
        self.warnings = warnings
        super().__init__(
            f"dataset {dataset_id}: archive build failed with {len(errors)} error(s): "
            + "; ".join(errors[:5])
        )


def build(
    dataset_id: str,
    transformation_dir: Path,
    archive_dir: Path,
    no_validate: bool = False,
) -> dict:
    """Assemble + validate a DwC-A from a transformation's output tables.

    Returns a result dict (paths, counts, coverage, errors, warnings) for
    callers; the pipeline uses it to write archive_summary.md and the report
    bundle. Raises ArchiveBuildError when the contract checks fail (unless
    no_validate is set).
    """
    dataset_id = str(dataset_id)
    output_dir = transformation_dir / "output"

    event = read_table(output_dir / "event.csv", EVENT_COLUMNS)
    occurrence = read_table(output_dir / "occurrence.csv", OCCURRENCE_COLUMNS)
    emof = read_table(output_dir / "emof.csv", EMOF_COLUMNS)
    dataset = read_dataset_json(output_dir / "dataset.json")

    errors, warnings = validate_tables(event, occurrence, emof)
    if errors and not no_validate:
        raise ArchiveBuildError(dataset_id, errors, warnings)

    bbox, date_range = event_coverage(event)
    if isinstance(dataset.get("geographic_coverage"), dict):
        bbox = dataset["geographic_coverage"] or bbox
    if isinstance(dataset.get("temporal_coverage"), dict):
        date_range = dataset["temporal_coverage"] or date_range

    record_counts = {
        "events": len(event),
        "occurrences": len(occurrence),
        "measurementOrFacts": len(emof),
    }

    archive_dir.mkdir(parents=True, exist_ok=True)
    write_tsv(event, archive_dir / "event.txt")
    write_tsv(occurrence, archive_dir / "occurrence.txt")
    write_tsv(emof, archive_dir / "extendedmeasurementorfact.txt")
    (archive_dir / "meta.xml").write_bytes(build_meta_xml())
    (archive_dir / "eml.xml").write_bytes(
        build_eml(dataset_id, dataset, record_counts, bbox, date_range)
    )

    zip_path = archive_dir / f"seacar-{dataset_id}-dwca.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for name in [
            "event.txt",
            "occurrence.txt",
            "extendedmeasurementorfact.txt",
            "meta.xml",
            "eml.xml",
        ]:
            zf.write(archive_dir / name, arcname=name)

    return {
        "dataset_id": dataset_id,
        "zip_path": str(zip_path),
        "archive_dir": str(archive_dir),
        "record_counts": record_counts,
        "bbox": bbox,
        "date_range": date_range,
        "errors": errors,
        "warnings": warnings,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dataset-id", required=True)
    ap.add_argument("--transformation-dir", type=Path)
    ap.add_argument("--archive-dir", type=Path)
    ap.add_argument(
        "--no-validate",
        action="store_true",
        help="write the archive even if referential-integrity checks fail",
    )
    args = ap.parse_args()

    dataset_id = str(args.dataset_id)
    transformation_dir = (
        args.transformation_dir
        if args.transformation_dir
        else DEFAULT_TRANSFORMATIONS / dataset_id
    )
    archive_dir = (
        args.archive_dir if args.archive_dir else DEFAULT_ARCHIVES / dataset_id / "archive"
    )

    try:
        result = build(dataset_id, transformation_dir, archive_dir, no_validate=args.no_validate)
    except ArchiveBuildError as exc:
        for warning in exc.warnings:
            print(f"warning: {warning}")
        for error in exc.errors:
            print(f"error: {error}", file=sys.stderr)
        print("error: refusing to build an archive with invalid tables", file=sys.stderr)
        return 1

    for warning in result["warnings"]:
        print(f"warning: {warning}")
    counts = result["record_counts"]
    print(f"archive: {result['zip_path']}")
    print(
        "records: "
        f"{counts['events']} events, "
        f"{counts['occurrences']} occurrences, "
        f"{counts['measurementOrFacts']} measurements"
    )
    if result["bbox"]:
        b = result["bbox"]
        print(
            "bbox: "
            f"W {b['west']}, E {b['east']}, "
            f"S {b['south']}, N {b['north']}"
        )
    if result["date_range"]:
        print(f"dates: {result['date_range']['start']} -> {result['date_range']['end']}")
    print("validation: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
