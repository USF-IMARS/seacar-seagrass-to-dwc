"""Inline HTML charts for the Quarto review site's taxonomic and measurement
extent sections.

Each chart is plain HTML/CSS (no plotting library, no CDN) printed from an
``output: asis`` cell, fed from ``report/bundles/<id>/archive_details.json``.
Every mark carries a hover/keyboard tooltip, and every chart is followed by a
collapsed table view, so no value depends on hovering or on color alone.

Colors are the first two slots of the dataviz reference palette (blue, orange),
validated as a pair; orange is under 3:1 on white, so value labels and the
table view are always present.
"""
from __future__ import annotations

import html
import json
import math

from .archive_details import nice_number

BLUE, ORANGE = "#257de0", "#f47230"
# sequential blue (reference palette steps 250/350/450/550/700), validated as an
# ordinal ramp; EMPTY is the neutral "nothing recorded" cell, not a ramp step
RAMP = ["#84b9f3", "#519ced", "#257de0", "#1b64be", "#0e3d7e"]
EMPTY = "#eeeeee"
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
MAX_TAXA = 30

ASSETS = """
<style>
.sc-viz { --ink:#191919; --ink-2:#666666; --grid:#e7e7e7; --base:#c2c2c2;
  font: 14px system-ui, -apple-system, "Segoe UI", sans-serif; color: var(--ink);
  margin: .75rem 0 1.25rem; }
.sc-title { font-weight: 600; margin-bottom: .15rem; }
.sc-sub { color: var(--ink-2); font-size: 12px; margin-bottom: .5rem; }
.sc-legend { display: flex; flex-wrap: wrap; gap: 4px 16px; color: var(--ink-2);
  font-size: 12px; margin-bottom: .5rem; }
.sc-key { display: inline-block; width: 10px; height: 10px; border-radius: 2px;
  margin-right: 6px; vertical-align: -1px; }
.sc-row { display: grid; grid-template-columns: 13rem 1fr; column-gap: 12px;
  align-items: center; padding: 3px 0; border-radius: 4px; cursor: default; }
.sc-row.sc-above { grid-template-columns: 1fr; row-gap: 3px; padding: 5px 0; }
.sc-row:hover, .sc-row:focus-visible { background: #f4f6f9; outline: none; }
.sc-name { font-size: 13px; line-height: 1.25; overflow-wrap: anywhere; }
.sc-name em { font-style: italic; }
.sc-flag { color: #b54708; font-size: 11px; margin-left: 4px; white-space: nowrap; }
.sc-track { display: flex; align-items: center; gap: 8px; min-width: 0; }
.sc-bar { display: flex; gap: 2px; height: 16px; flex: 0 0 auto;
  width: calc((100% - 4.5rem) * var(--f)); min-width: 2px; }
.sc-seg { height: 100%; }
.sc-bar .sc-seg:last-child { border-radius: 0 4px 4px 0; }
.sc-val { font-size: 12px; color: var(--ink-2); white-space: nowrap;
  font-variant-numeric: tabular-nums; }
.sc-split { display: flex; gap: 2px; height: 8px; margin: .25rem 0 .35rem; }
.sc-split .sc-seg:first-child { border-radius: 4px 0 0 4px; }
.sc-split .sc-seg:last-child { border-radius: 0 4px 4px 0; }
.sc-split .sc-seg:only-child { border-radius: 4px; }
.sc-hist { display: grid; grid-template-columns: 3rem 1fr; column-gap: 6px; margin-top: .5rem; }
.sc-yaxis { position: relative; height: 170px; }
.sc-yaxis span { position: absolute; right: 0; transform: translateY(50%); font-size: 11px;
  color: var(--ink-2); font-variant-numeric: tabular-nums; }
.sc-plot { position: relative; height: 170px; border-bottom: 1px solid var(--base); }
.sc-grid { position: absolute; left: 0; right: 0; border-top: 1px solid var(--grid); }
.sc-cols, .sc-xlabels { display: flex; gap: 2px; height: 100%; position: relative; }
.sc-colwrap { flex: 1 1 0; display: flex; align-items: flex-end; justify-content: center;
  height: 100%; min-width: 0; }
.sc-colwrap:hover .sc-col, .sc-colwrap:focus-visible .sc-col { filter: brightness(1.15); }
.sc-colwrap:focus-visible { outline: none; background: #f4f6f9; }
.sc-col { width: min(24px, 100%); border-radius: 4px 4px 0 0; background: var(--c); }
.sc-xlabels { height: auto; grid-column: 2; }
.sc-xlabels span { flex: 1 1 0; text-align: center; font-size: 11px; color: var(--ink-2);
  padding-top: 3px; min-width: 0; white-space: nowrap; font-variant-numeric: tabular-nums; }
.sc-xtitle { grid-column: 2; text-align: center; font-size: 12px; color: var(--ink-2); }
.sc-heat { display: grid; column-gap: 2px; row-gap: 2px; align-items: center; }
.sc-heat .sc-rowlabel { font-size: 12px; padding-right: 8px; white-space: nowrap; }
.sc-heat .sc-cell { height: 18px; border-radius: 2px; }
.sc-heat .sc-cell:hover, .sc-heat .sc-cell:focus-visible { outline: 2px solid #191919; outline-offset: -1px; }
.sc-heat .sc-collabel { font-size: 11px; color: var(--ink-2); text-align: center; white-space: nowrap;
  overflow: visible; font-variant-numeric: tabular-nums; }
.sc-multi { display: grid; grid-template-columns: 9rem 1fr; column-gap: 8px; row-gap: 14px; }
.sc-multi .sc-rowlabel { font-size: 12px; align-self: end; line-height: 1.2; }
.sc-multi .sc-rowlabel small { color: var(--ink-2); display: block; }
.sc-mini { height: 54px; display: flex; gap: 2px; align-items: flex-end;
  border-bottom: 1px solid var(--base); }
.sc-mini .sc-colwrap { height: 100%; }
.sc-mini-empty { font-size: 12px; color: var(--ink-2); align-self: center; }
.sc-table { margin-top: .5rem; font-size: 13px; }
.sc-table summary { color: var(--ink-2); cursor: pointer; font-size: 12px; }
.sc-table table { margin-top: .4rem; }
.sc-tip { position: fixed; z-index: 2000; pointer-events: none; background: #fff;
  border: 1px solid rgba(11,11,11,.10); border-radius: 6px; padding: 6px 9px;
  box-shadow: 0 2px 10px rgba(0,0,0,.14); font: 12px system-ui, -apple-system, sans-serif;
  color: #191919; max-width: 22rem; display: none; }
.sc-tip .sc-tip-title { color: #666666; margin-bottom: 3px; }
.sc-tip .sc-tip-row { display: flex; align-items: center; gap: 6px; }
.sc-tip .sc-tip-row b { font-variant-numeric: tabular-nums; }
.sc-tip .sc-line { width: 12px; height: 2px; flex: 0 0 auto; }
</style>
<script>
(function () {
  if (window.__seacarTips) { return; }
  window.__seacarTips = true;
  var tip = null;
  function show(el, x, y) {
    var data = JSON.parse(el.getAttribute('data-tip'));
    if (!tip) { tip = document.createElement('div'); tip.className = 'sc-tip'; document.body.appendChild(tip); }
    tip.replaceChildren();
    var title = document.createElement('div');
    title.className = 'sc-tip-title'; title.textContent = data.title; tip.appendChild(title);
    data.rows.forEach(function (r) {
      var row = document.createElement('div'); row.className = 'sc-tip-row';
      if (r[2]) { var k = document.createElement('span'); k.className = 'sc-line'; k.style.background = r[2]; row.appendChild(k); }
      var v = document.createElement('b'); v.textContent = r[0]; row.appendChild(v);
      var l = document.createElement('span'); l.textContent = r[1]; row.appendChild(l);
      tip.appendChild(row);
    });
    tip.style.display = 'block';
    var w = tip.offsetWidth, h = tip.offsetHeight;
    var left = Math.min(x + 14, window.innerWidth - w - 8);
    var top = y + 14 + h > window.innerHeight ? y - h - 10 : y + 14;
    tip.style.left = Math.max(8, left) + 'px'; tip.style.top = Math.max(8, top) + 'px';
  }
  function hide() { if (tip) { tip.style.display = 'none'; } }
  document.addEventListener('pointermove', function (e) {
    var el = e.target.closest && e.target.closest('[data-tip]');
    if (el) { show(el, e.clientX, e.clientY); } else { hide(); }
  });
  document.addEventListener('focusin', function (e) {
    var el = e.target.closest && e.target.closest('[data-tip]');
    if (el) { var r = el.getBoundingClientRect(); show(el, r.left + r.width / 2, r.bottom); } else { hide(); }
  });
  document.addEventListener('focusout', hide);
  document.addEventListener('scroll', hide, true);
})();
</script>
"""


