#!/usr/bin/env python3
"""
build_report.py - compare our reproduction of Star with the paper's results.

Put it in the comparison/ folder and run:
    python3 build_report.py

Only the Star method is compared. Inputs (paths relative to comparison/):
  paper_results/Exp-II.csv        paper: Table 3 "Star Insertions" (ms per star, avg of 100)
  paper_results/Index-Size.csv    paper: Table 3 Star index size (MB = MiB)
  paper_results/<Dataset>.log     paper: "Star indexing time: X ms"
  our_results/Exp-II.csv          ours: Phase I and Phase II (ms per star, avg of N)
  our_results/ram_log.csv         RAM while Exp-II.sh ran (from ram_monitor.py)
  our_results/index_ram_log.csv   RAM while indexes were built (same format)
  our_results/Exp-II.jpg          our chart drawn by drawFig.py (appendix)
  our_results/genQueries_times.csv  genQueries.sh timing, from file timestamps (optional)
  ../reproduce-exp-result/data/<Dataset>.log   our Star indexing time (full-graph build,
                                               deletion part of buildAllIndex.sh)
  ../reproduce-exp-result/data/<Dataset>.myG   our Star index of the full graph
  ../reproduce-exp-result/repeat.txt           N (star insertions per dataset)

Output (in comparison/):
  README.md   the comparison report
  assets/     figures, the copied Exp-II chart, comparison.csv

Options:
  --our-index-unit s|ms   unit of the number in OUR data/*.log (default: s).
                          buildAllIndex.sh divides the timer by 1000 but still
                          writes "ms", so the value is really seconds.
  --size-unit MiB|MB      unit of the paper's "Index Size (MB)" (default: MiB).
  --machine-ram GB        machine RAM for the charts (default: read /proc/meminfo).
  --paper-exp2-hours H    the authors' Exp-II run time (default: 8).
  --assets NAME           folder for figures and data (default: assets).
Needs matplotlib (in the project's .venv) for the charts.
"""

import argparse
import csv
import math
import os
import re
import shutil
import sys
from datetime import datetime

DATASETS = ["Deezer", "Amazon", "DBLP", "Skitter", "Patents",
            "Pokec", "LJ", "Orkut", "Wise"]
TS_FMT = "%Y-%m-%d %H:%M:%S"
PAPER_C, OURS_C, OURS_LIGHT = "#6b7280", "#2563eb", "#93c5fd"
DS_COLORS = ["#2563eb", "#f97316", "#16a34a", "#9333ea", "#dc2626",
             "#0891b2", "#ca8a04", "#db2777", "#4b5563"]


# =================================================================== reading
def find_dirs():
    here = os.path.dirname(os.path.abspath(__file__))
    if os.path.isdir(os.path.join(here, "paper_results")):
        comp = here
    elif os.path.isdir(os.path.join(here, "comparison", "paper_results")):
        comp = os.path.join(here, "comparison")
    else:
        sys.exit("Can't find paper_results/. Put this script in the comparison/ folder.")
    return comp, os.path.normpath(os.path.join(comp, "..", "reproduce-exp-result"))


def read_table_csv(path):
    """Read a 'dataset,col1,col2,...' CSV into {dataset: [floats]}."""
    out = {}
    if not os.path.isfile(path):
        return out
    with open(path, newline="") as f:
        for i, row in enumerate(csv.reader(f)):
            if not row or (i == 0 and not row[0].strip()):
                continue
            vals = []
            for c in row[1:]:
                try:
                    vals.append(float(c))
                except ValueError:
                    vals.append(None)
            out[row[0].strip()] = vals
    return out


def read_star_time(path):
    if not os.path.isfile(path):
        return None
    with open(path) as f:
        for line in f:
            m = re.match(r"\s*Star indexing time:\s*([\d.]+)", line)
            if m:
                try:
                    return float(m.group(1))
                except ValueError:
                    return None
    return None


def read_ram_log(path):
    """Rows of a ram_monitor.py CSV, sorted, duplicates and repeated headers removed."""
    rows, seen = [], set()
    if not os.path.isfile(path):
        return rows
    with open(path, newline="") as f:
        for rec in csv.reader(f):
            if not rec or rec[0] == "timestamp" or tuple(rec) in seen:
                continue
            seen.add(tuple(rec))
            try:
                ts = datetime.strptime(rec[0].strip(), TS_FMT)
                sysgb = float(rec[1])
                tree = float(rec[2]) if rec[2].strip() else None
                big = float(rec[4]) if len(rec) > 4 and rec[4].strip() else 0.0
            except (ValueError, IndexError):
                continue
            cmd = rec[5] if len(rec) > 5 else ""
            rows.append({"ts": ts, "sys": sysgb, "tree": tree, "big": big,
                         "cmd": cmd, "ds": dataset_of(cmd)})
    rows.sort(key=lambda r: r["ts"])
    return rows


def read_genqueries(path):
    """{dataset: {queries_s, sample_index_s, start, end, sets}} from genQueries_times.csv."""
    out = {}
    if not os.path.isfile(path):
        return out
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            d = (r.get("dataset") or "").strip()
            if not d:
                continue

            def num(key):
                try:
                    return float(r[key])
                except (KeyError, TypeError, ValueError):
                    return None

            def ts(key):
                try:
                    return datetime.strptime(r[key].strip(), TS_FMT)
                except (KeyError, AttributeError, ValueError):
                    return None
            out[d] = {"queries_s": num("queries_s"), "sample_index_s": num("sample_index_s"),
                      "sets": num("query_sets"), "start": ts("query_step_started"),
                      "mid": ts("sample_txt_written"), "end": ts("sample_index_written")}
    return out


def dataset_of(cmd):
    for name in DATASETS:
        if re.search(r"(^|[\s/])%s([._\s/]|$)" % re.escape(name), cmd or ""):
            return name
    return ""


