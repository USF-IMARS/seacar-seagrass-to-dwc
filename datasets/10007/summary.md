---
program_id: "10007"
habitat: "Submerged Aquatic Vegetation"
description: "Florida Keys Aquatic Preserves Seagrass Monitoring"
instructions: |-
  Drafted by the AI transform stage from data/profile/<program_id>/raw_data_profile.json;
  edit freely, then flip reviewed to true (with reviewed_by/reviewed_at) once you've
  checked it against what you know about the field program.

  What the body should cover, briefly:
  - what this dataset is and its rough size/shape
  - the sampling date range and number of stations
  - anything about the species/parameter mix worth flagging
  - data-quality oddities in the profile (unresolved SpeciesIDs, non-taxon codes,
    unusual QAQC flag rates, duplicates)
generated_by: "AI transform stage, 2026-12-02"
reviewed: false
reviewed_by: null
reviewed_at: null
---

# Florida Keys Aquatic Preserves Seagrass Monitoring (SEACAR 10007)

**What this dataset is.** Florida DEP Office of Resilience and Coastal
Protection, **Florida Keys Aquatic Preserves** seagrass monitoring program
(SEACAR `program_id` `10007`, habitat `Submerged Aquatic Vegetation`,
managed areas `15 - Florida Keys National Marine Sanctuary` / `26 -
Lignumvitae Key Aquatic Preserve`; profile names `Florida Keys NMS`,
`Lignumvitae Key AP`; program narrative: 14 sites in Lignumvitae Key AP + 4
in Coupon Bight AP). Semiannual fixed-transect **Braun-Blanquet** quadrat
sampling: **10 fixed 0.5 m × 0.5 m quadrats (0.25 m²) along a fixed 50 m
transect** per station; per-taxon **numeric percent cover** (ParameterID
`24`), **Braun-Blanquet score** (`21`), **Presence/Absence** (`69`); shoot
counts in protocol but not in this export. Benthic fauna codes (sponge,
cnidarian) recorded alongside seagrass/macroalgae.

**Rough size/shape (grounded in `data/profile/10007/raw_data_profile.json`,
verified on raw).** **10,745** pipe-delimited rows; **16** stations
(`ProgramLocationID` `LK0101`…`LK0802`, paired site `01`/`02`, constant per
station); **39 SpeciesIDs**; **3 parameters** (21=3,592; 24=4,841;
69=2,312); `ReportingLevel=Quadrat`, `SurveyMethod=Fixed`,
`HabitatClassification=Natural`, `QuadSize_m2=0.25`, `Include=1`, single
`ExportVersion`. Per event there are many per-quadrat rows per
species/parameter; **`QuadIdentifier` is NULL on all rows** (see data-quality
notes).

**Sampling date range & stations.** **2024-03-16 → 2025-08-27**; **60
sampling events** (16 stations; ~4 semiannual visits each; `LK06xx` only 2
visits each). WGS84 lat **24.881467…24.918924**, lon
**−80.692742…−80.652732**; all rows have coordinates; `Depth_M` NULL;
`EstuarineMarine=1`. Semiannual spring/summer.

**Species/parameter mix worth flagging.** **25 real taxa** + **14 non-taxon
placeholder codes**. Seagrass: *Halodule wrightii*, *Halophila
engelmannii*, *Syringodium filiforme*, *Thalassia testudinum*, *Ruppia
maritima*. Macroalgae (genus/species, drift/attached not split in export):
*Acanthophora sp.*, *Acetabularia spp.*, *Batophora spp.*, *Caulerpa
spp.*, *Chondria spp.*, *Dictyota spp.*, *Halimeda spp.*, *Jania spp.*,
*Laurencia spp.*, *Penicillus spp.*, *Rhipocephalus spp.*, *Sargassum
spp.*, *Udotea spp.*. Incidental fauna kept as recorded: *Porites
divaricata*, *Porites furcata*, *Porites porites*, *Siderastrea radians*,
*Siderastrea siderea*, *Oceanapia peltata*, *Hexacorallia*. **All 25 taxa
WoRMS-resolved** (`worms_lsids.json`; `unresolved_species=[]`,
`taxa.unresolved` empty; genus-rank matches on genus; `Vallisneria
americana` `null` in cache but not in dataset). **Absences kept** (P69=0
plus zero-cover P24/P21); occurrences 339 present / 1,161 absent. **Both**
Braun-Blanquet (`21`) **and** numeric percent cover (`24`) recorded;
Presence/Absence (`69`) never measurement. Non-taxon codes not taxa.

