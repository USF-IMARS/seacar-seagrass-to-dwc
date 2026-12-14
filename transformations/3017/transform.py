#!/usr/bin/env python3
"""SEACAR dataset 3017 (Loxahatchee River District Bi-Monthly Seagrass Monitoring) -> Darwin Core.

Haphazardly placed 1 m x 1 m gridded quadrats (25 grid cells 2007-2020, 100
grid cells 2021-present) at six stations in the Loxahatchee River estuary and
the southern Indian River Lagoon. One event per quadrat (QuadIdentifier) at a
station on a date.

- Parameter 70 Percent Occurrence (%): share of the quadrat's grid cells in
  which a taxon occurs, passed through as ``percentOccurrence`` (Percent), not
  converted to percentCover (same choice as dataset 3015). Occurrence-level for
  the six seagrass taxa; event-level for "Total seagrass", "Total macroalgae"
  and "Bare substrate".
- Parameter 69 Presence/Absence: sets occurrenceStatus; never an eMoF row.

Shared steps are in seacar_seagrass_to_dwc.sav; choices and evidence are in
transformation.md.

    python transform.py --input-dir data/raw/3017 --output-dir transformations/3017/output
"""
from __future__ import annotations

import sys

from seacar_seagrass_to_dwc import sav

PARAM_PERCENT_OCCURRENCE = "70"
MEASUREMENT_TYPE = "percentOccurrence"  # short camelCase; outside the GOOS seagrass EOV list

SAMPLING_PROTOCOL = (
    "haphazardly placed gridded 1 m x 1 m quadrats within pre-selected seagrass beds "
    "(25 grid cells 2007-2020, 100 grid cells 2021-present); per-taxon percent occurrence "
    "(percentage of grid cells occupied) and presence/absence; bi-monthly"
)

DATASET = {
    "title": "Loxahatchee River District Bi-Monthly Seagrass Monitoring",
    "institution": "Loxahatchee River District (LRD), Wildpine Ecological Laboratory",
    "citation": (
        "Loxahatchee River District (LRD), Wildpine Ecological Laboratory. (2025). "
        "Loxahatchee River District Bi-Monthly Seagrass Monitoring. Updated 02/26/2026. "
        "Distributed by: SEACAR Data Discovery Interface, Office of Resilience and Coastal "
        "Protection, Florida Department of Environmental Protection. "
        "https://data.florida-seacar.org/programs/details/3017"
    ),
    "abstract": (
        "Loxahatchee River District's Wildpine Ecological Laboratory staff monitored seagrass "
        "every other month (bi-monthly) at sites within the Loxahatchee River Estuary and at a "
        "reference site in the southern Indian River Lagoon, to characterize spatial and temporal "
        "variation in seagrass percent cover. This SEACAR export (program 3017) holds per-taxon "
        "percent occurrence in gridded 1 m x 1 m quadrats and presence/absence for six seagrass "
        "species, plus total seagrass, total macroalgae and bare substrate, at six stations, "
        "2007-10-22 to 2025-10-24."
    ),
    "source_url": "https://data.florida-seacar.org/programs/details/3017",
    "contacts": [
        {"name": "Jerry Metz", "role": "Loxahatchee River District, Wildpine Laboratory Technician/Researcher",
         "email": "Jerry.Metz@lrecd.org"},
    ],
    "methods": (
        "2007-current: haphazardly placed 1 m x 1 m quadrats within five pre-selected SAV beds "
        "(random survey design). Percent cover is estimated as percent presence/absence using a "
        "25 grid-cell 1 m x 1 m quadrat (2007-2020) or a 100 grid-cell quadrat (2021-present): "
        "percent occurrence (SEACAR ParameterID 70) is the percentage of grid cells in which a "
        "taxon occurs, reported per taxon and for total seagrass, total macroalgae and bare "
        "substrate; presence/absence (ParameterID 69) is reported per taxon. Values are passed "
        "through as reported (measurementType percentOccurrence, unit Percent); presence/absence "
        "sets occurrenceStatus. The source program also measured shoot density, canopy height "
        "and biomass, which are not in this SEACAR export."
    ),
    "habitat": sav.HABITAT,
    "keywords": ["seagrass", "submerged aquatic vegetation", "percent occurrence", "presence/absence",
                 "gridded quadrat", "Loxahatchee River", "Indian River Lagoon", "Florida", "SEACAR",
                 "Darwin Core"],
    "license": (
        "Neither the State of Florida nor the Florida Department of Environmental Protection makes "
        "any warranty, expressed or implied, and assumes no legal liability for the accuracy, "
        "completeness, or usefulness of this data."
    ),
    "managed_areas": ["Jensen Beach to Jupiter Inlet AP", "Loxahatchee River-Lake Worth Creek AP"],
    "geographic_description": (
        "Loxahatchee River estuary and southern Indian River Lagoon near Jupiter Inlet, Palm Beach "
        "and Martin counties, Florida, USA"
    ),
}


def percent_occurrence(row) -> dict:
    """Parameter 70 Percent Occurrence, as reported; the method names the
    quadrat's grid size (Grid_n). Same shape as ``sav.braun_blanquet``."""
    grid = sav.number(row["Grid_n"])
    cells = f"{grid} grid cells" if grid else "grid cells"
    return {"measurementType": MEASUREMENT_TYPE, "measurementUnit": sav.UNIT_PERCENT,
            "measurementValue": sav.number(row["ResultValue"]), "measurementAccuracy": "",
            "measurementMethod": f"percent occurrence: percentage of the {cells} of a 1 m x 1 m "
                                 "quadrat in which the taxon occurs; value as reported",
            "remarks": []}


PARAMETERS = [
    {"parameter_id": PARAM_PERCENT_OCCURRENCE, "measurement_type": MEASUREMENT_TYPE,
     "measurement_unit": sav.UNIT_PERCENT,
     "mapping": "percent of grid cells occupied (25 cells 2007-2020, 100 cells 2021+), as reported; "
                "occurrence-level for taxa, event-level for Total seagrass / Total macroalgae / "
                "Bare substrate"},
    sav.PRESENCE_ABSENCE_PARAMETER,
]


def main(argv=None) -> int:
    args = sav.parse_args(argv)
    source = sav.load(args.input_dir)
    rows = sav.prepare(source, sample_columns=["QuadIdentifier"])
    events = sav.events(rows, sampling_protocol=SAMPLING_PROTOCOL)
    occurrences = sav.occurrences(rows, source)
    emof = sav.measurements(rows, {PARAM_PERCENT_OCCURRENCE: percent_occurrence},
                            repeat_note="repeated reading")
    sav.write(args.output_dir, source, rows, events, occurrences, emof, DATASET, PARAMETERS,
              warnings=["Presence/Absence rows of the non-taxon codes (Total seagrass, Total macroalgae, "
                        "Bare substrate; 37,305 rows) create no occurrence; their percent occurrence "
                        "is kept as event-level eMoF",
                        "quadrat 201204_NB32 (NB, 2012-04-25) holds two readings for three codes "
                        "and two depths; readings are numbered, verbatimDepth is the first depth"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
