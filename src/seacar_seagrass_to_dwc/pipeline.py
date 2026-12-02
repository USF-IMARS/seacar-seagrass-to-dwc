"""End-to-end orchestration per dataset: fetch -> transform -> archive.

    python -m seacar_seagrass_to_dwc programs [--all]        # SEACAR programs to choose from
    python -m seacar_seagrass_to_dwc sheet --limit 3         # first 3 SEACAR datasets in the BEM sheet
    python -m seacar_seagrass_to_dwc add 570 3014            # onboard from that catalog
    python -m seacar_seagrass_to_dwc list
    python -m seacar_seagrass_to_dwc fetch 570
    python -m seacar_seagrass_to_dwc transform 570 [--force]
    python -m seacar_seagrass_to_dwc archive 570 [--force]
    python -m seacar_seagrass_to_dwc run 570 3014 3016      # several at once
    python -m seacar_seagrass_to_dwc run --all              # every dataset under datasets/*/
    python -m seacar_seagrass_to_dwc status

`programs` scrapes the SEACAR monitoring-program catalog (cached under
data/catalog/) and defaults to the Submerged Aquatic Vegetation subset;
`add` onboards the ids you pick by creating datasets/<id>/summary.md.

`run` is what the Makefile's `dataset`/`all` targets call: it walks datasets
one at a time, collects failures instead of aborting, and exits nonzero at
the end if anything failed, so a batch is resumable and one bad dataset
never blocks the rest.
"""
from __future__ import annotations

import argparse
import datetime
import json
import logging
import subprocess
import sys
from pathlib import Path

from . import (
    ai,
    build_archive,
    catalog,
    contract,
    discover,
    docs_scaffold,
    fetch,
    inventory,
    parse,
    profile,
    report_bundle,
    reviewable_docs,
    taxonomy,
    validate,
    worms,
)

logger = logging.getLogger(__name__)

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_ROOT = REPO_ROOT / "data"
DATASETS_ROOT = REPO_ROOT / "datasets"
TRANSFORMATIONS_ROOT = REPO_ROOT / "transformations"
ARCHIVES_ROOT = REPO_ROOT / "archives"


class NotReviewed(Exception):
    """transformation.md has not been signed off (reviewed: true)."""


def list_datasets() -> list[str]:
    """Dataset ids = datasets/*/summary.md front matter program_id, sorted
    (folders starting with _ are templates, skipped)."""
    ids = []
    for summary_path in sorted(DATASETS_ROOT.glob("*/summary.md")):
        if summary_path.parent.name.startswith("_"):
            continue
        front_matter, _ = reviewable_docs.read_reviewable_doc(summary_path)
        program_id = front_matter.get("program_id")
        if program_id:
            ids.append(str(program_id))
    return sorted(set(ids))


# ---------------------------------------------------------------- catalog


def _catalog_identity(entry: dict | None) -> dict:
    if not entry:
        return {}
    return {
        "habitat": ", ".join(entry.get("habitats") or []) or None,
        "description": entry.get("name") or None,
    }


def run_programs(
    show_all: bool = False,
    refresh: bool = False,
    habitat: str | None = None,
    as_json: bool = False,
) -> None:
    """Print the SEACAR monitoring-program catalog (seagrass-only by default),
    marking which programs are already onboarded under datasets/*/."""
    entries = catalog.load_catalog(REPO_ROOT, refresh=refresh)
    if as_json:
        print(json.dumps(entries, indent=2))
        return

    total = len(entries)
    # --habitat is an explicit filter: don't also apply the seagrass default
    seagrass_filter = not show_all and not habitat
    if seagrass_filter:
        entries = [e for e in entries if e.get("is_seagrass")]
    if habitat:
        needle = habitat.lower()
        entries = [
            e for e in entries if any(needle in h.lower() for h in e.get("habitats") or [])
        ]

    onboarded = set(list_datasets())
    label = "seagrass program(s)" if seagrass_filter else "program(s)"
    print(
        f"{len(entries)} {label} (of {total} in the SEACAR catalog)"
        + (f", habitat ~ {habitat!r}" if habitat else "")
        + f"; cached at {catalog.cache_path(REPO_ROOT).relative_to(REPO_ROOT)}"
    )
    header = f"{'ID':>6}  {'onboarded':<9}  {'habitats':<32}  {'indicators':<34}  {'region':<9}  program"
    print(header)
    print("-" * len(header))
    for e in sorted(
        entries, key=lambda x: int(x["program_id"]) if str(x["program_id"]).isdigit() else 0
    ):
        habitats = ", ".join(e.get("habitats") or []) or "-"
        indicators = ", ".join(e.get("indicators") or []) or "-"
        mark = "yes" if e["program_id"] in onboarded else ""
        name = (e.get("name") or "")[:60]
        print(
            f"{e['program_id']:>6}  {mark:<9}  {habitats[:32]:<32}  "
            f"{indicators[:34]:<34}  {(e.get('region') or '-'):<9}  {name}"
        )
    print(
        '\nOnboard with: make add DATASETS="<id> [<id> ...]"\n'
        "Then run them: make dataset DATASET_ID=\"<id> [<id> ...]\""
    )


