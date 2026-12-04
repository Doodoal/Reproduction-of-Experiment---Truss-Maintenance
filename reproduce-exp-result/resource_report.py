#!/usr/bin/env python3
"""
resource_report.py - one report on the experiment's setup and resource usage.

Combines:
  1. Machine specs  (GCP machine type/zone, CPU, RAM, OS, disk, compiler, Python)
  2. Disk usage     (filesystem totals, repo folders, every dataset and index file)
  3. RAM usage      (from ram_log.csv written by ram_monitor.py; concatenated
                     logs from several runs are fine: repeated header lines,
                     duplicate rows and gaps between runs are handled)

Output (in --out, default ./resource_report/):
  report.md              the full report, readable on GitHub / VS Code
  ram_timeline.png       RAM over time, one panel per run      (needs matplotlib)
  ram_by_step.png        peak RAM per experiment step/dataset  (needs matplotlib)
  ram_samples_clean.csv  the merged, de-duplicated samples

Usage (from the reproduce-exp-result folder):
    python3 resource_report.py
    python3 resource_report.py --csv ram_log.csv --repo . --out resource_report
Standard library only; matplotlib is used for the charts if it is installed.
"""

import argparse
import csv
import os
import platform
import re
import shutil
import statistics
import subprocess
import sys
import urllib.request
from collections import OrderedDict
from datetime import datetime

DATASETS = ["Deezer", "Amazon", "DBLP", "Skitter", "Patents",
            "Pokec", "LJ", "Orkut", "Wise"]
TS_FMT = "%Y-%m-%d %H:%M:%S"


# ======================================================================= helpers
def run(cmd):
    """Run a shell command, return stripped stdout or '' on failure."""
    try:
        out = subprocess.run(cmd, shell=True, stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL, timeout=120)
        return out.stdout.decode("utf-8", "replace").strip()
    except Exception:
        return ""


def human(nbytes):
    n = float(nbytes)
    for unit in ["B", "KB", "MB", "GB", "TB"]:
        if abs(n) < 1024 or unit == "TB":
            return ("%.0f %s" % (n, unit)) if unit == "B" else ("%.2f %s" % (n, unit))
        n /= 1024.0


def fmt_dur(seconds):
    seconds = int(round(seconds))
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return "%dh %02dm %02ds" % (h, m, s)


def gcp_metadata(path):
    """Read a value from the GCE metadata server ('' when not on GCP)."""
    req = urllib.request.Request(
        "http://metadata.google.internal/computeMetadata/v1/" + path,
        headers={"Metadata-Flavor": "Google"})
    try:
        with urllib.request.urlopen(req, timeout=2) as r:
            return r.read().decode().strip()
    except Exception:
        return ""


def md_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |",
           "|" + "|".join("---" for _ in headers) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(c) for c in r) + " |")
    return "\n".join(out)


# ======================================================================= 1. specs
def collect_specs():
    specs = OrderedDict()
    mt = gcp_metadata("instance/machine-type")
    zone = gcp_metadata("instance/zone")
    if mt:
        specs["Cloud"] = "Google Cloud Compute Engine"
        specs["Machine type"] = mt.rsplit("/", 1)[-1]
        specs["Zone"] = zone.rsplit("/", 1)[-1]
        specs["Provisioning"] = gcp_metadata("instance/scheduling/provisioning-model") or "STANDARD"
    cpu_model = ""
    try:
        with open("/proc/cpuinfo") as f:
            for line in f:
                if line.startswith("model name"):
                    cpu_model = line.split(":", 1)[1].strip()
                    break
    except OSError:
        pass
    specs["CPU"] = cpu_model or platform.processor() or "unknown"
    specs["vCPUs"] = str(os.cpu_count())
    try:
        with open("/proc/meminfo") as f:
            total_kb = int(f.readline().split()[1])
        specs["RAM (total)"] = "%.1f GB" % (total_kb / 1024.0 / 1024.0)
    except (OSError, ValueError, IndexError):
        pass
    os_name = ""
    try:
        with open("/etc/os-release") as f:
            for line in f:
                if line.startswith("PRETTY_NAME="):
                    os_name = line.split("=", 1)[1].strip().strip('"')
    except OSError:
        pass
    specs["OS"] = os_name or platform.platform()
    specs["Kernel"] = platform.release()
    specs["g++"] = run("g++ --version | head -1") or "not found"
    specs["Python (this script)"] = sys.version.split()[0]
    sys_py = run("/usr/bin/python3 --version")
    if sys_py:
        specs["Python (system)"] = sys_py.replace("Python ", "")
    return specs


