"""HTML for the review site's OBIS data-quality section (see ``qc.py``).

Every check is shown with an icon *and* a word (never color alone), its
obistools equivalent, a one-line result, and the rows behind it. Charts reuse
``report_charts`` (its ``ASSETS`` must be on the page first).
"""
from __future__ import annotations

from .report_charts import BLUE, ORANGE, _bar_row, _e, _histogram, _n, _table, _tip
from .report_plots import station_map

STATUS = {
    "pass": ("✅", "Pass"),
    "warn": ("⚠️", "Review"),
    "fail": ("❌", "Fail"),
    "skip": ("⏭️", "Not run"),
}
MANUAL_URL = "https://manual.obis.org/data_qc.html"

ASSETS = """
<style>
.qc-badge { display: inline-flex; gap: 4px; align-items: center; white-space: nowrap;
  font-size: 12px; font-weight: 600; padding: 1px 8px; border-radius: 999px;
  border: 1px solid #d0d0d0; background: #fafafa; color: #191919; }
.qc-table { font-size: 13px; }
.qc-table td, .qc-table th { vertical-align: top; }
.qc-table code { font-size: 12px; overflow-wrap: anywhere; }
.qc-result { margin: .25rem 0 .75rem; }
.qc-matrix td { text-align: left; }
.quickcheck-results th[scope=row] { font-weight: 600; white-space: nowrap; }
.quickcheck-results td { white-space: pre-wrap; overflow-wrap: anywhere; }
.quickcheck-frames h4 { font-size: 1rem; margin: 1rem 0 .25rem; }
.quickcheck-frames td:first-child code { white-space: nowrap; overflow-wrap: normal; }
details.sample-records { margin: .5rem 0; border: 1px solid #e0e0e0; border-radius: 6px; }
details.sample-records > summary { cursor: pointer; padding: .4rem .75rem; font-weight: 600; }
details.sample-records[open] > summary { border-bottom: 1px solid #e0e0e0; }
.sample-scroll { overflow-x: auto; padding: 0 .5rem; }
.sample-table th[scope=row] { font-weight: 500; white-space: nowrap; color: #444; }
.sample-table td { min-width: 12rem; max-width: 28rem; overflow-wrap: anywhere; }
.sample-table .blank { color: #999; }
.raw-columns td:first-child code { white-space: nowrap; }
.raw-columns td:nth-child(2) { min-width: 12rem; max-width: 18rem; }
.raw-columns td:nth-child(2) code { overflow-wrap: anywhere; }
.raw-columns td:nth-child(3) { min-width: 14rem; }
.raw-columns td:nth-child(4) { min-width: 16rem; color: #555; font-size: 12px; }
</style>
"""


def badge(status: str) -> str:
    icon, label = STATUS.get(status, ("•", status))
    return f'<span class="qc-badge">{icon} {label}</span>'


def _grid(headers: list[str], rows: list[list[str]], cls: str = "") -> str:
    """Bootstrap table; cells are already-escaped HTML."""
    head = "".join(f"<th>{_e(h)}</th>" for h in headers)
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in row) + "</tr>" for row in rows)
    return (f'<table class="table table-sm qc-table {cls}"><thead><tr>{head}</tr></thead>'
            f"<tbody>{body}</tbody></table>")


def check(qc: dict, check_id: str) -> dict:
    return next(c for c in qc["checks"] if c["id"] == check_id)


def counts_line(qc: dict) -> str:
    """'❌ 2 fail · ⚠️ 2 review · ✅ 3 pass' for the page header."""
    order = ["fail", "warn", "pass", "skip"]
    statuses = [c["status"] for c in qc.get("checks", qc.get("results", []))]
    return " · ".join(
        f"{STATUS[s][0]} {statuses.count(s)} {STATUS[s][1].lower()}"
        for s in order if statuses.count(s)
    )


def checklist(qc: dict, link_prefix: str = "") -> str:
    rows = [
        [badge(c["status"]), f'<a href="{link_prefix}#qc-{c["id"]}">{_e(c["title"])}</a>',
         f"<code>{_e(c.get('tool_source', 'obistools'))}::{_e(c['tool'])}</code>",
         _e(c["summary"])]
        for c in qc["checks"]
    ]
    return _grid(["result", "check", "equivalent", "finding"], rows)


