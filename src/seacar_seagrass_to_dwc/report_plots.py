"""Zoomable station maps for the Quarto review site.

Every map here is fed from ``report/bundles/<id>/archive_details.json``, i.e.
the final Darwin Core Archive -- never from raw SEACAR exports or transformation
CSVs. Maps are Leaflet (vendored under ``report/leaflet/``) over online tile
basemaps with a layer switcher; each station group is its own toggleable layer.
"""
from __future__ import annotations

import hashlib
import html
import json

# (name, tile URL template, Leaflet tile-layer options). The first is the default.
BASEMAPS = [
    (
        "OpenStreetMap",
        "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
        {
            "maxZoom": 19,
            "attribution": '&copy; <a href="https://www.openstreetmap.org/copyright">'
            "OpenStreetMap</a> contributors",
        },
    ),
    (
        "Satellite (Esri)",
        "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        {
            "maxZoom": 19,
            "attribution": "Tiles &copy; Esri &mdash; Source: Esri, Maxar, Earthstar Geographics, "
            "and the GIS User Community",
        },
    ),
    (
        "Ocean (Esri)",
        "https://server.arcgisonline.com/ArcGIS/rest/services/Ocean/World_Ocean_Base/MapServer/tile/{z}/{y}/{x}",
        {
            "maxZoom": 19,
            "maxNativeZoom": 13,
            "attribution": "Tiles &copy; Esri &mdash; Sources: GEBCO, NOAA, CHS, OSU, UNH, CSUMB, "
            "National Geographic, DeLorme, NAVTEQ, and Esri",
        },
    ),
]

STATION_COLOR = "#d62728"
GROUP_COLORS = [
    "#1f77b4", "#d62728", "#2ca02c", "#9467bd", "#ff7f0e",
    "#17becf", "#8c564b", "#e377c2", "#7f7f7f", "#bcbd22",
]

# Leaflet runs after the page loads; Quarto pages can define an AMD loader,
# which would make Leaflet's UMD wrapper register a module instead of the
# global ``L``, so ``define`` is hidden while leaflet.js loads.
_MAP_JS = """
(function () {
  var spec = %(spec)s;
  var map = L.map(spec.id, {preferCanvas: true, scrollWheelZoom: false});
  // Wheel zoom only after the map is clicked, so page scrolling isn't hijacked.
  map.on('click', function () { map.scrollWheelZoom.enable(); });
  map.on('mouseout', function () { map.scrollWheelZoom.disable(); });

  var basemaps = {};
  spec.basemaps.forEach(function (b, i) {
    basemaps[b.name] = L.tileLayer(b.url, b.options);
    if (i === 0) { basemaps[b.name].addTo(map); }
  });

  var overlays = {}, bounds = [];
  spec.groups.forEach(function (g) {
    var layer = L.layerGroup();
    g.points.forEach(function (p) {
      L.circleMarker([p[0], p[1]], {
        radius: 5, weight: 1, color: '#ffffff',
        fillColor: g.color, fillOpacity: 0.9
      }).bindTooltip(p[2]).addTo(layer);
      bounds.push([p[0], p[1]]);
    });
    layer.addTo(map);
    var swatch = '<span style="display:inline-block;width:10px;height:10px;' +
      'border-radius:50%%;margin-right:4px;background:' + g.color + '"></span>';
    overlays[swatch + g.label] = layer;
  });

  if (bounds.length) {
    map.fitBounds(bounds, {padding: [24, 24], maxZoom: 12});
  } else {
    map.setView([27.8, -83.5], 6);  // Florida
  }
  L.control.layers(basemaps, overlays, {collapsed: spec.collapsed}).addTo(map);
  L.control.scale({imperial: false}).addTo(map);
})();
"""


def _points(stations: list[dict]) -> list[list]:
    """[lat, lon, tooltip HTML] for every station with usable coordinates."""
    points = []
    for station in stations:
        try:
            lat, lon = float(station["lat"]), float(station["lon"])
        except (KeyError, TypeError, ValueError):
            continue
        locality = html.escape(str(station.get("locality") or "(no locality)"))
        note = f"<br>{html.escape(str(station['note']))}" if station.get("note") else ""
        points.append([lat, lon, f"<b>{locality}</b><br>{lat:.5f}, {lon:.5f}{note}"])
    return points


def station_map(
    groups: dict[str, list[dict]],
    asset_prefix: str = ".",
    height: int = 560,
    colors: dict[str, str] | None = None,
) -> str:
    """Self-contained Leaflet HTML plotting each named group of stations as
    its own colored, toggleable layer over switchable tile basemaps.

    ``asset_prefix`` is the path from the rendered page to the site root (where
    ``leaflet/`` is published), e.g. ``".."`` for pages under ``reports/``.
    ``colors`` overrides the default color of named groups. A station's
    optional ``note`` is added to its tooltip.
    """
    single = len(groups) == 1
    spec_groups = []
    for index, (label, stations) in enumerate(groups.items()):
        points = _points(stations)
        color = (colors or {}).get(label) or (
            STATION_COLOR if single else GROUP_COLORS[index % len(GROUP_COLORS)]
        )
        spec_groups.append({
            "label": f"{html.escape(str(label))} ({len(points):,})",
            "color": color,
            "points": points,
        })

    spec = {
        "groups": spec_groups,
        "basemaps": [{"name": n, "url": u, "options": o} for n, u, o in BASEMAPS],
        # one group: keep the switcher tucked away; several: it is the legend
        "collapsed": single,
    }
    payload = json.dumps(spec, separators=(",", ":"))
    spec["id"] = "station-map-" + hashlib.md5(payload.encode("utf-8")).hexdigest()[:12]
    # "</" inside an inline <script> could end it early; JSON allows "<\/".
    spec_js = json.dumps(spec, separators=(",", ":")).replace("</", "<\\/")
    prefix = str(asset_prefix).rstrip("/") or "."

    return (
        f'<link rel="stylesheet" href="{prefix}/leaflet/leaflet.css">\n'
        f'<div id="{spec["id"]}" style="height: {height}px; width: 100%;"></div>\n'
        "<script>window.__seacarDefine = window.define; window.define = undefined;</script>\n"
        f'<script src="{prefix}/leaflet/leaflet.js"></script>\n'
        "<script>window.define = window.__seacarDefine; delete window.__seacarDefine;</script>\n"
        f"<script>{_MAP_JS % {'spec': spec_js}}</script>"
    )