def machine_ram_gb():
    try:
        with open("/proc/meminfo") as f:
            return int(f.readline().split()[1]) / 1024.0 / 1024.0
    except (OSError, ValueError, IndexError):
        return None


# =================================================================== maths / format
def ratio(ours, paper):
    if ours is None or paper is None or paper == 0 or ours == 0:
        return None
    return ours / paper


def geomean(vals):
    vals = [v for v in vals if v and v > 0]
    if not vals:
        return None
    return math.exp(sum(math.log(v) for v in vals) / len(vals))


def fmt_num(v, digits=3):
    if v is None:
        return "-"
    if v == 0:
        return "0"
    if abs(v) >= 1000:
        return "{:,.0f}".format(v)
    if abs(v) >= 100:
        return "%.1f" % v
    if abs(v) >= 1:
        return "%.2f" % v
    return ("%." + str(digits) + "f") % v


def fmt_ratio(r):
    if r is None:
        return "n/a"
    return ("%.2fx" % r) if r >= 0.1 else ("%.3fx" % r)


def fmt_secs(s):
    if s is None:
        return "-"
    if s < 10:
        return "%.2f s" % s
    if s < 120:
        return "%.0f s" % s
    if s < 7200:
        return "%.1f min" % (s / 60)
    return "%.2f h" % (s / 3600)


def fmt_dur(s):
    s = int(round(s))
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    return "%dh %02dm" % (h, m) if h else "%dm %02ds" % (m, sec)


def fmt_hms(s):
    s = int(round(s))
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    return "%dh %02dm %02ds" % (h, m, sec) if h else "%dm %02ds" % (m, sec)


def md_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |",
           "|" + "|".join("---" if i == 0 else "---:" for i in range(len(headers))) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(c) for c in r) + " |")
    return "\n".join(out)


def totals(table):
    """{dataset: Phase I + Phase II} from an Exp-II.csv table (ms)."""
    out = {}
    for d, v in table.items():
        a = v[0] if len(v) > 0 else None
        b = v[1] if len(v) > 1 else None
        out[d] = None if (a is None and b is None) else (a or 0.0) + (b or 0.0)
    return out


def short_cmd(cmd):
    """'ballsIns.out (Wise)' from a full command line."""
    parts = (cmd or "").split()
    if not parts:
        return "-"
    prog = os.path.basename(parts[0])
    if prog.startswith("python") and len(parts) > 1:
        prog = os.path.basename(parts[1])
    d = dataset_of(cmd)
    return "%s (%s)" % (prog, d) if d else prog


def segments(rows):
    """Contiguous runs of rows with the same dataset: [(dataset, first, last)]."""
    segs = []
    for r in rows:
        if segs and segs[-1][0] == r["ds"]:
            segs[-1][2] = r
        else:
            segs.append([r["ds"], r, r])
    return [(d, a, b) for d, a, b in segs]


# =================================================================== charts
def plt_setup():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 9, "axes.spines.top": False,
                         "axes.spines.right": False})
    return plt


def floor_for_log(values, default=1e-4):
    pos = [v for v in values if v is not None and v > 0]
    return (min(pos) / 3.0) if pos else default


def grouped_log_bars(ax, labels, series, ylabel, title):
    """series: list of (name, values, color). Zeros drawn as hatched stubs."""
    import numpy as np
    n = len(series)
    width = 0.8 / n
    x = np.arange(len(labels))
    floor = floor_for_log([v for _, vals, _ in series for v in vals])
    for i, (name, vals, color) in enumerate(series):
        pos = x - 0.4 + width / 2 + i * width
        heights = [v if (v is not None and v > 0) else floor for v in vals]
        bars = ax.bar(pos, heights, width=width * 0.95, color=color, label=name)
        for b, v in zip(bars, vals):
            if v is None:
                b.set_alpha(0)
            elif v == 0:
                b.set_hatch("///")
                b.set_facecolor("white")
                b.set_edgecolor(color)
    ax.set_yscale("log")
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylabel(ylabel)
    ax.set_title(title, loc="left", fontsize=10)
    ax.grid(axis="y", alpha=0.3, which="both")
    ax.set_axisbelow(True)


def annotate_ratios(ax, paper_vals, our_vals):
    for i, (p, o) in enumerate(zip(paper_vals, our_vals)):
        r = ratio(o, p)
        if r is not None:
            ax.text(i, max(p, o) * 1.6, fmt_ratio(r), ha="center", fontsize=8)
    lo, hi = ax.get_ylim()
    ax.set_ylim(lo, hi * 5)


TITLE = {"fontsize": 13, "fontweight": "bold", "loc": "left", "pad": 24}


def fig_exp2(plt, ds, paper_tot, ours_table, n_ours, path):
    """Total insertion time per star: paper (Table 3) vs ours (Phase I + II)."""
    ours_tot = totals(ours_table)
    fig, ax = plt.subplots(figsize=(10, 4.6))
    pv = [paper_tot.get(d) for d in ds]
    ov = [ours_tot.get(d) for d in ds]
    grouped_log_bars(ax, ds, [("Paper (Table 3, avg of 100 stars)", pv, PAPER_C),
                              ("Ours (Phase I + II, avg of %s stars)" % (n_ours or "?"),
                               ov, OURS_C)],
                     "time per star insertion (ms, log)", "")
    ax.set_title("Exp-II: total Star insertion time, paper vs ours", **TITLE)
    ax.text(0, 1.015, "Number above each pair = ours / paper", transform=ax.transAxes,
            fontsize=9, color="#4b5563", va="bottom")
    annotate_ratios(ax, pv, ov)
    ax.legend(frameon=False, loc="upper left", fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)


