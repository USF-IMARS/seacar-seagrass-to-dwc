#!/usr/bin/env python3
"""SEACAR dataset 565 (Tampa Bay Seagrass Monitoring) -> Darwin Core.

Braun-Blanquet quadrats: one event per quadrat (QuadIdentifier, e.g.
``S1T18_550``) at a transect station on a date; parameter 21 (Braun-Blanquet)
becomes percent cover (macroalgaeCover for macroalgae), parameter 69
(Presence/Absence) sets occurrenceStatus. The drift/attached algae codes
(Attached algae, Drift algae, Drift red algae, Other green algae) are non-taxa
and give event-level macroalgaeCover facts; "No grass in quadrat" is an event
remark.

Dataset quirk: ManagedAreaName is NULL for ~47% of rows (transects outside the
aquatic preserve polygons), which would leave ``locality`` blank;
``fill_locality`` falls back to SEACAR's buffered managed area, then to the
SEACAR region name (Tampa Bay / Sarasota Bay).

Shared steps are in seacar_seagrass_to_dwc.sav; choices and evidence are in
transformation.md.

    python transform.py --input-dir data/raw/565 --output-dir transformations/565/output
"""
from __future__ import annotations

import sys

from seacar_seagrass_to_dwc import sav

SAMPLING_PROTOCOL = (
    "Braun-Blanquet percent-cover quadrat; fixed 1 m x 1 m quadrats every 10-25 m along "
    "fixed transects; Braun-Blanquet cover by species plus drift and attached algae; "
    "Presence/Absence recorded per taxon"
)

DATASET = {
    "title": "Tampa Bay Seagrass Monitoring",
    "institution": "Tampa Bay Interagency Seagrass Monitoring Program; Tampa Bay Estuary Program (TBEP)",
    "citation": "Tampa Bay Interagency Seagrass Monitoring Program; Tampa Bay Estuary Program (TBEP). "
                "(2025). Tampa Bay Seagrass Monitoring. Updated 11/19/2026. Distributed by: SEACAR Data "
                "Discovery Interface, Office of Resilience and Coastal Protection, Florida Department of "
                "Environmental Protection. https://data.florida-seacar.org/programs/details/565",
    "abstract": "Seagrass ecology, water quality, water clarity. Tampa Bay Seagrass Monitoring (SEACAR "
                "program 565): annual fixed-transect, 1 m x 1 m quadrat Braun-Blanquet cover sampling of "
                "submerged aquatic vegetation (seagrasses, macroalgae, cyanobacteria, drift and attached "
                "algae) and per-taxon presence/absence by the Tampa Bay Interagency Seagrass Monitoring "
                "Program, Tampa Bay and Sarasota Bay, Florida, 1997-2025.",
    "source_url": "https://data.florida-seacar.org/programs/details/565",
    "contacts": [
        {"name": "Ed Sherwood", "role": "Point of contact", "email": "esherwood@tbep.org"},
        {"name": "Sheila Scolaro", "role": "Community Programs Scientist", "email": "sscolaro@tbep.org"},
    ],
    "methods": "1,550 quadrats located every 10-25 m on approximately 62 transects, at 21 fixed locations. "
               "Each 1 m x 1 m quadrat is scored with the Braun-Blanquet cover-abundance scale (0.1 solitary; "
               "0.5 few, cover small; 1 <5%; 2 5-25%; 3 26-50%; 4 51-75%; 5 76-100%) per seagrass and algal "
               "taxon, with drift and attached algae scored as groups; zero cover is reported. SEACAR "
               "standardized export: parameters Braun Blanquet Score (21) and Presence/Absence (69).",
    "habitat": sav.HABITAT,
    "keywords": ["seagrass", "submerged aquatic vegetation", "Braun-Blanquet", "percent cover", "Tampa Bay",
                 "Sarasota Bay", "Florida", "SEACAR", "Darwin Core"],
    "license": "Neither the State of Florida nor the Florida Department of Environmental Protection makes any "
               "warranty, expressed or implied, and assumes no legal liability for the accuracy, completeness, "
               "or usefulness of this data.",
    "geographic_description": "Tampa Bay and southern Sarasota Bay, west-central Florida, USA (incl. Boca Ciega "
                              "Bay, Cockroach Bay, Pinellas County and Terra Ceia Aquatic Preserves)",
    "managed_areas": ["Boca Ciega Bay AP", "Cockroach Bay AP", "Pinellas County AP", "Terra Ceia AP"],
}

PARAMETERS = [sav.BRAUN_BLANQUET_PARAMETER, sav.PRESENCE_ABSENCE_PARAMETER]


def fill_locality(rows):
    """Blank ManagedAreaName -> SEACAR's buffered managed area, else the SEACAR
    region (CHIMMP: Tampa Bay / Sarasota Bay)."""
    rows = rows.copy()
    blank = rows["ManagedAreaName"] == ""
    rows.loc[blank, "ManagedAreaName"] = rows.loc[blank, "ManagedAreaName_Buff"]
    blank = rows["ManagedAreaName"] == ""
    rows.loc[blank, "ManagedAreaName"] = rows.loc[blank, "CHIMMP"]
    return rows


def main(argv=None) -> int:
    args = sav.parse_args(argv)
    source = sav.load(args.input_dir)
    rows = fill_locality(sav.prepare(source, sample_columns=["QuadIdentifier"]))
    events = sav.events(rows, sampling_protocol=SAMPLING_PROTOCOL)
    occurrences = sav.occurrences(rows, source)
    emof = sav.measurements(rows, {sav.PARAM_BRAUN_BLANQUET: sav.braun_blanquet})
    sav.write(args.output_dir, source, rows, events, occurrences, emof, DATASET, PARAMETERS)
    return 0


if __name__ == "__main__":
    sys.exit(main())