def _e(value) -> str:
    return html.escape(str(value), quote=True)


def _n(value) -> str:
    """Whole numbers with separators; other numbers trimmed to 4 places."""
    if value is None:
        return "—"
    number = float(value)
    return f"{number:,.0f}" if number.is_integer() else f"{number:,.4f}".rstrip("0").rstrip(".")


def _compact(value: float) -> str:
    if value >= 1_000_000:
        return f"{value / 1_000_000:g}M"
    if value >= 10_000:
        return f"{value / 1_000:g}K"
    return f"{value:,.0f}"


def _tip(title: str, rows: list[tuple]) -> str:
    """data-tip attribute: rows are (value, label) or (value, label, color)."""
    return _e(json.dumps({"title": title, "rows": [list(r) for r in rows]}))


def _legend(items: list[tuple[str, str]]) -> str:
    return '<div class="sc-legend">' + "".join(
        f'<span><span class="sc-key" style="background:{color}"></span>{_e(label)}</span>'
        for label, color in items
    ) + "</div>"


def _table(headers: list[str], rows: list[list]) -> str:
    head = "".join(f"<th>{_e(h)}</th>" for h in headers)
    body = "".join(
        "<tr>" + "".join(f"<td>{_e(cell)}</td>" for cell in row) + "</tr>" for row in rows
    )
    return (
        '<details class="sc-table"><summary>Table view</summary>'
        f'<table class="table table-sm"><thead><tr>{head}</tr></thead>'
        f"<tbody>{body}</tbody></table></details>"
    )