def fig_exp2_phases(plt, ds, ours_table, path):
    """Our Phase I / Phase II split (the paper only draws this, Fig. 5)."""
    fig, ax = plt.subplots(figsize=(10, 4.4))
    grouped_log_bars(ax, ds,
                     [("Phase I", [ours_table.get(d, [None, None])[0] for d in ds], OURS_C),
                      ("Phase II", [ours_table.get(d, [None, None])[1] for d in ds],
                       OURS_LIGHT)],
                     "time per star insertion (ms, log)", "")
    ax.set_title("Exp-II: our split between Phase I and Phase II", **TITLE)
    ax.text(0, 1.015, "The paper shows this split only as a chart (Fig. 5), without numbers",
            transform=ax.transAxes, fontsize=9, color="#4b5563", va="bottom")
    ax.legend(frameon=False, loc="upper left", fontsize=8)
    fig.text(0.01, 0.005, "Hatched bar = recorded as 0 (below the 0.001 ms resolution "
             "of the script's output).", fontsize=8, color="#6b7280")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(path, dpi=140)
    plt.close(fig)


def fig_pair(plt, ds, paper_vals, our_vals, ylabel, title, path, labels):
    fig, ax = plt.subplots(figsize=(10, 4.4))
    grouped_log_bars(ax, ds, [(labels[0], paper_vals, PAPER_C), (labels[1], our_vals, OURS_C)],
                     ylabel, "")
    ax.set_title(title, **TITLE)
    ax.text(0, 1.015, "Number above each pair = ours / paper", transform=ax.transAxes,
            fontsize=9, color="#4b5563", va="bottom")
    annotate_ratios(ax, paper_vals, our_vals)
    ax.legend(frameon=False, loc="upper left", fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)


def fig_ratio_overview(plt, ds, metrics, path):
    """One panel per metric: a stem from 1x to each dataset's ratio, labelled."""
    import numpy as np
    colors = [OURS_C, "#f97316", "#16a34a"]
    allr = [r for _, m in metrics for r in m.values() if r]
    lo = min(min(allr) / 2.5, 0.5) if allr else 0.1
    hi = max(max(allr) * 2.5, 2) if allr else 10
    fig, axes = plt.subplots(1, len(metrics), figsize=(5 * len(metrics), 0.42 * len(ds) + 1.6),
                             squeeze=False)
    y = np.arange(len(ds))[::-1]
    for i, (ax, (name, m)) in enumerate(zip(axes[0], metrics)):
        c = colors[i % 3]
        ax.axvspan(0.8, 1.25, color="#16a34a", alpha=0.10, lw=0)
        ax.axvline(1, color="black", lw=1)
        for yi, d in zip(y, ds):
            r = m.get(d)
            if not r:
                ax.text(1, yi, "  n/a", va="center", fontsize=8, color="#6b7280")
                continue
            ax.plot([1, r], [yi, yi], color=c, lw=2, alpha=0.6)
            ax.scatter([r], [yi], color=c, s=45, zorder=3)
            ax.text(r * (1.12 if r >= 1 else 1 / 1.12), yi, fmt_ratio(r), va="center",
                    ha="left" if r >= 1 else "right", fontsize=8)
        ax.set_xscale("log")
        ax.set_xlim(lo, hi)
        ax.set_yticks(y)
        ax.set_yticklabels(ds, fontsize=9)
        ax.set_title(name, fontsize=11, fontweight="bold", loc="left")
        ax.set_xlabel("ours / paper (log)")
        ax.grid(axis="x", alpha=0.3, which="major")
        ax.set_axisbelow(True)
    fig.suptitle("How far each result is from the paper   (1x = identical, "
                 "green band = within 0.8x-1.25x, left of 1x = ours lower)",
                 x=0.01, ha="left", fontsize=11)
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)


def fig_ram_peaks(plt, idx, e2, total_ram, path):
    """Two categories, indexing vs Exp-II: peak whole-system RAM and largest process."""
    import numpy as np
    cats, sys_peaks, proc_peaks, notes = [], [], [], []
    for name, rows, note in (("Index build", idx, "monitored part only"),
                             ("Exp-II", e2, "whole run")):
        if rows:
            cats.append("%s\n(%s)" % (name, note))
            sys_peaks.append(max(r["sys"] for r in rows))
            proc_peaks.append(max(r["big"] for r in rows))
    if not cats:
        return False
    fig, ax = plt.subplots(figsize=(7, 4.6))
    x = np.arange(len(cats))
    w = 0.36
    b1 = ax.bar(x - w / 2, sys_peaks, w, color=OURS_C, label="Peak RAM, whole machine")
    b2 = ax.bar(x + w / 2, proc_peaks, w, color=OURS_LIGHT,
                label="Peak RAM, largest single process")
    for bars in (b1, b2):
        for b in bars:
            ax.text(b.get_x() + b.get_width() / 2, b.get_height(),
                    " %.0f GB" % b.get_height(), ha="center", va="bottom", fontsize=8)
    if total_ram:
        ax.axhline(total_ram, color="#9ca3af", ls="--", lw=1)
        ax.text(len(cats) - 0.5, total_ram, "machine RAM %.0f GB" % total_ram,
                ha="right", va="bottom", fontsize=8, color="#6b7280")
        ax.set_ylim(0, total_ram * 1.12)
    ax.set_xticks(x)
    ax.set_xticklabels(cats)
    ax.set_ylabel("GB")
    ax.set_title("Peak RAM: building the indexes vs running Exp-II", **TITLE)
    ax.grid(axis="y", alpha=0.3)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, fontsize=8, loc="upper center",
              bbox_to_anchor=(0.5, -0.16), ncol=2)
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)
    return True