def run_sheet(limit: int | None = None, sheet_path: Path | None = None, as_json: bool = False) -> None:
    """Print dataset ids selected from the BEM inventory CSV (Seagrass=Y),
    resolved to SEACAR program ids. ``--limit N`` keeps the first N resolved
    datasets in sheet order -- the CLI behind ``make dataset N=3``."""
    selection = inventory.select(REPO_ROOT, limit=limit, sheet_path=sheet_path)
    if as_json:
        print(
            json.dumps(
                {
                    "dataset_ids": selection.dataset_ids,
                    "seagrass_rows": selection.seagrass_rows,
                    "skipped": [
                        {"program": program, "reason": reason}
                        for program, reason in selection.skipped
                    ],
                },
                indent=2,
            )
        )
        return

    for dataset_id in selection.dataset_ids:
        print(dataset_id)
    for program, reason in selection.skipped:
        print(f"skipped: {program} ({reason})", file=sys.stderr)


def run_add(dataset_ids: list[str], refresh: bool = False) -> None:
    """Create datasets/<id>/summary.md from the SEACAR catalog identity, so a
    chosen program can be run without hand-writing front matter."""
    try:
        entries = catalog.load_catalog(REPO_ROOT, refresh=refresh)
    except Exception as exc:
        logger.warning(
            "could not load the SEACAR catalog (%s); scaffolding bare summary files", exc
        )
        entries = []
    for dataset_id in dataset_ids:
        dataset_id = str(dataset_id)
        entry = catalog.find(entries, dataset_id)
        if entry is None:
            logger.warning("dataset %s: not in the SEACAR catalog; scaffolding anyway", dataset_id)
        docs_scaffold.ensure_summary(
            dataset_id, DATASETS_ROOT, identity=_catalog_identity(entry)
        )
        print(f"dataset {dataset_id}: ready at datasets/{dataset_id}/summary.md")
    print(
        '\nrun them with: make dataset DATASET_ID="'
        + " ".join(str(i) for i in dataset_ids)
        + '"'
    )


# ---------------------------------------------------------------- fetch


