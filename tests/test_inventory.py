"""Selecting datasets from the FL DEP BEM inventory CSV."""
from pathlib import Path

import pytest

from seacar_seagrass_to_dwc import inventory


SHEET = """\
,,,,,
,,Invertebrates,,,Vegetation
,status,Program,Repository,Contacts,Seagrass
,---------------,,,,32
,emailed,Seagrass Integrated Mapping and Monitoring (SIMM) Program,FWC GeoData,,Y
,ok,Charlotte Harbor Seagrass Monitoring,SEACAR,,Y
,ok,Estero Bay Seagrass Monitoring,SEACAR,,Y
,ok,National Wetland Inventory,SEACAR,,Y
,ok,Seagrass (SJRWMD),SEACAR,,Y
"""


def _entries():
    return [
        {"program_id": "570", "name": "Charlotte Harbor Seagrass Monitoring"},
        {"program_id": "571", "name": "Estero Bay Seagrass Monitoring"},
        {"program_id": "71", "name": "National Wetland Inventory"},
    ]


def _sheet(tmp_path: Path, text: str = SHEET) -> Path:
    path = tmp_path / "inventory.csv"
    path.write_text(text, encoding="utf-8")
    return path


def test_read_seagrass_rows_uses_the_marked_column(tmp_path: Path):
    rows = inventory.read_seagrass_rows(_sheet(tmp_path))
    assert [row.program for row in rows] == [
        "Seagrass Integrated Mapping and Monitoring (SIMM) Program",
        "Charlotte Harbor Seagrass Monitoring",
        "Estero Bay Seagrass Monitoring",
        "National Wetland Inventory",
        "Seagrass (SJRWMD)",
    ]


def test_select_resolves_in_sheet_order_and_skips_unmatched(tmp_path: Path):
    selection = inventory.select(
        tmp_path, sheet_path=_sheet(tmp_path), entries=_entries()
    )

    assert selection.dataset_ids == ["570", "571", "71"]
    assert selection.seagrass_rows == 5
    assert [program for program, _ in selection.skipped] == [
        "Seagrass Integrated Mapping and Monitoring (SIMM) Program",
        "Seagrass (SJRWMD)",
    ]
    assert "not SEACAR" in selection.skipped[0][1]
    assert "not found in the SEACAR catalog" in selection.skipped[1][1]


def test_select_limit_counts_resolved_datasets(tmp_path: Path):
    selection = inventory.select(
        tmp_path, limit=2, sheet_path=_sheet(tmp_path), entries=_entries()
    )

    assert selection.dataset_ids == ["570", "571"]
    assert selection.seagrass_rows == 5


def test_select_limit_zero_returns_nothing(tmp_path: Path):
    selection = inventory.select(
        tmp_path, limit=0, sheet_path=_sheet(tmp_path), entries=_entries()
    )

    assert selection.dataset_ids == []
    assert selection.seagrass_rows == 5


def test_select_by_repository_link_when_present(tmp_path: Path):
    text = (
        ",Program,Repository,Seagrass\n"
        ",Renamed Program,https://data.florida-seacar.org/programs/details/3014,Y\n"
    )
    entries = _entries() + [{"program_id": "3014", "name": "Indian River Seagrass"}]
    selection = inventory.select(
        tmp_path, sheet_path=_sheet(tmp_path, text), entries=entries
    )

    assert selection.dataset_ids == ["3014"]


def test_short_names_use_known_aliases(tmp_path: Path):
    text = (
        ",Program,Repository,Seagrass\n"
        ",Seagrass (SJRWMD),SEACAR,Y\n"
        ",SFWMD Regional Seagrass Mapping,SEACAR,Y\n"
        ",North Biscayne Bay Seagrass Loss Monitoring Program,SEACAR,Y\n"
    )
    entries = [
        {"program_id": "3013", "name": "Indian River Lagoon fixed seagrass transects (SJRWMD)"},
        {"program_id": "3019", "name": "South Florida Water Management District (SFWMD) Regional Seagrass Mapping"},
        {"program_id": "5027", "name": "North Biscayne Bay Seagrass Monitoring Program"},
    ]
    selection = inventory.select(
        tmp_path, sheet_path=_sheet(tmp_path, text), entries=entries
    )

    assert selection.dataset_ids == ["3013", "3019", "5027"]


def test_missing_sheet_is_an_error(tmp_path: Path):
    with pytest.raises(FileNotFoundError):
        inventory.select(tmp_path, entries=_entries())