def result(c: dict) -> str:
    return f'<p class="qc-result">{badge(c["status"])} {_e(c["summary"])}</p>'


def taxa_table(c: dict) -> str:
    rows = [r for r in c["rows"] if r["status"] != "pass"]
    if not rows:
        return ""
    return _grid(
        ["result", "scientificName", "scientificNameID", "occurrences", "issue"],
        [[badge(r["status"]), f"<em>{_e(r['scientificName'])}</em>",
          f"<code>{_e(r['scientificNameID'] or '(blank)')}</code>",
          _n(r["occurrences"]), _e(r["issue"])] for r in rows],
    )


def fields_table(c: dict) -> str:
    rows = []
    for r in c["rows"]:
        if not r["in_archive"]:
            finding = "not in the archive"
        else:
            parts = []
            if r["blank"]:
                parts.append(f"{_n(r['blank'])} of {_n(r['rows'])} rows blank")
            if r["invalid"]:
                parts.append(f"{_n(r['invalid'])} not in the vocabulary "
                             f"(e.g. {', '.join(r['invalid_examples'])})")
            finding = "; ".join(parts) or f"all {_n(r['rows'])} rows populated"
        rows.append([badge(r["status"]), _e(r["table"]), f"<code>{_e(r['field'])}</code>",
                     _e(r["level"]), _e(finding)])
    return _grid(["result", "table", "term", "OBIS", "finding"], rows)


def coordinates_list(c: dict) -> str:
    area = c["expected_area"]
    items = [
        f"{_n(c['zero'])} of {_n(c['events'])} events at 0, 0 (dropped by OBIS)",
        f"{_n(c['stations_outside'])} of {_n(c['stations'])} stations outside the expected area: "
        f"{_e(area['name'])}, {area['south']}–{area['north']}°N, "
        f"{abs(area['east'])}–{abs(area['west'])}°W",
        f"countryCode: {_e(', '.join(c['country_codes']) or '(blank)')} · "
        f"stateProvince: {_e(', '.join(c['state_provinces']) or '(blank)')}",
    ]
    return "<ul>" + "".join(f"<li>{i}</li>" for i in items) + "</ul>"


def station_qc_map(qc: dict, asset_prefix: str = "..") -> str:
    """Stations colored by whether any coordinate check flags them."""
    buffer = qc["parameters"]["onland_buffer_m"]
    passed, flagged = [], []
    for s in qc["stations"]:
        reasons = []
        if s["outside"]:
            reasons.append("outside the expected area")
        if s["shoredistance"] is not None and s["shoredistance"] < -buffer:
            reasons.append("on land")
        facts = []
        if s["shoredistance"] is not None:
            facts.append(f"shore distance {_n(s['shoredistance'])} m")
        if s["bathymetry"] is not None:
            facts.append(f"bathymetry {_n(s['bathymetry'])} m")
        note = "; ".join(([f"flagged: {', '.join(reasons)}"] if reasons else []) + facts)
        (flagged if reasons else passed).append({**s, "note": note})
    flagged_label, passed_label = "Flagged", "Passed"
    return station_map(
        {flagged_label: flagged, passed_label: passed},
        asset_prefix=asset_prefix,
        height=440,
        colors={flagged_label: ORANGE, passed_label: BLUE},
    )


def _bars(title: str, subtitle: str, rows: list[tuple[str, int]], unit: str,
          headers: list[str]) -> str:
    scale = max((n for _, n in rows), default=0) or 1
    bars = "".join(
        _bar_row(_e(label), [(n, BLUE)], scale, _n(n), _tip(label, [(_n(n), unit, BLUE)]))
        for label, n in rows
    )
    return (
        f'<div class="sc-viz"><div class="sc-title">{_e(title)}</div>'
        f'<div class="sc-sub">{_e(subtitle)}</div>{bars}'
        + _table(headers, [[label, _n(n)] for label, n in rows]) + "</div>"
    )