def fig_exp2_ram(plt, rows, total_ram, path):
    """Continuous RAM while Exp-II.sh ran, with a band per dataset."""
    if not rows:
        return False
    from matplotlib.patches import Patch
    t0 = rows[0]["ts"]
    mins = [(r["ts"] - t0).total_seconds() / 60.0 for r in rows]
    fig, ax = plt.subplots(figsize=(16, 5))
    seen = []
    for d, a, b in segments(rows):
        if not d:
            continue
        x0 = (a["ts"] - t0).total_seconds() / 60.0
        x1 = (b["ts"] - t0).total_seconds() / 60.0
        c = DS_COLORS[DATASETS.index(d) % len(DS_COLORS)]
        ax.axvspan(x0, x1, color=c, alpha=0.13, lw=0)
        if d not in seen:
            seen.append(d)
        if x1 - x0 > (mins[-1] or 1) * 0.05:
            ax.text((x0 + x1) / 2, 0.97, d, transform=ax.get_xaxis_transform(),
                    ha="center", va="top", fontsize=9, color=c, fontweight="bold")
    l1, = ax.plot(mins, [r["sys"] for r in rows], color=OURS_C, lw=1.2, label="whole machine")
    l2, = ax.plot(mins, [r["tree"] if r["tree"] is not None else float("nan") for r in rows],
                  color="#f97316", lw=1.0, label="Exp-II processes (sum)")
    handles = [l1, l2]
    if total_ram:
        l3 = ax.axhline(total_ram, color="#9ca3af", ls="--", lw=1,
                        label="machine RAM (%.0f GB)" % total_ram)
        handles.append(l3)
        ax.set_ylim(0, total_ram * 1.12)
    else:
        ax.set_ylim(bottom=0)
    ax.set_xlim(0, mins[-1] if mins[-1] > 0 else 1)
    ax.set_xlabel("minutes since Exp-II monitoring started")
    ax.set_ylabel("RAM (GB)")
    ax.set_title("RAM while Exp-II.sh ran", **TITLE)
    ax.text(0, 1.015, "Shaded band = dataset being processed", transform=ax.transAxes,
            fontsize=9, color="#4b5563", va="bottom")
    ax.grid(alpha=0.3)
    ds_handles = [Patch(color=DS_COLORS[DATASETS.index(d) % len(DS_COLORS)], alpha=0.35,
                        label=d) for d in seen]
    leg1 = ax.legend(handles=ds_handles, title="Dataset", frameon=False, fontsize=9,
                     loc="upper left", bbox_to_anchor=(1.01, 1.0))
    ax.add_artist(leg1)
    ax.legend(handles=handles, frameon=False, fontsize=9, loc="lower left",
              bbox_to_anchor=(1.01, 0.0))
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)
    return True


def fig_genqueries(plt, ds, gq, path):
    """Horizontal stacked bars: query generation + sample index rebuild per dataset."""
    import numpy as np
    rows = [d for d in ds if d in gq]
    if not rows:
        return False
    q = [(gq[d]["queries_s"] or 0) / 60.0 for d in rows]
    s = [(gq[d]["sample_index_s"] or 0) / 60.0 for d in rows]
    fig, ax = plt.subplots(figsize=(10, 0.42 * len(rows) + 2.2))
    y = np.arange(len(rows))[::-1]
    ax.barh(y, q, color=OURS_C, label="Queries + sample graph")
    ax.barh(y, s, left=q, color=OURS_LIGHT, label="Sample index rebuild")
    for yi, a, b in zip(y, q, s):
        ax.text(a + b, yi, "  " + fmt_dur((a + b) * 60), va="center", fontsize=8)
    ax.set_yticks(y)
    ax.set_yticklabels(rows)
    ax.set_xlabel("minutes")
    ax.set_xlim(0, max(a + b for a, b in zip(q, s)) * 1.15 or 1)
    ax.set_title("genQueries.sh: time per dataset", **TITLE)
    ax.text(0, 1.015, "From file timestamps (the run's console output was not kept)",
            transform=ax.transAxes, fontsize=9, color="#4b5563", va="bottom")
    ax.grid(axis="x", alpha=0.3)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.22),
              ncol=2)
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)
    return True


def fig_sample_vs_full(plt, ds, gq, our_time, path):
    """Our full index build (indexing log) vs the sample index rebuild (genQueries)."""
    rows = [d for d in ds if d in gq]
    full = [our_time[d] / 1000 if our_time.get(d) else None for d in rows]
    samp = [gq[d]["sample_index_s"] for d in rows]
    if not any(full) or not any(v is not None for v in samp):
        return False
    fig, ax = plt.subplots(figsize=(10, 4.6))
    grouped_log_bars(ax, rows, [("Full index build (indexing log, one run)", full, OURS_C),
                                ("Sample index rebuild (genQueries.sh, file timestamps)",
                                 samp, OURS_LIGHT)],
                     "seconds (log scale)", "")
    ax.set_title("Our Star index builds: full graph vs sample graph", **TITLE)
    ax.text(0, 1.015, "Number above each pair = sample / full", transform=ax.transAxes,
            fontsize=9, color="#4b5563", va="bottom")
    annotate_ratios(ax, [f or 0 for f in full], [v or 0 for v in samp])
    from matplotlib.patches import Patch
    ax.legend(handles=[Patch(color=OURS_C, label="Full index build (indexing log, one run)"),
                       Patch(color=OURS_LIGHT,
                             label="Sample index rebuild (genQueries.sh, file timestamps)")],
              frameon=False, loc="upper left", fontsize=8)
    fig.text(0.01, 0.005, "Hatched bar = under 1 s (file timestamps have 1-second "
             "resolution).", fontsize=8, color="#6b7280")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(path, dpi=140)
    plt.close(fig)
    return True


