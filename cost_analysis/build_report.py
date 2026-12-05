#!/usr/bin/env python3
"""
build_report.py (cost_analysis) - server specs, total resources used, and cost.

Put it in <repo root>/cost_analysis/ and run:
    python3 build_report.py                    # default price: CA$0.595/hour
    python3 build_report.py --price 0.595
    python3 build_report.py --uptime-hours 30  # override the total running time

Earlier boots saved by hand (the journal of a restarted VM may not keep them)
are read from first_boot.csv in this folder:
    boot,start,end,hours[,cost_cad]
    1,2026-12-04 00:47:38,2026-12-04 17:19:48,16.536,9.84
If cost_cad is given it is used as the real cost of that boot; otherwise the
boot is priced at --price. Boots from the journal that overlap a saved boot are
not counted twice.

Writes, in the same folder:
  README.md            the summary
  ram_all_runs.png     RAM over every monitored run (needs matplotlib)
  uptime_by_boot.csv   each boot of the VM, its running time and cost

Where the numbers come from:
  * specs:     Google Cloud metadata server, /proc, lsblk, os-release
  * uptime:    first_boot.csv (saved boots) + the system journal's list of boots
  * RAM:       every ram_log.csv in the repository (from ram_monitor.py), merged
  * disk:      current disk usage, plus the datasets and indexes in data/
  * downloads: "saved [bytes]" lines from wget in master.log / tmux_output.txt
Standard library only; matplotlib is used for the chart if it is installed.
"""

import argparse
import csv
import json
import os
import platform
import re
import shutil
import subprocess
import urllib.request
from collections import OrderedDict
from datetime import datetime

TS_FMT = "%Y-%m-%d %H:%M:%S"
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
REPRO = os.path.join(ROOT, "reproduce-exp-result")


# =================================================================== helpers
def run(cmd):
    try:
        out = subprocess.run(cmd, shell=True, stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL, timeout=120)
        return out.stdout.decode("utf-8", "replace").strip()
    except Exception:
        return ""


def human(n):
    n = float(n)
    for unit in ["B", "KB", "MB", "GB", "TB"]:
        if abs(n) < 1024 or unit == "TB":
            return ("%.0f %s" % (n, unit)) if unit == "B" else ("%.2f %s" % (n, unit))
        n /= 1024.0


def fmt_dur(s):
    s = int(round(s))
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    return "%dh %02dm %02ds" % (h, m, sec)


def md_table(headers, rows, right=None):
    right = right or []
    out = ["| " + " | ".join(headers) + " |",
           "|" + "|".join("---:" if i in right else "---" for i in range(len(headers))) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(c) for c in r) + " |")
    return "\n".join(out)


def gcp(path):
    req = urllib.request.Request("http://metadata.google.internal/computeMetadata/v1/" + path,
                                 headers={"Metadata-Flavor": "Google"})
    try:
        with urllib.request.urlopen(req, timeout=2) as r:
            return r.read().decode().strip()
    except Exception:
        return ""