def onland_chart(c: dict) -> str:
    if not c.get("buffers"):
        return ""
    return _bars(
        "Stations flagged on land, by buffer",
        "check_onland(buffer =): a station is flagged when it lies more than the buffer "
        "inland of the OBIS shoreline. Coarse shorelines often put nearshore seagrass "
        "stations just 'inland'.",
        [(f"{b['buffer_m']} m buffer", b["stations"]) for b in c["buffers"]],
        "stations flagged", ["buffer", "stations flagged"],
    )


def onland_table(c: dict) -> str:
    if not c.get("flagged"):
        return ""
    return _grid(
        ["locality", "latitude", "longitude", "shore distance (m)", "bathymetry (m)"],
        [[_e(s["locality"] or "(blank)"), _n(s["lat"]), _n(s["lon"]),
          _n(s["shoredistance"]), _n(s["bathymetry"])] for s in c["flagged"]],
    )


def depth_charts(c: dict) -> str:
    parts = []
    if c["with_depth"]:
        parts.append(_bars(
            "Events whose depth exceeds bathymetry + margin",
            "check_depth(depthmargin =): a larger margin tolerates the coarse bathymetry grid.",
            [(f"{m['margin_m']} m margin", m["events_flagged"]) for m in c["margins"]],
            "events flagged", ["depth margin", "events flagged"],
        ))
        parts.append('<div class="sc-viz"><div class="sc-title">Recorded depth (verbatimDepth)</div>'
                     + _histogram(c["depth_histogram"], "m") + "</div>")
    if not c.get("lookup_error"):
        parts.append(_bars(
            "Stations where any recorded depth would be flagged, by margin",
            "Stations whose bathymetry + margin is 0 m or less: the grid reports land or "
            "zero depth there, so any depth greater than 0 m would exceed it.",
            [(f"{m['margin_m']} m margin", m["stations_bathymetry_shallower"]) for m in c["margins"]],
            "stations", ["depth margin", "stations"],
        ))
        parts.append(
            '<div class="sc-viz"><div class="sc-title">OBIS bathymetry at each station</div>'
            '<div class="sc-sub">Metres below sea level; negative values are above sea level '
            "on the bathymetry grid.</div>"
            + _histogram(c["bathymetry_histogram"], "m") + "</div>"
        )
    return "".join(parts)


def dates_table(c: dict) -> str:
    labels = {
        "date": "date (YYYY-MM-DD)", "datetime": "date and time", "month": "year-month (YYYY-MM)",
        "year": "year (YYYY)", "interval": "interval (start/end)",
        "blank": "blank", "invalid": "not ISO 8601",
    }
    rows = [[_e(labels.get(shape, shape)), _n(n)] for shape, n in c["shapes"].items()]
    table = _grid(["eventDate form", "events"], rows)
    if c["invalid_examples"]:
        table += "<p>Examples of invalid values: " + ", ".join(
            f"<code>{_e(v)}</code>" for v in c["invalid_examples"]) + "</p>"
    return table


def identifiers_table(c: dict) -> str:
    rows = [
        [_e(r["table"]), f"<code>{_e(r['field'])}</code>", _n(r["rows"]), _n(r["blank"]),
         _n(r["distinct"]), _n(r["duplicated"]),
         ", ".join(f"<code>{_e(v)}</code>" for v in r["examples"])]
        for r in c["rows"]
    ]
    parent = c["parent"]
    note = (
        f"<p><code>parentEventID</code>: {_n(parent['with_parent'])} event(s) have a parent; "
        f"{_n(parent['orphans'])} parent(s) are not an eventID.</p>"
        if parent["present"] else
        "<p>No <code>parentEventID</code> column: every event is a top-level sampling event, "
        "so there is no hierarchy to cross-check.</p>"
    )
    return _grid(["table", "identifier", "rows", "blank", "distinct", "duplicated", "examples"],
                 rows) + note


def extension_table(c: dict) -> str:
    rows = [
        [f"{_e(link['table'])}.<code>{_e(link['field'])}</code>", _e(link["target"]),
         _n(link["rows"]), _n(link["orphans"]),
         ", ".join(f"<code>{_e(v)}</code>" for v in link["examples"])]
        for link in c["links"]
    ]
    return _grid(["extension key", "must match", "rows with a value", "unmatched", "examples"], rows)