def fig_genqueries_timeline(plt, ds, gq, path):
    """Continuous timeline of the genQueries.sh run: one lane per dataset."""
    import numpy as np
    rows = [d for d in ds if d in gq and gq[d]["start"] and gq[d]["mid"] and gq[d]["end"]]
    if not rows:
        return False
    t0 = min(gq[d]["start"] for d in rows)
    t1 = max(gq[d]["end"] for d in rows)
    total = (t1 - t0).total_seconds()

    def m(t):
        return (t - t0).total_seconds() / 60.0
    fig, ax = plt.subplots(figsize=(16, 0.42 * len(rows) + 2.4))
    y = np.arange(len(rows))[::-1]
    for yi, d in zip(y, rows):
        g = gq[d]
        a, b, c = m(g["start"]), m(g["mid"]), m(g["end"])
        ax.barh(yi, b - a, left=a, color=OURS_C, height=0.6)
        ax.barh(yi, c - b, left=b, color=OURS_LIGHT, height=0.6)
        ax.text(c, yi, "  " + g["end"].strftime("%H:%M:%S"), va="center", fontsize=8,
                color="#4b5563")
    ax.set_yticks(y)
    ax.set_yticklabels(rows)
    ax.set_xlim(0, m(t1) * 1.08 or 1)
    ax.set_xlabel("minutes since genQueries.sh started (%s UTC)" % t0.strftime(TS_FMT))
    ax.set_title("genQueries.sh timeline: total run time %s" % fmt_hms(total), **TITLE)
    ax.text(0, 1.015, "Datasets run one after another; label = when each sample index was "
            "written. From file timestamps.", transform=ax.transAxes, fontsize=9,
            color="#4b5563", va="bottom")
    ax.grid(axis="x", alpha=0.3)
    ax.set_axisbelow(True)
    from matplotlib.patches import Patch
    ax.legend(handles=[Patch(color=OURS_C, label="Queries + sample graph"),
                       Patch(color=OURS_LIGHT, label="Sample index rebuild")],
              frameon=False, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.2),
              ncol=2)
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)
    return True


