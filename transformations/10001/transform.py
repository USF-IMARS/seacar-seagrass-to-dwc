#!/usr/bin/env python3
"""SEACAR dataset 10001 (Loxahatchee River District Landscape-Scale Seagrass Mapping Area) -> Darwin Core.

Randomly located sampling points in the Loxahatchee River estuary, 2007
survey. At each point a 9 m2 collapsible quadrat (3 x 3 grid of 1 m2 cells)
was read for seagrass presence/absence per cell. One event per sampling point
(ProgramLocationID) on a date; the export has no QuadIdentifier/SiteIdentifier.

- Parameter 70 Percent Occurrence (%): share of the 9 grid cells in which a
  taxon occurs, passed through as ``percentOccurrence`` (Percent), as for the
  sister LRD dataset 3017. Occurrence-level for the five seagrasses,
  event-level for "Total seagrass".
- Parameter 69 Presence/Absence: sets occurrenceStatus; never an eMoF row.
- Quirk: 559 points carry a 2018/2022 station label (e.g. CB2018-0266) but
  repeat, value for value, the 2007 point at the same coordinates and date.
  They are dropped as relabelled copies (``drop_relabelled_copies``).

Shared steps are in seacar_seagrass_to_dwc.sav; choices and evidence are in
transformation.md.

    python transform.py --input-dir data/raw/10001 --output-dir transformations/10001/output
"""
from __future__ import annotations

import sys

from seacar_seagrass_to_dwc import sav

PARAM_PERCENT_OCCURRENCE = "70"
MEASUREMENT_TYPE = "percentOccurrence"  # short camelCase; outside the GOOS seagrass EOV list

SAMPLING_PROTOCOL = (
    "landscape-scale random point survey (snorkel); 9 m2 collapsible quadrat gridded into "
    "nine 1 m2 cells; per-taxon presence/absence in each cell, reported as percent occurrence "
    "(percentage of the 9 cells occupied) and presence/absence per quadrat"
)

DATASET = {
    "title": "Loxahatchee River District Landscape-Scale Seagrass Mapping Area",
    "institution": "Loxahatchee River District (LRD), Wildpine Ecological Laboratory",
    "citation": (
        "Loxahatchee River District (LRD), Wildpine Ecological Laboratory. (2022). "
        "Loxahatchee River District Landscape-Scale Seagrass Mapping Area. Updated 02/14/2024. "
        "Distributed by: SEACAR Data Discovery Interface, Office of Resilience and Coastal "
        "Protection, Florida Department of Environmental Protection. "
        "https://data.florida-seacar.org/programs/details/10001"
    ),
    "abstract": (
        "The project quantified seagrass occurrence and density using in situ observations based "
        "on a random design that locates sampling points throughout the Loxahatchee River estuary. "
        "At each sampling point, a 9 m2 collapsible quadrat was used to collect seagrass "
        "presence/absence within each 1 m2 square of the 9 m2 grid, giving a landscape-scale, "
        "species-specific assessment of seagrasses in the estuary. This SEACAR export (program "
        "10001) holds the 2007 survey: per-taxon percent occurrence (share of the nine cells "
        "occupied) and presence/absence for five seagrass species plus total seagrass at 1,077 "
        "sampling points, 2007-04-10 to 2007-10-08."
    ),
    "source_url": "https://data.florida-seacar.org/programs/details/10001",
    "contacts": [
        {"name": "Jerry Metz", "role": "Loxahatchee River District, Wildpine Laboratory Technician/Researcher",
         "email": "Jerry.Metz@lrecd.org"},
    ],
    "methods": (
        "Landscape-scale mapping performed while snorkeling at randomly located sampling points. "
        "Seagrass presence or absence was quantified by deploying a 9 m2 quadrat (3 x 3 grid of "
        "1 m2 cells) at each point. SEACAR reports, per taxon and for total seagrass, percent "
        "occurrence (ParameterID 70: percentage of the nine cells in which the taxon occurs, "
        "equivalent to the program's 0-9 abundance score) and presence/absence (ParameterID 69). "
        "Values are passed through as reported (measurementType percentOccurrence, unit Percent); "
        "presence/absence sets occurrenceStatus. The program description also mentions 2010, 2018 "
        "and 2022 surveys (density categories, water depth, Modified Braun-Blanquet scores); "
        "those are not in this SEACAR export. Sampling points whose 2018/2022 station label "
        "duplicates a 2007 point (same coordinates, date and values) were removed as copies."
    ),
    "habitat": sav.HABITAT,
    "keywords": ["seagrass", "submerged aquatic vegetation", "percent occurrence", "presence/absence",
                 "gridded quadrat", "landscape-scale survey", "Loxahatchee River", "Florida", "SEACAR",
                 "Darwin Core"],
    "license": (
        "Neither the State of Florida nor the Florida Department of Environmental Protection makes "
        "any warranty, expressed or implied, and assumes no legal liability for the accuracy, "
        "completeness, or usefulness of this data."
    ),
    "managed_areas": ["Jensen Beach to Jupiter Inlet AP", "Loxahatchee River-Lake Worth Creek AP"],
    "geographic_description": "Loxahatchee River estuary near Jupiter Inlet, Palm Beach and Martin counties, Florida, USA",
}