def machine_uptime():
    """Total running time of this VM across all boots.

    Uses the boot list in the system journal (each boot's first and last log
    entry), which covers every stop/start since the VM was created. Falls back
    to /proc/uptime (current boot only). Returns dict or None.
    """
    def from_json(out):
        import json
        boots = json.loads(out)
        spans = []
        for b in boots:
            first = int(b["first_entry"]) / 1e6
            last = int(b["last_entry"]) / 1e6
            spans.append((first, last))
        return spans

    def from_text(out):
        pat = re.compile(r"(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)")
        spans = []
        for line in out.splitlines():
            found = pat.findall(line)
            if len(found) >= 2:
                a = datetime.strptime(found[0], TS_FMT).timestamp()
                b = datetime.strptime(found[1], TS_FMT).timestamp()
                spans.append((a, b))
        return spans

    spans = []
    for prefix in ("sudo -n ", ""):
        out = run(prefix + "journalctl --list-boots -o json --no-pager")
        if out.startswith("["):
            try:
                spans = from_json(out)
            except Exception:
                spans = []
        if not spans:
            spans = from_text(run(prefix + "journalctl --list-boots --no-pager"))
        if spans:
            break

    try:
        with open("/proc/uptime") as f:
            current = float(f.read().split()[0])
    except (OSError, ValueError):
        current = None

    if spans:
        # the current boot is still running: count it up to now
        now = datetime.now().timestamp()
        first, _ = spans[-1]
        spans[-1] = (first, now)
        total = sum(max(0.0, b - a) for a, b in spans)
        return {"total": total, "boots": len(spans),
                "first_boot": datetime.fromtimestamp(spans[0][0]),
                "current": current, "method": "system journal (all boots)"}
    if current is not None:
        return {"total": current, "boots": 1,
                "first_boot": datetime.fromtimestamp(datetime.now().timestamp() - current),
                "current": current, "method": "/proc/uptime (current boot only)"}
    return None


def collect_disks():
    rows = []
    out = run("lsblk -b -d -o NAME,SIZE,TYPE,MODEL -n")
    for line in out.splitlines():
        parts = line.split(None, 3)
        if len(parts) >= 3 and parts[2] == "disk" and int(parts[1]) > 0:
            rows.append([parts[0], human(int(parts[1])),
                         parts[3].strip() if len(parts) > 3 else ""])
    return rows


# ======================================================================= 2. disk
def du_bytes(path):
    out = run("du -sb %s" % shlex_quote(path))
    try:
        return int(out.split()[0])
    except (ValueError, IndexError):
        return 0


def shlex_quote(s):
    return "'" + s.replace("'", "'\\''") + "'"


def collect_disk_usage(repo):
    info = OrderedDict()
    total, used, free = shutil.disk_usage("/")
    info["fs"] = (total, used, free)
    info["repo_total"] = du_bytes(repo)
    subdirs = []
    for name in sorted(os.listdir(repo)):
        p = os.path.join(repo, name)
        if os.path.isdir(p) and not os.path.islink(p):
            subdirs.append((name, du_bytes(p)))
    subdirs.sort(key=lambda x: x[1], reverse=True)
    info["subdirs"] = subdirs
    data_dir = os.path.join(repo, "data")
    per_ds = []
    if os.path.isdir(data_dir):
        files = os.listdir(data_dir)
        for ds in DATASETS:
            graph = os.path.join(data_dir, ds + ".txt")
            gsize = os.path.getsize(graph) if os.path.isfile(graph) else None
            related = 0
            for fname in files:
                p = os.path.join(data_dir, fname)
                if fname.startswith(ds) and fname != ds + ".txt":
                    related += du_bytes(p) if os.path.isdir(p) else os.path.getsize(p)
            per_ds.append((ds, gsize, related))
    info["datasets"] = per_ds
    return info


