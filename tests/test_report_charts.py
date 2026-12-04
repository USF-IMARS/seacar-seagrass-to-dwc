"""Taxonomic / measurement charts: escaped, legend only when needed, table views."""
import html
import json
import re

import pandas as pd

from seacar_seagrass_to_dwc import archive_details, report_charts


def _taxon(name, present, absent=0, lsid="urn:lsid:x"):
    return {"scientificName": name, "scientificNameID": lsid, "taxonRank": "species",
            "kingdom": "Plantae", "occurrences": present + absent, "present": present,
            "absent": absent, "events_present": present}


def _tips(markup: str) -> list[dict]:
    return [json.loads(html.unescape(t)) for t in re.findall(r'data-tip="([^"]*)"', markup)]


def test_taxa_chart_single_series_has_no_legend():
    markup = report_charts.taxa_chart([_taxon("Halodule wrightii", 10), _taxon("Ruppia", 5, lsid="")])
    assert "sc-legend" not in markup  # no absences: one series, the title names it
    assert "⚠ no LSID" in markup
    assert "--f:1.0000" in markup and "--f:0.5000" in markup  # bars scale to the largest
    assert [t["title"] for t in _tips(markup)] == ["Halodule wrightii", "Ruppia"]
    assert "Table view" in markup


def test_taxa_chart_present_absent_legend_and_escaping():
    markup = report_charts.taxa_chart([_taxon("<script>x</script>", 3, absent=7)])
    assert "<script>x" not in markup
    assert "&lt;script&gt;" in markup
    assert 'class="sc-legend"' in markup
    rows = _tips(markup)[0]["rows"]
    assert rows[0][:2] == ["3", "present"] and rows[1][:2] == ["7", "absent"]


def test_taxa_chart_caps_bars_but_tables_every_taxon():
    taxa = [_taxon(f"Taxon {i}", 100 - i) for i in range(40)]
    markup = report_charts.taxa_chart(taxa)
    assert len(_tips(markup)) == report_charts.MAX_TAXA
    assert markup.count("<tr>") == 1 + 40  # header + every taxon


def test_value_histogram_modes():
    coded = archive_details._value_histogram(pd.Series([0, 0.5, 0.5, 88.0, None]))
    assert coded == {"mode": "distinct", "bins": [
        {"value": 0.0, "rows": 1}, {"value": 0.5, "rows": 2}, {"value": 88.0, "rows": 1}]}

    continuous = archive_details._value_histogram(pd.Series(range(100)), bins=10)
    assert continuous["mode"] == "bins"
    assert len(continuous["bins"]) == 10
    assert sum(b["rows"] for b in continuous["bins"]) == 100


def test_measurement_type_chart():
    row = {"measurementType": "percentCover", "measurementUnit": "percent", "rows": 4,
           "occurrence_level": 3, "event_level": 1, "blank_values": 1,
           "min": 0.0, "max": 88.0, "mean": 29.5,
           "histogram": {"mode": "distinct", "bins": [{"value": 0.0, "rows": 1}, {"value": 88.0, "rows": 2}]}}
    markup = report_charts.measurement_type_chart(row)
    assert "percentCover (percent)" in markup
    assert "⚠ 1 blank or non-numeric value(s)" in markup
    assert "occurrence-level 3" in markup and "event-level 1" in markup
    assert sum("rows" in [r[1] for r in t["rows"]] for t in _tips(markup)) == 2  # one tip per column


def test_methods_chart_empty_is_blank():
    assert report_charts.methods_chart([]) == ""
    assert "Braun" in report_charts.methods_chart([{"measurementMethod": "Braun-Blanquet", "rows": 5}])


def test_taxa_ranked_by_presence_when_absences_recorded():
    taxa = [_taxon("Alpha", 1, absent=9), _taxon("Beta", 8, absent=2)]
    markup = report_charts.taxa_chart(taxa)
    assert [t["title"] for t in _tips(markup)] == ["Beta", "Alpha"]
    assert "8 of 10" in markup


def test_shared_bins_keep_coded_values_and_rebin_mixed():
    coded = {"a": {"mode": "distinct", "bins": [{"value": 0.5, "rows": 2}, {"value": 88.0, "rows": 1}]},
             "b": {"mode": "distinct", "bins": [{"value": 0.5, "rows": 4}]}}
    labels, ranges, counts = report_charts._shared_bins(coded)
    assert labels == ranges == ["0.5", "88"]
    assert counts == {"a": [2, 1], "b": [4, 0]}

    mixed = dict(coded, c={"mode": "bins", "bins": [{"from": 0.0, "to": 5.0, "rows": 3},
                                                    {"from": 90.0, "to": 95.0, "rows": 1}]})
    labels, ranges, counts = report_charts._shared_bins(mixed)
    assert ranges[0] == "0–5" and labels[0] == "0"
    assert counts["a"][0] == 2
    assert counts["a"][ranges.index("85–90")] == 1  # coded 88 lands in its 5-wide bin
    assert sum(counts["c"]) == 4


def test_distribution_rows_marks_missing_datasets():
    markup = report_charts.distribution_rows(
        {"570": {"mode": "distinct", "bins": [{"value": 1.0, "rows": 3}]}, "571": {}},
        "Sample size", unit="square metre", empty_note="not measured")
    assert "not measured" in markup
    assert _tips(markup)[0]["rows"][0][:2] == ["100.0%", "of the dataset's values"]
    nothing = report_charts.distribution_rows({"570": {}}, "Depth", empty_note="no depth")
    assert "no depth in any archive" in nothing


def test_years_heatmap_fills_gaps_and_scales():
    markup = report_charts.years_heatmap({"570": {"2000": 500, "2003": 1}, "10007": {"2003": 60}})
    tips = [t["title"] for t in _tips(markup)]
    assert tips[:4] == ["570 · 2000", "570 · 2001", "570 · 2002", "570 · 2003"]  # empty years kept
    assert report_charts.EMPTY in markup
    assert report_charts._ramp_color(500, 500) == report_charts.RAMP[-1]
    assert report_charts._ramp_color(0, 500) == report_charts.EMPTY