def run_fetch(dataset_id: str) -> Path:
    """discover -> download -> parse -> profile -> WoRMS pre-resolve.

    Sentinel: data/profile/<id>/raw_data_profile.json (delete it to re-fetch).
    """
    dataset_id = str(dataset_id)
    profile_dir = DATA_ROOT / "profile" / dataset_id
    profile_path = profile_dir / "raw_data_profile.json"
    if profile_path.is_file():
        logger.info("dataset %s: profile exists, skipping fetch stage", dataset_id)
        report_bundle.write_bundle(dataset_id)
        return profile_path

    logger.info("=== dataset %s: discover ===", dataset_id)
    meta = discover.discover(dataset_id)
    if not meta.dataset_zip_url:
        raise RuntimeError(
            f"dataset {dataset_id}: no standardized-export zip link found on {meta.source_url}"
        )

    logger.info("=== dataset %s: fetch ===", dataset_id)
    raw = fetch.fetch(dataset_id, meta.dataset_zip_url, raw_dir=DATA_ROOT / "raw")

    logger.info("=== dataset %s: parse ===", dataset_id)
    df = parse.parse(raw.txt_path)

    logger.info("=== dataset %s: profile ===", dataset_id)
    species_ref = taxonomy.load_species_reference(raw.xlsx_path)
    raw_profile = profile.raw_data_profile(df, species_ref)
    if raw_profile["unresolved_species"]:
        logger.warning(
            "dataset %s: %d SpeciesID(s) missing from Ref_Species entirely -- "
            "see raw_data_profile.json: unresolved_species",
            dataset_id, len(raw_profile["unresolved_species"]),
        )

    profile_dir.mkdir(parents=True, exist_ok=True)
    profile_path.write_text(json.dumps(raw_profile, indent=2, default=str))

    logger.info("=== dataset %s: WoRMS pre-resolve ===", dataset_id)
    query_names = {
        taxonomy.worms_query_name(taxonomy.lookup(species_ref, sid))
        for sid in df["SpeciesID"].unique()
    }
    query_names.discard(None)
    try:
        lsids = worms.resolve_lsids(
            query_names, cache_path=DATA_ROOT / "taxonomy_cache" / "worms_lsids.json"
        )
        resolved = sum(1 for v in lsids.values() if v)
        logger.info("dataset %s: WoRMS resolved %d/%d names", dataset_id, resolved, len(lsids))
        (profile_dir / "worms_lsids.json").write_text(json.dumps(lsids, indent=2, sort_keys=True))
    except Exception as exc:  # network problems degrade, never fail the stage
        logger.warning("dataset %s: WoRMS pre-resolve skipped (%s)", dataset_id, exc)

    date_range = raw_profile["sample_date_range"]
    report_meta = {
        "program_id": dataset_id,
        "title": meta.title or f"SEACAR program {dataset_id}",
        "organization": meta.organization,
        "managed_areas": meta.managed_areas,
        "habitat": meta.fields.get("Habitats"),
        "summary": meta.summary,
        "citation": meta.citation,
        "methods": meta.methods,
        "source_url": meta.source_url,
        "contacts": [{"name": c.name, "role": c.role, "email": c.email} for c in meta.contacts],
        "date_range": date_range,
        "archive_filename": f"seacar-{dataset_id}-dwca.zip",
    }
    (profile_dir / "report_meta.json").write_text(json.dumps(report_meta, indent=2, default=str))

    try:
        entry = catalog.find(catalog.load_catalog(REPO_ROOT), dataset_id)
    except Exception as exc:  # catalog is nice-to-have; never fail the fetch stage
        logger.warning("dataset %s: could not read the SEACAR catalog (%s)", dataset_id, exc)
        entry = None
    docs_scaffold.ensure_summary(dataset_id, DATASETS_ROOT, identity=_catalog_identity(entry))
    report_bundle.write_bundle(dataset_id)
    logger.info("dataset %s: fetch stage complete", dataset_id)
    return profile_path


# ---------------------------------------------------------------- transform


def run_transform(dataset_id: str, force: bool = False) -> dict:
    """AI transform stage: opencode writes transformation.md + transform.py +
    contract-valid output tables. Sentinel: valid outputs (unless force)."""
    dataset_id = str(dataset_id)
    logger.info("=== dataset %s: AI transform ===", dataset_id)
    result = ai.run_transform(
        dataset_id, repo_root=REPO_ROOT,
        transformation_dir=TRANSFORMATIONS_ROOT / dataset_id, force=force,
    )
    if result.get("skipped"):
        logger.info("dataset %s: valid transformation outputs already exist (use --force to redo)", dataset_id)
    else:
        logger.info(
            "dataset %s: transform complete (model %s, %d attempt(s)) -- review "
            "transformations/%s/transformation.md, then flip reviewed: true",
            dataset_id, result.get("model_used"), result["attempts"], dataset_id,
        )
    report_bundle.write_bundle(dataset_id)
    return result


# ---------------------------------------------------------------- archive


def _check_reviewed(dataset_id: str) -> None:
    path = TRANSFORMATIONS_ROOT / dataset_id / "transformation.md"
    if not path.is_file():
        raise NotReviewed(
            f"dataset {dataset_id}: no transformation.md yet (run the transform stage first)"
        )
    front_matter, _ = reviewable_docs.read_reviewable_doc(path)
    if not front_matter.get("reviewed"):
        raise NotReviewed(
            f"dataset {dataset_id}: transformation.md is not reviewed -- flip reviewed: true "
            "after human review (or pass --force for a draft archive)"
        )


