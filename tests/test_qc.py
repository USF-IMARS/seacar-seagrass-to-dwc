"""OBIS data-quality checks (obistools equivalents) on archive tables."""
from datetime import date

import pandas as pd

from seacar_seagrass_to_dwc import qc, report_qc
from tests.test_contract import _emof_frame, _event_frame, _occurrence_frame


def _tables(**event_kwargs):
    event = _event_frame(**event_kwargs)
    occurrence = _occurrence_frame(list(event["eventID"]))
    emof = _emof_frame(list(event["eventID"]), include_occurrence=True)
    return {"event": event, "occurrence": occurrence, "emof": emof}


def _by_id(result):
    return {c["id"]: c for c in result["checks"]}


def _online(monkeypatch, xy, aphia):
    """Fake OBIS xylookup / WoRMS responses."""
    monkeypatch.setattr(qc, "_post_json", lambda url, payload, timeout=60: [
        xy for _ in payload["points"]
    ])
    monkeypatch.setattr(qc, "_get_json", lambda url, timeout=30: aphia)


def test_clean_archive_offline():
    result = qc.run(_tables(), lookups=False)
    checks = _by_id(result)
    assert checks["dates"]["status"] == "pass"
    assert checks["identifiers"]["status"] == "pass"
    assert checks["extension_eventids"]["status"] == "pass"
    assert checks["coordinates"]["status"] == "pass"
    assert checks["onland"]["status"] == "skip"
    # depth is recorded but bathymetry could not be looked up
    assert checks["depth"]["status"] == "skip"
    # contract lacks minimum/maximumDepthInMeters and the eMoF *ID terms
    assert checks["required_fields"]["status"] == "warn"
    assert result["status"] == "warn"


def test_required_field_blank_and_vocabulary():
    tables = _tables()
    tables["occurrence"].loc[0, "scientificNameID"] = ""
    tables["occurrence"].loc[1, "occurrenceStatus"] = "Present"
    check = qc.check_required_fields(tables)
    rows = {(r["table"], r["field"]): r for r in check["rows"]}
    assert check["status"] == "fail"
    assert rows[("occurrence", "scientificNameID")]["blank"] == 1
    assert rows[("occurrence", "occurrenceStatus")]["invalid_examples"] == ["Present"]
    assert rows[("event", "minimumDepthInMeters")]["in_archive"] is False


def test_coordinates_out_of_area_and_zero():
    tables = _tables()
    tables["event"].loc[0, ["decimalLatitude", "decimalLongitude"]] = ["0", "0"]
    tables["event"].loc[1, ["decimalLatitude", "decimalLongitude"]] = ["40.7", "-74.0"]
    check, stations = qc.check_coordinates(tables["event"])
    assert check["status"] == "fail"
    assert check["zero"] == 1
    assert check["stations_outside"] == 2  # 0,0 and New York are both outside Florida
    assert len(stations) == 2


def test_dates_iso8601():
    event = _event_frame(n=6)
    event["eventDate"] = ["2021-03-15", "2021-03", "2021-03-15T10:00Z",
                          "2021-03-01/2021-03-05", "03/15/2021", "2021-02-30"]
    event["year"], event["month"] = "2021", "3"
    check = qc.check_dates(event, today=date(2026, 1, 1))
    assert check["status"] == "fail"
    assert check["shapes"]["invalid"] == 2
    assert check["invalid_examples"] == ["03/15/2021", "2021-02-30"]
    assert check["year_month_mismatch"] == 0


def test_dates_future_and_mismatch_warn():
    event = _event_frame(n=2, date="2030-01-02")
    check = qc.check_dates(event, today=date(2026, 1, 1))
    assert check["status"] == "warn"
    assert check["future"] == 2
    assert check["year_month_mismatch"] == 2  # year 2021, month 3 in the fixture


def test_identifiers_and_extensions():
    tables = _tables()
    tables["event"]["parentEventID"] = ["", "urn:missing"]
    tables["emof"].loc[0, "eventID"] = "urn:orphan"
    ids = qc.check_identifiers(tables)
    assert ids["status"] == "fail"
    assert ids["parent"] == {"present": True, "with_parent": 1, "orphans": 1,
                             "examples": ["urn:missing"]}
    ext = qc.check_extension_eventids(tables)
    assert ext["status"] == "fail"
    assert ext["links"][1]["examples"] == ["urn:orphan"]


def test_onland_depth_and_taxa_with_lookups(monkeypatch, tmp_path):
    # station 300 m inland, bathymetry 1 m: a 2 m depth exceeds it with no margin
    _online(monkeypatch, {"shoredistance": -300, "grids": {"bathymetry": 1}},
            {"scientificname": "Halodule wrightii", "status": "accepted",
             "isMarine": 1, "isBrackish": 0})
    cache = tmp_path / "cache.json"
    result = qc.run(_tables(), cache_path=cache)
    checks = _by_id(result)
    assert checks["taxa"]["status"] == "pass"
    assert checks["onland"]["status"] == "warn"
    assert [b["stations"] for b in checks["onland"]["buffers"]] == [1, 1, 1, 0, 0]
    margins = {m["margin_m"]: m["events_flagged"] for m in checks["depth"]["margins"]}
    assert margins[0] == 2 and margins[qc.DEPTH_MARGIN_M] == 0
    assert checks["depth"]["status"] == "pass"
    assert cache.is_file()

    # a second run is served from the cache
    monkeypatch.setattr(qc, "_post_json", lambda *a, **k: (_ for _ in ()).throw(OSError()))
    monkeypatch.setattr(qc, "_get_json", lambda *a, **k: (_ for _ in ()).throw(OSError()))
    assert _by_id(qc.run(_tables(), cache_path=cache))["onland"]["status"] == "warn"


