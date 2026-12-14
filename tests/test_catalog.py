"""SEACAR program catalog: parsing, seagrass filtering, onboarding."""
from pathlib import Path

import pytest

from seacar_seagrass_to_dwc import catalog, pipeline

HTML = """\
<html><body>
<table id="dtList"><tbody>
  <tr>
    <td><a href="/programs/details/570">570</a></td>
    <td><a href="/programs/details/570">Charlotte Harbor Seagrass Monitoring</a></td>
    <td>Florida Department of Environmental Protection (DEP)</td>
    <td class="nosort hidden">Submerged Aquatic Vegetation</td>
    <td class="nosort hidden">SAV - Percent Cover, SAV - Additional Indicators</td>
    <td class="nosort hidden">SW</td>
    <td class="nosort hidden nosearch">Gasparilla Sound-Charlotte Harbor AP</td>
    <td><a href="/programs/details/570">View</a></td>
  </tr>
  <tr>
    <td><a href="/programs/details/71">71</a></td>
    <td><a href="/programs/details/71">National Wetland Inventory</a></td>
    <td>U.S. Fish and Wildlife Service (USFWS)</td>
    <td class="nosort hidden">Coastal Wetlands</td>
    <td class="nosort hidden">Wetlands - Acreage</td>
    <td class="nosort hidden">NW, NE, SW, SE</td>
    <td class="nosort hidden nosearch"></td>
    <td><a href="/programs/details/71">View</a></td>
  </tr>
</tbody></table>
</body></html>
"""


def _entries():
    return [p.to_dict() for p in catalog.parse_catalog(HTML)]


def test_parse_catalog():
    programs = catalog.parse_catalog(HTML)
    assert [p.program_id for p in programs] == ["570", "71"]

    seagrass, wetland = programs
    assert seagrass.name == "Charlotte Harbor Seagrass Monitoring"
    assert seagrass.is_seagrass is True
    assert wetland.is_seagrass is False
    assert seagrass.managed_areas == ["Gasparilla Sound-Charlotte Harbor AP"]
    assert wetland.region == "NW, NE, SW, SE"  # commas inside the cell text
    assert seagrass.url.endswith("/programs/details/570")


def test_programs_marks_onboarded_and_filters(tmp_path: Path, monkeypatch, capsys):
    monkeypatch.setattr(pipeline, "DATASETS_ROOT", tmp_path / "datasets")
    monkeypatch.setattr(pipeline.catalog, "load_catalog", lambda *a, **k: _entries())
    (tmp_path / "datasets" / "570").mkdir(parents=True)
    (tmp_path / "datasets" / "570" / "summary.md").write_text(
        '---\nprogram_id: "570"\n---\n'
    )

    pipeline.run_programs()
    out = capsys.readouterr().out
    assert "1 seagrass program(s)" in out
    assert "570" in out and "yes" in out
    assert "71" not in out  # non-seagrass hidden by default

    pipeline.run_programs(show_all=True)
    out = capsys.readouterr().out
    assert "of 2 in the SEACAR catalog" in out
    assert "71" in out

    pipeline.run_programs(habitat="wetland")
    out = capsys.readouterr().out
    assert "71" in out
    assert "570" not in out


def test_run_add_scaffolds_identity(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(pipeline, "DATASETS_ROOT", tmp_path / "datasets")
    monkeypatch.setattr(pipeline.catalog, "load_catalog", lambda *a, **k: _entries())

    pipeline.run_add(["570"])

    text = (tmp_path / "datasets" / "570" / "summary.md").read_text()
    assert 'program_id: "570"' in text
    assert "Submerged Aquatic Vegetation" in text
    assert "Charlotte Harbor Seagrass Monitoring" in text
    assert "reviewed: false" in text
