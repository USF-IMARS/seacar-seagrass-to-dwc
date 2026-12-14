"""Contract checks: column requirements, key uniqueness, referential integrity."""
from pathlib import Path

import pandas as pd
import pytest

from seacar_seagrass_to_dwc import contract


def _event_frame(n=2, lat="27.5", lon="-82.5", date="2021-03-15"):
    return pd.DataFrame([
        {
            "eventID": f"urn:seacar:event:570:MP05:{date}:Q{i}",
            "eventDate": date, "year": "2021", "month": "3",
            "samplingProtocol": "quadrat", "sampleSizeValue": "1", "sampleSizeUnit": "square metres",
            "habitat": "Submerged Aquatic Vegetation", "decimalLatitude": lat, "decimalLongitude": lon,
            "geodeticDatum": "WGS84", "countryCode": "US", "stateProvince": "Florida",
            "locality": "Charlotte Harbor", "verbatimDepth": "2", "eventRemarks": "station MP05",
        }
        for i in range(n)
    ], columns=contract.EVENT_COLUMNS)


def _occurrence_frame(event_ids):
    rows = []
    for i, eid in enumerate(event_ids):
        rows.append({
            "occurrenceID": f"{eid}:2795", "eventID": eid, "basisOfRecord": "HumanObservation",
            "occurrenceStatus": "present", "scientificName": "Halodule wrightii",
            "scientificNameID": "urn:lsid:marinespecies.org:taxname:208925", "taxonRank": "species",
            "kingdom": "Plantae", "phylum": "Tracheophyta", "class": "Liliopsida",
            "order": "Alismatales", "family": "Cymodoceaceae", "genus": "Halodule",
            "vernacularName": "", "taxonID": "", "occurrenceRemarks": "",
        })
    return pd.DataFrame(rows, columns=contract.OCCURRENCE_COLUMNS)


def _emof_frame(event_ids, occurrence_ids=(), include_occurrence=False):
    rows = []
    for eid in event_ids:
        row = {
            "measurementID": f"{eid}:S2795:P21", "eventID": eid,
            "occurrenceID": f"{eid}:2795" if include_occurrence else "",
            "measurementType": "percentCover", "measurementValue": "15",
            "measurementUnit": "percent", "measurementMethod": "Braun-Blanquet cover-abundance scale",
            "measurementRemarks": "raw class 2",
        }
        rows.append(row)
    return pd.DataFrame(rows, columns=contract.EMOF_COLUMNS)


def test_validate_tables_clean():
    event = _event_frame()
    occurrence = _occurrence_frame(list(event["eventID"]))
    emof = _emof_frame(list(event["eventID"]), include_occurrence=True)
    errors, warnings = contract.validate_tables(event, occurrence, emof)
    assert errors == []
    assert warnings == []


def test_validate_tables_duplicate_and_orphan():
    event = _event_frame()
    occurrence = _occurrence_frame(list(event["eventID"]))
    emof = _emof_frame(["urn:seacar:event:999:XX:2021-01-01:Q1"])  # orphan eventID
    emof = pd.concat([emof, emof], ignore_index=True)  # duplicate measurementID
    errors, warnings = contract.validate_tables(event, occurrence, emof)
    assert any("duplicate" in e and "measurementID" in e for e in errors)
    assert any("not in event.csv" in e for e in errors)


def test_validate_tables_blank_keys():
    event = _event_frame()
    event.loc[0, "eventID"] = ""
    occurrence = _occurrence_frame(list(event["eventID"]))
    emof = _emof_frame(list(event["eventID"]))
    errors, _ = contract.validate_tables(event, occurrence, emof)
    assert any("blank eventID" in e for e in errors)


def test_validate_tables_empty_occurrence_warns():
    event = _event_frame()
    occurrence = pd.DataFrame(columns=contract.OCCURRENCE_COLUMNS)
    emof = _emof_frame(list(event["eventID"]))
    errors, warnings = contract.validate_tables(event, occurrence, emof)
    assert errors == []
    assert any("occurrence.csv has no data rows" in w for w in warnings)


def test_read_table_requires_contract_columns(tmp_path: Path):
    path = tmp_path / "event.csv"
    _event_frame().to_csv(path, index=False)
    df = contract.read_table(path, contract.EVENT_COLUMNS)
    assert list(df.columns) == contract.EVENT_COLUMNS
    assert len(df) == 2


