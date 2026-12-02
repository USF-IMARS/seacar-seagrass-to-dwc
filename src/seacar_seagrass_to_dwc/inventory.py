"""Select datasets from the FL DEP BEM inventory spreadsheet.

The inventory CSV is the human-curated list of programs to mobilize. Its
``Seagrass`` column marks the rows in scope; the program names are matched to
the SEACAR catalog (``data/catalog/programs.json``) to recover the numeric
program id used everywhere else in this repo.

The CSV's ``Repository`` cells only say ``SEACAR`` (the hyperlinks are not
preserved on export), so matching is by normalized program name. Rows outside
SEACAR or names the catalog does not know are reported as skipped rather than
guessed, keeping ``N=...`` selections deterministic.
"""
from __future__ import annotations

import csv
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from . import catalog

SHEET_FILENAME = "FL DEP BEM Inventory & OBIS Ingestion Compilation - Final BEM.csv"
TRUTHY = {"y", "yes", "true", "1"}

# The CSV export drops the sheet's hyperlinks, and a few program labels are
# shortened relative to the SEACAR catalog. These are the unambiguous matches
# (verified against the original sheet's Repository links).
SHEET_ALIASES = {
    "north biscayne bay seagrass loss monitoring program": "5027",
    "seagrass sjrwmd": "3013",
    "sfwmd regional seagrass mapping": "3019",
}


@dataclass
class SheetRow:
    program: str
    repository: str


@dataclass
class Selection:
    dataset_ids: list[str] = field(default_factory=list)
    seagrass_rows: int = 0
    skipped: list[tuple[str, str]] = field(default_factory=list)


def default_sheet_path(repo_root: Path) -> Path:
    return repo_root / SHEET_FILENAME


def _normalize(name: str) -> str:
    name = unicodedata.normalize("NFKD", name)
    return re.sub(r"[^a-z0-9]+", " ", name.lower()).strip()


def read_seagrass_rows(path: Path) -> list[SheetRow]:
    """Rows flagged ``Y`` in the sheet's Seagrass column, in sheet order.

    The export has a couple of title/count rows before the real header, so the
    header is found by looking for the ``Program`` + ``Seagrass`` columns.
    """
    with path.open(newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.reader(handle))

    header_index = None
    header: list[str] = []
    for index, row in enumerate(rows):
        cells = [cell.strip() for cell in row]
        if "Program" in cells and "Seagrass" in cells:
            header_index, header = index, cells
            break
    if header_index is None:
        raise ValueError(f"{path}: no header row with 'Program' and 'Seagrass' columns")

    program_i = header.index("Program")
    seagrass_i = header.index("Seagrass")
    repository_i = header.index("Repository") if "Repository" in header else None

    selected: list[SheetRow] = []
    for row in rows[header_index + 1:]:
        if len(row) <= max(program_i, seagrass_i):
            continue
        if row[seagrass_i].strip().lower() not in TRUTHY:
            continue
        program = row[program_i].strip()
        if not program:
            continue
        repository = (
            row[repository_i].strip()
            if repository_i is not None and len(row) > repository_i
            else ""
        )
        selected.append(SheetRow(program=program, repository=repository))
    return selected


def _repository_id(repository: str) -> str | None:
    match = re.search(r"/programs/details/(\d+)", repository)
    return match.group(1) if match else None


def select(
    repo_root: Path,
    limit: int | None = None,
    sheet_path: Path | None = None,
    entries: list[dict] | None = None,
) -> Selection:
    """Resolve sheet rows to SEACAR program ids, keeping sheet order.

    ``limit`` is the number of *resolved* datasets to return (the ``N`` in
    ``make dataset N=3``), not the number of raw rows. Rows that are not
    SEACAR or have no catalog match are skipped and recorded.
    """
    if limit is not None and limit < 0:
        raise ValueError("limit must be zero or greater")

    path = sheet_path or default_sheet_path(repo_root)
    if not path.is_file():
        raise FileNotFoundError(f"inventory sheet not found: {path}")

    rows = read_seagrass_rows(path)
    if entries is None:
        entries = catalog.load_catalog(repo_root)

    by_name: dict[str, dict] = {}
    for entry in entries:
        name = _normalize(entry.get("name") or "")
        if name:
            by_name.setdefault(name, entry)

    selection = Selection(seagrass_rows=len(rows))
    seen: set[str] = set()
    for row in rows:
        if limit is not None and len(selection.dataset_ids) >= limit:
            break

        program_id = _repository_id(row.repository)
        entry = None
        if program_id:
            entry = catalog.find(entries, program_id)
        elif row.repository and "seacar" not in row.repository.lower():
            selection.skipped.append(
                (row.program, f"repository is {row.repository!r}, not SEACAR")
            )
            continue
        else:
            alias_id = SHEET_ALIASES.get(_normalize(row.program))
            entry = (
                catalog.find(entries, alias_id)
                if alias_id
                else by_name.get(_normalize(row.program))
            )

        if entry is None:
            selection.skipped.append((row.program, "not found in the SEACAR catalog"))
            continue

        program_id = str(entry["program_id"])
        if program_id in seen:
            continue
        seen.add(program_id)
        selection.dataset_ids.append(program_id)

    return selection