def _bar_row(name_html: str, segments: list[tuple[float, str]], scale: float,
             total_label: str, tip: str, above: bool = False) -> str:
    total = sum(value for value, _ in segments)
    fraction = total / scale if scale else 0
    segs = "".join(
        f'<span class="sc-seg" style="flex:{value} 1 0;background:{color}"></span>'
        for value, color in segments
        if value > 0
    )
    return (
        f'<div class="sc-row{" sc-above" if above else ""}" tabindex="0" data-tip="{tip}">'
        f'<div class="sc-name">{name_html}</div>'
        f'<div class="sc-track"><span class="sc-bar" style="--f:{fraction:.4f}">{segs}</span>'
        f'<span class="sc-val">{_e(total_label)}</span></div></div>'
    )


def taxa_chart(taxa: list[dict]) -> str:
    """Ranked horizontal bars of occurrences per taxon, split present/absent."""
    if not taxa:
        return "<p><em>(no occurrence rows in the archive)</em></p>"
    # rank by presence: in present/absent surveys every taxon has one record
    # per event, so the occurrence totals tie and say nothing
    taxa = sorted(taxa, key=lambda row: (-row["present"], -row["occurrences"], row["scientificName"]))
    shown = taxa[:MAX_TAXA]
    rest = taxa[MAX_TAXA:]
    has_absent = any(row["absent"] for row in taxa)
    scale = max(row["occurrences"] for row in shown)

    parts = ['<div class="sc-viz">', '<div class="sc-title">Occurrences per taxon</div>']
    sub = "Ranked by occurrences recorded as present" if has_absent else "Ranked by occurrence records"
    if rest:
        sub += f"; the {len(shown):,} most frequent of {len(taxa):,} taxa (all are in the table view)"
    parts.append(f'<div class="sc-sub">{_e(sub)}. ⚠ marks a taxon with no WoRMS LSID.</div>')
    if has_absent:
        parts.append(_legend([("present", BLUE), ("absent", ORANGE)]))

    for row in shown:
        name = f"<em>{_e(row['scientificName'])}</em>"
        if not row.get("scientificNameID"):
            name += '<span class="sc-flag">⚠ no LSID</span>'
        tip_rows = [(_n(row["present"]), "present", BLUE)]
        if has_absent:
            tip_rows.append((_n(row["absent"]), "absent", ORANGE))
        tip_rows += [
            (_n(row["events_present"]), "events with the taxon present"),
            (row.get("taxonRank") or "—", "rank"),
            (row.get("kingdom") or "—", "kingdom"),
            (row.get("scientificNameID") or "none", "WoRMS LSID"),
        ]
        parts.append(_bar_row(
            name,
            [(row["present"], BLUE), (row["absent"], ORANGE)],
            scale,
            f"{_n(row['present'])} of {_n(row['occurrences'])}" if has_absent else _n(row["occurrences"]),
            _tip(row["scientificName"], tip_rows),
        ))

    parts.append(_table(
        ["scientific name", "rank", "kingdom", "present", "absent", "present events",
         "occurrences", "WoRMS LSID"],
        [[r["scientificName"], r.get("taxonRank") or "", r.get("kingdom") or "",
          _n(r["present"]), _n(r["absent"]), _n(r["events_present"]),
          _n(r["occurrences"]), r.get("scientificNameID") or "—"] for r in taxa],
    ))
    parts.append("</div>")
    return "".join(parts)


