"""Station maps: vendored Leaflet, tile basemaps, one layer per station group."""
import json
import re
from pathlib import Path

from seacar_seagrass_to_dwc import report_plots

STATIONS = [
    {"lon": -80.19, "lat": 25.76, "locality": "Miami"},
    {"lon": -80.20, "lat": 25.77, "locality": "<Key> & Bay"},
    {"lon": None, "lat": 25.0, "locality": "no coordinates"},
]


def _spec(html: str) -> dict:
    return json.loads(re.search(r"var spec = (\{.*?\});\n", html).group(1).replace("<\\/", "</"))


def test_leaflet_assets_are_vendored():
    leaflet = Path(report_plots.__file__).resolve().parents[2] / "report" / "leaflet"
    for name in ["leaflet.js", "leaflet.css", "LICENSE", "images/layers.png"]:
        assert (leaflet / name).is_file()


def test_single_dataset_map():
    html = report_plots.station_map({"Event stations": STATIONS}, asset_prefix="..")

    assert 'href="../leaflet/leaflet.css"' in html
    assert 'src="../leaflet/leaflet.js"' in html
    assert "unpkg.com" not in html and "cdn.jsdelivr.net" not in html
    spec = _spec(html)
    assert f'id="{spec["id"]}"' in html
    assert [b["name"] for b in spec["basemaps"]][0] == "OpenStreetMap"
    assert spec["collapsed"] is True
    (group,) = spec["groups"]
    assert group["label"] == "Event stations (2)"  # the station without coordinates is skipped
    assert [p[:2] for p in group["points"]] == [[25.76, -80.19], [25.77, -80.2]]
    assert "&lt;Key&gt; &amp; Bay" in group["points"][1][2]  # locality is escaped


def test_groups_map_colors_each_dataset():
    html = report_plots.station_map({"570": STATIONS, "571": STATIONS[:1]})

    spec = _spec(html)
    assert spec["collapsed"] is False  # the layer control doubles as the legend
    assert [g["label"] for g in spec["groups"]] == ["570 (2)", "571 (1)"]
    assert spec["groups"][0]["color"] != spec["groups"][1]["color"]


def test_empty_map_still_renders():
    spec = _spec(report_plots.station_map({"Event stations": []}))
    assert spec["groups"][0]["points"] == []