# =================================================================== specs
def collect_specs():
    s = OrderedDict()
    mt = gcp("instance/machine-type")
    if mt:
        s["Cloud"] = "Google Cloud Compute Engine"
        s["Instance name"] = gcp("instance/name")
        s["Machine type"] = mt.rsplit("/", 1)[-1]
        s["Zone"] = gcp("instance/zone").rsplit("/", 1)[-1]
        s["Provisioning model"] = (gcp("instance/scheduling/provisioning-model")
                                   or "STANDARD")
    cpu = ""
    try:
        with open("/proc/cpuinfo") as f:
            for line in f:
                if line.startswith("model name"):
                    cpu = line.split(":", 1)[1].strip()
                    break
    except OSError:
        pass
    s["CPU"] = cpu or platform.processor() or "unknown"
    s["vCPUs"] = str(os.cpu_count())
    try:
        with open("/proc/meminfo") as f:
            s["RAM"] = "%.1f GB" % (int(f.readline().split()[1]) / 1024.0 / 1024.0)
    except (OSError, ValueError, IndexError):
        pass
    total, _, _ = shutil.disk_usage("/")
    disks = []
    for line in run("lsblk -b -d -o NAME,SIZE,TYPE -n").splitlines():
        p = line.split()
        if len(p) >= 3 and p[2] == "disk" and int(p[1]) > 0:
            disks.append("%s %s" % (p[0], human(int(p[1]))))
    s["Disk"] = ", ".join(disks) or human(total)
    osname = ""
    try:
        with open("/etc/os-release") as f:
            for line in f:
                if line.startswith("PRETTY_NAME="):
                    osname = line.split("=", 1)[1].strip().strip('"')
    except OSError:
        pass
    s["OS"] = osname or platform.platform()
    s["Kernel"] = platform.release()
    s["g++"] = run("g++ --version | head -1") or "not found"
    s["Python (system)"] = run("/usr/bin/python3 --version").replace("Python ", "") or "-"
    venv_py = os.path.join(REPRO, ".venv", "bin", "python3")
    if os.path.exists(venv_py):
        s["Python (experiment .venv)"] = run('"%s" --version' % venv_py).replace("Python ", "")
    return s


# =================================================================== uptime
def boots():
    """List of (start, end) timestamps for every boot, current boot up to now."""
    spans = []
    for prefix in ("sudo -n ", ""):
        out = run(prefix + "journalctl --list-boots -o json --no-pager")
        if out.startswith("["):
            try:
                spans = [(int(b["first_entry"]) / 1e6, int(b["last_entry"]) / 1e6)
                         for b in json.loads(out)]
            except Exception:
                spans = []
        if not spans:
            for line in run(prefix + "journalctl --list-boots --no-pager").splitlines():
                found = re.findall(r"(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)", line)
                if len(found) >= 2:
                    spans.append((datetime.strptime(found[0], TS_FMT).timestamp(),
                                  datetime.strptime(found[1], TS_FMT).timestamp()))
        if spans:
            break
    now = datetime.now().timestamp()
    if spans:
        spans[-1] = (spans[-1][0], now)
        return spans, "system journal (every boot of the VM)"
    try:
        with open("/proc/uptime") as f:
            up = float(f.read().split()[0])
        return [(now - up, now)], "/proc/uptime (current boot only)"
    except (OSError, ValueError):
        return [], "unknown"


def saved_boots(path):
    """Boots saved by hand: [(start_ts, end_ts, cost_or_None)]."""
    out = []
    if not os.path.isfile(path):
        return out
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            try:
                a = datetime.strptime(row["start"].strip(), TS_FMT).timestamp()
                b = datetime.strptime(row["end"].strip(), TS_FMT).timestamp()
            except (KeyError, ValueError, AttributeError):
                continue
            cost = None
            try:
                col = next((k for k in ("cost_cad", "cost", "cost_usd")
                            if (row.get(k) or "").strip()), None)
                if col:
                    cost = float(row[col])
            except ValueError:
                pass
            out.append((a, b, cost))
    return out


def merge_boots(saved, journal, label="system journal"):
    """Saved boots first, then journal boots that don't overlap any saved one.
    Returns [(start, end, cost_or_None, source)] sorted by start."""
    merged = [(a, b, c, "first_boot.csv") for a, b, c in saved]
    for a, b in journal:
        if any(a < sb and b > sa for sa, sb, _ in saved):
            continue  # same boot already recorded in first_boot.csv
        merged.append((a, b, None, label))
    merged.sort(key=lambda x: x[0])
    return merged


# =================================================================== RAM
def find_ram_logs():
    """Every RAM log in the repository (ram_log.csv, index_ram_log.csv, ...)."""
    logs = []
    for dirpath, dirnames, files in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if not d.startswith(".") and d != "cost_analysis"]
        for f in files:
            if f.endswith("ram_log.csv"):
                logs.append(os.path.join(dirpath, f))
    return sorted(logs)