def test_taxa_qualifier_and_non_marine(monkeypatch):
    occurrence = _occurrence_frame(["e1", "e2"])
    occurrence.loc[0, "scientificName"] = "Halodule spp."
    _online(monkeypatch, {}, {"scientificname": "Halodule", "status": "accepted",
                              "isMarine": 1, "isBrackish": 0})
    check = qc.check_taxa(occurrence, {"xy": {}, "aphia": {}}, lookups=True)
    issues = {r["scientificName"]: r for r in check["rows"]}
    assert issues["Halodule spp."]["status"] == "warn"
    assert "identificationQualifier" in issues["Halodule spp."]["issue"]

    _online(monkeypatch, {}, {"scientificname": "Halodule wrightii", "status": "accepted",
                              "isMarine": 0, "isBrackish": 0})
    check = qc.check_taxa(occurrence.iloc[[1]], {"xy": {}, "aphia": {}}, lookups=True)
    assert check["status"] == "fail"


def test_describe_numeric_and_text():
    frame = pd.DataFrame({"n": ["1", "2", "3", ""], "t": ["a", "a", "b", "c"]})
    rows = {r["field"]: r for r in qc.describe(frame)}
    assert rows["n"]["type"] == "numeric" and rows["n"]["missing"] == 1
    assert rows["n"]["lowest"] == [1.0, 2.0, 3.0]
    assert rows["t"]["top"][0] == {"value": "a", "rows": 2}


def test_report_renders_every_check(monkeypatch):
    _online(monkeypatch, {"shoredistance": -300, "grids": {"bathymetry": 1}},
            {"scientificname": "Halodule wrightii", "status": "accepted",
             "isMarine": 1, "isBrackish": 0})
    result = qc.run(_tables())
    assert "obistools::check_onland" in report_qc.checklist(result)
    assert "Flagged" in report_qc.station_qc_map(result)
    assert "1 warn" not in report_qc.counts_line(result)  # labels are words, not codes
    assert "review" in report_qc.counts_line(result)
    html = report_qc.depth_charts(report_qc.check(result, "depth"))
    assert "Events whose depth exceeds bathymetry" in html
    assert report_qc.matrix({"570": {"qc": result}}).count("qc-badge") == len(result["checks"])


def test_flatten_one_row_per_measurement():
    tables = _tables()
    check = qc.check_flatten(tables)
    assert check["status"] == "pass"
    assert check["flattened_rows"] == check["emof_rows"] == 2

    # an occurrence-level measurement pointing at the other event
    tables["emof"].loc[0, "eventID"] = tables["event"].loc[1, "eventID"]
    check = qc.check_flatten(tables)
    assert check["status"] == "fail"
    assert check["eventid_mismatch"] == 1


def test_flatten_duplicate_occurrence_breaks_one_to_many():
    tables = _tables()
    tables["occurrence"] = pd.concat([tables["occurrence"]] * 2, ignore_index=True)
    check = qc.check_flatten(tables)
    assert check["status"] == "fail"
    assert any(step["error"] for step in check["steps"])


def test_terms_against_tdwg_list(monkeypatch, tmp_path):
    meta = tmp_path / "meta.xml"
    meta.write_text(
        '<archive xmlns="http://rs.tdwg.org/dwc/text/">'
        '<core rowType="http://rs.tdwg.org/dwc/terms/Event"><files><location>event.txt</location>'
        '</files><field index="0" term="http://rs.tdwg.org/dwc/terms/eventID"/>'
        '<field index="1" term="http://rs.tdwg.org/dwc/terms/depth"/>'
        '<field index="2" term="http://rs.tdwg.org/dwc/terms/notATerm"/>'
        '<field index="3" term="http://purl.org/dc/terms/modified"/></core></archive>'
    )
    monkeypatch.setattr(qc, "_get_text", lambda url, timeout=30: (
        "term_localName,term_isDefinedBy,term_deprecated\n"
        "eventID,http://rs.tdwg.org/dwc/terms/,\n"
        "depth,http://rs.tdwg.org/dwc/terms/,true\n"
    ))
    check = qc.check_terms(meta, {"xy": {}, "aphia": {}, "dwc_terms": {}}, lookups=True)
    status = {r["name"]: r["status"] for r in check["rows"]}
    assert status == {"eventID": "pass", "depth": "warn", "notATerm": "fail", "modified": "skip"}
    assert check["status"] == "fail"

    offline = qc.check_terms(meta, {"xy": {}, "aphia": {}, "dwc_terms": {}}, lookups=False)
    assert offline["status"] == "skip"


def test_sample_records_every_column_expandable():
    rows = [{"eventID": "e1", "locality": "", "depth": "1"},
            {"eventID": "e2", "locality": "Bay <A>", "depth": "2"}]
    html = report_qc.sample_records("Event", rows, 13601)
    assert html.startswith('<details class="sample-records">')
    assert "first 2 of 13,601 records, 3 columns" in html
    assert html.count('<th scope="row">') == 3
    assert "Bay &lt;A&gt;" in html and 'class="blank"' in html
    assert report_qc.sample_records("Event", []) == ""
