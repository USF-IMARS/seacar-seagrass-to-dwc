"""Small shared plotting helpers for the Quarto review site.

Every plot here is fed from ``report/bundles/<id>/archive_details.json``, i.e.
the final Darwin Core Archive -- never from raw SEACAR exports or transformation
CSVs. Station maps use a bundled Natural Earth 110m coastline (public domain)
so rendering stays offline.
If geopandas is unavailable the stations still plot without a basemap rather
than breaking the review render.
"""
from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt

REPO_ROOT = Path(__file__).resolve().parents[2]
COASTLINE_PATH = REPO_ROOT / "report" / "data" / "ne_110m_coastline.geojson"


def _points(stations: list[dict]) -> list[tuple[float, float]]:
    points = []
    for station in stations:
        try:
            points.append((float(station["lon"]), float(station["lat"])))
        except (KeyError, TypeError, ValueError):
            continue
    return points


def _bounds(points: list[tuple[float, float]]) -> tuple[tuple[float, float], tuple[float, float]] | None:
    if not points:
        return None
    lons, lats = zip(*points)
    lon_pad = max(0.25, (max(lons) - min(lons)) * 0.15)
    lat_pad = max(0.25, (max(lats) - min(lats)) * 0.15)
    return (min(lons) - lon_pad, max(lons) + lon_pad), (min(lats) - lat_pad, max(lats) + lat_pad)


def _draw_coastline(ax, bounds) -> bool:
    if not COASTLINE_PATH.is_file():
        return False
    try:
        import geopandas as gpd

        coastline = gpd.read_file(COASTLINE_PATH)
        if bounds:
            (xmin, xmax), (ymin, ymax) = bounds
            coastline = coastline.cx[xmin:xmax, ymin:ymax]
        if coastline.empty:
            return False
        coastline.plot(ax=ax, color="#9aa0a6", linewidth=0.7, zorder=0)
        return True
    except Exception:
        # Basemap is a convenience; a missing optional dependency must not
        # fail the report render.
        return False


def _finish(ax, bounds, title: str) -> None:
    if bounds:
        (xmin, xmax), (ymin, ymax) = bounds
        ax.set_xlim(xmin, xmax)
        ax.set_ylim(ymin, ymax)
    ax.set_xlabel("longitude")
    ax.set_ylabel("latitude")
    ax.set_title(title)
    ax.set_aspect("equal", adjustable="box")
    if ax.get_legend_handles_labels()[0]:
        ax.legend(loc="best", fontsize=8)


def station_map(
    stations: list[dict],
    ax=None,
    title: str = "Archive event stations",
) -> "plt.Axes":
    """Plot archive event locations over a coastline basemap."""
    if ax is None:
        _, ax = plt.subplots(figsize=(7, 5))

    points = _points(stations)
    bounds = _bounds(points)
    _draw_coastline(ax, bounds)

    if points:
        lons, lats = zip(*points)
        ax.scatter(
            lons, lats, s=12, c="#c62828", alpha=0.75,
            edgecolors="white", linewidths=0.3, label="archive stations", zorder=2,
        )

    _finish(ax, bounds, title)
    return ax


def station_groups_map(
    groups: dict[str, list[dict]],
    ax=None,
    title: str = "Archive event stations by dataset",
) -> "plt.Axes":
    """Plot several datasets' archived stations on one coastline basemap."""
    if ax is None:
        _, ax = plt.subplots(figsize=(8, 7))

    all_points = [point for stations in groups.values() for point in _points(stations)]
    bounds = _bounds(all_points)
    _draw_coastline(ax, bounds)

    for label, stations in groups.items():
        points = _points(stations)
        if not points:
            continue
        lons, lats = zip(*points)
        ax.scatter(
            lons, lats, s=7, alpha=0.55, edgecolors="none",
            label=str(label), zorder=2,
        )

    _finish(ax, bounds, title)
    return ax