def load_file(path):
    rows = []
    with open(path, newline="") as f:
        for rec in csv.reader(f):
            if not rec or rec[0] == "timestamp":
                continue
            try:
                ts = datetime.strptime(rec[0].strip(), TS_FMT)
                sysgb = float(rec[1])
            except (ValueError, IndexError):
                continue
            try:
                tree = float(rec[2]) if rec[2].strip() else None
            except (ValueError, IndexError):
                tree = None
            rows.append({"ts": ts, "sys": sysgb, "tree": tree,
                         "cmd": rec[5] if len(rec) > 5 else ""})
    rows.sort(key=lambda r: r["ts"])
    return rows


def run_label(path):
    """Readable name of a run from its log's location."""
    rel = os.path.relpath(path, ROOT)
    folder = os.path.basename(os.path.dirname(path))
    fname = os.path.basename(path)
    if fname.startswith("index"):
        return "Index build (incomplete: monitoring started near its end)"
    m = re.match(r"(failed_)?N_(\d+)_run$", folder)
    if m:
        n = int(m.group(2))
        pool = 6 if (n == 100 and not m.group(1)) else 20
        name = "Exp-II, N = %d, pool size = %d" % (n, pool)
        if m.group(1):
            name += " (failed: ran out of RAM)"
        elif n == 100:
            name += " (first valid run)"
        elif n in (5, 10):
            name += " (invalid: only one query set existed)"
        return name
    if folder == "initial_run":
        return ("Initial run: mostly Wise index build + Exp-II, N = 1, pool size = 20 "
                "(monitoring started near the end)")
    if rel.startswith("comparison"):
        return "Exp-II, N = 100, pool size = 6 (final run)"
    return rel


def load_runs(logs):
    """One run per log file; a log whose samples all appear in another is dropped."""
    runs = []
    for p in logs:
        rows = load_file(p)
        if rows:
            runs.append({"path": os.path.relpath(p, ROOT), "name": run_label(p),
                         "rows": rows, "keys": set((r["ts"], r["sys"]) for r in rows)})
    keep = []
    for r in runs:
        dup = False
        for o in runs:
            if o is r or not r["keys"] <= o["keys"]:
                continue
            # r is contained in o: drop r, unless identical and r is the preferred copy
            if r["keys"] == o["keys"]:
                pref = lambda x: (x["path"].startswith("reproduce-exp-result"), x["path"])
                if pref(r) > pref(o):
                    continue
            dup = True
            break
        if not dup:
            keep.append(r)
    keep.sort(key=lambda r: r["rows"][0]["ts"])
    return keep


# =================================================================== disk / network
def du(path):
    out = run("du -sb '%s'" % path.replace("'", "'\\''"))
    try:
        return int(out.split()[0])
    except (ValueError, IndexError):
        return 0


def data_totals():
    d = os.path.join(REPRO, "data")
    tot = {"graphs": 0, "indexes": 0, "queries_and_other": 0}
    if not os.path.isdir(d):
        return tot
    for name in os.listdir(d):
        p = os.path.join(d, name)
        size = du(p) if os.path.isdir(p) else os.path.getsize(p)
        if name.endswith((".myG", ".order", ".truss")):
            tot["indexes"] += size
        elif name.endswith(".txt"):
            tot["graphs"] += size
        else:
            tot["queries_and_other"] += size
    return tot


def downloads():
    """Files downloaded by wget, from saved logs: {filename: bytes}."""
    files = OrderedDict()
    pat = re.compile(r"[\u2018'`\"]?([^\u2018\u2019'`\"\s]+)[\u2019'`\"]? saved \[(\d+)")
    for dirpath, dirnames, fnames in os.walk(ROOT):
        dirnames[:] = [x for x in dirnames if not x.startswith(".") and x != "cost_analysis"]
        for f in fnames:
            if f in ("master.log", "tmux_output.txt") or f.endswith("_output.txt"):
                try:
                    with open(os.path.join(dirpath, f), errors="replace") as fh:
                        for m in pat.finditer(fh.read()):
                            files[os.path.basename(m.group(1))] = int(m.group(2))
                except OSError:
                    pass
    return files