# ======================================================================= 3. RAM
def classify(cmd):
    """Map a command line to (step, dataset)."""
    c = cmd or ""
    ds = ""
    for name in DATASETS:
        if re.search(r"(^|[\s/])%s([._\s]|$)" % re.escape(name), c):
            ds = name
            break
    if "randomPMulNode" in c:
        step = "query generation (randomPMulNode.py)"
    elif "index.out" in c:
        step = "star index build (index.out)"
    elif "ballsIns" in c:
        step = "insertion experiment (ballsIns.out)"
    elif "ballDel" in c:
        step = "deletion experiment (ballDel.out)"
    elif "star.out" in c:
        step = "star (star.out)"
    elif "filter.py" in c:
        step = "dataset filtering (filter.py)"
    elif re.search(r"\b(wget|gzip|tar|unzip|sed|grep|cat)\b", c):
        step = "download / unpack"
    elif re.search(r"\b(g\+\+|cc1plus|make|ld)\b", c):
        step = "compile"
    elif "drawFig" in c:
        step = "plotting (drawFig.py)"
    elif not c:
        step = "(idle / none)"
    else:
        exe = os.path.basename(c.split()[0])
        if exe.startswith("python") and len(c.split()) > 1:
            exe = os.path.basename(c.split()[1])
        step = "other (%s)" % exe
    return step, ds


def load_samples(path):
    """Read a (possibly concatenated) ram_log.csv; return sorted unique rows."""
    rows, seen = [], set()
    with open(path, newline="") as f:
        for rec in csv.reader(f):
            if not rec or rec[0] == "timestamp":
                continue  # blank line or a repeated header from concatenation
            try:
                ts = datetime.strptime(rec[0].strip(), TS_FMT)
                sys_gb = float(rec[1])
            except (ValueError, IndexError):
                continue
            key = tuple(rec)
            if key in seen:
                continue  # duplicate row (same sample saved twice)
            seen.add(key)

            def num(i):
                try:
                    return float(rec[i]) if rec[i].strip() != "" else None
                except (ValueError, IndexError):
                    return None
            rows.append({
                "ts": ts, "sys": sys_gb, "tree": num(2),
                "nproc": int(num(3) or 0), "big_gb": num(4) or 0.0,
                "big_cmd": rec[5] if len(rec) > 5 else "",
            })
    rows.sort(key=lambda r: r["ts"])
    return rows


def split_runs(rows):
    """Split samples into runs wherever the time gap is much larger than usual."""
    if not rows:
        return [], 0.0
    gaps = [(b["ts"] - a["ts"]).total_seconds() for a, b in zip(rows, rows[1:])]
    gaps_pos = [g for g in gaps if g > 0]
    interval = statistics.median(gaps_pos) if gaps_pos else 5.0
    limit = max(60.0, 10 * interval)
    runs, cur = [], [rows[0]]
    for g, r in zip(gaps, rows[1:]):
        if g > limit:
            runs.append(cur)
            cur = []
        cur.append(r)
    runs.append(cur)
    return runs, interval


def summarize(values):
    vals = [v for v in values if v is not None]
    if not vals:
        return None
    return {"avg": sum(vals) / len(vals), "min": min(vals), "max": max(vals),
            "p95": sorted(vals)[int(0.95 * (len(vals) - 1))]}


def analyze_ram(rows, interval):
    by_step, by_step_ds = OrderedDict(), OrderedDict()
    for r in rows:
        step, ds = classify(r["big_cmd"])
        for table, key in ((by_step, step), (by_step_ds, (step, ds or "-"))):
            d = table.setdefault(key, {"peak": 0.0, "peak_at": None, "n": 0,
                                       "sum": 0.0, "cmd": ""})
            d["n"] += 1
            d["sum"] += r["big_gb"]
            if r["big_gb"] >= d["peak"]:
                d["peak"], d["peak_at"], d["cmd"] = r["big_gb"], r["ts"], r["big_cmd"]
    return by_step, by_step_ds


