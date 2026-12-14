#!/usr/bin/env python3
"""SEACAR dataset 997 (Apalachicola Bay Ephemeral SAV Monitoring) -> Darwin Core.

Fixed-station quadrats: each station (EB1-EB3, AP4) has lettered sites
(SiteIdentifier, e.g. EB2_A) and the quadrat numbers restart at every site, so
one event is one quadrat at one site of a station on a date. Every taxon in a
quadrat has both a Braun-Blanquet class (parameter 21) and a numeric percent
cover (parameter 24); both become cover facts. Parameter 69
(Presence/Absence) sets occurrenceStatus. The shared SAV steps are in
seacar_seagrass_to_dwc.sav; the choices and their evidence are in
transformation.md.

    python transform.py --input-dir data/raw/997 --output-dir transformations/997/output
"""
from __future__ import annotations

import sys

from seacar_seagrass_to_dwc import sav

SAMPLING_PROTOCOL = (
    "Fixed-station quadrat survey; numbered quadrats at lettered sites per station; "
    "Braun-Blanquet cover-abundance class and numeric percent cover per taxon; "
    "1 m2 quadrats at EB2/EB3, 0.25 m2 at EB1/AP4"
)
PC_METHOD = "numeric percent-cover estimate per quadrat"

# "Bare substrate" (SpeciesGroup1 Substrate) is reported as a percent cover. It
# is not seagrass, and an event-level percentCover means total seagrass cover,
# so it gets its own camelCase type instead.
BARE_SUBSTRATE = "5114"
BARE_SUBSTRATE_TYPE = "bareSubstrateCover"

DATASET = {
    "title": "Apalachicola Bay Ephemeral SAV Monitoring",
    "institution": "Florida Department of Environmental Protection (DEP), Office of Resilience and Coastal Protection (RCP), Apalachicola National Estuarine Research Reserve (ANERR)",
    "citation": "Florida Department of Environmental Protection (DEP), Office of Resilience and Coastal Protection (RCP), Apalachicola National Estuarine Research Reserve (ANERR). (2004). Apalachicola Bay Ephemeral SAV Monitoring. Updated 06/30/2020. Distributed by: SEACAR Data Discovery Interface, Office of Resilience and Coastal Protection, Florida Department of Environmental Protection. https://data.florida-seacar.org/programs/details/997",
    "abstract": "Submerged aquatic vegetation monitoring. Apalachicola Bay Ephemeral SAV Monitoring (SEACAR program 997): 2003-2004 quadrat surveys of ephemeral, mostly low-salinity submerged aquatic vegetation (Vallisneria americana, Najas guadalupensis, Potamogeton pusillus, Zannichellia palustris, Ruppia maritima, Chara and others) at four fixed stations (EB1, EB2, EB3, AP4) in East Bay and Apalachicola Bay, within the Apalachicola Bay Aquatic Preserve and Apalachicola National Estuarine Research Reserve, Florida. Cover per taxon is reported both as a Braun-Blanquet class and as a numeric percent cover, with presence/absence.",
    "source_url": "https://data.florida-seacar.org/programs/details/997",
    "contacts": [
        {"name": "Jenna Harper", "role": "Deputy Director, Office of Resilience and Coastal Protection",
         "email": "jennifer.harper@dep.state.fl.us"},
    ],
    "methods": "Program methods (SEACAR): transects, quadrats, cores, YSI meters. In this export: fixed stations, each with lettered sites and numbered quadrats; quadrat size 1 m2 at stations EB2 and EB3 and 0.25 m2 at EB1 and AP4 (SEACAR method metadata). For every taxon recorded in a quadrat the program reports a Braun-Blanquet cover-abundance class (0.1 solitary, 0.5 few, 1 <5%, 2 5-25%, 3 26-50%, 4 51-75%, 5 76-100%; converted here to the class midpoint percent cover), a numeric percent cover, and presence/absence. Zero cover and drift algae are reported; attached algae are not separated. Drift algae, brown algae, filamentous algae and bare substrate are recorded as non-taxon cover categories.",
    "habitat": sav.HABITAT,
    "keywords": ["seagrass", "submerged aquatic vegetation", "Braun-Blanquet", "percent cover",
                 "Apalachicola Bay", "East Bay", "Apalachicola National Estuarine Research Reserve",
                 "Florida", "SEACAR", "Darwin Core"],
    "license": "Neither the State of Florida nor the Florida Department of Environmental Protection makes any warranty, expressed or implied, and assumes no legal liability for the accuracy, completeness, or usefulness of this data.",
    "geographic_description": "Apalachicola Bay and East Bay, Franklin County, northwest Florida, USA (Apalachicola Bay Aquatic Preserve; Apalachicola National Estuarine Research Reserve)",
    "managed_areas": ["Apalachicola Bay AP", "Apalachicola NERR"],
}

PARAMETERS = [
    sav.BRAUN_BLANQUET_PARAMETER,
    {**sav.PERCENT_COVER_PARAMETER,
     "mapping": sav.PERCENT_COVER_PARAMETER["mapping"] + f"; {BARE_SUBSTRATE_TYPE} for Bare substrate"},
    sav.PRESENCE_ABSENCE_PARAMETER,
]


def add_site_quadrat(source: dict) -> None:
    """Sample key = SiteIdentifier:QuadIdentifier (quadrat numbers restart at each site)."""
    rows = source["rows"]
    rows["_sample"] = rows["SiteIdentifier"] + ":" + rows["QuadIdentifier"]


def percent_cover(row) -> dict:
    fact = sav.percent_cover(row, method=PC_METHOD)
    if row["SpeciesID"] == BARE_SUBSTRATE:
        fact["measurementType"] = BARE_SUBSTRATE_TYPE
    return fact


def main(argv=None) -> int:
    args = sav.parse_args(argv)
    source = sav.load(args.input_dir)
    add_site_quadrat(source)
    rows = sav.prepare(source, sample_columns=["_sample"])
    events = sav.events(rows, sampling_protocol=SAMPLING_PROTOCOL)
    occurrences = sav.occurrences(rows, source)
    emof = sav.measurements(rows, {sav.PARAM_BRAUN_BLANQUET: sav.braun_blanquet,
                                   sav.PARAM_PERCENT_COVER: percent_cover})
    sav.write(args.output_dir, source, rows, events, occurrences, emof, DATASET, PARAMETERS)
    return 0


if __name__ == "__main__":
    sys.exit(main())