# =================================================================== chart
def chart(runs, total_ram, path):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except Exception:
        return False
    n = len(runs)
    if not n:
        return False
    fig, axes = plt.subplots(n, 1, figsize=(12, 3.1 * n + 0.8), squeeze=False)
    top = max(r["sys"] for run in runs for r in run["rows"])  # same scale on every panel
    for i, run in enumerate(runs):
        ax = axes[i][0]
        rr = run["rows"]
        t0 = rr[0]["ts"]
        # one piece per stretch without long gaps, so a gap is left empty
        pieces, cur = [], []
        for j, r in enumerate(rr):
            if j and (r["ts"] - rr[j - 1]["ts"]).total_seconds() > 600:
                pieces.append(cur)
                cur = []
            cur.append(r)
        pieces.append(cur)
        for piece in pieces:
            xs = [(r["ts"] - t0).total_seconds() / 60.0 for r in piece]
            ys = [r["sys"] for r in piece]
            ax.fill_between(xs, ys, color="#2563eb", alpha=0.25, lw=0)
            ax.plot(xs, ys, color="#2563eb", lw=1.1)
        if total_ram:
            ax.axhline(total_ram, color="#9ca3af", ls="--", lw=1)
        peak = max(rr, key=lambda r: r["sys"])
        dur = (rr[-1]["ts"] - t0).total_seconds()
        ax.set_title("%d. %s" % (i + 1, run["name"]), loc="left", fontsize=12,
                     fontweight="bold", pad=20)
        ax.text(0, 1.02, "%s  |  %s monitored  |  peak %.1f GB  |  %s"
                % (t0.strftime("%Y-%m-%d %H:%M"), fmt_dur(dur), peak["sys"], run["path"]),
                transform=ax.transAxes, fontsize=8.5, color="#4b5563", va="bottom")
        ax.set_ylabel("RAM (GB)")
        ax.set_xlabel("minutes since monitoring started")
        ax.set_xlim(0, max(dur / 60.0, 1))
        ax.set_ylim(0, max(total_ram or 0, top) * 1.08)
        ax.grid(alpha=0.3)
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
    fig.suptitle("Whole-machine RAM in every monitored run (dashed line = machine RAM)",
                 x=0.01, ha="left", fontsize=13, fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 1 - 0.5 / (3.1 * n + 0.8)))
    fig.savefig(path, dpi=130)
    plt.close(fig)
    return True