# ======================================================================= charts
def make_charts(runs, by_step_ds, total_ram_gb, outdir):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except Exception:
        return []
    made = []
    n = len(runs)
    fig, axes = plt.subplots(n, 1, figsize=(11, 3.2 * n), squeeze=False)
    for i, rr in enumerate(runs):
        ax = axes[i][0]
        t0 = rr[0]["ts"]
        hrs = [(r["ts"] - t0).total_seconds() / 3600.0 for r in rr]
        ax.plot(hrs, [r["sys"] for r in rr], color="#2563eb", lw=1.2,
                label="whole system")
        ax.plot(hrs, [r["tree"] if r["tree"] is not None else float("nan") for r in rr],
                color="#f97316", lw=1.0, label="master.sh + children")
        if total_ram_gb:
            ax.axhline(total_ram_gb, color="#9ca3af", ls="--", lw=1,
                       label="machine RAM (%.0f GB)" % total_ram_gb)
        ax.set_title("Run %d: started %s, %s" % (
            i + 1, t0.strftime("%Y-%m-%d %H:%M"),
            fmt_dur((rr[-1]["ts"] - t0).total_seconds())), fontsize=10, loc="left")
        ax.set_ylabel("RAM (GB)")
        ax.set_ylim(bottom=0)
        ax.grid(alpha=0.3)
        if i == 0:
            ax.legend(loc="upper left", fontsize=8, frameon=False)
    axes[-1][0].set_xlabel("hours since run start")
    fig.tight_layout()
    p = os.path.join(outdir, "ram_timeline.png")
    fig.savefig(p, dpi=130)
    plt.close(fig)
    made.append("ram_timeline.png")

    items = [(k, v) for k, v in by_step_ds.items() if v["peak"] > 0.01]
    items.sort(key=lambda kv: kv[1]["peak"])
    if items:
        labels = ["%s%s" % (k[0].split(" (")[0], "" if k[1] == "-" else " - " + k[1])
                  for k, _ in items]
        fig, ax = plt.subplots(figsize=(10, 0.35 * len(items) + 1.2))
        ax.barh(labels, [v["peak"] for _, v in items], color="#2563eb")
        for y, (_, v) in enumerate(items):
            ax.text(v["peak"], y, " %.2f GB" % v["peak"], va="center", fontsize=8)
        ax.set_xlabel("peak RAM of the largest process (GB)")
        ax.set_title("Peak RAM by step and dataset", fontsize=10, loc="left")
        ax.grid(axis="x", alpha=0.3)
        fig.tight_layout()
        fig.savefig(os.path.join(outdir, "ram_by_step.png"), dpi=130)
        plt.close(fig)
        made.append("ram_by_step.png")
    return made


