"""Shared SAV transform steps on a tiny synthetic SEACAR export."""
import json

import pandas as pd
import pytest

from seacar_seagrass_to_dwc import sav
from seacar_seagrass_to_dwc.parse import REQUIRED_COLUMNS

SPECIES = [  # SpeciesID, CommonIdentifier, Group1, ScientificName, GenusName, Phylum, Kingdom
    (1, "Thalassia testudinum", "Seagrass", "Thalassia testudinum", "Thalassia", "Tracheophyta", "Plantae"),
    (2, "Caulerpa", "Macroalgae", "Caulerpa spp.", "Caulerpa", "Chlorophyta", "Plantae"),
    (15472, "Total seagrass", "Seagrass", None, None, None, None),
    (3681, "No grass in quadrat", "Seagrass", None, None, None, None),
]


def _row(row_id, quad, species, param, value, group="Seagrass", **extra):
    common = next(s[1] for s in SPECIES if s[0] == species)
    base = {c: "" for c in REQUIRED_COLUMNS}
    base.update({
        "RowID": str(row_id), "ProgramID": "9", "Habitat": "Submerged Aquatic Vegetation",
        "ParameterID": param, "ResultValue": value, "SampleDate": "2024-05-01 00:00:00.000",
        "Include": "1", "LocationID": "100", "ProgramLocationID": "ST1",
        "OriginalLatitude": "27.50000000", "OriginalLongitude": "-82.25000000",
        "ManagedAreaName": "14 - Estero Bay Aquatic Preserve", "SpeciesID": str(species),
        "CommonIdentifier": common, "QuadSize_m2": "1.0000", "QuadIdentifier": quad,
        "SiteIdentifier": "", "SEACAR_QAQCFlagCode": "7Q",
        "SEACAR_QAQC_Description": "7Q - No defined thresholds for this parameter",
        "SpeciesGroup1": group, "Depth_M": "NULL",
    })
    base.update(extra)
    return base


@pytest.fixture
def raw_dir(tmp_path):
    raw = tmp_path / "data" / "raw" / "9"
    raw.mkdir(parents=True)
    rows = [
        _row(1, "1", 1, "21", "2"),            # Thalassia class 2 -> 15
        _row(2, "1", 1, "69", "1"),            # present
        _row(3, "1", 2, "21", "9", "Macroalgae"),  # off the scale -> blank
        _row(4, "1", 2, "69", "0", "Macroalgae"),  # absent
        _row(5, "1", 15472, "21", "3"),        # event-level total seagrass
        _row(6, "2", 3681, "21", "0"),         # no grass: event remark only
        _row(7, "2", 1, "21", "1"),            # two readings of one taxon -> :1, :2
        _row(8, "2", 1, "21", "0.5"),
        _row(9, "2", 1, "21", "0.5"),          # exact duplicate of row 8 (different RowID) -> dropped
        _row(10, "2", 1, "21", "4", Include="0"),  # excluded by SEACAR
    ]
    pd.DataFrame(rows).to_csv(raw / "SAV - 9.txt", sep="|", index=False)
    ref = pd.DataFrame(SPECIES, columns=["SpeciesID", "CommonIdentifier", "Group1", "ScientificName",
                                         "GenusName", "Phylum", "Kingdom"])
    for column in ["CommonName", "Family", "Order", "Class", "Source"]:
        ref[column] = None
    with pd.ExcelWriter(raw / "SEACAR_Metadata.xlsx") as writer:
        ref.to_excel(writer, sheet_name="Ref_Species", startrow=7, index=False)
    (raw / "worms_lsids.json").write_text(json.dumps({"Thalassia testudinum": "urn:lsid:t", "Caulerpa": None}))
    return raw


def _build(raw_dir):
    source = sav.load(raw_dir)
    rows = sav.prepare(source, sample_columns=["QuadIdentifier"])
    return (source, rows, sav.events(rows, "quadrat"), sav.occurrences(rows, source),
            sav.measurements(rows, {"21": sav.braun_blanquet}))