def _rebuild_tables(dataset_id: str) -> None:
    transform_py = TRANSFORMATIONS_ROOT / dataset_id / "transform.py"
    output_dir = TRANSFORMATIONS_ROOT / dataset_id / "output"
    cmd = [
        sys.executable, str(transform_py),
        "--input-dir", str(DATA_ROOT / "raw" / dataset_id),
        "--output-dir", str(output_dir),
    ]
    subprocess.run(cmd, check=True)


def _archive_summary_lines(dataset_id: str, result: dict, validation: dict) -> list[str]:
    counts = result["record_counts"]
    bbox, date_range = result["bbox"], result["date_range"]
    lines = [
        f"# Archive summary: dataset {dataset_id}",
        "",
        f"`seacar-{dataset_id}-dwca.zip`: **{counts['events']:,}** events, "
        f"**{counts['occurrences']:,}** occurrences, "
        f"**{counts['measurementOrFacts']:,}** measurements.",
        "",
    ]
    if date_range:
        lines.append(f"- date range: {date_range['start']} to {date_range['end']}")
    if bbox:
        lines.append(
            f"- bounding box: ({bbox['south']:.4f}, {bbox['west']:.4f}) to "
            f"({bbox['north']:.4f}, {bbox['east']:.4f})"
        )
    lines.append(
        f"- validation: {'passed' if not validation['errors'] else 'FAILED'}"
        + (f" ({len(validation['errors'])} error(s))" if validation["errors"] else "")
    )
    for warning in validation["warnings"]:
        lines.append(f"- warning: {warning}")
    lines += [
        "",
        "## Review checklist",
        "",
        "- record counts are sane against the raw-data profile (occurrence:event ratio, measurement counts)",
        "- date range and bounding box match the program's managed areas",
        "- eml.xml title/citation/contacts/methods are right",
        "- spot-check event.txt/occurrence.txt/extendedmeasurementorfact.txt samples",
        "- source: https://data.florida-seacar.org/programs/details/" + dataset_id,
        "",
    ]
    return lines


def run_archive(dataset_id: str, force: bool = False) -> dict:
    """Deterministic archive stage: rebuild tables, build + validate the DwC-A,
    write archive_summary.md, update the report bundle."""
    dataset_id = str(dataset_id)
    if not force:
        _check_reviewed(dataset_id)
    else:
        logger.warning("dataset %s: FORCE -- building from an unreviewed transformation", dataset_id)

    logger.info("=== dataset %s: rebuild transformation tables ===", dataset_id)
    _rebuild_tables(dataset_id)

    logger.info("=== dataset %s: build archive ===", dataset_id)
    transformation_dir = TRANSFORMATIONS_ROOT / dataset_id
    archive_dir = ARCHIVES_ROOT / dataset_id / "archive"
    result = build_archive.build(dataset_id, transformation_dir, archive_dir)

    errors, warnings, counts = validate.validate_archive(dataset_id, archive_dir)
    validation = {"errors": errors, "warnings": warnings, "counts": counts}
    (report_bundle._bundle_dir(dataset_id) / "validation.json").write_text(
        json.dumps(validation, indent=2)
    )
    if errors:
        raise RuntimeError(f"dataset {dataset_id}: archive failed validation: {errors}")

    logger.info("=== dataset %s: write archive summary ===", dataset_id)
    archive_root = docs_scaffold.ensure_archive_summary(dataset_id, ARCHIVES_ROOT)
    docs_scaffold.fill_archive_summary(
        archive_root, dataset_id,
        datetime.date.today().isoformat(),
        _archive_summary_lines(dataset_id, result, validation),
    )

    report_bundle.write_bundle(dataset_id)
    logger.info(
        "dataset %s: archive ready at %s (review archives/%s/archive_summary.md)",
        dataset_id, result["zip_path"], dataset_id,
    )
    return result


# ---------------------------------------------------------------- batch


def run_batch(dataset_ids: list[str], force: bool = False) -> int:
    """fetch + transform + archive for each dataset, collecting failures.
    Returns the number of failures (0 = all clean)."""
    failures: list[tuple[str, str]] = []
    for dataset_id in dataset_ids:
        try:
            run_fetch(dataset_id)
            run_transform(dataset_id, force=force)
            run_archive(dataset_id, force=force)
        except NotReviewed as exc:
            logger.info("%s", exc)
        except Exception as exc:
            logger.error("dataset %s failed: %s", dataset_id, exc)
            failures.append((dataset_id, str(exc)))
    if failures:
        print("\nfailed datasets:")
        for dataset_id, error in failures:
            print(f"  {dataset_id}: {error}")
    else:
        print("\nall datasets completed without errors")
    return len(failures)