def flatten_table(c: dict) -> str:
    rows = [
        [_e(step["step"]), "—" if step["rows"] is None else _n(step["rows"]),
         _e(step["error"]) or "✅ one-to-many"]
        for step in c["steps"]
    ]
    rows.append(["<b>flattened records</b>", f"<b>{_n(c['flattened_rows'])}</b>",
                 f"eMoF has {_n(c['emof_rows'])} rows"
                 + (" ✅" if c["flattened_rows"] == c["emof_rows"] else " ❌")])
    out = _grid(["join", "rows", "result"], rows)
    if c["eventid_mismatch"]:
        out += (f"<p>❌ {_n(c['eventid_mismatch'])} occurrence-level measurement(s) carry a "
                "different eventID than their occurrence, e.g. "
                + ", ".join(f"<code>{_e(v)}</code>" for v in c["eventid_mismatch_examples"])
                + "</p>")
    return out


def terms_table(c: dict) -> str:
    flagged = [r for r in c["rows"] if r["status"] != "pass"]
    if not c["rows"]:
        return ""
    if not flagged:
        files = sorted({r["file"] for r in c["rows"]})
        return (f"<p>All {len(c['rows'])} columns in {', '.join(files)} map to current "
                "Darwin Core terms.</p>")
    return _grid(
        ["result", "file", "term", "issue"],
        [[badge(r["status"]), _e(r["file"]), f"<code>{_e(r['term'])}</code>", _e(r["issue"])]
         for r in flagged],
    )


def matrix(details: dict[str, dict]) -> str:
    """Datasets x checks, for the across-archives page."""
    with_qc = {ds: d["qc"] for ds, d in details.items() if d.get("qc")}
    if not with_qc:
        return ""
    first = next(iter(with_qc.values()))
    headers = ["dataset"] + [c["title"] for c in first["checks"]]
    rows = []
    for ds, qc in with_qc.items():
        cells = [f'<a href="reports/{_e(ds)}.html#obis-quality-checks">{_e(ds)}</a>']
        for c in qc["checks"]:
            cells.append(f'<span title="{_e(c["summary"])}">{badge(c["status"])}</span>')
        rows.append(cells)
    return _grid(headers, rows, cls="qc-matrix")


def sample_records(label: str, rows: list[dict], total: int | None = None) -> str:
    """Expandable table of sample records: one row per column, one column per record."""
    if not rows:
        return ""
    columns = list(rows[0])
    head = '<th scope="col">Column</th>' + "".join(
        f'<th scope="col">Record {i}</th>' for i in range(1, len(rows) + 1))
    body = ""
    for column in columns:
        cells = "".join(
            f"<td>{_e(row.get(column))}</td>" if str(row.get(column) or "").strip()
            else '<td class="blank">—</td>'
            for row in rows)
        body += f'<tr><th scope="row"><code>{_e(column)}</code></th>{cells}</tr>'
    of = f" of {total:,}" if total else ""
    return (f'<details class="sample-records"><summary>{_e(label)}: first {len(rows)}{of} '
            f"records, {len(columns)} columns</summary>"
            f'<div class="sample-scroll"><table class="table table-sm qc-table sample-table">'
            f"<thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div></details>")


# --------------------------------------------------------------------------- DarwinCore_quickCheck

def quickcheck_results(qcq: dict) -> str:
    """The web checker's Results table: check name, then its ✅ / ⚠️ / ❌ message(s)."""
    body = "".join(
        f'<tr id="qc-quick-{_e(r["id"])}"><th scope="row">{_e(r["check"])}</th>'
        f"<td>{'<br>'.join(_e(m) for m in r['messages'])}</td></tr>"
        for r in qcq["results"]
    )
    return ('<table class="table table-sm qc-table quickcheck-results">'
            "<thead><tr><th></th><th>Result</th></tr></thead>"
            f"<tbody>{body}</tbody></table>")


def _plain(value: float) -> str:
    """A statistic without thousands separators (years stay 2024, not 2,024)."""
    return str(int(value)) if float(value).is_integer() else f"{value:.4f}".rstrip("0").rstrip(".")


