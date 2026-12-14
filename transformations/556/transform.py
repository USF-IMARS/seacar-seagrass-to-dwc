#!/usr/bin/env python3
"""SEACAR dataset 556 (St. Andrew Bay Aquatic Preserve Seagrass Monitoring) -> Darwin Core.

Volunteer fall monitoring of fixed transects in St. Andrew Bay (stations S1-S10,
behind Shell Island) and West Bay (WB 1-WB 7), 2000-2007. Along each transect
1 m2 quadrats are read at marked distances (QuadIdentifier = metre mark, e.g.
-20, 0, 10 ... 435), so one event is one quadrat at a station on a date.
Parameter 24 (numeric Percent Cover) becomes percentCover for the three
seagrasses and for "Total seagrass" (event level); parameter 69
(Presence/Absence, derived by SEACAR from the cover) sets occurrenceStatus.

Dataset quirk: ManagedAreaName is NULL for 11 of the 16 stations (all six West
Bay stations and five St. Andrew Bay stations just outside the preserve
polygon), which would leave ``locality`` blank; ``fill_locality`` fills it
from SEACAR's buffered managed area, else names West Bay.

Shared steps are in seacar_seagrass_to_dwc.sav; choices and evidence are in
transformation.md.

    python transform.py --input-dir data/raw/556 --output-dir transformations/556/output
"""
from __future__ import annotations

import sys
from functools import partial

from seacar_seagrass_to_dwc import sav

SAMPLING_PROTOCOL = (
    "percent-cover quadrat; 1 m x 1 m quadrats read at marked distances along fixed transects; "
    "numeric percent cover by seagrass species plus total seagrass"
)
PC_METHOD = "numeric percent-cover estimate per 1 square metre quadrat"
WEST_BAY = "West Bay, St. Andrew Bay"

DATASET = {
    "title": "St. Andrew Bay Aquatic Preserve Seagrass Monitoring",
    "institution": "St. Andrew Bay Resource Management Association",
    "citation": (
        "St. Andrew Bay Resource Management Association. (2007). St. Andrew Bay Aquatic Preserve "
        "Seagrass Monitoring. Updated 06/30/2020. Distributed by: SEACAR Data Discovery Interface, "
        "Office of Resilience and Coastal Protection, Florida Department of Environmental Protection. "
        "https://data.florida-seacar.org/programs/details/556"
    ),
    "abstract": (
        "St. Andrew Bay Aquatic Preserve Seagrass Monitoring (SEACAR program 556). Linda Fitzhugh "
        "(Gulf Coast State College), the St. Andrew Bay Resource Management Association (SABRMA) and "
        "community volunteers monitored seagrass almost every fall in St. Andrew Bay behind Shell "
        "Island and in West Bay (West Bay Bowl and West Bay Arm), northwest Florida. This SEACAR export "
        "holds numeric percent cover and presence/absence of Thalassia testudinum, Halodule wrightii "
        "and Syringodium filiforme, plus total seagrass cover, in 1 m2 quadrats along 16 fixed "
        "transects, 2000-2007."
    ),
    "source_url": "https://data.florida-seacar.org/programs/details/556",
    "contacts": [
        {"name": "Linda Fitzhugh", "role": "Project lead, Gulf Coast State College (per SEACAR program description)"},
    ],
    "methods": (
        "Percent cover by seagrass species and drift algae was estimated in 1 m2 quadrats along fixed "
        "transects (SEACAR program description); quadrats are identified by their distance mark along "
        "the transect. SEACAR reports numeric percent cover per species and for total seagrass "
        "(ParameterID 24) and a presence/absence value derived from it (ParameterID 69). Percent cover "
        "is published as reported (percentCover); presence/absence sets occurrenceStatus; total seagrass "
        "is an event-level percentCover. Drift algae, DO, pH and salinity (YSI 600 QS or Hydrolab Quanta, "
        "Florida Lakewatch protocols) are not part of this export."
    ),
    "habitat": sav.HABITAT,
    "keywords": ["seagrass", "submerged aquatic vegetation", "percent cover", "St. Andrew Bay",
                 "West Bay", "St. Andrews Aquatic Preserve", "Florida", "SEACAR", "Darwin Core"],
    "license": (
        "Neither the State of Florida nor the Florida Department of Environmental Protection makes any "
        "warranty, expressed or implied, and assumes no legal liability for the accuracy, completeness, "
        "or usefulness of this data."
    ),
    "geographic_description": "St. Andrew Bay (behind Shell Island) and West Bay, Bay County, northwest Florida, USA",
    "managed_areas": ["St. Andrews AP"],
}

PARAMETERS = [sav.PERCENT_COVER_PARAMETER, sav.PRESENCE_ABSENCE_PARAMETER]


def fill_locality(rows):
    """Blank ManagedAreaName -> SEACAR's buffered managed area, else West Bay
    for the WB stations (the program description names West Bay)."""
    rows = rows.copy()
    blank = rows["ManagedAreaName"] == ""
    rows.loc[blank, "ManagedAreaName"] = rows.loc[blank, "ManagedAreaName_Buff"]
    west_bay = (rows["ManagedAreaName"] == "") & rows["ProgramLocationID"].str.startswith("WB")
    rows.loc[west_bay, "ManagedAreaName"] = WEST_BAY
    return rows


def main(argv=None) -> int:
    args = sav.parse_args(argv)
    source = sav.load(args.input_dir)
    rows = fill_locality(sav.prepare(source, sample_columns=["QuadIdentifier"]))
    events = sav.events(rows, sampling_protocol=SAMPLING_PROTOCOL)
    occurrences = sav.occurrences(rows, source)
    emof = sav.measurements(rows, {sav.PARAM_PERCENT_COVER: partial(sav.percent_cover, method=PC_METHOD)})
    sav.write(args.output_dir, source, rows, events, occurrences, emof, DATASET, PARAMETERS)
    return 0


if __name__ == "__main__":
    sys.exit(main())
