"""DarwinCore_quickCheck reproduced on archive tables (offline: WoRMS skipped)."""
from seacar_seagrass_to_dwc import quickcheck, report_qc
from tests.test_qc import _tables


def _by_id(result):
    return {r["id"]: r for r in result["results"]}


def test_clean_archive_matches_web_messages():
    result = quickcheck.run(_tables(), lookups=False)
    rows = _by_id(result)
    assert [r["check"] for r in result["results"]][:5] == [
        "Required columns", "Duplicate eventIDs", "Required occur columns",
        "Duplicate occurrenceIDs", "Required emof columns"]
    assert rows["event_required"]["messages"] == ["✅ Passed required columns!"]
    assert rows["latitude"]["messages"] == ["✅ Passed `decimalLatitude` bounds!"]
    assert rows["depth"]["status"] == "warn"  # no minimum/maximumDepthInMeters
    assert rows["scientific_names"]["status"] == "skip"
    assert rows["merge"]["status"] == "pass"
    frames = {f["name"]: f for f in result["dataframes"]}
    assert set(frames) == {"Event", "Occurrence", "EMOF"}
    assert frames["Event"]["rows"] == 2
    columns = {r["column"]: r for r in frames["Event"]["describe"]}
    assert columns["eventID"]["numeric"] is None
    lat = columns["decimalLatitude"]["numeric"]
    assert set(lat) == {"min", "5%", "25%", "50%", "75%", "95%", "max"}
    assert lat["min"] <= lat["50%"] <= lat["max"]


def test_failures_and_blank_cells():
    tables = _tables()
    tables["event"].loc[1, "eventID"] = tables["event"].loc[0, "eventID"]
    tables["event"].loc[0, "decimalLatitude"] = "95"
    tables["occurrence"] = tables["occurrence"].drop(columns="basisOfRecord")
    rows = _by_id(quickcheck.run(tables, lookups=False))
    assert rows["event_dupes"]["status"] == "fail"
    assert rows["latitude"]["messages"][0].startswith("❌ Invalid `decimalLatitude`")
    assert "basisOfRecord" in rows["occurrence_required"]["messages"][0]
    tables["emof"].loc[0, "measurementRemarks"] = ""
    message = quickcheck.null_values(quickcheck._as_uploaded(tables["emof"]))
    assert message == "⚠️  Columns ['measurementRemarks'] have missing values."


def test_depth_consistency():
    import pandas as pd
    frame = pd.DataFrame({"minimumDepthInMeters": ["1", "5", "x"],
                          "maximumDepthInMeters": ["2", "3", "4"]})
    message = quickcheck.depth_consistency(frame)
    assert "rows [1]" in message and "Non-numeric values in minimumDepthInMeters" in message


def test_scientific_names_by_name(monkeypatch):
    replies = {
        "Halodule wrightii": [{"scientificname": "Halodule wrightii", "status": "accepted",
                               "valid_name": "Halodule wrightii", "url": "u1"}],
        "Penicillus": [{"scientificname": "Penicillus", "status": "unaccepted",
                        "valid_name": "Verpa", "url": "u2"}, {"status": "accepted"}],
        "Hydrilla verticillata": None,
    }
    monkeypatch.setattr(quickcheck.qc, "_get_json", lambda url, timeout=30: next(
        v for k, v in replies.items() if k.replace(" ", "%20") in url))
    import pandas as pd
    frame = pd.DataFrame({"scientificName": list(replies)})
    cache = {}
    messages = quickcheck.scientific_names(frame, cache, lookups=True)
    assert any("more than 1 match for name='Penicillus'" in m for m in messages)
    assert "⚠️  response.status_code=204 for name='Hydrilla verticillata'." in messages
    assert len(messages) == 2 and cache["worms_names"]["Halodule wrightii"]["status_code"] == 200


def test_report_renders_like_web():
    result = quickcheck.run(_tables(), lookups=False)
    html = report_qc.quickcheck_results(result)
    assert "<th>Result</th>" in html and "Duplicate eventIDs" in html
    summary = report_qc.dataframes_summary(result)
    assert "Summary of Loaded DataFrames" in summary and "Rows: 2 | Columns:" in summary
    assert "<th>95%</th>" in summary and "<th>max</th>" in summary
    assert report_qc.quickcheck_matrix({"570": {"quickcheck": result}}).count("qc-badge") == len(
        result["results"])