# ---------------------------------------------------------------- status


def status_line(dataset_id: str) -> str:
    profile_path = DATA_ROOT / "profile" / dataset_id / "raw_data_profile.json"
    stage = report_bundle._stage(dataset_id)
    transformation_fm, _ = reviewable_docs.read_reviewable_doc(
        TRANSFORMATIONS_ROOT / dataset_id / "transformation.md"
    )
    archive_fm, _ = reviewable_docs.read_reviewable_doc(
        ARCHIVES_ROOT / dataset_id / "archive_summary.md"
    )
    profile = json.loads(profile_path.read_text()) if profile_path.is_file() else {}
    counts = profile.get("row_count")
    reviewed_t = "yes" if transformation_fm.get("reviewed") else "no"
    reviewed_a = "yes" if archive_fm.get("reviewed") else "no"
    return (
        f"{dataset_id:>8}  stage={stage or '-':<12}  rows={counts if counts is not None else '-':>9}"
        f"  transform_reviewed={reviewed_t:<3}  archive_reviewed={reviewed_a}"
    )


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="command", required=True)

    sub.add_parser("list", help="print dataset ids discovered under datasets/*/summary.md")
    sub.add_parser("status", help="one-line stage/review status per dataset")
    p_bundle = sub.add_parser("bundle", help="regenerate a dataset's report bundle")
    p_bundle.add_argument("dataset_id")

    p_programs = sub.add_parser(
        "programs", help="list SEACAR programs to choose from (seagrass-only by default)"
    )
    p_programs.add_argument("--all", action="store_true", help="include non-seagrass programs")
    p_programs.add_argument("--habitat", help="only programs with this habitat substring")
    p_programs.add_argument("--refresh", action="store_true", help="re-scrape the SEACAR catalog")
    p_programs.add_argument("--json", action="store_true", help="machine-readable output")

    p_sheet = sub.add_parser(
        "sheet", help="select dataset ids from the BEM inventory CSV (Seagrass=Y)"
    )
    p_sheet.add_argument(
        "--limit", type=int, metavar="N", help="keep the first N resolved datasets"
    )
    p_sheet.add_argument("--sheet", type=Path, help="inventory CSV path")
    p_sheet.add_argument("--json", action="store_true", help="machine-readable output")

    p_add = sub.add_parser(
        "add", help="onboard dataset(s) from the SEACAR catalog (creates summary.md)"
    )
    p_add.add_argument("dataset_ids", nargs="+")
    p_add.add_argument("--refresh", action="store_true", help="re-scrape the SEACAR catalog")

    for name in ["fetch", "transform", "archive"]:
        p = sub.add_parser(name)
        p.add_argument("dataset_id")
        if name != "fetch":
            p.add_argument("--force", action="store_true")

    p_run = sub.add_parser("run", help="fetch + transform + archive")
    p_run.add_argument("dataset_id", nargs="*")
    p_run.add_argument("--all", action="store_true")
    p_run.add_argument("--force", action="store_true")

    args = ap.parse_args()

    if args.command == "list":
        for dataset_id in list_datasets():
            print(dataset_id)
        return

    if args.command == "status":
        for dataset_id in list_datasets():
            print(status_line(dataset_id))
        return

    if args.command == "bundle":
        report_bundle.write_bundle(args.dataset_id)
        return

    if args.command == "programs":
        run_programs(
            show_all=args.all, refresh=args.refresh, habitat=args.habitat, as_json=args.json
        )
        return

    if args.command == "sheet":
        run_sheet(limit=args.limit, sheet_path=args.sheet, as_json=args.json)
        return

    if args.command == "add":
        run_add(args.dataset_ids, refresh=args.refresh)
        return

    if args.command == "fetch":
        run_fetch(args.dataset_id)
        return
    if args.command == "transform":
        run_transform(args.dataset_id, force=args.force)
        return
    if args.command == "archive":
        run_archive(args.dataset_id, force=args.force)
        return

    if args.command == "run":
        ids = list_datasets() if args.all else [str(i) for i in args.dataset_id]
        if not ids:
            ap.error("pass one or more dataset ids, or --all")
        failures = run_batch(ids, force=args.force)
        if failures:
            sys.exit(1)


if __name__ == "__main__":
    main()
