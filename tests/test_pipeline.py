"""Pipeline stage behavior: archives build whether or not the transform is reviewed."""
from pathlib import Path

from seacar_seagrass_to_dwc import pipeline
from seacar_seagrass_to_dwc.reviewable_docs import read_reviewable_doc


def test_archive_builds_without_transformation_review(tmp_path: Path, monkeypatch):
    transformations = tmp_path / "transformations"
    archives = tmp_path / "archives"
    transformation_dir = transformations / "570"
    transformation_dir.mkdir(parents=True)
    (transformation_dir / "transformation.md").write_text(
        "---\n"
        "generated_by: test model, 2026-12-02\n"
        "reviewed: false\n"
        "reviewed_by: null\n"
        "reviewed_at: null\n"
        "---\n"
        "not reviewed yet\n"
    )

    monkeypatch.setattr(pipeline, "TRANSFORMATIONS_ROOT", transformations)
    monkeypatch.setattr(pipeline, "ARCHIVES_ROOT", archives)
    monkeypatch.setattr(pipeline, "_rebuild_tables", lambda dataset_id: None)
    monkeypatch.setattr(
        pipeline.build_archive,
        "build",
        lambda *args, **kwargs: {
            "zip_path": str(archives / "570" / "archive" / "seacar-570-dwca.zip"),
            "record_counts": {"events": 2, "occurrences": 2, "measurementOrFacts": 2},
            "bbox": None,
            "date_range": None,
        },
    )
    monkeypatch.setattr(
        pipeline.validate,
        "validate_archive",
        lambda *args, **kwargs: (
            [],
            [],
            {"events": 2, "occurrences": 2, "measurementOrFacts": 2},
        ),
    )
    monkeypatch.setattr(
        pipeline.report_bundle, "BUNDLES_ROOT", tmp_path / "report" / "bundles"
    )
    monkeypatch.setattr(pipeline.report_bundle, "write_bundle", lambda dataset_id, **kwargs: None)

    result = pipeline.run_archive("570")

    assert result["record_counts"]["events"] == 2
    summary_path = archives / "570" / "archive_summary.md"
    assert summary_path.is_file()
    front_matter, body = read_reviewable_doc(summary_path)
    assert front_matter["reviewed"] is False
    assert "Archive summary: dataset 570" in body


def test_stage_detection(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(pipeline, "DATA_ROOT", tmp_path / "data")
    monkeypatch.setattr(pipeline, "TRANSFORMATIONS_ROOT", tmp_path / "transformations")
    monkeypatch.setattr(pipeline, "ARCHIVES_ROOT", tmp_path / "archives")
    assert pipeline.stage("570") is None

    profile = tmp_path / "data" / "profile" / "570" / "raw_data_profile.json"
    profile.parent.mkdir(parents=True)
    profile.write_text("{}")
    assert pipeline.stage("570") == "fetched"

    event = tmp_path / "transformations" / "570" / "output" / "event.csv"
    event.parent.mkdir(parents=True)
    event.write_text("eventID\n")
    assert pipeline.stage("570") == "transformed"

    meta = tmp_path / "archives" / "570" / "archive" / "meta.xml"
    meta.parent.mkdir(parents=True)
    meta.write_text("<archive/>")
    assert pipeline.stage("570") == "archived"
