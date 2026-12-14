#!/usr/bin/env python3
"""SEACAR dataset 570 (Charlotte Harbor Seagrass Monitoring) -> Darwin Core.

Braun-Blanquet quadrats: one event per quadrat (QuadIdentifier) at a station
on a date; parameter 21 (Braun-Blanquet) becomes percent cover, parameter 69
(Presence/Absence) sets occurrenceStatus. The shared SAV steps are in
seacar_seagrass_to_dwc.sav; the choices and their evidence are in
transformation.md.

    python transform.py --input-dir data/raw/570 --output-dir transformations/570/output
"""
from __future__ import annotations

import sys

from seacar_seagrass_to_dwc import sav

SAMPLING_PROTOCOL = (
    "Braun-Blanquet percent-cover quadrat; fixed 1 m x 1 m quadrat; "
    "regularly-spaced quadrats along shore-to-deep-edge transects; "
    "percent cover by species plus total seagrass"
)

DATASET = {
    "title": "Charlotte Harbor Seagrass Monitoring",
    "institution": "Florida Department of Environmental Protection (DEP), Office of Resilience and Coastal Protection (RCP), Charlotte Harbor Aquatic Preserves",
    "citation": "Florida Department of Environmental Protection (DEP), Office of Resilience and Coastal Protection (RCP), Charlotte Harbor Aquatic Preserves. (2025). Charlotte Harbor Seagrass Monitoring. Updated 03/23/2026. Distributed by: SEACAR Data Discovery Interface, Office of Resilience and Coastal Protection, Florida Department of Environmental Protection. https://data.florida-seacar.org/programs/details/570",
    "abstract": "Seagrass ecology, water quality, water clarity. Charlotte Harbor Seagrass Monitoring (SEACAR program 570): fixed-transect 1 m x 1 m quadrat Braun-Blanquet percent-cover sampling of submerged aquatic vegetation (per-species and total seagrass) with drift-algae notation across Charlotte Harbor Aquatic Preserves (Cape Haze, Gasparilla Sound-Charlotte Harbor, Lemon Bay, Matlacha Pass, Pine Island Sound), Florida.",
    "source_url": "https://data.florida-seacar.org/programs/details/570",
    "contacts": [
        {"name": "Melynda Brown", "role": "Southwest Florida Aquatic Preserves Manager", "email": "Melynda.A.Brown@FloridaDEP.gov"},
        {"name": "Arielle Taylor-Manges", "role": "Environmental Specialist III", "email": "Arielle.TaylorManges@FloridaDEP.gov"},
    ],
    "methods": "SAV evaluated for total cover using the Braun-Blanquet method (0.1: solitary, 0.5: few, 1: < 5%, 2: 5-25%, 3: 26-50%, 4: 51-75%, 5: 76-100%) and by species with regularly-spaced 1 m x 1 m quadrats along transects from shore to deep edge of the SAV. Fixed transects with repeat sampling stations; beginning and end of bed vary each year. Presence/Absence recorded per species per quadrat; drift algae and total seagrass recorded as non-taxon codes.",
    "habitat": sav.HABITAT,
    "keywords": ["seagrass", "submerged aquatic vegetation", "Braun-Blanquet", "percent cover", "Charlotte Harbor", "Florida", "SEACAR", "Darwin Core"],
    "license": "Neither the State of Florida nor the Florida Department of Environmental Protection makes any warranty, expressed or implied, and assumes no legal liability for the accuracy, completeness, or usefulness of this data.",
    "geographic_description": "Charlotte Harbor Aquatic Preserves, southwest Florida, USA (Cape Haze, Gasparilla Sound-Charlotte Harbor, Lemon Bay, Matlacha Pass, Pine Island Sound)",
    "managed_areas": ["Cape Haze AP", "Gasparilla Sound-Charlotte Harbor AP", "Lemon Bay AP", "Matlacha Pass AP", "Pine Island Sound AP"],
}


def main(argv=None) -> int:
    args = sav.parse_args(argv)
    source = sav.load(args.input_dir)
    rows = sav.prepare(source, sample_columns=["QuadIdentifier"])
    events = sav.events(rows, sampling_protocol=SAMPLING_PROTOCOL)
    occurrences = sav.occurrences(rows, source)
    emof = sav.measurements(rows, {sav.PARAM_BRAUN_BLANQUET: sav.braun_blanquet})
    sav.write(args.output_dir, source, rows, events, occurrences, emof, DATASET,
              [sav.BRAUN_BLANQUET_PARAMETER, sav.PRESENCE_ABSENCE_PARAMETER])
    return 0


if __name__ == "__main__":
    sys.exit(main())