def make_disk_chart(disk, outdir):
    """One figure: filesystem usage, repo folders, and per-dataset sizes."""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except Exception:
        return []
    GB = 1024.0 ** 3
    total, used, free = disk["fs"]
    repo = disk["repo_total"]
    folders = [(n, s) for n, s in disk["subdirs"] if s > 0][:10]
    datasets = [(d, g or 0, r) for d, g, r in disk["datasets"] if (g or 0) + r > 0]

    panels = 1 + (1 if folders else 0) + (1 if datasets else 0)
    heights = [1.1]
    if folders:
        heights.append(0.35 * len(folders) + 0.8)
    if datasets:
        heights.append(0.38 * len(datasets) + 0.9)
    fig, axes = plt.subplots(panels, 1, figsize=(10, sum(heights) + 1.2),
                             gridspec_kw={"height_ratios": heights}, squeeze=False)
    axes = [a[0] for a in axes]

    # panel 1: root filesystem
    ax = axes[0]
    other = max(0, used - repo)
    reserved = max(0, total - used - free)
    parts = [(repo, "this repository", "#2563eb"),
             (other, "OS, packages, everything else", "#93c5fd"),
             (free, "free", "#e5e7eb")]
    if reserved > 0.01 * total:
        parts.append((reserved, "reserved by the filesystem", "#d1d5db"))
    left = 0.0
    for size, label, color in parts:
        ax.barh([0], [size / GB], left=[left], color=color,
                label="%s: %.1f GB" % (label, size / GB))
        left += size / GB
    ax.set_xlim(0, total / GB)
    ax.set_yticks([])
    ax.set_title("Root disk (GB): %.1f of %.1f GB used (%.0f%%)"
                 % (used / GB, total / GB, 100.0 * used / total), fontsize=10, loc="left")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.35), ncol=len(parts),
              fontsize=8, frameon=False)

    i = 1
    if folders:
        ax = axes[i]
        i += 1
        names = [n for n, _ in folders][::-1]
        sizes = [s / GB for _, s in folders][::-1]
        ax.barh(names, sizes, color="#2563eb")
        for y, s in enumerate(sizes):
            ax.text(s, y, " %s" % human(s * GB), va="center", fontsize=8)
        ax.set_xlabel("GB")
        ax.set_title("Repository folders", fontsize=10, loc="left")
        ax.grid(axis="x", alpha=0.3)
        ax.set_xlim(0, max(sizes) * 1.2 if sizes else 1)

    if datasets:
        ax = axes[i]
        datasets.sort(key=lambda x: x[1] + x[2])
        names = [d for d, _, _ in datasets]
        g = [x[1] / GB for x in datasets]
        r = [x[2] / GB for x in datasets]
        ax.barh(names, g, color="#2563eb", label="graph file (.txt)")
        ax.barh(names, r, left=g, color="#f97316",
                label="generated (samples, queries, indexes)")
        for y, (a, b) in enumerate(zip(g, r)):
            ax.text(a + b, y, " %s" % human((a + b) * GB), va="center", fontsize=8)
        ax.set_xlabel("GB")
        ax.set_title("Datasets in data/", fontsize=10, loc="left")
        ax.grid(axis="x", alpha=0.3)
        ax.set_xlim(0, max(a + b for a, b in zip(g, r)) * 1.2)
        ax.legend(loc="lower right", fontsize=8, frameon=False)

    fig.tight_layout()
    fig.savefig(os.path.join(outdir, "disk_usage.png"), dpi=130)
    plt.close(fig)
    return ["disk_usage.png"]