**Data-quality oddities in the profile.**

- **Non-taxon codes (14; `non_taxon_species`; no `ScientificName` in
  `Ref_Species`; never Occurrences; routed to event-level facts/remarks):**
  `15472 Total seagrass` (aggregate; P24 per-quadrat multi-row), `15413
  Drift red algae`, `15420 Other green algae`, `15454 Other red algae`,
  `15396 Brown algae`, `15644 Total calcareous green algae`, `15052
  Avrainvillea` (genus-level info but `ScientificName` NULL; no cache LSID;
  non-taxon per repo rule), `5437 Porifera`, `5451 Octocorallia`, `6033
  Ascidiacea`, `14689 Unknown barrel sponge`, `14692 Unknown
  finger/branching sponge`, `15623 Unknown encrusting sponge`, `15652
  Unknown tube sponge`. (Contract examples `No grass in quadrat`/`Drift
  algae` not SpeciesIDs here.)
- **Unresolved SpeciesIDs:** none (`unresolved_species=[]`, all 39 in
  `Ref_Species`, all 25 taxa WoRMS-resolved). But see `Avrainvillea` and
  `Hexacorallia` notes; `Drift_Attached` NULL.
- **QAQC (`qaqc_flag_counts`; `Ref_QAQCFlag`; nothing excluded,
  `Include=1`):** `6Q` **4,841** (within threshold tolerance; P24), `7Q`
  **3,591** (no defined thresholds; P21), `1Q/7Q` **2,312** (1Q calculated
  by SEACAR + 7Q; P69), `7Q/15Q` **1** (+15Q unexpected value; `Include=1`).
  **Single anomaly:** one param-21 **raw `9`** (`RowID 15118946`;
  `LK0502` `2025-03-14` site `02`; **Ascidiacea**; `7Q/15Q`; `Include=1`) —
  not a documented Braun-Blanquet class; retained; no percentCover invented;
  SEACAR flags it. No exclusion-grade flags; no `Include=0`.
- **Duplicates:** **no exact duplicate rows**; `RowID` unique; **no
  unmapped parameters**; no missing dates; no missing coordinates; no
  summary rows; `n_species_ids=39`; nothing silently dropped. **However,
  per-quadrat structure + no quadrat key:** many event+species+parameter
  groups have **>1 source row** (P24 685, P21 677 keys; 1,362 total) with
  **differing values** (separate 0.25 m² quadrats; `ReportingLevel=Quadrat`)
  but **`QuadIdentifier` NULL on every row**; cannot key/reconstruct
  individual quadrats; not duplicates; retained. Event grain in the DwC
  transform is station-visit, not per-quadrat (see
  `transformations/10007/transformation.md`).
- **`Depth_M`/`PlotSize_m2`/`Grid_n` NULL**; `Drift_Attached` NULL;
  `verbatimDepth` blank; `QuadSize_m2=0.25`; `AreaID=AreaID_Buff=15/26`;
  `ManagedAreaName=ManagedAreaName_Buff`; `CoralRegion` partial; `SampleDate`
  always midnight EST~UTC-5; `ExportVersion 2026-09-03 13:17:52.330`.
- **`ReportingLevel=Quadrat`** (no site-aggregated rows); no `No grass in
  quadrat` code; no shoot-count (52) parameter; no `program_files/`.

Grounded in `data/profile/10007/raw_data_profile.json` (+ `report_meta.json`,
`worms_lsids.json`, raw `SEACAR_Metadata.xlsx` `Col_SAV`/`Ref_Species`/
`Ref_Parameters`/`Ref_QAQCFlag`/`Ref_Include`/`Ref_MethodMetadata`,
`SAV - 10007.txt`). **Not human-reviewed.**
