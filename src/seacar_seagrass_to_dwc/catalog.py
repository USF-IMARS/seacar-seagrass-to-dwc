"""Browse the SEACAR monitoring-program catalog.

`https://data.florida-seacar.org/programs` is a server-rendered table of every
program SEACAR tracks -- id, name, managing entity, habitats, indicators,
region, managed areas -- so it's the authoritative "list to choose from" for
picking seagrass datasets. We scrape it once into a JSON cache
(`data/catalog/programs.json`, gitignored) and answer from there, so listing
programs keeps working offline after the first fetch.

Nothing here fetches a program's data or touches the AI stage -- this is just
discovery/onboarding support for `pipeline programs` / `pipeline add`.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, asdict
from pathlib import Path

import requests
from lxml import html

from .discover import BASE_URL, _text

PROGRAMS_URL = f"{BASE_URL}/programs"
SEAGRASS_HABITAT = "Submerged Aquatic Vegetation"


@dataclass
class Program:
    program_id: str
    name: str
    organization: str
    habitats: list[str]
    indicators: list[str]
    region: str
    managed_areas: list[str]
    url: str

    @property
    def is_seagrass(self) -> bool:
        return any(SEAGRASS_HABITAT.lower() in h.lower() for h in self.habitats)

    def to_dict(self) -> dict:
        data = asdict(self)
        data["is_seagrass"] = self.is_seagrass
        return data


def _split(text: str) -> list[str]:
    return [part.strip() for part in text.split(",") if part.strip()]


def parse_catalog(page: bytes | str) -> list[Program]:
    """Parse the programs-list table. Kept separate from the network call so it
    can be tested against a checked-in HTML snippet."""
    tree = html.fromstring(page)
    programs: list[Program] = []
    for row in tree.xpath('//table[@id="dtList"]//tbody/tr'):
        cells = row.xpath("./td")
        if len(cells) < 7:
            continue
        link = cells[1].xpath(".//a/@href")
        if not link:
            continue
        program_id = _text(cells[0])
        programs.append(
            Program(
                program_id=program_id,
                name=_text(cells[1]),
                organization=_text(cells[2]),
                habitats=_split(_text(cells[3])),
                indicators=_split(_text(cells[4])),
                region=_text(cells[5]),
                managed_areas=_split(_text(cells[6])),
                url=f"{BASE_URL}{link[0]}",
            )
        )
    return programs


def fetch_catalog(session: requests.Session | None = None, timeout: int = 30) -> list[Program]:
    session = session or requests.Session()
    resp = session.get(PROGRAMS_URL, timeout=timeout)
    resp.raise_for_status()
    programs = parse_catalog(resp.content)
    if not programs:
        raise RuntimeError(
            "parsed zero programs from the SEACAR programs page -- the page "
            "layout probably changed; re-check the xpaths in catalog.parse_catalog"
        )
    return programs


def cache_path(repo_root: Path) -> Path:
    return repo_root / "data" / "catalog" / "programs.json"


def load_catalog(repo_root: Path, refresh: bool = False) -> list[dict]:
    """Load the cached catalog (fetching it once if missing or refresh=True)."""
    path = cache_path(repo_root)
    if refresh or not path.is_file():
        programs = fetch_catalog()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps([p.to_dict() for p in programs], indent=2))
        return [p.to_dict() for p in programs]
    return json.loads(path.read_text(encoding="utf-8"))


def find(catalog: list[dict], program_id: str) -> dict | None:
    return next((p for p in catalog if p["program_id"] == str(program_id)), None)
