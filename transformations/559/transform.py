#!/usr/bin/env python3
"""SEACAR dataset 559 (Northern Big Bend Seagrass Monitoring) -> Darwin Core.

FWC/FWRI annual summer survey of fixed stations in the Big Bend Seagrasses
Aquatic Preserve, 2012-2018. At each station ten 0.25 m2 quadrats are scored
with a modified Braun-Blanquet scale; SEACAR reports, per taxon and station,
the *mean* score (ParameterID 22) and presence/absence (ParameterID 69).

- One event per station (ProgramLocationID, which already carries the survey
  year, e.g. MK03-2013) on its date. The export has no QuadIdentifier, so the
  quadrats themselves are not resolvable; the empty sample part is dropped
  from the eventID.
- Parameter 22 Modified Braun Blanquet Score: a mean of ordinal classes, so it
  has no percent-cover midpoint. Passed through as ``braunBlanquetScore``
  (dimensionless, 0-5 scale) rather than converted (``mean_braun_blanquet``).
- Parameter 69 Presence/Absence: sets occurrenceStatus; never an eMoF row.
- "Drift red algae" is a non-taxon macroalgae aggregate: its score is an
  event-level fact, its presence row creates no occurrence.

Shared steps are in seacar_seagrass_to_dwc.sav; choices and evidence are in
transformation.md.

    python transform.py --input-dir data/raw/559 --output-dir transformations/559/output
"""
from __future__ import annotations

import sys

from seacar_seagrass_to_dwc import sav

PARAM_MODIFIED_BB = "22"
MEASUREMENT_TYPE = "braunBlanquetScore"  # short camelCase; outside the GOOS seagrass EOV list
MEASUREMENT_UNIT = "dimensionless"

SAMPLING_PROTOCOL = (
    "modified Braun-Blanquet cover-abundance scoring (0-5) in ten 0.25 m2 quadrats per fixed "
    "station; per-taxon mean score per station reported (sampleSize is one quadrat)"
)

MEAN_BB_METHOD = (
    "mean of modified Braun-Blanquet scores (0 absent, 0.1 solitary shoot, 0.5 few shoots, "
    "1 <5%, 2 5-25%, 3 25-50%, 4 50-75%, 5 75-100% cover) over the station's 0.25 m2 quadrats "
    "(nominally 10); value as reported, not converted to percent cover"
)

DATASET = {
    "title": "Northern Big Bend Seagrass Monitoring",
    "institution": "Florida Fish and Wildlife Conservation Commission (FWC), Fish and Wildlife Research Institute (FWRI)",
    "citation": (
        "Florida Fish and Wildlife Conservation Commission (FWC), Fish and Wildlife Research Institute (FWRI). "
        "(2018). Northern Big Bend Seagrass Monitoring. Updated 02/14/2021. Distributed by: SEACAR Data "
        "Discovery Interface, Office of Resilience and Coastal Protection, Florida Department of "
        "Environmental Protection. https://data.florida-seacar.org/programs/details/559"
    ),
    "abstract": (
        "Seagrass ecology, bay scallops and urchin density, water quality. Northern Big Bend Seagrass "
        "Monitoring (SEACAR program 559): annual summer survey of fixed stations in the Big Bend "
        "Seagrasses Aquatic Preserve, Florida, 2012-2018. At each station ten 0.25 m2 quadrats were "
        "scored with a modified Braun-Blanquet scale; this SEACAR export holds the per-taxon mean "
        "score and presence/absence per station for five seagrasses and twenty macroalgal taxa, "
        "plus drift red algae. Scallop, urchin and water-quality data are not part of this export."
    ),
    "source_url": "https://data.florida-seacar.org/programs/details/559",
    "contacts": [
        {"name": "Laura Yarbro", "role": "Research Staff, FWRI", "email": "laura.yarbro@myfwc.com"},
        {"name": "Paul Carlson Jr.", "role": "Point of contact, FWRI", "email": "paul.carlson@myfwc.com"},
    ],
    "methods": (
        "Fixed stations were visited once a year in summer. At each station ten 0.25 m2 quadrats were "
        "scored per taxon with a modification of the Braun-Blanquet technique (FWRI methods; 0 absent, "
        "0.1 solitary shoot, 0.5 few shoots, 1 <5%, 2 5-25%, 3 25-50%, 4 50-75%, 5 75-100% cover). "
        "SEACAR reports the mean score per taxon and station (ParameterID 22) and presence/absence "
        "(ParameterID 69). The mean score is published as reported (measurementType braunBlanquetScore, "
        "dimensionless): a mean of ordinal classes has no percent-cover midpoint, so it is not converted. "
        "Presence/absence sets occurrenceStatus. Drift red algae is reported as an event-level fact. "
        "Individual quadrats are not identified in the export, so one event is one station-year."
    ),
    "habitat": sav.HABITAT,
    "keywords": ["seagrass", "submerged aquatic vegetation", "macroalgae", "Braun-Blanquet",
                 "presence/absence", "Big Bend", "Florida", "SEACAR", "Darwin Core"],
    "license": (
        "Neither the State of Florida nor the Florida Department of Environmental Protection makes any "
        "warranty, expressed or implied, and assumes no legal liability for the accuracy, completeness, "
        "or usefulness of this data."
    ),
    "managed_areas": ["Big Bend Seagrasses AP"],
    "geographic_description": "Big Bend Seagrasses Aquatic Preserve, northern Gulf coast of Florida, USA",
}


def mean_braun_blanquet(row) -> dict:
    """Parameter 22: mean modified Braun-Blanquet score, as reported. Same
    shape as ``sav.braun_blanquet``; no percent conversion (see module doc)."""
    return {"measurementType": MEASUREMENT_TYPE, "measurementUnit": MEASUREMENT_UNIT,
            "measurementValue": sav.number(row["ResultValue"]), "measurementAccuracy": "",
            "measurementMethod": MEAN_BB_METHOD,
            "remarks": []}


PARAMETERS = [
    {"parameter_id": PARAM_MODIFIED_BB, "measurement_type": MEASUREMENT_TYPE,
     "measurement_unit": MEASUREMENT_UNIT,
     "mapping": "mean modified Braun-Blanquet score per station, as reported (not converted to percent); "
                "occurrence-level for taxa, event-level for Drift red algae"},
    sav.PRESENCE_ABSENCE_PARAMETER,
]


def main(argv=None) -> int:
    args = sav.parse_args(argv)
    source = sav.load(args.input_dir)
    # No quadrat identifier: one event per station (ProgramLocationID) and
    # date, so the empty sample part is dropped from the eventID.
    rows = sav.prepare(source, sample_columns=["QuadIdentifier"])
    rows["_event_id"] = rows["_event_id"].str.rstrip(":")
    events = sav.events(rows, sampling_protocol=SAMPLING_PROTOCOL)
    events["eventRemarks"] = events["eventRemarks"] + "; date nominal (30 June of survey year)"
    occurrences = sav.occurrences(rows, source)
    emof = sav.measurements(rows, {PARAM_MODIFIED_BB: mean_braun_blanquet})
    sav.write(args.output_dir, source, rows, events, occurrences, emof, DATASET, PARAMETERS,
              warnings=["Modified Braun-Blanquet values are station means of an ordinal scale; published as "
                        "braunBlanquetScore, not percentCover",
                        "347 score rows carry SEACAR flag 15Q (outside expected values), incl. one mean of 5.3 "
                        "above the 0-5 scale; kept as reported with the flag in measurementRemarks",
                        "Presence/Absence rows of the non-taxon code Drift red algae create no occurrence",
                        "every SampleDate is 30 June; treated as a nominal survey-year date"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