# =================================================================== main
def main():
    ap = argparse.ArgumentParser(description="Specs, resources used and cost of the VM.")
    ap.add_argument("--price", type=float, default=0.595,
                    help="CAD per hour for boots without a known cost (default 0.595, "
                         "the average rate billed for the first boot)")
    ap.add_argument("--boots-csv", default=os.path.join(HERE, "first_boot.csv"),
                    help="CSV of boots saved by hand (default: first_boot.csv here)")
    ap.add_argument("--uptime-hours", type=float, default=None,
                    help="override the total running time, in hours")
    args = ap.parse_args()

    specs = collect_specs()
    journal, method = boots()
    saved = saved_boots(args.boots_csv)
    allb = merge_boots(saved, journal,
                       "system journal" if "journal" in method else "/proc/uptime")
    if saved:
        method = "`%s` (saved before the restart) + %s" % (os.path.basename(args.boots_csv),
                                                          method)

    def boot_cost(a, b, c):
        return c if c is not None else (b - a) / 3600 * args.price

    if args.uptime_hours is not None:
        total_up = args.uptime_hours * 3600
        cost = total_up / 3600 * args.price
        method = "given with --uptime-hours"
    else:
        total_up = sum(max(0.0, b - a) for a, b, _, _ in allb)
        cost = sum(boot_cost(a, b, c) for a, b, c, _ in allb)
    spans = allb

    with open(os.path.join(HERE, "uptime_by_boot.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["boot", "start", "end", "hours", "cost_cad", "cost_basis", "source"])
        for i, (a, b, c, src) in enumerate(allb):
            w.writerow([i + 1, datetime.fromtimestamp(a).strftime(TS_FMT),
                        datetime.fromtimestamp(b).strftime(TS_FMT),
                        "%.3f" % ((b - a) / 3600), "%.2f" % boot_cost(a, b, c),
                        "billed" if c is not None else "estimated at CA$%.3f/h" % args.price,
                        src])

    logs = find_ram_logs()
    runs = load_runs(logs)
    seen_rows = {}
    for run in runs:
        for r in run["rows"]:
            seen_rows[(r["ts"], r["sys"])] = r
    rows = sorted(seen_rows.values(), key=lambda r: r["ts"])
    m = re.match(r"([\d.]+)", specs.get("RAM", ""))
    total_ram = float(m.group(1)) if m else None
    has_chart = chart(runs, total_ram, os.path.join(HERE, "ram_all_runs.png"))

    fs_total, fs_used, fs_free = shutil.disk_usage("/")
    repo_size = du(ROOT)
    dt = data_totals()
    dl = downloads()

    # ------------------------------------------------------------ README
    L = []
    L.append("# Cost and resource analysis")
    L.append("")
    L.append("Generated %s by `cost_analysis/build_report.py`."
             % datetime.now().strftime("%Y-%m-%d %H:%M"))
    L.append("")
    L.append("## At a glance")
    L.append("")
    glance = [("VM running time", "%s (%d boot%s)" % (fmt_dur(total_up), len(spans),
                                                     "" if len(spans) == 1 else "s")),
              ("Compute cost", "**CA$%.2f** (average CA$%.3f/hour)"
               % (cost, cost / (total_up / 3600) if total_up else 0))]
    if rows:
        glance.append(("Peak RAM used", "%.1f GB%s" % (
            max(r["sys"] for r in rows),
            (" of %.0f GB (%.0f%%)" % (total_ram, 100 * max(r["sys"] for r in rows) / total_ram))
            if total_ram else "")))
    glance.append(("Disk used now", "%s of %s" % (human(fs_used), human(fs_total))))
    if dl:
        glance.append(("Data downloaded (logged)", human(sum(dl.values()))))
    L.append(md_table(["", ""], glance))
    L.append("")

    L.append("## Server")
    L.append("")
    L.append(md_table(["Item", "Value"], list(specs.items())))
    L.append("")

    L.append("## Running time and cost")
    L.append("")
    L.append("Running time comes from %s. Boots with a billed cost use it; the others are "
             "estimated at **CA$%.3f per hour**. All amounts are in Canadian dollars." % (method, args.price))
    L.append("")
    if spans and args.uptime_hours is None:
        brows = []
        for i, (a, b, c, src) in enumerate(spans):
            current = (i == len(spans) - 1 and src != "first_boot.csv")
            brows.append((i + 1, datetime.fromtimestamp(a).strftime(TS_FMT),
                          datetime.fromtimestamp(b).strftime(TS_FMT)
                          + (" (still running)" if current else ""),
                          fmt_dur(b - a), "CA$%.2f" % boot_cost(a, b, c),
                          "billed" if c is not None else "estimated", src))
        brows.append(("**Total**", "", "", "**%s**" % fmt_dur(total_up), "**CA$%.2f**" % cost,
                      "", ""))
        L.append(md_table(["Boot", "Started", "Ended", "Running time", "Cost", "Cost basis",
                           "Source"], brows, right=[3, 4]))
        L.append("")
    L.append("## RAM")
    L.append("")
    if rows:
        sysv = [r["sys"] for r in rows]
        tree = [r["tree"] for r in rows if r["tree"] is not None]
        peak = max(rows, key=lambda r: r["sys"])
        L.append("From %d RAM log(s) written by `ram_monitor.py` (%d samples; logs that "
                 "only repeat another log's samples are counted once). Monitoring did not "
                 "cover the whole running time, so these values describe the monitored "
                 "periods. Pool size = how many insertion processes `avgMul.sh` runs at "
                 "once (`poolSize.txt`)." % (len(runs), len(rows)))
        L.append("")
        stats = [("Whole system", "%.2f" % (sum(sysv) / len(sysv)), "%.2f" % min(sysv),
                  "%.2f" % max(sysv))]
        if tree:
            stats.append(("Experiment processes (master.sh and children)",
                          "%.2f" % (sum(tree) / len(tree)), "%.2f" % min(tree),
                          "%.2f" % max(tree)))
        L.append(md_table(["GB", "Average", "Lowest", "Highest"], stats, right=[1, 2, 3]))
        L.append("")
        L.append("Highest RAM at %s, while running: `%s`"
                 % (peak["ts"].strftime(TS_FMT), (peak["cmd"] or "-")[:120]))
        L.append("")
        rrows = []
        for i, run in enumerate(runs):
            rr = run["rows"]
            rrows.append(("%d. %s" % (i + 1, run["name"]), rr[0]["ts"].strftime(TS_FMT),
                          fmt_dur((rr[-1]["ts"] - rr[0]["ts"]).total_seconds()),
                          "%.1f" % max(r["sys"] for r in rr), "`%s`" % run["path"]))
        L.append(md_table(["Run", "Monitoring started", "Monitored for", "Peak GB", "Log file"],
                          rrows, right=[3]))
        L.append("")
        if any(os.path.basename(r["path"]).startswith("index")
               or os.path.basename(os.path.dirname(r["path"])) == "initial_run" for r in runs):
            L.append("> **Warning:** the index build (mostly Wise) was only monitored near "
                     "its end, so its "
                     "log is incomplete. Its peak is the highest value seen in that window, "
                     "and the real peak of the whole build may have been higher.")
            L.append("")
        if has_chart:
            L.append("![RAM in every run](ram_all_runs.png)")
            L.append("")
    else:
        L.append("No `ram_log.csv` found in the repository.")
        L.append("")

    L.append("## Disk")
    L.append("")
    L.append(md_table(["", "Size"], [
        ("Disk used now (whole VM)", "%s of %s (%.0f%%)" % (human(fs_used), human(fs_total),
                                                           100.0 * fs_used / fs_total)),
        ("Repository folder", human(repo_size)),
        ("Graph files (`data/*.txt`)", human(dt["graphs"])),
        ("Index files (`data/*.myG`, `.order`, `.truss`)", human(dt["indexes"])),
        ("Queries and other files in `data/`", human(dt["queries_and_other"])),
    ]))
    L.append("")
    L.append("Measured when this file was generated; temporary files deleted during the run "
             "(compressed downloads, `temp.txt`) are not included.")
    L.append("")

    if dl:
        L.append("## Downloads")
        L.append("")
        L.append("Files that `wget` reported as saved in the logs kept in the repository. "
                 "The datasets were downloaded more than once (the repository was reset), "
                 "and not every attempt was logged, so the real total is higher.")
        L.append("")
        L.append(md_table(["File", "Size"], [(k, human(v)) for k, v in dl.items()]
                          + [("**Total**", "**%s**" % human(sum(dl.values())))], right=[1]))
        L.append("")

    text = "\n".join(L) + "\n"
    with open(os.path.join(HERE, "README.md"), "w") as f:
        f.write(text)
    print(text)
    print("Saved README.md%s and uptime_by_boot.csv in %s"
          % (", ram_all_runs.png" if has_chart else "", HERE))


if __name__ == "__main__":
    main()