def _histogram(histogram: dict, unit: str) -> str:
    bins = histogram.get("bins") or []
    if not bins:
        return '<div class="sc-sub">(no numeric values to plot)</div>'
    distinct = histogram.get("mode") == "distinct"
    total = sum(b["rows"] for b in bins)
    step = nice_number(max(b["rows"] for b in bins) / 4)
    top = step * math.ceil(max(b["rows"] for b in bins) / step)
    ticks = [step * i for i in range(int(round(top / step)) + 1)]

    ranges = [_n(b["value"]) if distinct else f"{_n(b['from'])}–{_n(b['to'])}" for b in bins]
    # columns are labelled by value (or a bin's lower bound); every column when
    # they fit, otherwise every nth -- the tooltip always has the full range
    labels = [_n(b["value"]) if distinct else _n(b["from"]) for b in bins]
    every = 1 if len(bins) <= 12 else math.ceil(len(bins) / 8)

    grid = "".join(f'<div class="sc-grid" style="bottom:{t / top * 100:.2f}%"></div>' for t in ticks[1:])
    yaxis = "".join(f'<span style="bottom:{t / top * 100:.2f}%">{_compact(t)}</span>' for t in ticks)
    unit_suffix = f" {unit}" if unit and unit != "(blank)" else ""
    cols = "".join(
        f'<div class="sc-colwrap" tabindex="0" data-tip="'
        + _tip(
            f"value {label}{unit_suffix}",
            [(_n(b["rows"]), "rows", BLUE), (f"{b['rows'] / total:.1%}", "of numeric values")],
        )
        + f'"><div class="sc-col" style="--c:{BLUE};height:{b["rows"] / top * 100:.2f}%"></div></div>'
        for b, label in zip(bins, ranges)
    )
    xlabels = "".join(
        f"<span>{_e(label) if i % every == 0 else ''}</span>"
        for i, label in enumerate(labels)
    )
    xtitle = ("distinct values" if distinct else f"bins of width {_n(bins[0]['to'] - bins[0]['from'])}, labelled by lower bound") + (f" ({unit})" if unit_suffix else "")
    return (
        '<div class="sc-hist">'
        f'<div class="sc-yaxis">{yaxis}</div>'
        f'<div class="sc-plot">{grid}<div class="sc-cols">{cols}</div></div>'
        f'<div class="sc-xlabels">{xlabels}</div>'
        f'<div class="sc-xtitle">{_e(xtitle)}</div>'
        "</div>"
    )


