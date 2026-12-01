"""Report bundle aggregates computed from small synthetic transformation outputs."""
import json
from pathlib import Path

from seacar_seagrass_to_dwc import report_bundle
from tests.test_contract import _emof_frame, _event_frame, _occurrence_frame


def _fake_repo(tmp_path: Path) -> Path:
    """A repo-root-shaped directory with one transformed dataset '570'."""
    output_dir = tmp_path / "transformations" / "570" / "output"
    output_dir.mkdir(parents=True)
    event = _event_frame()
    event.loc[:, "eventDate"] = ["2020-01-01", "2021-06-01"]
    event.to_csv(output_dir / "event.csv", index=False)
    occurrence = _occurrence_frame(list(event["eventID"]))
    occurrence.to_csv(output_dir / "occurrence.csv", index=False)
    emof = _emof_frame(list(event["eventID"]), include_occurrence=True)
    emof.to_csv(output_dir / "emof.csv", index=False)
    profile_dir = tmp_path / "data" / "profile" / "570"
    profile_dir.mkdir(parents=True)
    (profile_dir / "raw_data_profile.json").write_text(
        json.dumps({"row_count": 10, "n_program_locations": 2, "n_species_ids": 1})
    )
    (profile_dir / "report_meta.json").write_text(
        json.dumps({"title": "Test Seagrass", "organization": "Test Org"})
    )
    return tmp_path


def test_aggregates(tmp_path: Path):
    repo = _fake_repo(tmp_path)
    agg = report_bundle._aggregates("570", repo_root=repo)

    assert agg["counts"] == {"events": 2, "occurrences": 2, "measurementOrFacts": 2}
    assert agg["events_per_year"] == {"2020": 1, "2021": 1}
    # both events are at the same (lat, lon, locality) -- one station
    assert len(agg["stations"]) == 1
    species = agg["species_table"]
    assert len(species) == 1
    assert species[0]["scientificName"] == "Halodule wrightii"
    assert species[0]["occurrences"] == 2
    stats = agg["measurement_type_stats"]
    assert stats[0]["measurementType"] == "percentCover"
    assert stats[0]["count"] == 2


def test_stage_detection(tmp_path: Path):
    repo = _fake_repo(tmp_path)
    assert report_bundle._stage("570", repo_root=repo) == "transformed"

    # archive present -> archived
    (repo / "archives" / "570" / "archive").mkdir(parents=True)
    (repo / "archives" / "570" / "archive" / "meta.xml").write_text("<archive/>")
    assert report_bundle._stage("570", repo_root=repo) == "archived"

    # only profile -> fetched
    import shutil
    shutil.rmtree(repo / "transformations")
    shutil.rmtree(repo / "archives")
    assert report_bundle._stage("570", repo_root=repo) == "fetched"


def test_write_bundle(tmp_path: Path, monkeypatch):
    repo = _fake_repo(tmp_path)
    monkeypatch.setattr(report_bundle, "BUNDLES_ROOT", tmp_path / "report" / "bundles")
    out = report_bundle.write_bundle("570", repo_root=repo)
    names = {p.name for p in out.iterdir()}
    assert {"report_meta.json", "raw_data_profile.json", "aggregates.json", "review_state.json"} <= names
    meta = json.loads((out / "report_meta.json").read_text())
    assert meta["program_id"] == "570"
    assert meta["archive_filename"] == "seacar-570-dwca.zip"
    agg = json.loads((out / "aggregates.json").read_text())
    assert agg["stage"] == "transformed"