# =================================================================== main
def main():
    ap = argparse.ArgumentParser(description="Compare Star results: paper vs ours.")
    ap.add_argument("--our-index-unit", choices=["s", "ms"], default="s")
    ap.add_argument("--size-unit", choices=["MiB", "MB"], default="MiB")
    ap.add_argument("--machine-ram", type=float, default=None)
    ap.add_argument("--paper-exp2-hours", type=float, default=8.0)
    ap.add_argument("--assets", default="assets")
    args = ap.parse_args()

    comp, repro = find_dirs()
    out = os.path.join(comp, args.assets)
    os.makedirs(out, exist_ok=True)
    readme_path = os.path.join(comp, "README.md")
    data_dir = os.path.join(repro, "data")
    ours_dir = os.path.join(comp, "our_results")
    size_div = 1024.0 * 1024.0 if args.size_unit == "MiB" else 1e6
    total_ram = args.machine_ram or machine_ram_gb()

    def link(name):
        return "%s/%s" % (args.assets, name)

    # ---------------------------------------------------------------- load
    paper_e2 = read_table_csv(os.path.join(comp, "paper_results", "Exp-II.csv"))
    paper_tot = {d: v[0] for d, v in paper_e2.items() if v}
    ours_e2 = read_table_csv(os.path.join(ours_dir, "Exp-II.csv"))
    ours_tot = totals(ours_e2)
    paper_size_t = read_table_csv(os.path.join(comp, "paper_results", "Index-Size.csv"))
    ds = [d for d in DATASETS if d in paper_tot or d in ours_e2 or d in paper_size_t]

    n_ours = None
    try:
        with open(os.path.join(repro, "repeat.txt")) as f:
            n_ours = int(f.read().strip())
    except (OSError, ValueError):
        pass

    idx_rows = read_ram_log(os.path.join(ours_dir, "index_ram_log.csv"))
    idx_rows_build = [r for r in idx_rows if re.search(r"index\.out|randomPMulNode|G2Ours",
                                                       r["cmd"])]
    e2_rows = read_ram_log(os.path.join(ours_dir, "ram_log.csv"))
    gq = read_genqueries(os.path.join(ours_dir, "genQueries_times.csv"))

    paper_time, our_time, paper_size, our_size, seen_build = {}, {}, {}, {}, {}
    for d in ds:
        paper_time[d] = read_star_time(os.path.join(comp, "paper_results", d + ".log"))
        t = read_star_time(os.path.join(data_dir, d + ".log"))
        our_time[d] = (t * 1000.0 if args.our_index_unit == "s" else t) if t is not None else None
        paper_size[d] = (paper_size_t.get(d) or [None])[0]
        f = os.path.join(data_dir, d + ".myG")
        our_size[d] = os.path.getsize(f) / size_div if os.path.isfile(f) else None
        # how long the full-graph index build was visible in the indexing RAM log
        full = [r for r in idx_rows if re.search(r"index\.out\s+%s\.txt\s" % re.escape(d),
                                                 r["cmd"] + " ")]
        if len(full) > 1:
            seen_build[d] = (full[-1]["ts"] - full[0]["ts"]).total_seconds()

    # ---------------------------------------------------------------- numbers
    r_tot = {d: ratio(ours_tot.get(d), paper_tot.get(d)) for d in ds}
    r_it = {d: ratio(our_time[d], paper_time[d]) for d in ds}
    r_is = {d: ratio(our_size[d], paper_size[d]) for d in ds}

    e2_secs = (e2_rows[-1]["ts"] - e2_rows[0]["ts"]).total_seconds() if len(e2_rows) > 1 else None
    e2_by_ds = {}
    for d, a, b in segments(e2_rows):
        if d:
            e2_by_ds[d] = e2_by_ds.get(d, 0.0) + (b["ts"] - a["ts"]).total_seconds()
    e2_peak_ds = {}
    for r in e2_rows:
        if r["ds"]:
            e2_peak_ds[r["ds"]] = max(e2_peak_ds.get(r["ds"], 0.0), r["sys"])

    # ---------------------------------------------------------------- charts
    figs = {}
    try:
        plt = plt_setup()
        fig_ratio_overview(plt, ds, [("Exp-II total insertion time", r_tot),
                                     ("Indexing time", r_it), ("Index size", r_is)],
                           os.path.join(out, "ratio_overview.png"))
        figs["ratio"] = "ratio_overview.png"
        fig_exp2(plt, ds, paper_tot, ours_e2, n_ours, os.path.join(out, "exp2_comparison.png"))
        figs["exp2"] = "exp2_comparison.png"
        fig_exp2_phases(plt, ds, ours_e2, os.path.join(out, "exp2_phases.png"))
        figs["phases"] = "exp2_phases.png"
        fig_pair(plt, ds, [paper_time[d] / 1000 if paper_time[d] else None for d in ds],
                 [our_time[d] / 1000 if our_time[d] else None for d in ds],
                 "seconds (log scale)",
                 "Star indexing time (label = ours / paper)",
                 os.path.join(out, "index_time.png"),
                 ("Paper (Table 3)", "Ours"))
        figs["time"] = "index_time.png"
        fig_pair(plt, ds, [paper_size[d] for d in ds], [our_size[d] for d in ds],
                 "%s (log scale)" % args.size_unit, "Star index size (label = ours / paper)",
                 os.path.join(out, "index_size.png"), ("Paper", "Ours"))
        figs["size"] = "index_size.png"
        if fig_ram_peaks(plt, idx_rows_build, e2_rows, total_ram,
                         os.path.join(out, "ram_peaks.png")):
            figs["ram_peaks"] = "ram_peaks.png"
        if fig_exp2_ram(plt, e2_rows, total_ram, os.path.join(out, "exp2_ram.png")):
            figs["exp2_ram"] = "exp2_ram.png"
        if fig_genqueries(plt, ds, gq, os.path.join(out, "genqueries_time.png")):
            figs["gq"] = "genqueries_time.png"
        if fig_genqueries_timeline(plt, ds, gq, os.path.join(out, "genqueries_timeline.png")):
            figs["gq_timeline"] = "genqueries_timeline.png"
        if fig_sample_vs_full(plt, ds, gq, our_time, os.path.join(out, "sample_vs_full_index.png")):
            figs["gq_vs_full"] = "sample_vs_full_index.png"
    except ImportError:
        print("matplotlib not found: activate the .venv to get the charts.")
    for old in ("exp2_runs.png", "exp2_all_runs.png", "exp2_side_by_side.png", "ours_ram_timeline.png",
                "ours_ram_by_step.png", "ours_disk_usage.png"):
        p = os.path.join(out, old)
        if os.path.isfile(p):
            os.remove(p)

    copied = []
    src = os.path.join(ours_dir, "Exp-II.jpg")
    if os.path.isfile(src):
        shutil.copy2(src, os.path.join(out, "ours_Exp-II.jpg"))
        copied.append("ours_Exp-II.jpg")

    # ---------------------------------------------------------------- report
    def summary_line(name, rr):
        vals = [r for r in rr.values() if r]
        if not vals:
            return (name, "-", "-", "-", "0/%d" % len(ds))
        close = sum(1 for r in vals if 0.8 <= r <= 1.25)
        return (name, fmt_ratio(geomean(vals)), fmt_ratio(min(vals)), fmt_ratio(max(vals)),
                "%d/%d" % (close, len(vals)))

    L = []
    L.append("# Star: paper vs our reproduction")
    L.append("")
    L.append("Generated %s by `build_report.py`. Only the **Star** method is compared. "
             "Figures and the merged numbers (`comparison.csv`) are in `%s/`."
             % (datetime.now().strftime("%Y-%m-%d %H:%M"), args.assets))
    L.append("")
    L.append("Ratios are **ours / paper**: 1x means identical, below 1x means ours is "
             "lower (faster or smaller), above 1x means higher.")
    L.append("")

    L.append("## Summary")
    L.append("")
    srows = [summary_line("Exp-II total insertion time (N = %s vs 100)" % (n_ours or "?"),
                          r_tot),
             summary_line("Star indexing time (full graph, same code)", r_it),
             summary_line("Star index size", r_is)]
    if e2_secs:
        rt = ratio(e2_secs, args.paper_exp2_hours * 3600)
        srows.append(("Exp-II run time (%s vs about %g h*)" % (fmt_dur(e2_secs),
                                                             args.paper_exp2_hours),
                      fmt_ratio(rt), "-", "-", "-"))
    L.append(md_table(["Metric", "Typical ratio (geometric mean)", "Lowest", "Highest",
                       "Within 0.8x-1.25x"], srows))
    L.append("")
    if e2_secs:
        L.append("\\* The authors' estimate, from a comment in their `master.sh`; the paper "
                 "itself gives no run time.")
        L.append("")
    if "ratio" in figs:
        L.append("![ratio overview](%s)" % link(figs["ratio"]))
        L.append("")

    # ---------------- Exp-II
    L.append("## Exp-II: Star insertion time")
    L.append("")
    L.append("Both sides average the same number of star insertions per dataset: the "
             "paper inserts 100 random stars (Section 7), and our run used `repeat.txt` "
             "= **%s**. The paper gives exact numbers only for the **total** time per star "
             "insertion (Table 3, \"Star Insertions\"); its Phase I / Phase II split is "
             "only drawn (Fig. 5). We therefore compare our **Phase I + Phase II** with "
             "that total." % (n_ours if n_ours is not None else "?"))
    L.append("")
    rows = []
    for d in ds:
        o = ours_e2.get(d, [None, None]) + [None, None]
        rows.append((d, fmt_num(o[0]), fmt_num(o[1]), fmt_num(ours_tot.get(d)),
                     fmt_num(paper_tot.get(d)), fmt_ratio(r_tot[d])))
    L.append(md_table(["Dataset", "Ours Phase I (ms)", "Ours Phase II (ms)",
                       "Ours total (ms)", "Paper total (ms)", "Ratio"], rows))
    L.append("")
    for key in ("exp2", "phases"):
        if key in figs:
            L.append("![%s](%s)" % (key, link(figs[key])))
            L.append("")
    L.append("- Times are written with 3 decimals (0.001 ms = 1 microsecond), so the "
             "smallest values are only accurate to about ±0.001 ms.")
    L.append("- Our VM's CPU (Xeon Platinum 8581C) is several generations newer than the "
             "paper's Xeon E5-2630 v4, which lowers absolute times.")
    L.append("")
    # ---------------- run time and RAM
    if e2_rows or idx_rows:
        L.append("## Run time and memory")
        L.append("")
    if e2_rows:
        L.append("Exp-II ran for **%s**, from %s to %s (first and last sample of "
                 "`our_results/ram_log.csv`). The authors' `master.sh` estimates Exp-II at "
                 "about **%g h**."
                 % (fmt_dur(e2_secs or 0), e2_rows[0]["ts"].strftime(TS_FMT),
                    e2_rows[-1]["ts"].strftime(TS_FMT), args.paper_exp2_hours))
        L.append("")
        trows = [(d, fmt_dur(e2_by_ds[d]), "%.0f" % e2_peak_ds.get(d, 0))
                 for d in DATASETS if d in e2_by_ds]
        if trows:
            L.append(md_table(["Dataset", "Time in Exp-II", "Peak RAM, whole machine (GB)"],
                              trows))
            L.append("")
        if "exp2_ram" in figs:
            L.append("![Exp-II RAM](%s)" % link(figs["exp2_ram"]))
            L.append("")
    if idx_rows_build or e2_rows:
        prow = []
        if idx_rows_build:
            pk = max(idx_rows_build, key=lambda r: r["sys"])
            pp = max(idx_rows_build, key=lambda r: r["big"])
            prow.append(("Index build", "%.1f" % pk["sys"], "%.1f" % pp["big"],
                         "`%s`" % short_cmd(pp["cmd"])))
        if e2_rows:
            pk = max(e2_rows, key=lambda r: r["sys"])
            pp = max(e2_rows, key=lambda r: r["big"])
            prow.append(("Exp-II", "%.1f" % pk["sys"], "%.1f" % pp["big"],
                         "`%s`" % short_cmd(pp["cmd"])))
        L.append("Peak memory of the two stages. They ran at different times, so they are "
                 "shown as separate bars rather than one timeline.")
        L.append("")
        L.append(md_table(["Stage", "Peak RAM, whole machine (GB)",
                           "Peak RAM, largest process (GB)", "Largest process"], prow))
        L.append("")
        if idx_rows_build:
            L.append("Index-build monitoring started while `master.sh` was already running, "
                     "so it covers only the later datasets. It does include Wise, by far the "
                     "largest graph, so its peak stands for the peak of the whole index "
                     "build.")
            L.append("")
        if e2_rows:
            L.append("Exp-II needs far more memory than indexing because `avgMul.sh` runs "
                     "several insertion processes at once (`poolSize.txt`), each loading "
                     "its own copy of the index.")
            L.append("")
        if "ram_peaks" in figs:
            L.append("![RAM peaks](%s)" % link(figs["ram_peaks"]))
            L.append("")

    # ---------------- query generation
    if gq:
        gds = [d for d in ds if d in gq]
        starts = [gq[d]["start"] for d in gds if gq[d]["start"]]
        ends = [gq[d]["end"] for d in gds if gq[d]["end"]]
        L.append("## Query generation (genQueries.sh)")
        L.append("")
        L.append("Before Exp-II, `data/genQueries.sh` drew %s random stars per dataset and "
                 "rebuilt only the **sample** index (the graph without those stars); the "
                 "full indexes were not rebuilt. Its console output was lost, so these times "
                 "come from the timestamps of the files it wrote "
                 "(`our_results/genQueries_times.csv`, VM clock in UTC)."
                 % ("%d" % max((gq[d]["sets"] or 0) for d in gds) if gds else "?"))
        L.append("")
        if starts and ends:
            L.append("It ran for **%s**, from %s to %s."
                     % (fmt_hms((max(ends) - min(starts)).total_seconds()),
                        min(starts).strftime(TS_FMT), max(ends).strftime(TS_FMT)))
            L.append("")
        rows = []
        tq = ts_ = tf = 0.0
        for d in gds:
            q, si = gq[d]["queries_s"], gq[d]["sample_index_s"]
            tq += q or 0
            ts_ += si or 0
            full = our_time[d] / 1000 if our_time.get(d) else None
            tf += full or 0
            rows.append((d, fmt_secs(q), "< 1 s" if si == 0 else fmt_secs(si),
                         fmt_secs((q or 0) + (si or 0)) if q is not None or si is not None else "-",
                         fmt_secs(full), fmt_ratio(ratio(si, full))))
        rows.append(("**All datasets**", "**%s**" % fmt_secs(tq), "**%s**" % fmt_secs(ts_),
                     "**%s**" % fmt_secs(tq + ts_), "**%s**" % fmt_secs(tf),
                     "**%s**" % fmt_ratio(ratio(ts_, tf))))
        L.append(md_table(["Dataset", "Queries + sample graph", "Sample index rebuild",
                           "Total", "Full index build (ours)", "Sample / full"], rows))
        L.append("")
        L.append("- *Queries + sample graph* = time from the previous dataset's last file to "
                 "`<Dataset>_sample.txt`; *sample index rebuild* = from `<Dataset>_sample.txt` "
                 "to `<Dataset>_sample.myG` (timestamps have 1-second resolution).")
        L.append("- The full-graph indexes are only used for the indexing time and index "
                 "size we compare with the paper; Exp-II needs only the sample index. "
                 "Running `genQueries.sh` instead of the whole `buildAllIndex.sh` therefore "
                 "skips the full-graph builds (%s in total) when only the queries change."
                 % fmt_secs(sum((our_time.get(d) or 0) / 1000 for d in gds)))
        L.append("")
        if "gq_timeline" in figs:
            L.append("![genQueries timeline](%s)" % link(figs["gq_timeline"]))
            L.append("")
        if "gq" in figs:
            L.append("![genQueries time](%s)" % link(figs["gq"]))
            L.append("")
        if "gq_vs_full" in figs:
            L.append("The sample index is built from almost the same graph as the full one, "
                     "so both builds should take about as long. The full build time is the "
                     "program's own timer (indexing log); the sample time also includes "
                     "loading the graph and writing the index file, so it can come out a "
                     "little longer.")
            L.append("")
            L.append("![sample vs full index](%s)" % link(figs["gq_vs_full"]))
            L.append("")

    # ---------------- indexing time
    L.append("## Star indexing time")
    L.append("")
    L.append("Paper: Table 3, \"Indexing Time\", Star column. Ours: the time to build the "
             "Star index of the **full graph**, measured by the same program (`G2Ours.sh`, in "
             "the deletion part of `data/buildAllIndex.sh`), one build per dataset.")
    L.append("")
    L.append("The two are directly comparable: `N` (`repeat.txt`) only sets how many query "
             "sets are drawn, and each index is built once whatever `N` is, so the number of "
             "repeats plays no part in this time. What can still differ:")
    L.append("")
    L.append("- **Hardware and compiler:** Xeon Platinum 8581C and gcc 13.3 (ours) against "
             "Xeon E5-2630 v4 and gcc 8.5 (paper).")
    L.append("- **Run-to-run variation:** each of our values comes from a single build.")
    L.append("- **Dataset versions:** where our index is larger than the paper's (see Star "
             "index size), our copy of the graph has more edges, so it takes longer to index.")
    L.append("")
    if args.our_index_unit == "s":
        msg = ("> **Unit correction.** `data/buildAllIndex.sh` divides the program's "
               "timer by 1000 but still writes \"ms\", so the numbers in our `data/*.log` "
               "are seconds; they are multiplied by 1000 here.")
        if seen_build:
            d0 = max(seen_build, key=seen_build.get)
            msg += (" The indexing RAM log confirms it: the %s index build was visible "
                    "for %s, against %s in its log."
                    % (d0, fmt_secs(seen_build[d0]), fmt_secs(our_time[d0] / 1000)))
        L.append(msg)
        L.append("")
    rows = []
    tp = to = 0.0
    for d in ds:
        rows.append((d, fmt_secs(paper_time[d] / 1000 if paper_time[d] else None),
                     fmt_secs(our_time[d] / 1000 if our_time[d] else None),
                     fmt_ratio(r_it[d])))
        tp += (paper_time[d] or 0) / 1000
        to += (our_time[d] or 0) / 1000
    rows.append(("**All datasets**", "**%s**" % fmt_secs(tp), "**%s**" % fmt_secs(to),
                 "**%s**" % fmt_ratio(ratio(to, tp))))
    L.append(md_table(["Dataset", "Paper", "Ours", "Ratio"], rows))
    L.append("")
    if "time" in figs:
        L.append("![indexing time](%s)" % link(figs["time"]))
        L.append("")

    # ---------------- index size
    L.append("## Star index size")
    L.append("")
    L.append("Paper: Table 3, \"Index Size (MB)\", Star column. Ours: size of "
             "`data/<Dataset>.myG` (the index of the full graph), in %s (%s bytes)."
             % (args.size_unit, "1,048,576" if args.size_unit == "MiB" else "1,000,000"))
    L.append("")
    rows = [(d, fmt_num(paper_size[d]), fmt_num(our_size[d]), fmt_ratio(r_is[d])) for d in ds]
    L.append(md_table(["Dataset", "Paper (%s)" % args.size_unit,
                       "Ours (%s)" % args.size_unit, "Ratio"], rows))
    L.append("")
    off = [d for d in ds if r_is[d] and not (0.95 <= r_is[d] <= 1.05)]
    if off:
        L.append("More than 5%% off the paper: **%s**. The index stores the graph, so a "
                 "larger index usually means our copy of the dataset has more edges than "
                 "the one the paper used." % ", ".join(off))
        L.append("")
    if "size" in figs:
        L.append("![index size](%s)" % link(figs["size"]))
        L.append("")

    if copied:
        L.append("## Appendix: our Exp-II chart")
        L.append("")
        L.append("Drawn by the project's `drawFig.py`, in the same style as the paper's "
                 "Fig. 5, for a visual comparison of the phase split.")
        L.append("")
        L.append("![our Exp-II](%s)" % link("ours_Exp-II.jpg"))
        L.append("")

    report = "\n".join(L) + "\n"
    with open(readme_path, "w") as f:
        f.write(report)

    with open(os.path.join(out, "comparison.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["dataset", "insertion_paper_ms", "ours_phase1_ms", "ours_phase2_ms",
                    "insertion_ours_ms", "insertion_ratio",
                    "index_time_paper_ms", "index_time_ours_ms", "index_time_ratio",
                    "index_size_paper_" + args.size_unit, "index_size_ours_" + args.size_unit,
                    "index_size_ratio", "exp2_seconds", "exp2_peak_ram_gb",
                    "genqueries_queries_s", "genqueries_sample_index_s"])
        for d in ds:
            o = ours_e2.get(d, [None, None]) + [None, None]
            w.writerow([d, paper_tot.get(d), o[0], o[1], ours_tot.get(d), r_tot[d],
                        paper_time[d], our_time[d], r_it[d],
                        paper_size[d], our_size[d], r_is[d],
                        e2_by_ds.get(d), e2_peak_ds.get(d),
                        gq.get(d, {}).get("queries_s"), gq.get(d, {}).get("sample_index_s")])

    print(report)
    print("Saved %s, plus comparison.csv and %d figures in %s/"
          % (readme_path, len(figs) + len(copied), out))


if __name__ == "__main__":
    main()