def drop_relabelled_copies(source: dict) -> None:
    """Drop sampling points labelled with a later survey year (``<area>2018-`` /
    ``<area>2022-``) whose readings repeat, value for value, a 2007-labelled
    point at the same coordinates on the same date. Counted in exclusions."""
    df = source["rows"]
    label_year = df["ProgramLocationID"].str.extract(r"^[A-Z]+(\d{4})-", expand=False)
    fingerprint = {
        loc: (g["OriginalLatitude"].iat[0], g["OriginalLongitude"].iat[0], g["_date"].iat[0],
              frozenset(zip(g["SpeciesID"], g["ParameterID"], g["ResultValue"])))
        for loc, g in df.groupby("ProgramLocationID")
    }
    originals = {fp for loc, fp in fingerprint.items() if "2007-" in loc}
    copies = {loc for loc, fp in fingerprint.items() if "2007-" not in loc and fp in originals}
    dropped = df["ProgramLocationID"].isin(copies)
    source["rows"] = df[~dropped].reset_index(drop=True)
    source["exclusions"].append({
        "reason": "relabelled_copy_of_2007_point", "count": int(dropped.sum()),
        "detail": (f"{len(copies)} ProgramLocationIDs labelled 2018/2022 "
                   f"({ {y: int(n) for y, n in label_year[dropped].value_counts().sort_index().items()} }) whose every reading "
                   "equals the 2007-labelled point at the same coordinates and date; 2007 point kept"),
    })


def percent_occurrence(row) -> dict:
    """Parameter 70 Percent Occurrence, as reported (share of the Grid_n = 9
    cells occupied). Same shape as ``sav.braun_blanquet``."""
    grid = sav.number(row["Grid_n"])
    cells = f"{grid} grid cells (1 m2 each)" if grid else "grid cells"
    return {"measurementType": MEASUREMENT_TYPE, "measurementUnit": sav.UNIT_PERCENT,
            "measurementValue": sav.number(row["ResultValue"]), "measurementAccuracy": "",
            "measurementMethod": f"percent occurrence: percentage of the {cells} of a 9 m2 "
                                 "quadrat in which the taxon occurs; value as reported",
            "remarks": []}


PARAMETERS = [
    {"parameter_id": PARAM_PERCENT_OCCURRENCE, "measurement_type": MEASUREMENT_TYPE,
     "measurement_unit": sav.UNIT_PERCENT,
     "mapping": "percent of the 9 grid cells occupied, as reported; occurrence-level for taxa, "
                "event-level for Total seagrass"},
    sav.PRESENCE_ABSENCE_PARAMETER,
]


def main(argv=None) -> int:
    args = sav.parse_args(argv)
    source = sav.load(args.input_dir)
    drop_relabelled_copies(source)
    # No quadrat/site identifier: one event per sampling point and date, so the
    # empty sample part is dropped from the eventID (no trailing ':').
    rows = sav.prepare(source, sample_columns=["QuadIdentifier"])
    rows["_event_id"] = rows["_event_id"].str.rstrip(":")
    events = sav.events(rows, sampling_protocol=SAMPLING_PROTOCOL)
    occurrences = sav.occurrences(rows, source)
    emof = sav.measurements(rows, {PARAM_PERCENT_OCCURRENCE: percent_occurrence})
    sav.write(args.output_dir, source, rows, events, occurrences, emof, DATASET, PARAMETERS,
              warnings=["Presence/Absence rows of the non-taxon code Total seagrass create no occurrence; "
                        "its percent occurrence is kept as event-level eMoF",
                        "sampling point NWF2018-0122 shares coordinates and date with NWF2007-0122 but "
                        "differs for Halodule wrightii and Total seagrass (100 vs 0); both kept as "
                        "separate events"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
