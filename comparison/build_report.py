#!/usr/bin/env python3
"""
build_report.py - compare our reproduction of Star with the paper's results.

Put it in the comparison/ folder and run:
    python3 build_report.py

Only the Star method is compared. Inputs (paths relative to comparison/):
  paper_results/Exp-II.csv        paper: column 1 = Table 3 "Star Insertions" (ms)
  paper_results/Index-Size.csv    paper: Star index size per dataset
  paper_results/<Dataset>.log     paper: "Star indexing time: X ms"
  our_results/Exp-II.csv          ours (final run)
  our_results/*.png               our resource charts (added as an appendix)
  ../reproduce-exp-result/data/<Dataset>.log   our Star indexing time
  ../reproduce-exp-result/data/<Dataset>.myG   our Star index (its size)
  ../reproduce-exp-result/<run>/Exp-II.csv     extra runs (optional chart)

Output (next to this script, in comparison/):
  README.md     the comparison report
  assets/       its figures, the copied charts of our run, and comparison.csv

Options:
  --our-index-unit s|ms   unit of the number in OUR data/*.log (default: s).
                          buildAllIndex.sh divides the timer by 1000 but still
                          writes "ms", so the value is really seconds.
  --size-unit MiB|MB      unit of the paper's "Index Size (MB)" (default: MiB,
                          i.e. 1,048,576 bytes; this is what matches the files).
  --no-extra-runs         leave out the extra runs chart.
  --assets NAME           folder for figures and data (default: assets).
Needs matplotlib (already in the project's .venv).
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
EXTRA_RUNS = [("initial_run_results", "Initial run", 1),
              ("N_5_run", "N = 5 run", 5),
              ("N_10_run", "N = 10 run", 10)]
PAPER_C, OURS_C = "#6b7280", "#2563eb"
PHASE2_PAPER_C, PHASE2_OURS_C = "#d1d5db", "#93c5fd"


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
    """Read a 'dataset,col1,col2' CSV into {dataset: [floats]}, plus header."""
    out, header = {}, []
    if not os.path.isfile(path):
        return out, header
    with open(path, newline="") as f:
        for i, row in enumerate(csv.reader(f)):
            if not row:
                continue
            if i == 0 and not row[0].strip():
                header = [c.strip() for c in row[1:]]
                continue
            vals = []
            for c in row[1:]:
                try:
                    vals.append(float(c))
                except ValueError:
                    vals.append(None)
            out[row[0].strip()] = vals
    return out, header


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


# =================================================================== maths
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


def md_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |",
           "|" + "|".join("---" if i == 0 else "---:" for i in range(len(headers))) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(c) for c in r) + " |")
    return "\n".join(out)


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


def grouped_log_bars(ax, labels, series, ylabel, title, zero_note=True):
    """series: list of (name, values, color). Zeros drawn as hatched stubs."""
    import numpy as np
    n = len(series)
    width = 0.8 / n
    x = np.arange(len(labels))
    allv = [v for _, vals, _ in series for v in vals]
    floor = floor_for_log(allv)
    for i, (name, vals, color) in enumerate(series):
        pos = x - 0.4 + width / 2 + i * width
        heights = [v if (v is not None and v > 0) else floor for v in vals]
        bars = ax.bar(pos, heights, width=width * 0.95, color=color, label=name)
        for b, v in zip(bars, vals):
            if v is None:
                b.set_alpha(0)
            elif v == 0 and zero_note:
                b.set_hatch("///")
                b.set_facecolor("white")
                b.set_edgecolor(color)
    ax.set_yscale("log")
    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=0)
    ax.set_ylabel(ylabel)
    ax.set_title(title, loc="left", fontsize=10)
    ax.grid(axis="y", alpha=0.3, which="both")
    ax.set_axisbelow(True)


def totals(table):
    """{dataset: Phase I + Phase II} from an Exp-II.csv table (ms)."""
    out = {}
    for d, v in table.items():
        a = v[0] if len(v) > 0 else None
        b = v[1] if len(v) > 1 else None
        out[d] = None if (a is None and b is None) else (a or 0.0) + (b or 0.0)
    return out


def fig_exp2(plt, ds, paper_tot, ours_table, path):
    """Top: total insertion time, paper (Table 3) vs ours. Bottom: our phase split."""
    ours_tot = totals(ours_table)
    fig, axes = plt.subplots(2, 1, figsize=(10, 7.4))
    ax = axes[0]
    pv = [paper_tot.get(d) for d in ds]
    ov = [ours_tot.get(d) for d in ds]
    grouped_log_bars(ax, ds, [("Paper (Table 3, Star insertion)", pv, PAPER_C),
                              ("Ours (Phase I + Phase II)", ov, OURS_C)],
                     "time per star insertion (ms, log)",
                     "Exp-II: total Star insertion time (label = ours / paper)")
    for i, (p, o) in enumerate(zip(pv, ov)):
        r = ratio(o, p)
        if r is not None:
            ax.text(i, max(p, o) * 1.6, fmt_ratio(r), ha="center", fontsize=8)
    lo, hi = ax.get_ylim()
    ax.set_ylim(lo, hi * 5)
    ax.legend(frameon=False, loc="upper left", fontsize=8)

    ax = axes[1]
    grouped_log_bars(ax, ds,
                     [("Phase I", [ours_table.get(d, [None, None])[0] for d in ds], OURS_C),
                      ("Phase II", [ours_table.get(d, [None, None])[1] for d in ds],
                       PHASE2_OURS_C)],
                     "time (ms, log)",
                     "Our split between the two phases (the paper gives this only as a "
                     "chart, Fig. 5)")
    ax.legend(frameon=False, loc="upper left", fontsize=8)
    fig.text(0.01, 0.005, "Hatched bar = recorded as 0 (below the 0.001 ms resolution "
             "of the script's output).", fontsize=8, color="#6b7280")
    fig.tight_layout(rect=(0, 0.02, 1, 1))
    fig.savefig(path, dpi=140)
    plt.close(fig)


def fig_exp2_runs(plt, ds, paper_tot, runs, path):
    """Total insertion time: paper vs each of our runs."""
    import numpy as np
    markers = ["o", "s", "^", "D", "v"]
    colors = ["#2563eb", "#f97316", "#16a34a", "#9333ea", "#dc2626"]
    run_tots = [(name, totals(t)) for name, t in runs]
    allv = [v for _, t in run_tots for v in t.values() if v] + \
           [v for v in paper_tot.values() if v]
    floor = floor_for_log(allv)
    fig, ax = plt.subplots(figsize=(10, 4.4))
    x = np.arange(len(ds))
    pv = [paper_tot.get(d) for d in ds]
    ax.scatter(x, [v if v else floor for v in pv], marker="_", s=500, color="black",
               label="Paper (Table 3)", zorder=3, linewidths=2.5)
    off = np.linspace(-0.25, 0.25, len(run_tots)) if len(run_tots) > 1 else [0]
    for i, (name, t) in enumerate(run_tots):
        vals = [t.get(d) for d in ds]
        xs = [xi + off[i] for xi, v in zip(x, vals) if v is not None]
        ys = [v if v else floor for v in vals if v is not None]
        zeros = [v == 0 for v in vals if v is not None]
        ax.scatter(xs, ys, marker=markers[i % 5], s=36, label=name, zorder=4,
                   edgecolors=colors[i % 5],
                   facecolors=["none" if z else colors[i % 5] for z in zeros])
    ax.set_yscale("log")
    ax.set_xticks(x)
    ax.set_xticklabels(ds)
    ax.set_ylabel("time per star insertion (ms, log)")
    ax.set_title("Total Star insertion time: paper vs every run", loc="left", fontsize=10)
    ax.grid(axis="y", alpha=0.3, which="both")
    ax.set_axisbelow(True)
    ax.legend(frameon=False, fontsize=8, ncol=3, loc="upper left")
    fig.text(0.01, 0.005, "Hollow marker = recorded as 0 (below the output resolution).",
             fontsize=8, color="#6b7280")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(path, dpi=140)
    plt.close(fig)


def fig_pair(plt, ds, paper_vals, our_vals, ylabel, title, path, annotate_ratio=True):
    fig, ax = plt.subplots(figsize=(10, 4.2))
    grouped_log_bars(ax, ds, [("Paper", paper_vals, PAPER_C), ("Ours", our_vals, OURS_C)],
                     ylabel, title)
    if annotate_ratio:
        for i, (p, o) in enumerate(zip(paper_vals, our_vals)):
            r = ratio(o, p)
            if r is not None:
                top = max(v for v in (p, o) if v)
                ax.text(i, top * 1.5, fmt_ratio(r), ha="center", fontsize=8,
                        color="#111827")
        ymin, ymax = ax.get_ylim()
        ax.set_ylim(ymin, ymax * 4)
    ax.legend(frameon=False, loc="upper left")
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)


def fig_ratio_overview(plt, ds, metrics, path):
    """metrics: list of (name, {dataset: ratio})."""
    import numpy as np
    colors = ["#2563eb", "#93c5fd", "#f97316", "#16a34a"]
    markers = ["o", "o", "s", "D"]
    fig, ax = plt.subplots(figsize=(9, 0.45 * len(ds) + 1.8))
    y = np.arange(len(ds))[::-1]
    off = np.linspace(-0.27, 0.27, len(metrics))
    allr = [r for _, m in metrics for r in m.values() if r]
    for i, (name, m) in enumerate(metrics):
        ys = [yi + off[i] for yi, d in zip(y, ds) if m.get(d)]
        xs = [m[d] for d in ds if m.get(d)]
        ax.scatter(xs, ys, color=colors[i % 4], marker=markers[i % 4], s=40,
                   label=name, zorder=3)
    ax.axvline(1, color="black", lw=1)
    ax.axvspan(0.8, 1.25, color="#16a34a", alpha=0.08, lw=0)
    ax.set_xscale("log")
    if allr:
        lo, hi = min(allr), max(allr)
        ax.set_xlim(min(lo / 2, 0.5), max(hi * 2, 2))
    ax.set_yticks(y)
    ax.set_yticklabels(ds)
    ax.set_xlabel("ours / paper (log scale)   <- ours lower   |   ours higher ->")
    ax.set_title("How far each result is from the paper (1x = identical; "
                 "green band = within 0.8x-1.25x)", loc="left", fontsize=10)
    ax.grid(axis="x", alpha=0.3, which="both")
    ax.set_axisbelow(True)
    ax.legend(frameon=False, fontsize=8, loc="upper center",
              bbox_to_anchor=(0.5, -0.18), ncol=len(metrics))
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)


# =================================================================== main
def main():
    ap = argparse.ArgumentParser(description="Compare Star results: paper vs ours.")
    ap.add_argument("--our-index-unit", choices=["s", "ms"], default="s")
    ap.add_argument("--size-unit", choices=["MiB", "MB"], default="MiB")
    ap.add_argument("--no-extra-runs", action="store_true")
    ap.add_argument("--assets", default="assets",
                    help="folder (inside comparison/) for figures and data")
    args = ap.parse_args()

    comp, repro = find_dirs()
    out = os.path.join(comp, args.assets)   # figures, copied charts, comparison.csv
    os.makedirs(out, exist_ok=True)
    readme_path = os.path.join(comp, "README.md")

    def link(name):
        """Path of an asset as seen from README.md."""
        return "%s/%s" % (args.assets, name)
    data_dir = os.path.join(repro, "data")
    size_div = 1024.0 * 1024.0 if args.size_unit == "MiB" else 1e6

    # ---------------------------------------------------------------- load
    # paper_results/Exp-II.csv: its first column equals Table 3 "Star Insertions"
    # (total time per star insertion); its second column is Table 3 "Star
    # Deletions", which is not used.
    paper_e2, _ = read_table_csv(os.path.join(comp, "paper_results", "Exp-II.csv"))
    paper_tot = {d: v[0] for d, v in paper_e2.items() if v}
    ours_e2, _ = read_table_csv(os.path.join(comp, "our_results", "Exp-II.csv"))
    ours_tot = totals(ours_e2)
    paper_size_t, _ = read_table_csv(os.path.join(comp, "paper_results", "Index-Size.csv"))
    ds = [d for d in DATASETS if d in paper_e2 or d in ours_e2 or d in paper_size_t]
    ds += [d for d in list(paper_e2) + list(ours_e2) if d not in ds]

    paper_time, our_time, paper_size, our_size, ts_check = {}, {}, {}, {}, {}
    for d in ds:
        paper_time[d] = read_star_time(os.path.join(comp, "paper_results", d + ".log"))
        t = read_star_time(os.path.join(data_dir, d + ".log"))
        our_time[d] = (t * 1000.0 if args.our_index_unit == "s" else t) if t is not None else None
        paper_size[d] = paper_size_t.get(d, [None])[0]
        f = os.path.join(data_dir, d + ".myG")
        our_size[d] = os.path.getsize(f) / size_div if os.path.isfile(f) else None
        fs = os.path.join(data_dir, d + "_sample.myG")
        if os.path.isfile(f) and os.path.isfile(fs):
            gap = os.path.getmtime(f) - os.path.getmtime(fs)
            ts_check[d] = gap if gap > 0 else None

    # settings of the final run, and how many query sets exist
    n_repeat = None
    try:
        with open(os.path.join(repro, "repeat.txt")) as f:
            n_repeat = int(f.read().strip())
    except (OSError, ValueError):
        pass
    qsets = []
    for d in ds:
        qdir = os.path.join(data_dir, d + "_query")
        if os.path.isdir(qdir):
            qsets.append(len([f for f in os.listdir(qdir)
                              if re.match(r"private_\d+\.txt$", f)]))
    n_queries = min(qsets) if qsets else None

    runs, diluted = [], []
    if not args.no_extra_runs:
        for folder, label, n in EXTRA_RUNS:
            t, _ = read_table_csv(os.path.join(repro, folder, "Exp-II.csv"))
            if t:
                if n_queries is not None and n > n_queries:
                    diluted.append((label, n))
                    label += " (invalid*)"
                runs.append((label, t))
    runs.append(("Final run (our_results)", ours_e2))

    # ---------------------------------------------------------------- ratios
    r_tot = {d: ratio(ours_tot.get(d), paper_tot.get(d)) for d in ds}
    r_it = {d: ratio(our_time[d], paper_time[d]) for d in ds}
    r_is = {d: ratio(our_size[d], paper_size[d]) for d in ds}

    # ---------------------------------------------------------------- charts
    figs = {}
    try:
        plt = plt_setup()
        fig_exp2(plt, ds, paper_tot, ours_e2, os.path.join(out, "exp2_comparison.png"))
        figs["exp2"] = "exp2_comparison.png"
        if len(runs) > 1:
            fig_exp2_runs(plt, ds, paper_tot, runs, os.path.join(out, "exp2_all_runs.png"))
            figs["runs"] = "exp2_all_runs.png"
        fig_pair(plt, ds, [paper_time[d] / 1000 if paper_time[d] else None for d in ds],
                 [our_time[d] / 1000 if our_time[d] else None for d in ds],
                 "seconds (log scale)", "Star indexing time (label above bars = ours / paper)",
                 os.path.join(out, "index_time.png"))
        figs["time"] = "index_time.png"
        fig_pair(plt, ds, [paper_size[d] for d in ds], [our_size[d] for d in ds],
                 "%s (log scale)" % args.size_unit,
                 "Star index size (label above bars = ours / paper)",
                 os.path.join(out, "index_size.png"))
        figs["size"] = "index_size.png"
        fig_ratio_overview(plt, ds, [("Exp-II total insertion time", r_tot),
                                     ("Indexing time", r_it), ("Index size", r_is)],
                           os.path.join(out, "ratio_overview.png"))
        figs["ratio"] = "ratio_overview.png"
    except ImportError:
        print("matplotlib not found: activate the .venv to get the charts.")

    copied = []
    for name in ["Exp-II.jpg", "ram_timeline.png", "ram_by_step.png", "disk_usage.png"]:
        src = os.path.join(comp, "our_results", name)
        if os.path.isfile(src):
            shutil.copy2(src, os.path.join(out, "ours_" + name))
            copied.append(name)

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
    L.append(md_table(["Metric", "Typical ratio (geometric mean)", "Lowest", "Highest",
                       "Within 0.8x-1.25x"],
                      [summary_line("Exp-II total insertion time", r_tot),
                       summary_line("Star indexing time", r_it),
                       summary_line("Star index size", r_is)]))
    L.append("")
    if "ratio" in figs:
        L.append("![ratio overview](%s)" % link(figs["ratio"]))
        L.append("")

    # Exp-II
    L.append("## Exp-II: Star insertion time")
    L.append("")
    L.append("The paper shows the Phase I / Phase II split only as a chart (Fig. 5), "
             "without numbers. Its exact numbers are the **total** time per star "
             "insertion, in Table 3 (\"Star Insertions\", Star column). We therefore "
             "compare our **Phase I + Phase II** with that total. In "
             "`paper_results/Exp-II.csv`, the first column holds these Table 3 insertion "
             "times; the second column holds Table 3's *deletion* times and is not used.")
    L.append("")
    rows = []
    for d in ds:
        o = ours_e2.get(d, [None, None])
        rows.append((d, fmt_num(paper_tot.get(d)), fmt_num(o[0]), fmt_num(o[1]),
                     fmt_num(ours_tot.get(d)), fmt_ratio(r_tot[d])))
    L.append(md_table(["Dataset", "Paper total (ms)", "Ours Phase I", "Ours Phase II",
                       "Ours total (ms)", "Ratio"], rows))
    L.append("")
    if "exp2" in figs:
        L.append("![exp2](%s)" % link(figs["exp2"]))
        L.append("")
    L.append("Reading these numbers:")
    L.append("")
    L.append("- The paper averages 100 star insertions per dataset (Section 7). Our final "
             "run averages **%s** (`repeat.txt`), so each of our numbers comes from %s "
             "and can vary a lot from run to run."
             % (n_repeat if n_repeat is not None else "?",
                "a single random star" if n_repeat == 1 else "fewer stars"))
    L.append("- The scripts write times with 3 decimals (0.001 ms = 1 microsecond). Many "
             "of our values are at or near that limit, so they're only accurate to about "
             "±0.001 ms.")
    L.append("- Different hardware (CPU, memory speed) also shifts absolute times.")
    L.append("")
    if "runs" in figs:
        L.append("### All our runs")
        L.append("")
        L.append("Total insertion time of every Exp-II run we made, against the paper "
                 "(black line). Only the final run is used in the tables above.")
        L.append("")
        L.append("![all runs](%s)" % link(figs["runs"]))
        L.append("")
        if diluted:
            L.append("**\\* Invalid runs.** The query folders (`data/<Dataset>_query/`) only "
                     "contain %d query set(s) (`private_1.txt`, `queryN_1.txt`), because "
                     "the queries were generated with `repeat.txt` = %d when the indexes "
                     "were built. The %s run(s) asked for more queries than exist: the "
                     "extra runs found no query file, added nothing to the total, but "
                     "`avgMul.sh` still divided by N. Their averages are therefore about "
                     "1/N of the real value. To run with N > 1, regenerate the queries "
                     "with the new `repeat.txt` first (`randomPs.sh` in "
                     "`data/buildAllIndex.sh`, which `master.sh` runs)."
                     % (n_queries, n_queries, " and ".join("N = %d" % n for _, n in diluted)))
            L.append("")

    # Indexing time
    L.append("## Star indexing time")
    L.append("")
    L.append("Paper: Table 3, \"Indexing Time\", Star column.")
    L.append("")
    if args.our_index_unit == "s":
        L.append("> **Unit correction.** `data/buildAllIndex.sh` divides the program's "
                 "timer by 1000 but still writes \"ms\", so the numbers in our "
                 "`data/*.log` are seconds. They are multiplied by 1000 here. The file "
                 "timestamps confirm this (last column): the time between writing "
                 "`<Dataset>_sample.myG` and `<Dataset>.myG` matches our value in seconds. "
                 "Run with `--our-index-unit ms` to turn the correction off.")
        L.append("")
    rows = []
    for d in ds:
        rows.append((d, fmt_secs(paper_time[d] / 1000 if paper_time[d] else None),
                     fmt_secs(our_time[d] / 1000 if our_time[d] else None),
                     fmt_ratio(r_it[d]), fmt_secs(ts_check.get(d))))
    L.append(md_table(["Dataset", "Paper", "Ours", "Ratio",
                       "Check: gap between index files"], rows))
    L.append("")
    L.append("The timestamp check is approximate: for the first datasets, the original "
             "script also built other methods' indexes between the two files, which "
             "makes the gap longer than the Star build alone.")
    L.append("")
    if "time" in figs:
        L.append("![indexing time](%s)" % link(figs["time"]))
        L.append("")

    # Index size
    L.append("## Star index size")
    L.append("")
    L.append("Paper: Table 3, \"Index Size (MB)\", Star column. Ours: size of "
             "`data/<Dataset>.myG` (the index of the full graph), in %s (%s bytes)."
             % (args.size_unit, "1,048,576" if args.size_unit == "MiB" else "1,000,000"))
    L.append("")
    rows = []
    for d in ds:
        rows.append((d, fmt_num(paper_size[d]), fmt_num(our_size[d]), fmt_ratio(r_is[d])))
    L.append(md_table(["Dataset", "Paper (%s)" % args.size_unit,
                       "Ours (%s)" % args.size_unit, "Ratio"], rows))
    L.append("")
    off = [d for d in ds if r_is[d] and not (0.95 <= r_is[d] <= 1.05)]
    if off:
        L.append("Datasets more than 5%% off the paper: **%s**. Since the index stores the "
                 "graph, a larger index usually means our copy of that dataset has more "
                 "edges than the one the paper used (a different version or different "
                 "preprocessing)." % ", ".join(off))
        L.append("")
    if "size" in figs:
        L.append("![index size](%s)" % link(figs["size"]))
        L.append("")

    # Appendix
    if copied:
        L.append("## Appendix: our run")
        L.append("")
        L.append("These charts come from `our_results/` and have no equivalent with numbers "
                 "in the paper. See `our_results/report.md` for the machine and resource "
                 "details.")
        L.append("")
        titles = {"Exp-II.jpg": "Exp-II as drawn by the project's drawFig.py "
                                "(compare visually with the paper's Fig. 5)",
                  "ram_timeline.png": "RAM over time", "ram_by_step.png": "Peak RAM by step",
                  "disk_usage.png": "Disk usage"}
        for name in copied:
            L.append("**%s**" % titles.get(name, name))
            L.append("")
            L.append("![%s](%s)" % (name, link("ours_" + name)))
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
                    "index_size_ratio"])
        for d in ds:
            o = ours_e2.get(d, [None, None])
            w.writerow([d, paper_tot.get(d), o[0], o[1], ours_tot.get(d), r_tot[d],
                        paper_time[d], our_time[d], r_it[d],
                        paper_size[d], our_size[d], r_is[d]])

    print(report)
    print("Saved %s, plus comparison.csv and %d figures in %s/"
          % (readme_path, len(figs) + len(copied), out))


if __name__ == "__main__":
    main()