# ======================================================================= report
def main():
    ap = argparse.ArgumentParser(description="Report the experiment's setup and resource usage.")
    ap.add_argument("--csv", default="ram_log.csv", help="RAM log (concatenated is fine)")
    ap.add_argument("--repo", default=".", help="reproduce-exp-result folder")
    ap.add_argument("--out", default="resource_report", help="output folder")
    ap.add_argument("--price", type=float, default=None,
                    help="optional on-demand price in USD/hour, to estimate cost")
    ap.add_argument("--uptime-hours", type=float, default=None,
                    help="override the VM's total running time (hours) used for cost")
    args = ap.parse_args()
    repo = os.path.abspath(args.repo)
    os.makedirs(args.out, exist_ok=True)

    specs = collect_specs()
    up = machine_uptime()
    if args.uptime_hours is not None:
        up = {"total": args.uptime_hours * 3600.0, "boots": None, "first_boot": None,
              "current": None, "method": "given with --uptime-hours"}
    if up:
        specs["Total VM running time"] = "%s (%s%s)" % (
            fmt_dur(up["total"]), up["method"],
            ", %d boot(s)" % up["boots"] if up["boots"] else "")
        if up["first_boot"]:
            specs["First boot"] = up["first_boot"].strftime(TS_FMT)
    disks = collect_disks()
    disk = collect_disk_usage(repo)

    rows = load_samples(args.csv) if os.path.isfile(args.csv) else []
    runs, interval = split_runs(rows)
    by_step, by_step_ds = analyze_ram(rows, interval)
    total_ram_gb = None
    m = re.match(r"([\d.]+)", specs.get("RAM (total)", ""))
    if m:
        total_ram_gb = float(m.group(1))
    charts = make_charts(runs, by_step_ds, total_ram_gb, args.out) if rows else []
    disk_charts = make_disk_chart(disk, args.out)
    charts = disk_charts + charts

    with open(os.path.join(args.out, "ram_samples_clean.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["run", "timestamp", "system_used_gb", "tree_rss_gb",
                    "n_processes", "biggest_process_gb", "step", "dataset",
                    "biggest_process"])
        for i, rr in enumerate(runs):
            for r in rr:
                step, ds = classify(r["big_cmd"])
                w.writerow([i + 1, r["ts"].strftime(TS_FMT), r["sys"],
                            "" if r["tree"] is None else r["tree"], r["nproc"],
                            r["big_gb"], step, ds, r["big_cmd"]])

    L = []
    L.append("# Experiment resource report")
    L.append("")
    L.append("Generated %s on `%s` for `%s`." % (
        datetime.now().strftime(TS_FMT), platform.node(), repo))
    L.append("")

    # ---- setup
    L.append("## 1. Machine")
    L.append("")
    L.append(md_table(["Item", "Value"], list(specs.items())))
    L.append("")
    if disks:
        L.append("Disks:")
        L.append("")
        L.append(md_table(["Device", "Size", "Model"], disks))
        L.append("")

    # ---- disk
    total, used, free = disk["fs"]
    L.append("## 2. Disk usage")
    L.append("")
    L.append("Root filesystem: **%s used** of %s (%.0f%%), %s free. "
             "Measured when this report was generated, not the peak during the run."
             % (human(used), human(total), 100.0 * used / total, human(free)))
    L.append("")
    L.append("Repository folder: **%s**" % human(disk["repo_total"]))
    L.append("")
    if disk["subdirs"]:
        L.append(md_table(["Folder", "Size"],
                          [(n, human(s)) for n, s in disk["subdirs"] if s > 0]))
        L.append("")
    if disk["datasets"]:
        L.append("Datasets (`data/`): graph file and everything generated from it "
                 "(samples, queries, indexes, logs):")
        L.append("")
        rows_ds = []
        tg = tr = 0
        for ds, g, rel in disk["datasets"]:
            rows_ds.append((ds, human(g) if g is not None else "missing", human(rel)))
            tg += g or 0
            tr += rel
        rows_ds.append(("**Total**", "**%s**" % human(tg), "**%s**" % human(tr)))
        L.append(md_table(["Dataset", "Graph file (.txt)", "Generated files"], rows_ds))
        L.append("")
    for c in disk_charts:
        L.append("![%s](%s)" % (c, c))
        L.append("")

    # ---- RAM
    L.append("## 3. RAM usage")
    L.append("")
    if not rows:
        L.append("No RAM samples found in `%s`." % args.csv)
    else:
        span = sum((rr[-1]["ts"] - rr[0]["ts"]).total_seconds() for rr in runs)
        L.append("%d samples (about every %.0f s) in %d monitored window(s), "
                 "%s of monitoring in total."
                 % (len(rows), interval, len(runs), fmt_dur(span)))
        L.append("")
        early_steps = ("compile", "download / unpack", "(idle / none)")
        late = [i + 1 for i, rr in enumerate(runs)
                if rr[0]["tree"] is not None
                and classify(rr[0]["big_cmd"])[0] not in early_steps]
        if late:
            L.append("Monitoring started while master.sh was already running in window(s) %s, "
                     "so the earlier part of those runs was not recorded. Durations below "
                     "cover the monitored time only, not the full experiment; peak values "
                     "are still valid for the steps that were monitored."
                     % ", ".join(str(i) for i in late))
            L.append("")
        s = summarize(r["sys"] for r in rows)
        t = summarize(r["tree"] for r in rows)
        peak_sys = max(rows, key=lambda r: r["sys"])
        stat_rows = [("Whole system (like `free`)", "%.2f" % s["avg"], "%.2f" % s["min"],
                      "%.2f" % s["p95"], "%.2f" % s["max"],
                      peak_sys["ts"].strftime(TS_FMT))]
        if t:
            peak_tree = max((r for r in rows if r["tree"] is not None),
                            key=lambda r: r["tree"])
            stat_rows.append(("master.sh + children (sum of RSS)", "%.2f" % t["avg"],
                              "%.2f" % t["min"], "%.2f" % t["p95"], "%.2f" % t["max"],
                              peak_tree["ts"].strftime(TS_FMT)))
        L.append(md_table(["Overall (GB)", "Average", "Lowest", "95th pct", "Highest",
                           "Peak at"], stat_rows))
        L.append("")
        if total_ram_gb:
            L.append("Peak use was **%.0f%%** of the machine's %.0f GB."
                     % (100.0 * s["max"] / total_ram_gb, total_ram_gb))
            L.append("")

        L.append("### Per run")
        L.append("")
        run_rows = []
        for i, rr in enumerate(runs):
            rs = summarize(r["sys"] for r in rr)
            rt = summarize(r["tree"] for r in rr)
            dur = (rr[-1]["ts"] - rr[0]["ts"]).total_seconds()
            run_rows.append((i + 1, rr[0]["ts"].strftime(TS_FMT),
                             rr[-1]["ts"].strftime(TS_FMT), fmt_dur(dur),
                             "%.2f" % rs["avg"], "%.2f" % rs["max"],
                             "%.2f" % rt["max"] if rt else "-"))
        L.append(md_table(["Run", "Start", "End", "Duration", "System avg GB",
                           "System peak GB", "master.sh peak GB"], run_rows))
        L.append("")

        L.append("### By step")
        L.append("")
        L.append("Based on the largest process in each sample. \"Time\" is roughly how "
                 "long that step was the main RAM user.")
        L.append("")
        step_rows = []
        for k, v in sorted(by_step.items(), key=lambda kv: kv[1]["peak"], reverse=True):
            step_rows.append((k, "%.2f" % v["peak"], "%.2f" % (v["sum"] / v["n"]),
                              fmt_dur(v["n"] * interval),
                              v["peak_at"].strftime(TS_FMT)))
        L.append(md_table(["Step", "Peak GB", "Avg GB", "Time", "Peak at"], step_rows))
        L.append("")

        L.append("### By step and dataset")
        L.append("")
        sd_rows = []
        for (step, ds), v in sorted(by_step_ds.items(),
                                    key=lambda kv: kv[1]["peak"], reverse=True):
            if v["peak"] < 0.01:
                continue
            sd_rows.append((step, ds, "%.2f" % v["peak"], fmt_dur(v["n"] * interval),
                            "`%s`" % (v["cmd"][:90] + ("..." if len(v["cmd"]) > 90 else ""))))
        L.append(md_table(["Step", "Dataset", "Peak GB", "Time", "Command at peak"], sd_rows))
        L.append("")
        for c in charts:
            if c not in disk_charts:
                L.append("![%s](%s)" % (c, c))
                L.append("")

    if args.price:
        L.append("## 4. Cost estimate")
        L.append("")
        if up:
            hours = up["total"] / 3600.0
            L.append("Total VM running time %s x $%.4f/h = **$%.2f** for compute."
                     % (fmt_dur(up["total"]), args.price, hours * args.price))
            L.append("")
            L.append("This counts every hour the VM was running (setup, downloads, failed "
                     "attempts and idle time included), which is what Google bills. It "
                     "runs up to the moment this report was generated, so the final bill "
                     "grows until the VM is stopped. Disk storage and any free-trial "
                     "credits are not included.")
        else:
            L.append("Could not determine the VM's running time; rerun with "
                     "`--uptime-hours N`.")
        L.append("")

    L.append("## Notes")
    L.append("")
    L.append("- RAM was sampled by `ram_monitor.py`; short spikes between samples can be missed.")
    L.append("- \"master.sh + children\" adds up each process's RSS; shared memory can be "
             "counted twice, so it may slightly exceed real use. The whole-system figure "
             "is MemTotal - MemAvailable.")
    L.append("- Steps and datasets are inferred from the command line of the largest process.")
    L.append("- Gaps longer than %.0f s between samples are treated as separate runs."
             % max(60.0, 10 * interval))

    report = "\n".join(L) + "\n"
    with open(os.path.join(args.out, "report.md"), "w") as f:
        f.write(report)
    print(report)
    print("Saved to %s/ (report.md%s, ram_samples_clean.csv)"
          % (args.out, "".join(", " + c for c in charts)))


if __name__ == "__main__":
    main()