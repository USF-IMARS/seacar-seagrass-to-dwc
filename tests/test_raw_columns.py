"""Raw-dataset section: column summary, SEACAR definitions, parameter mapping."""
import json

import pandas as pd

from seacar_seagrass_to_dwc import raw_columns, report_qc


def _write_raw(repo):
    raw = repo / "data" / "raw" / "1"
    raw.mkdir(parents=True)
    (raw / "SAV - 1.txt").write_text(
        "RowID|ParameterID|ResultValue|QuadIdentifier|Year\n1|21|1|NULL|2024\n2|21|2||2024\n3|24|2||2024\n",
        encoding="utf-8")
    sheet = pd.DataFrame([["SAV Export Table Column Definitions", None, None],
                          ["Column Name", "Datatype", "Description"],
                          ["ResultValue", "float", "Program-reported result value"]])
    sheet.to_excel(raw / "SEACAR_Metadata.xlsx", sheet_name="Col_SAV", header=False, index=False)
    prof = repo / "data" / "profile" / "1"
    prof.mkdir(parents=True)
    (prof / "raw_data_profile.json").write_text(json.dumps({"parameters": [
        {"parameter_id": "21", "name": "Braun Blanquet Score", "units": "Score", "rows": 2}]}))
    out = repo / "transformations" / "1" / "output"
    out.mkdir(parents=True)
    (out / "profile.json").write_text(json.dumps({"parameters": {"mapped": [
        {"parameter_id": "21", "measurement_type": "percentCover", "measurement_unit": "Percent",
         "mapping": "midpoint conversion"}]}}))


def test_raw_section(tmp_path):
    _write_raw(tmp_path)
    raw = raw_columns.raw_section("1", tmp_path)
    cols = {c["column"]: c for c in raw["columns"]}
    assert raw["rows"] == 3
    assert cols["ResultValue"]["description"] == "Program-reported result value"
    assert cols["ResultValue"]["examples"][0] == "2" and cols["ResultValue"]["distinct"] == 2
    assert cols["QuadIdentifier"]["filled"] == 0  # NULL and blank are empty
    assert raw["parameters"] == [{"parameter_id": "21", "name": "Braun Blanquet Score", "units": "Score",
                                  "rows": 2, "measurement_type": "percentCover",
                                  "measurement_unit": "Percent", "mapping": "midpoint conversion"}]
    assert (tmp_path / "data" / "profile" / "1" / "raw_columns.json").is_file()

    html = report_qc.raw_columns_table(raw)
    assert "⚠️ Quadrat" in html  # used for eventID but empty here
    assert "Columns not used in the archive (2)" in html  # RowID, Year
    assert "percentCover" in report_qc.raw_parameters_table(raw)


def test_no_raw_export(tmp_path):
    assert raw_columns.raw_section("1", tmp_path) is None
