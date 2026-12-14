"""Archive details are computed from the final DwC-A, not the transformation."""
from pathlib import Path

from seacar_seagrass_to_dwc import archive_details, build_archive
from tests.test_build_archive import _write_transformation


def _build_test_archive(tmp_path: Path) -> Path:
    transformation_dir = _write_transformation(tmp_path)
    archive_dir = tmp_path / "archives" / "570" / "archive"
    build_archive.build("570", transformation_dir, archive_dir)
    return archive_dir


def test_build_from_final_archive(tmp_path: Path):
    archive_dir = _build_test_archive(tmp_path)

    details = archive_details.build("570", repo_root=tmp_path)

    assert details is not None
    assert details["summary"]["title"] == "Test Seagrass"
    assert details["archive"]["filename"] == "seacar-570-dwca.zip"
    assert details["archive"]["record_counts"] == {
        "events": 2,
        "occurrences": 2,
        "measurementOrFacts": 2,
    }
    assert details["archive"]["files"][0]["name"] == "event.txt"
    assert set(details["archive"]["zip_entries"]) == {
        "event.txt",
        "occurrence.txt",
        "extendedmeasurementorfact.txt",
        "meta.xml",
        "eml.xml",
    }

    assert details["validation"]["passed"] is True
    assert details["validation"]["errors"] == []

    assert details["spatial"]["bbox"] == {
        "south": 27.5,
        "north": 27.5,
        "west": -82.5,
        "east": -82.5,
    }
    assert details["spatial"]["unique_stations"] == 1
    assert details["spatial"]["events_with_coordinates"] == 2
    assert details["spatial"]["bbox_matches_eml"] is True
    assert details["spatial"]["stations"] == [
        {"lat": 27.5, "lon": -82.5, "locality": "Charlotte Harbor"}
    ]

    assert details["temporal"]["date_range"] == {
        "start": "2021-03-15",
        "end": "2021-03-15",
    }
    assert details["temporal"]["events_per_year"] == {"2021": 2}
    assert details["temporal"]["unique_dates"] == 1
    assert details["temporal"]["date_range_matches_eml"] is True

    assert details["taxonomic"]["taxa"] == 1
    assert details["taxonomic"]["present"] == 2
    assert details["taxonomic"]["absent"] == 0
    assert details["taxonomic"]["taxa_table"][0]["scientificName"] == "Halodule wrightii"
    assert details["taxonomic"]["taxa_table"][0]["events_present"] == 2
    assert details["taxonomic"]["unresolved_lsid"] == []

    assert details["measurements"]["rows"] == 2
    assert details["measurements"]["types"][0]["measurementType"] == "percentCover"
    assert details["measurements"]["types"][0]["rows"] == 2

    assert details["relationships"]["events_with_occurrences"] == 2
    assert details["relationships"]["events_without_occurrences"] == 0
    assert details["relationships"]["occurrences_without_measurements"] == 0

    assert details["eml"]["title"] == "Test Seagrass"
    assert details["eml"]["organization"] == "Test Org"
    assert details["eml"]["source_url"] == ""
    assert details["eml"]["bbox"] is not None
    assert details["eml"]["date_range"] == {
        "start": "2021-03-15",
        "end": "2021-03-15",
    }

    checks = {c["id"]: c for c in details["qc"]["checks"]}
    assert checks["dates"]["status"] == "pass"
    assert checks["identifiers"]["status"] == "pass"
    assert checks["extension_eventids"]["status"] == "pass"
    assert checks["onland"]["status"] == "skip"  # tests run offline
    quick = {r["id"]: r for r in details["quickcheck"]["results"]}
    assert quick["event_dupes"]["messages"] == ["✅ No duplicate eventIDs!"]
    assert quick["merge"]["status"] == "pass"
    frames = {f["name"]: f for f in details["quickcheck"]["dataframes"]}
    event_id = next(r for r in frames["Event"]["describe"] if r["column"] == "eventID")
    assert event_id["count"] == event_id["unique"] == 2
    assert details["samples"]["event"][0]["eventDate"] == "2021-03-15"

    assert (archive_dir / "event.txt").is_file()


def test_missing_archive_returns_none(tmp_path: Path):
    assert archive_details.build("404", repo_root=tmp_path) is None