def test_read_table_missing_columns_raise(tmp_path: Path):
    path = tmp_path / "event.csv"
    _event_frame().drop(columns=["verbatimDepth"]).to_csv(path, index=False)
    with pytest.raises(ValueError, match="verbatimDepth"):
        contract.read_table(path, contract.EVENT_COLUMNS)


def test_event_coverage():
    event = _event_frame(lat="26.4", lon="-82.2", date="2010-02-01")
    event.loc[1, ["decimalLatitude", "decimalLongitude", "eventDate"]] = ["26.7", "-81.8", "2025-09-01"]
    bbox, date_range = contract.event_coverage(event)
    assert bbox == {"south": 26.4, "north": 26.7, "west": -82.2, "east": -81.8}
    assert date_range == {"start": "2010-02-01", "end": "2025-09-01"}


def test_archive_emof_gets_nerc_ids():
    emof = _emof_frame(["e1"], include_occurrence=False)
    emof["measurementType"] = "macroalgaeCover"
    emof["measurementUnit"] = "Percent"
    out = contract.add_vocabulary_ids(emof)
    assert list(out.columns) == contract.ARCHIVE_EMOF_COLUMNS
    assert out["measurementTypeID"].iloc[0].endswith("/P01/current/PCOV7736/")
    assert out["measurementUnitID"].iloc[0].endswith("/P06/current/UPCT/")

    emof["measurementType"], emof["measurementUnit"] = "dissolvedOxygen", "milligram per litre"
    out = contract.add_vocabulary_ids(emof)
    assert out["measurementTypeID"].iloc[0] == out["measurementUnitID"].iloc[0] == ""


def test_archive_id_terms_are_obis_terms():
    terms = dict(contract.ARCHIVE_EMOF_FIELDS)
    assert terms["measurementTypeID"] == "http://rs.iobis.org/obis/terms/measurementTypeID"


def test_archive_occurrence_splits_identification_qualifier():
    occurrence = _occurrence_frame(["e1", "e2"])
    occurrence["scientificName"] = ["Caulerpa spp.", "Halodule wrightii"]
    out = contract.split_qualifiers(occurrence)
    assert list(out.columns) == contract.ARCHIVE_OCCURRENCE_COLUMNS
    assert list(out["scientificName"]) == ["Caulerpa", "Halodule wrightii"]
    assert list(out["identificationQualifier"]) == ["spp.", ""]


def test_fill_defaults_and_optional_columns(tmp_path):
    tables = {"event": _event_frame(n=2)}
    tables["occurrence"] = _occurrence_frame(list(tables["event"]["eventID"]))
    emof = _emof_frame(list(tables["event"]["eventID"]), include_occurrence=True)
    path = tmp_path / "emof.csv"
    emof.to_csv(path, index=False)
    emof = contract.read_table(path, contract.EMOF_COLUMNS, optional=contract.EMOF_OPTIONAL_COLUMNS)
    assert emof["measurementAccuracy"].eq("").all()
    tables["occurrence"] = tables["occurrence"].assign(recordedBy=["Jane Doe", ""], identifiedBy="")
    tables["emof"] = emof.assign(measurementDeterminedBy=["Jane Doe"] + [""] * (len(emof) - 1))
    out = contract.fill_defaults(tables)
    assert list(out["occurrence"]["recordedBy"]) == ["Jane Doe", ""]
    assert out["occurrence"]["identifiedBy"].eq("").all()
    assert list(out["emof"]["measurementDeterminedBy"]) == ["Jane Doe"] + [""] * (len(emof) - 1)
    dates = dict(zip(tables["event"]["eventID"], tables["event"]["eventDate"]))
    assert list(out["emof"]["measurementDeterminedDate"]) == list(out["emof"]["eventID"].map(dates))


def test_water_clarity_type_id_only_for_secchi_metres():
    frame = pd.DataFrame({c: ["", ""] for c in contract.EMOF_COLUMNS})
    frame["measurementType"] = "waterClarity"
    frame["measurementUnit"] = ["m", "per metre"]
    out = contract.add_vocabulary_ids(frame)
    assert out["measurementTypeID"].iloc[0].endswith("/SECCSDNX/")
    assert out["measurementTypeID"].iloc[1] == ""
    assert out["measurementUnitID"].iloc[1].endswith("/UPRM/")
