#!/usr/bin/env python3
"""SEACAR dataset 10007 (Florida Keys Aquatic Preserves Seagrass Monitoring) -> Darwin Core.

QuadIdentifier is empty in this export, so one event is one station visit at
a site (SiteIdentifier) on a date; the 10 quadrats of a visit share it and
their readings are numbered. Parameter 21 (Braun-Blanquet) and parameter 24
(numeric percent cover) both become percent cover; parameter 69
(Presence/Absence) sets occurrenceStatus. The shared SAV steps are in
seacar_seagrass_to_dwc.sav; the choices and their evidence are in
transformation.md.

    python transform.py --input-dir data/raw/10007 --output-dir transformations/10007/output
"""

from __future__ import annotations

import sys
from functools import partial

from seacar_seagrass_to_dwc import sav

SAMPLING_PROTOCOL = (
    "Braun-Blanquet percent-cover quadrat; 10 fixed 0.5 m x 0.5 m quadrats placed along a "
    "fixed 50 m transect per station; Braun-Blanquet cover-abundance + numeric percent "
    "cover by species plus total seagrass; Presence/Absence recorded per taxon"
)
PC_METHOD = "numeric percent-cover estimate per 0.25 square metre quadrat"

DATASET = {
    "title": "Florida Keys Aquatic Preserves Seagrass Monitoring",
    "institution": "Florida Department of Environmental Protection (DEP), Office of "
    "Resilience and Coastal Protection (RCP), Florida Keys Aquatic "
    "Preserves",
    "citation": "Florida Department of Environmental Protection (DEP), Office of "
    "Resilience and Coastal Protection (RCP), Florida Keys Aquatic Preserves. "
    "(2025). Florida Keys Aquatic Preserves Seagrass Monitoring. Updated "
    "11/24/2025. Distributed by: SEACAR Data Discovery Interface, Office of "
    "Resilience and Coastal Protection, Florida Department of Environmental "
    "Protection. https://data.florida-seacar.org/programs/details/10007",
    "abstract": "Florida Keys Aquatic Preserves Seagrass Monitoring (SEACAR program "
    "10007): semiannual fixed-transect, 0.25 m2 quadrat Braun-Blanquet "
    "percent-cover + numeric percent-cover + Presence/Absence sampling of "
    "submerged aquatic vegetation (seagrass + macroalgae + benthic fauna "
    "codes) across 16 sites in Lignumvitae Key Aquatic Preserve and Coupon "
    "Bight Aquatic Preserve, Florida Keys, Florida. SEACAR standardized "
    "export; parameters Percent Cover (24), Braun Blanquet Score (21), "
    "Presence/Absence (69).",
    "source_url": "https://data.florida-seacar.org/programs/details/10007",
    "contacts": [
        {
            "name": "Nicholas Parr",
            "role": "Environmental Manager",
            "email": "Nicholas.Parr@FloridaDEP.gov",
        },
        {
            "name": "Robin Sarabia",
            "role": "FL Keys Aquatic Preserves Manager/Program Consultant",
            "email": "Robin.Sarabia@FloridaDEP.gov",
        },
    ],
    "methods": "10 0.5 m x 0.5 m quads (0.25 m2 each) are placed along a fixed 50 m "
    "transect and are monitored using Braun-Blanquet methodology (0.1 "
    "solitary/negligible; 0.5 few cover small; 1 <5%; 2 5-25%; 3 26-50%; 4 "
    "51-75%; 5 76-100%); meter marks are randomized per season; numeric "
    "percent cover (ParameterID 24) and Presence/Absence (ParameterID 69) are "
    "also recorded per taxon per quadrat; seagrass shoot counts are taken by "
    "counting every shoot within the quadrat (not present in this export). "
    "Fixed transects; natural habitat; semiannual sampling; 14 sites in "
    "Lignumvitae Key Aquatic Preserve + 4 sites in Coupon Bight Aquatic "
    "Preserve.",
    "habitat": sav.HABITAT,
    "keywords": [
        "seagrass",
        "submerged aquatic vegetation",
        "Braun-Blanquet",
        "percent cover",
        "Florida Keys",
        "Florida Keys Aquatic Preserves",
        "Florida",
        "SEACAR",
        "Darwin Core",
    ],
    "license": "Neither the State of Florida nor the Florida Department of Environmental "
    "Protection makes any warranty, expressed or implied, and assumes no legal "
    "liability for the accuracy, completeness, or usefulness of this data.",
    "managed_areas": ["Florida Keys NMS", "Lignumvitae Key AP"],
    "geographic_description": "Florida Keys Aquatic Preserves, Florida Keys, Florida, USA "
    "(Lignumvitae Key Aquatic Preserve + Coupon Bight Aquatic "
    "Preserve; Florida Keys National Marine Sanctuary)",
}

PARAMETERS = [
    sav.PERCENT_COVER_PARAMETER,
    sav.BRAUN_BLANQUET_PARAMETER,
    sav.PRESENCE_ABSENCE_PARAMETER,
]


def main(argv=None) -> int:
    args = sav.parse_args(argv)
    source = sav.load(args.input_dir)
    rows = sav.prepare(source, sample_columns=["QuadIdentifier", "SiteIdentifier"])
    events = sav.events(rows, sampling_protocol=SAMPLING_PROTOCOL)
    occurrences = sav.occurrences(rows, source)
    emof = sav.measurements(
        rows,
        {
            sav.PARAM_BRAUN_BLANQUET: sav.braun_blanquet,
            sav.PARAM_PERCENT_COVER: partial(sav.percent_cover, method=PC_METHOD),
        },
        repeat_note="quadrat reading",
    )
    sav.write(args.output_dir, source, rows, events, occurrences, emof, DATASET, PARAMETERS)
    return 0


if __name__ == "__main__":
    sys.exit(main())
