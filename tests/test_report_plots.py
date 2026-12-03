"""Report plot helpers use transformed station points and the bundled coastline."""
import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from seacar_seagrass_to_dwc import report_plots


def test_bundled_coastline_is_valid_geojson():
    assert report_plots.COASTLINE_PATH.is_file()
    data = json.loads(report_plots.COASTLINE_PATH.read_text())
    assert data["type"] == "FeatureCollection"
    assert data["features"]


def test_station_maps_render_with_basemap():
    stations = [
        {"lon": -82.5, "lat": 27.8, "locality": "Tampa Bay"},
        {"lon": -82.6, "lat": 27.9, "locality": "Tampa Bay"},
    ]

    fig, ax = plt.subplots()
    report_plots.station_map(stations, ax=ax, title="Test stations")
    assert ax.get_title() == "Test stations"
    assert ax.get_xlabel() == "longitude"
    plt.close(fig)

    fig, ax = plt.subplots()
    report_plots.station_groups_map({"570": stations, "571": stations}, ax=ax)
    assert ax.get_title() == "Transformed event stations by dataset"
    plt.close(fig)
