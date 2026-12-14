"""Archive build + validation on synthetic contract-valid tables."""
import zipfile
from pathlib import Path

import pytest

from seacar_seagrass_to_dwc import build_archive, validate
from tests.test_contract import _emof_frame, _event_frame, _occurrence_frame


def _write_transformation(tmp_path: Path) -> Path:
    output_dir = tmp_path / "transformations" / "570" / "output"
    output_dir.mkdir(parents=True)
    event = _event_frame()
    occurrence = _occurrence_frame(list(event["eventID"]))
    emof = _emof_frame(list(event["eventID"]), include_occurrence=True)
    event.to_csv(output_dir / "event.csv", index=False)
    occurrence.to_csv(output_dir / "occurrence.csv", index=False)
    emof.to_csv(output_dir / "emof.csv", index=False)
    (output_dir / "dataset.json").write_text(
        '{"title": "Test Seagrass", "institution": "Test Org", "abstract": "A test.",'
        ' "contacts": [{"name": "Jane Doe", "email": "jane@example.org"}],'
        ' "methods": "Quadrat sampling."}'
    )
    return tmp_path / "transformations" / "570"


def test_build_and_validate_roundtrip(tmp_path: Path):
    transformation_dir = _write_transformation(tmp_path)
    archive_dir = tmp_path / "archives" / "570" / "archive"
    result = build_archive.build("570", transformation_dir, archive_dir)

    assert result["record_counts"] == {"events": 2, "occurrences": 2, "measurementOrFacts": 2}
    zip_path = Path(result["zip_path"])
    assert zip_path.is_file()
    with zipfile.ZipFile(zip_path) as zf:
        assert set(zf.namelist()) == {
            "event.txt", "occurrence.txt", "extendedmeasurementorfact.txt", "meta.xml", "eml.xml",
        }

    errors, warnings, counts = validate.validate_archive("570", archive_dir)
    assert errors == []
    assert counts == {"events": 2, "occurrences": 2, "measurementOrFacts": 2}


def test_build_refuses_orphan_join(tmp_path: Path):
    transformation_dir = _write_transformation(tmp_path)
    orphan = _emof_frame(["urn:seacar:event:999:XX:2021-01-01:Q1"])
    path = transformation_dir / "output" / "emof.csv"
    orphan.to_csv(path, mode="a", header=False, index=False)

    with pytest.raises(build_archive.ArchiveBuildError):
        build_archive.build("570", transformation_dir, tmp_path / "archives" / "570" / "archive")


def test_eml_has_title_and_counts(tmp_path: Path):
    transformation_dir = _write_transformation(tmp_path)
    archive_dir = tmp_path / "archives" / "570" / "archive"
    build_archive.build("570", transformation_dir, archive_dir)

    from lxml import etree
    eml = etree.parse(str(archive_dir / "eml.xml")).getroot()
    title = eml.find(".//{*}title")
    assert title is not None and (title.text or "").strip() == "Test Seagrass"
    comments = " ".join(
        c.text for c in eml.iter(etree.Comment)
    )
    assert "events: 2" in comments


def test_eml_carries_dataset_level_terms(tmp_path: Path):
    transformation_dir = _write_transformation(tmp_path)
    path = transformation_dir / "output" / "dataset.json"
    path.write_text(path.read_text()[:-1] + ', "citation": "Test Org (2025).",'
                    ' "source_url": "https://example.org/570",'
                    ' "license": "CC-BY 4.0", "license_url": "https://creativecommons.org/licenses/by/4.0/"}')
    archive_dir = tmp_path / "archives" / "570" / "archive"
    build_archive.build("570", transformation_dir, archive_dir)

    from lxml import etree
    dataset = etree.parse(str(archive_dir / "eml.xml")).getroot().find("dataset")
    ids = [e.text for e in dataset.findall("alternateIdentifier")]
    assert ids == ["urn:seacar:dataset:570", "https://example.org/570"]
    assert dataset.find("creator/organizationName").text == "Test Org"
    owners = [p for p in dataset.findall("associatedParty") if p.findtext("role") == "owner"]
    assert owners and owners[0].findtext("organizationName") == "Test Org"
    assert dataset.find("intellectualRights/para/ulink").get("url").startswith("https://creativecommons")
    assert dataset.getparent().findtext(".//gbif/citation") == "Test Org (2025)."
    source = dataset.findall("abstract/para")[-1]
    assert source.text.startswith("Original data: SEACAR") and source.find("ulink").get("url")

    occurrence = (archive_dir / "occurrence.txt").read_text().splitlines()
    header = occurrence[0].split("\t")
    assert occurrence[1].split("\t")[header.index("recordedBy")] == ""  # never an organization