def dataframes_summary(qcq: dict) -> str:
    """The web checker's 'Summary of Loaded DataFrames': shape and describe(include='all').T."""
    stats = ["min", "5%", "25%", "50%", "75%", "95%", "max"]
    parts = []
    for frame in qcq["dataframes"]:
        rows = []
        for r in frame["describe"]:
            numeric = r.get("numeric") or {}
            rows.append(
                [f"<code>{_e(r['column'])}</code>", _n(r["count"]),
                 "" if r["unique"] is None else _n(r["unique"]),
                 "" if r["top"] is None else _e(r["top"]),
                 "" if r["freq"] is None else _n(r["freq"])]
                + [_plain(numeric[k]) if k in numeric else "" for k in stats]
            )
        parts.append(
            f"<h4>{_e(frame['name'])}</h4><p>Rows: {_n(frame['rows'])} | "
            f"Columns: {_n(frame['columns'])}</p>"
            + _grid(["", "count", "unique", "top", "freq"] + stats, rows)
        )
    return ('<details class="sample-records quickcheck-frames"><summary>Summary of Loaded '
            f'DataFrames</summary><div class="sample-scroll">{"".join(parts)}</div></details>')


def quickcheck_matrix(details: dict[str, dict]) -> str:
    """Datasets x quickCheck checks, for the across-archives page."""
    with_qc = {ds: d["quickcheck"] for ds, d in details.items() if d.get("quickcheck")}
    if not with_qc:
        return ""
    first = next(iter(with_qc.values()))
    headers = ["dataset"] + [r["check"] for r in first["results"]]
    rows = []
    for ds, qcq in with_qc.items():
        cells = [f'<a href="reports/{_e(ds)}.html#darwincore_quickcheck">{_e(ds)}</a>']
        for r in qcq["results"]:
            tip = " ".join(r["messages"])[:300]
            cells.append(f'<span title="{_e(tip)}">{badge(r["status"])}</span>')
        rows.append(cells)
    return f'<div class="sample-scroll">{_grid(headers, rows, cls="qc-matrix")}</div>'



# --------------------------------------------------------------------------- raw dataset

def raw_parameters_table(raw: dict) -> str:
    """Raw ParameterIDs and the measurement each became in the archive."""
    rows = [
        [f"<code>{_e(p['parameter_id'])}</code>", _e(p.get("name") or ""), _e(p.get("units") or ""),
         _n(p["rows"]) if p.get("rows") is not None else "",
         f"<code>{_e(p['measurement_type'])}</code>" + (f" ({_e(p['measurement_unit'])})" if p.get("measurement_unit") else "")
         if p.get("measurement_type") else "<em>no measurement row</em>",
         _e(p.get("mapping") or "")]
        for p in raw.get("parameters") or []
    ]
    return _grid(["ParameterID", "ParameterName", "Units", "Rows", "measurementType (unit)", "How it is mapped"],
                 rows, cls="raw-parameters")


def _raw_column_row(c: dict, total: int) -> list[str]:
    if c["filled"] == 0:
        holds = "<em>empty in this export</em>"
    else:
        share = "every row" if c["filled"] == total else f"{_n(c['filled'])} of {_n(total)} rows"
        examples = ", ".join(f"<code>{_e(v)}</code>" for v in c["examples"])
        holds = (f"{share}; {_n(c['distinct'])} distinct"
                 + (f'<br><span class="examples">e.g. {examples}</span>' if examples else ""))
    use = _e(c["use"])
    if c["filled"] == 0 and not c["use"].startswith("Not used"):
        use = "⚠️ " + use
    return [f"<code>{_e(c['column'])}</code>", holds, use,
            _e(c.get("description") or "")]


def raw_columns_table(raw: dict) -> str:
    """Every export column: what it holds here, how it is used, SEACAR's definition.
    Columns the archive does not use go in a collapsed block below."""
    headers = ["Column", "In this export", "Use in the archive", "SEACAR definition (Col_SAV)"]
    used = [c for c in raw["columns"] if not c["use"].startswith("Not used")]
    unused = [c for c in raw["columns"] if c["use"].startswith("Not used")]
    table = lambda cols: ('<div class="sample-scroll">'
                          + _grid(headers, [_raw_column_row(c, raw["rows"]) for c in cols], cls="raw-columns")
                          + "</div>")
    out = table(used)
    if unused:
        out += (f'<details class="sample-records"><summary>Columns not used in the archive ({len(unused)})'
                f"</summary>{table(unused)}</details>")
    return out
