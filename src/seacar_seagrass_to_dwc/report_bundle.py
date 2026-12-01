"""Write the per-dataset report bundle the quarto site renders from.

A bundle is a small, fixed-schema set of JSONs under report/bundles/<id>/ --
the site's ONLY data dependency. It is regenerated after every pipeline stage
(fetched/transformed/archived) so partially-processed datasets appear on the
site immediately, at whatever stage they reached.

Bundles are gitignored: the site is rendered locally where the data lives,
and only the rendered HTML ships to GitHub Pages. Schema is stable so the
report pages never touch the (possibly multi-GB) CSVs.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pandas as pd

from .reviewable_docs import read_reviewable_doc

REPORT_ROOT = Path(__file__).resolve().parents[2] / "report"
BUNDLES_ROOT = REPORT_ROOT / "bundles"

STAGES = ("fetched", "transformed", "archived")

# station-map points per dataset; enough to sanity-check geography, small
# enough that ~25 bundles stay a few MB total
MAX_MAP_POINTS = 2000
MAX_BB_ROWS_FOR_COUNTS = 5_000_000


def _bundle_dir(dataset_id: str) -> Path:
    d = BUNDLES_ROOT / str(dataset_id)
    d.mkdir(parents=True, exist_ok=True)
    return d


def _write_json(path: Path, data) -> None:
    path.write_text(json.dumps(data, indent=2, default=str))


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _stage(dataset_id: str, repo_root: Path | None = None) -> str | None:
    """The furthest stage a dataset has reached, from artifacts on disk."""
    repo_root = repo_root or _repo_root()
    profile = repo_root / "data" / "profile" / dataset_id / "raw_data_profile.json"
    outputs = repo_root / "transformations" / dataset_id / "output" / "event.csv"
    archive = repo_root / "archives" / dataset_id / "archive"
    if archive.is_dir() and (archive / "meta.xml").is_file():
        return "archived"
    if outputs.is_file():
        return "transformed"
    if profile.is_file():
        return "fetched"
    return None


def review_state(dataset_id: str, repo_root: Path | None = None) -> dict:
    repo = repo_root or _repo_root()
    states = {}
    for label, path in {
        "summary": repo / "datasets" / dataset_id / "summary.md",
        "transformation": repo / "transformations" / dataset_id / "transformation.md",
        "archive_summary": repo / "archives" / dataset_id / "archive_summary.md",
    }.items():
        fm, _ = read_reviewable_doc(path)
        states[label] = {
            "drafted": bool(fm.get("generated_by")),
            "reviewed": bool(fm.get("reviewed")),
            "reviewed_by": fm.get("reviewed_by"),
            "reviewed_at": fm.get("reviewed_at"),
        }
    return states


def _aggregates(dataset_id: str, repo_root: Path | None = None) -> dict:
    """Chart/table data computed from the transformation outputs, aggregated
    before it ever reaches a plot (heavy datasets must not stall rendering)."""
    repo = repo_root or _repo_root()
    output_dir = repo / "transformations" / dataset_id / "output"
    agg: dict = {"species_table": [], "measurement_type_stats": [], "bb_class_counts": [],
                 "events_per_year": {}, "stations": [], "counts": None, "validation": None}

    validation_path = _bundle_dir(dataset_id) / "validation.json"
    if validation_path.is_file():
        agg["validation"] = _read_json(validation_path)

    if not (output_dir / "event.csv").is_file():
        return agg

    event = pd.read_csv(output_dir / "event.csv", dtype=str, keep_default_na=False)
    agg["counts"] = {"events": len(event)}

    dates = event["eventDate"].str.slice(0, 4)
    dates = dates[dates != ""]
    agg["events_per_year"] = {str(k): int(v) for k, v in dates.value_counts().sort_index().items()}

    stations = (
        event[(event["decimalLatitude"] != "") & (event["decimalLongitude"] != "")]
        [["decimalLatitude", "decimalLongitude", "locality"]]
        .drop_duplicates()
    )
    if len(stations) > MAX_MAP_POINTS:
        stations = stations.sample(MAX_MAP_POINTS, random_state=0)
    agg["stations"] = [
        {"lat": float(r.decimalLatitude), "lon": float(r.decimalLongitude), "locality": r.locality}
        for r in stations.itertuples(index=False)
    ]

    occ_path = output_dir / "occurrence.csv"
    if occ_path.is_file():
        occ = pd.read_csv(occ_path, dtype=str, keep_default_na=False)
        agg["counts"]["occurrences"] = len(occ)
        if len(occ):
            present = occ.assign(present=occ["occurrenceStatus"].eq("present").astype(int))
            grouped = (
                present.groupby(["scientificName", "taxonRank", "scientificNameID"], dropna=False)
                .agg(occurrences=("occurrenceID", "count"), events_present=("present", "sum"))
                .reset_index()
                .sort_values("occurrences", ascending=False)
                .fillna("")
            )
            agg["species_table"] = grouped.to_dict(orient="records")

    emof_path = output_dir / "emof.csv"
    if emof_path.is_file():
        emof = pd.read_csv(emof_path, dtype=str, keep_default_na=False)
        agg["counts"]["measurementOrFacts"] = len(emof)
        if len(emof):
            emof["_value"] = pd.to_numeric(emof["measurementValue"], errors="coerce")
            stats = (
                emof.groupby("measurementType")["_value"]
                .agg(count="count", min="min", max="max", mean="mean")
                .reset_index()
            )
            agg["measurement_type_stats"] = [
                {
                    "measurementType": row["measurementType"],
                    "count": int(row["count"]),
                    "min": None if pd.isna(row["min"]) else float(row["min"]),
                    "max": None if pd.isna(row["max"]) else float(row["max"]),
                    "mean": None if pd.isna(row["mean"]) else round(float(row["mean"]), 4),
                }
                for _, row in stats.iterrows()
            ]
            # Braun-Blanquet raw-class distributions: rows whose measurementType
            # mentions the scale, counts per reported value
            bb = emof[emof["measurementType"].str.contains("braun|blanquet", case=False, na=False)]
            if len(bb) <= MAX_BB_ROWS_FOR_COUNTS:
                agg["bb_class_counts"] = {
                    str(mt): {str(k): int(v) for k, v in g["measurementValue"].value_counts().sort_index().items()}
                    for mt, g in bb.groupby("measurementType")
                }

    return agg


def write_bundle(dataset_id: str, repo_root: Path | None = None) -> Path:
    """Regenerate report/bundles/<id>/* from the artifacts on disk. Safe to run
    at any stage; missing pieces are simply absent from the bundle."""
    repo = repo_root or _repo_root()
    out = _bundle_dir(dataset_id)

    stage = _stage(dataset_id, repo)
    profile_path = repo / "data" / "profile" / dataset_id / "raw_data_profile.json"
    report_meta_path = repo / "data" / "profile" / dataset_id / "report_meta.json"
    transform_profile_path = repo / "transformations" / dataset_id / "output" / "profile.json"

    report_meta = _read_json(report_meta_path)
    report_meta.setdefault("program_id", str(dataset_id))
    report_meta["archive_filename"] = f"seacar-{dataset_id}-dwca.zip"
    report_meta["source_download_url"] = (
        f"https://data.florida-seacar.org/programs/details/{dataset_id}"
    )
    _write_json(out / "report_meta.json", report_meta)

    if profile_path.is_file():
        _write_json(out / "raw_data_profile.json", _read_json(profile_path))
    else:
        (out / "raw_data_profile.json").unlink(missing_ok=True)

    if transform_profile_path.is_file():
        _write_json(out / "transform_profile.json", _read_json(transform_profile_path))
    else:
        (out / "transform_profile.json").unlink(missing_ok=True)

    (out / "aggregates.json").write_text(
        json.dumps({"generated_at": date.today().isoformat(), "stage": stage, **_aggregates(dataset_id, repo)},
                   indent=2, default=str)
    )
    (out / "review_state.json").write_text(
        json.dumps({"stage": stage, "reviewed": review_state(dataset_id, repo)}, indent=2)
    )
    return out