def test_load_counts_exclusions(raw_dir):
    source = sav.load(raw_dir)
    counts = {e["reason"]: e["count"] for e in source["exclusions"]}
    assert source["source_rows"] == 10 and len(source["rows"]) == 8
    assert counts == {"missing_or_unparseable_date": 0, "exact_duplicate_source_rows": 1, "include_flag_excluded": 1}


def test_events(raw_dir):
    _, _, events, _, _ = _build(raw_dir)
    assert list(events["eventID"]) == ["urn:seacar:event:9:ST1:2024-05-01:1", "urn:seacar:event:9:ST1:2024-05-01:2"]
    first, second = events.iloc[0], events.iloc[1]
    assert (first["decimalLatitude"], first["sampleSizeValue"], first["locality"]) == ("27.5", "1", "Estero Bay Aquatic Preserve")
    assert first["verbatimDepth"] == ""
    assert first["eventRemarks"] == "station=ST1; quadrat=1; QAQC=7Q"
    assert "no grass in quadrat" in second["eventRemarks"]


def test_occurrences(raw_dir):
    _, _, _, occ, _ = _build(raw_dir)
    by_name = occ.set_index(["eventID", "scientificName"])
    e1 = "urn:seacar:event:9:ST1:2024-05-01:1"
    assert by_name.loc[(e1, "Thalassia testudinum"), "occurrenceStatus"] == "present"
    assert by_name.loc[(e1, "Thalassia testudinum"), "scientificNameID"] == "urn:lsid:t"
    assert by_name.loc[(e1, "Caulerpa spp."), "occurrenceStatus"] == "absent"
    assert by_name.loc[(e1, "Caulerpa spp."), "taxonRank"] == "genus"
    # no Presence/Absence row -> unknown
    assert by_name.loc[("urn:seacar:event:9:ST1:2024-05-01:2", "Thalassia testudinum"), "occurrenceStatus"] == ""
    assert "Total seagrass" not in set(occ["scientificName"])


def test_measurements(raw_dir):
    _, _, _, _, emof = _build(raw_dir)
    m = emof.set_index("measurementID")
    e1, e2 = "urn:seacar:event:9:ST1:2024-05-01:1", "urn:seacar:event:9:ST1:2024-05-01:2"
    thalassia = m.loc[f"{e1}:S1:P21"]
    assert (thalassia["measurementValue"], thalassia["measurementAccuracy"]) == ("15", "10")
    assert thalassia["measurementRemarks"] == "Braun-Blanquet class 2; QAQC 7Q - No defined thresholds for this parameter"
    caulerpa = m.loc[f"{e1}:S2:P21"]
    assert (caulerpa["measurementType"], caulerpa["measurementValue"]) == ("macroalgaeCover", "")
    assert "outside the Braun-Blanquet scale" in caulerpa["measurementRemarks"]
    total = m.loc[f"{e1}:S15472:P21"]
    assert total["occurrenceID"] == "" and total["measurementRemarks"].startswith("Total seagrass; ")
    # repeated readings numbered by value; no-grass code has no measurement
    assert [m.loc[f"{e2}:S1:P21:{i}", "measurementValue"] for i in (1, 2)] == ["0.5", "2.5"]
    assert m.loc[f"{e2}:S1:P21:2", "measurementRemarks"].endswith("duplicate source row 2 of 2")
    assert not any(":S3681:" in i for i in emof["measurementID"])
    assert list(emof.columns) == sav.EMOF_COLUMNS


def test_write_and_profile(raw_dir, tmp_path):
    source, rows, events, occ, emof = _build(raw_dir)
    out = tmp_path / "out"
    prof = sav.write(out, source, rows, events, occ, emof, {"title": "T"},
                     [sav.BRAUN_BLANQUET_PARAMETER, sav.PRESENCE_ABSENCE_PARAMETER])
    assert {p.name for p in out.iterdir()} == {"event.csv", "occurrence.csv", "emof.csv", "dataset.json", "profile.json"}
    dataset = json.loads((out / "dataset.json").read_text())
    assert dataset["title"] == "T" and dataset["temporal_coverage"]["start"] == "2024-05-01"
    assert {"record_counts", "exclusions", "warnings"} <= set(prof)
    assert any("Caulerpa spp." in w for w in prof["warnings"])  # no LSID
    assert prof["parameters"]["mapped"][0]["rows"] == 6
