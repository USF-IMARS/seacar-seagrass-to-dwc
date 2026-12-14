#!/usr/bin/env python3
"""SEACAR dataset 571 (Estero Bay Seagrass Monitoring) -> Darwin Core.

Braun-Blanquet quadrats: one event per quadrat (QuadIdentifier) at a station
on a date; parameter 21 (Braun-Blanquet) becomes percent cover, parameter 69
(Presence/Absence) sets occurrenceStatus. The shared SAV steps are in
seacar_seagrass_to_dwc.sav; the choices and their evidence are in
transformation.md.

    python transform.py --input-dir data/raw/571 --output-dir transformations/571/output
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
    "title": "Estero Bay Seagrass Monitoring",
    "institution": "Florida Department of Environmental Protection (DEP), Office of Resilience and Coastal Protection (RCP), Estero Bay Aquatic Preserve",
    "citation": "Florida Department of Environmental Protection (DEP), Office of Resilience and Coastal Protection (RCP), Estero Bay Aquatic Preserve. (2025). Estero Bay Seagrass Monitoring. Updated 03/23/2026. Distributed by: SEACAR Data Discovery Interface, Office of Resilience and Coastal Protection, Florida Department of Environmental Protection. https://data.florida-seacar.org/programs/details/571",
    "abstract": "Seagrass ecology; bi-annual monitoring in February and August. Estero Bay Seagrass Monitoring (SEACAR program 571): fixed-transect regularly-spaced 1 m x 1 m quadrat Braun-Blanquet percent-cover sampling of submerged aquatic vegetation (per-species and total seagrass) with drift-algae notation from shore to deep edge of the SAV bed at 5 fixed stations in Estero Bay Aquatic Preserve, Florida. Presence/Absence is recorded per species per quadrat.",
    "source_url": "https://data.florida-seacar.org/programs/details/571",
    "contacts": [
        {"name": "Stephanie Erickson", "role": "", "email": "Stephanie.Erickson@dep.state.fl.us"},
        {"name": "Melynda Brown", "role": "Southwest Florida Aquatic Preserves Manager", "email": "Melynda.A.Brown@FloridaDEP.gov"},
        {"name": "Rebecca Cray", "role": "", "email": "Rebecca.Cray@floridadep.gov"},
    ],
    "methods": "SAV evaluated for total cover using the Braun-Blanquet method (0.1: solitary, 0.5: few, 1: < 5%, 2: 5\u201325%, 3: 26\u201350%, 4: 51\u201375%, 5: 76\u2013100%) and by species with regularly-spaced 1 m \u00d7 1 m quadrats along transects (n=5) from shore to deep edge of the SAV. Blade lengths (cm), shoot counts, epiphyte cover category, sediment type and water depth (cm) are also recorded for each quadrat. Salinity, temperature, dissolved oxygen, secchi depth and PAR also measured at the mid- and deepest end points along each transect. ""Fixed transects with repeat sampling stations; beginning and end of bed vary each year; bi-annual sampling in February and August. Presence/Absence recorded per species per quadrat; drift algae and total seagrass recorded as non-taxon codes; no-grass-in-quadrat events flagged. ""NOTE: in this standardized SEACAR export only ParameterID 21 (Braun Blanquet Score) and ParameterID 69 (Presence/Absence) are present; blade lengths, shoot counts, epiphyte cover, sediment type, water depth, and water-quality measures in the narrative are not included in this dataset.",
    "habitat": sav.HABITAT,
    "keywords": ["seagrass", "submerged aquatic vegetation", "Braun-Blanquet", "percent cover", "Estero Bay", "Estero Bay Aquatic Preserve", "Florida", "SEACAR", "Darwin Core"],
    "license": "Neither the State of Florida nor the Florida Department of Environmental Protection makes any warranty, expressed or implied, and assumes no legal liability for the accuracy, completeness, or usefulness of this data.",
    "managed_areas": ["Estero Bay AP"],
    "geographic_description": "Estero Bay Aquatic Preserve, southwest Florida, USA; managed area 14 - Estero Bay Aquatic Preserve; stations EB01-EB05",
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
