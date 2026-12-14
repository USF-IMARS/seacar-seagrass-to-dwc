#!/usr/bin/env python3
"""SEACAR dataset 564 (Western Pinellas County Seagrass Monitoring) -> Darwin Core.

Numeric percent-cover quadrats: one event per 0.25 m2 quadrat (QuadIdentifier,
the metre mark 0-30 along a 30 m transect) at a station on a date; parameter
24 (Percent Cover) becomes percentCover / macroalgaeCover, parameter 69
(Presence/Absence, calculated by SEACAR) sets occurrenceStatus. One quirk:
the export's Depth_M column holds centimetres, so verbatimDepth is converted
to metres. The shared SAV steps are in seacar_seagrass_to_dwc.sav; the
choices and their evidence are in transformation.md.

    python transform.py --input-dir data/raw/564 --output-dir transformations/564/output
"""
from __future__ import annotations

import sys
from functools import partial

import pandas as pd

from seacar_seagrass_to_dwc import sav

SAMPLING_PROTOCOL = (
    "Visual percent-cover quadrat; 0.25 m2 (0.5 m x 0.5 m) quadrat read at 0, 5, 10, 15, 20, "
    "25 and 30 m along a 30 m transect laid roughly north-south; numeric percent cover by "
    "species plus total SAV and drift/attached/rhizophytic algae"
)
PC_METHOD = "visual numeric percent-cover estimate per 0.25 square metre quadrat"

DATASET = {
    "title": "Western Pinellas County Seagrass Monitoring",
    "institution": "Pinellas County, Department of Environmental Management; Tampa Bay Estuary Program (TBEP)",
    "citation": "Pinellas County, Department of Environmental Management; Tampa Bay Estuary Program (TBEP). "
                "(2019). Western Pinellas County Seagrass Monitoring. Updated 06/30/2020. Distributed by: "
                "SEACAR Data Discovery Interface, Office of Resilience and Coastal Protection, Florida "
                "Department of Environmental Protection. https://data.florida-seacar.org/programs/details/564",
    "abstract": "Seagrass ecology, water quality, water clarity. Western Pinellas County Seagrass Monitoring "
                "(SEACAR program 564): 30 m transects in Clearwater Harbor, St. Joseph Sound (randomized "
                "since 2006), Boca Ciega Bay and Feather Sound (fixed), with 0.25 m2 quadrats read every "
                "5 m for numeric percent cover of each seagrass species, total SAV, Caulerpa, Halophila "
                "and drift, attached and rhizophytic algae, Pinellas County, Florida. This SEACAR export "
                "covers 2011-2019.",
    "source_url": "https://data.florida-seacar.org/programs/details/564",
    "contacts": [
        {"name": "Sarah Nappier", "role": "Point of contact", "email": "snappier@pinellas.gov"},
        {"name": "Nicole Bradshaw", "role": "Point of contact", "email": "nbradshaw@pinellas.gov"},
    ],
    "methods": "30 m transects are laid generally north-to-south. At 0, 5, 10, 15, 20, 25 and 30 m, species "
               "present, % coverage, visual appearance, depth, epiphytic coverage and type and sediment are "
               "recorded in a 0.25 m2 quadrat. At 0, 15 and 30 m, three 10 cm x 10 cm short-shoot counts are "
               "made for each species present and 5 blade lengths are measured (shoot counts, blade lengths, "
               "epiphytes, sediment and Hydrolab/Secchi data are not in the SEACAR export). 1998-2005: 14 fixed "
               "transects; 2006-present: randomized design in Clearwater Harbor and St. Joseph Sound; 11 fixed "
               "transects in Boca Ciega Bay and 2 in Feather Sound. Presence/Absence is derived by SEACAR "
               "from the cover values (QAQC 1Q). Depth in the export is in centimetres and is converted to "
               "metres here.",
    "habitat": sav.HABITAT,
    "keywords": ["seagrass", "submerged aquatic vegetation", "percent cover", "Pinellas County",
                 "Clearwater Harbor", "St. Joseph Sound", "Boca Ciega Bay", "Feather Sound", "Tampa Bay",
                 "Florida", "SEACAR", "Darwin Core"],
    "license": "Neither the State of Florida nor the Florida Department of Environmental Protection makes any "
               "warranty, expressed or implied, and assumes no legal liability for the accuracy, "
               "completeness, or usefulness of this data.",
    "geographic_description": "Western Pinellas County estuarine waters (Clearwater Harbor, St. Joseph Sound, "
                              "Boca Ciega Bay, Feather Sound/Old Tampa Bay), Florida, USA",
    "managed_areas": ["Pinellas County AP", "Boca Ciega Bay AP"],
}

PARAMETERS = [
    {**sav.PERCENT_COVER_PARAMETER,
     "mapping": "numeric percent cover as reported (values >100 kept, SEACAR flag 17Q in measurementRemarks); "
                "macroalgaeCover for macroalgae; Total SAV is event-level percentCover"},
    sav.PRESENCE_ABSENCE_PARAMETER,
]

WARNINGS = [
    "Depth_M holds centimetres in this export (median 145, max 400); verbatimDepth = Depth_M / 100.",
    "Percent cover above 100 kept as reported (Total SAV 101-180, one Drift algae 590); flagged 17Q by SEACAR.",
    "Stations 'W3' (2019) and 'FD-0x-19' (Feather Sound 2019) repeat readings within one QuadIdentifier; "
    "numbered as repeated quadrat readings in measurementID.",
]


def depth_in_metres(events: pd.DataFrame) -> pd.DataFrame:
    """Depth_M is in centimetres in this export: convert verbatimDepth to metres."""
    depth = pd.to_numeric(events["verbatimDepth"], errors="coerce")
    has = depth.notna()
    events = events.copy()
    events.loc[has, "verbatimDepth"] = (depth[has] / 100).map(sav.number)
    events.loc[has, "eventRemarks"] = events.loc[has, "eventRemarks"] + "; depth converted from cm"
    return events


def main(argv=None) -> int:
    args = sav.parse_args(argv)
    source = sav.load(args.input_dir)
    rows = sav.prepare(source, sample_columns=["QuadIdentifier"])
    events = depth_in_metres(sav.events(rows, sampling_protocol=SAMPLING_PROTOCOL))
    occurrences = sav.occurrences(rows, source)
    emof = sav.measurements(rows, {sav.PARAM_PERCENT_COVER: partial(sav.percent_cover, method=PC_METHOD)},
                            repeat_note="repeated quadrat reading")
    sav.write(args.output_dir, source, rows, events, occurrences, emof, DATASET, PARAMETERS, WARNINGS)
    return 0


if __name__ == "__main__":
    sys.exit(main())