def measurement_type_chart(row: dict) -> str:
    """One measurement type: occurrence- vs event-level split, then the
    distribution of its numeric values."""
    unit = row.get("measurementUnit") or ""
    name = row["measurementType"] + (f" ({unit})" if unit and unit != "(blank)" else "")
    occ, evt = row["occurrence_level"], row["event_level"]
    mean = "—" if row["mean"] is None else f"{row['mean']:,.2f}"
    stats = f"{_n(row['rows'])} rows · min {_n(row['min'])} · mean {mean} · max {_n(row['max'])}"
    if row["blank_values"]:
        stats += f" · ⚠ {_n(row['blank_values'])} blank or non-numeric value(s)"

    split_tip = _tip(name, [(_n(occ), "occurrence-level", BLUE), (_n(evt), "event-level", ORANGE)])
    split = "".join(
        f'<span class="sc-seg" style="flex:{value} 1 0;background:{color}"></span>'
        for value, color in [(occ, BLUE), (evt, ORANGE)]
        if value
    )
    histogram = row.get("histogram") or {}
    bins = histogram.get("bins") or []
    if histogram.get("mode") == "distinct":
        table_rows = [[_n(b["value"]), _n(b["rows"])] for b in bins]
    else:
        table_rows = [[f"{_n(b['from'])} – {_n(b['to'])}", _n(b["rows"])] for b in bins]
    return (
        '<div class="sc-viz">'
        f'<div class="sc-title">{_e(name)}</div>'
        f'<div class="sc-sub">{_e(stats)}</div>'
        f'<div class="sc-split" tabindex="0" data-tip="{split_tip}">{split}</div>'
        + _legend([(f"occurrence-level {_n(occ)}", BLUE), (f"event-level {_n(evt)}", ORANGE)])
        + '<div class="sc-sub" style="margin-top:.5rem">Value distribution</div>'
        + _histogram(histogram, unit)
        + _table(["value" if histogram.get("mode") == "distinct" else "value range", "rows"], table_rows)
        + "</div>"
    )


def methods_chart(methods: list[dict]) -> str:
    """Ranked bars of measurement rows per measurementMethod."""
    if not methods:
        return ""
    scale = max(m["rows"] for m in methods)
    total = sum(m["rows"] for m in methods)
    rows = "".join(
        _bar_row(
            _e(m["measurementMethod"]),
            [(m["rows"], BLUE)],
            scale,
            _n(m["rows"]),
            _tip(m["measurementMethod"], [(_n(m["rows"]), "rows", BLUE),
                                          (f"{m['rows'] / total:.1%}", "of measurement rows")]),
            above=True,
        )
        for m in methods
    )
    return (
        '<div class="sc-viz"><div class="sc-title">Measurement rows per method</div>'
        + rows
        + _table(["measurement method", "rows"], [[m["measurementMethod"], _n(m["rows"])] for m in methods])
        + "</div>"
    )


def _ramp_color(value: float, top: float) -> str:
    """Log-scaled step of RAMP for a count (0 -> EMPTY)."""
    if not value:
        return EMPTY
    step = math.log1p(value) / math.log1p(top) if top > 1 else 1
    return RAMP[min(len(RAMP) - 1, int(step * len(RAMP)))]


def _ramp_legend(top: float, unit: str) -> str:
    # lower bound of each log-scaled step, so the legend matches _ramp_color
    bounds = [math.expm1(math.log1p(top) * i / len(RAMP)) for i in range(len(RAMP))]
    items = [(f"no {unit}", EMPTY)] + [
        (f"{_compact(max(1, math.ceil(b)))}+", color) for b, color in zip(bounds, RAMP)
    ]
    return _legend(items)


def heatmap(
    rows: dict[str, dict[str, int]],
    columns: list[str],
    title: str,
    subtitle: str,
    unit: str = "events",
    column_labels: list[str] | None = None,
    tick_labels: list[str] | None = None,
) -> str:
    """Rows x columns grid of counts on a log-scaled sequential ramp.
    ``column_labels`` name columns in tooltips and the table view;
    ``tick_labels`` (default: the same) are what the axis prints."""
    if not rows:
        return ""
    top = max((v for row in rows.values() for v in row.values()), default=0)
    labels = column_labels or columns
    template = f"grid-template-columns: max-content repeat({len(columns)}, minmax(6px, 1fr))"
    cells = []
    for name, values in rows.items():
        cells.append(f'<div class="sc-rowlabel">{_e(name)}</div>')
        for column, label in zip(columns, labels):
            value = values.get(column, 0)
            tip = _tip(f"{name} · {label}", [(_n(value), unit, _ramp_color(value, top) if value else None)])
            cells.append(
                f'<div class="sc-cell" tabindex="0" style="background:{_ramp_color(value, top)}" '
                f'data-tip="{tip}"></div>'
            )
    cells.append("<div></div>")
    cells += [f'<div class="sc-collabel">{_e(tick)}</div>' for tick in tick_labels or labels]
    table = _table(
        ["dataset", "period", unit],
        [[name, label, _n(values[column])]
         for name, values in rows.items()
         for column, label in zip(columns, labels) if values.get(column)],
    )
    return (
        f'<div class="sc-viz"><div class="sc-title">{_e(title)}</div>'
        f'<div class="sc-sub">{_e(subtitle)}</div>'
        + _ramp_legend(top, unit)
        + f'<div class="sc-heat" style="{template}">{"".join(cells)}</div>'
        + table
        + "</div>"
    )


def years_heatmap(events_per_year: dict[str, dict[str, int]]) -> str:
    """Events per dataset per calendar year, every year from first to last."""
    years = sorted({int(y) for row in events_per_year.values() for y in row})
    if not years:
        return ""
    columns = [str(y) for y in range(years[0], years[-1] + 1)]
    every = 1 if len(columns) <= 15 else 5  # ticks on round years
    return heatmap(
        events_per_year, columns, "Events per year",
        f"{columns[0]}–{columns[-1]}; color steps are log-scaled so small programs stay visible.",
        tick_labels=[c if int(c) % every == 0 else "" for c in columns],
    )


def months_heatmap(events_per_month: dict[str, dict[str, int]]) -> str:
    """Events per dataset per calendar month: the sampling season."""
    return heatmap(
        events_per_month, [str(m) for m in range(1, 13)], "Sampling season",
        "Events per calendar month, all years combined.", column_labels=MONTHS,
    )


def _shared_bins(histograms: dict[str, dict], max_distinct: int = 25, bins: int = 20):
    """Re-bin per-dataset histograms onto one x-axis.

    Coded values (every dataset in distinct mode, few values overall) keep their
    exact values; otherwise values land in round-width bins, with a binned
    dataset's bins assigned by midpoint. Returns (labels, ranges, counts by dataset).
    """
    filled = {k: h for k, h in histograms.items() if h.get("bins")}
    if not filled:
        return [], [], {}
    if all(h["mode"] == "distinct" for h in filled.values()):
        keys = sorted({b["value"] for h in filled.values() for b in h["bins"]})
        if len(keys) <= max_distinct:
            labels = [_n(k) for k in keys]
            counts = {
                name: [next((b["rows"] for b in h["bins"] if b["value"] == k), 0) for k in keys]
                for name, h in filled.items()
            }
            return labels, labels, counts
    points = [
        (b["value"], b["value"]) if "value" in b else (b["from"], b["to"])
        for h in filled.values() for b in h["bins"]
    ]
    lo, hi = min(p[0] for p in points), max(p[1] for p in points)
    width = nice_number((hi - lo) / bins) if hi > lo else 1.0
    start = math.floor(lo / width) * width
    n = max(1, math.ceil((hi - start) / width))
    counts = {}
    for name, h in filled.items():
        row = [0] * n
        for b in h["bins"]:
            x = b["value"] if "value" in b else (b["from"] + b["to"]) / 2
            row[min(n - 1, max(0, int((x - start) // width)))] += b["rows"]
        counts[name] = row
    edges = [start + width * i for i in range(n + 1)]
    labels = [_n(round(e, 10)) for e in edges[:-1]]
    ranges = [f"{_n(round(a, 10))}–{_n(round(b, 10))}" for a, b in zip(edges[:-1], edges[1:])]
    return labels, ranges, counts


def distribution_rows(
    histograms: dict[str, dict],
    title: str,
    unit: str | None = None,
    empty_note: str = "no values",
) -> str:
    """One small histogram per dataset on a shared x-axis. Heights are each
    dataset's share of its own values, so programs of any size compare."""
    labels, ranges, counts = _shared_bins(histograms)
    unit_suffix = f" {unit}" if unit else ""
    shares = {
        name: [c / sum(row) for c in row] for name, row in counts.items() if sum(row)
    }
    top = max((v for row in shares.values() for v in row), default=1) or 1
    every = 1 if len(labels) <= 12 else math.ceil(len(labels) / 8)

    rows = []
    for name in histograms:
        total = sum(counts.get(name, []))
        rows.append(
            f'<div class="sc-rowlabel">{_e(name)}<small>{_n(total)} value(s)</small></div>'
        )
        if not total:
            rows.append(f'<div class="sc-mini-empty">{_e(empty_note)}</div>')
            continue
        cols = "".join(
            f'<div class="sc-colwrap" tabindex="0" data-tip="'
            + _tip(f"{name} · {rng}{unit_suffix}",
                   [(f"{share:.1%}", "of the dataset's values", BLUE), (_n(count), "rows")])
            + f'"><div class="sc-col" style="--c:{BLUE};height:{share / top * 100:.2f}%"></div></div>'
            for share, count, rng in zip(shares[name], counts[name], ranges)
        )
        rows.append(f'<div class="sc-mini">{cols}</div>')

    if not labels:
        return (
            f'<div class="sc-viz"><div class="sc-title">{_e(title)}</div>'
            f'<div class="sc-sub">{_e(empty_note)} in any archive.</div></div>'
        )
    xlabels = "".join(
        f"<span>{_e(label) if i % every == 0 else ''}</span>" for i, label in enumerate(labels)
    )
    coded = labels == ranges
    xtitle = ("values" if coded else "bins labelled by lower bound") + (f" ({unit})" if unit else "")
    table = _table(
        ["dataset", "value" if coded else "range", "rows", "share"],
        [[name, rng, _n(c), f"{c / sum(counts[name]):.1%}"]
         for name in counts for c, rng in zip(counts[name], ranges) if c],
    )
    return (
        f'<div class="sc-viz"><div class="sc-title">{_e(title)}</div>'
        '<div class="sc-sub">Bar height is the share of each dataset\'s own values.</div>'
        f'<div class="sc-multi">{"".join(rows)}'
        f'<div></div><div class="sc-xlabels">{xlabels}</div>'
        f'<div></div><div class="sc-xtitle">{_e(xtitle)}</div></div>'
        + table
        + "</div>"
    )
