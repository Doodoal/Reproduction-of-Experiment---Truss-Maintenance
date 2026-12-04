#!/usr/bin/env python3
"""
build_cost_readme.py - server specs, total resources used, and estimated cost.

Put it in <repo root>/cost_analysis/ and run:
    python3 build_cost_readme.py               # default price: $2.10/hour
    python3 build_cost_readme.py --price 2.10
    python3 build_cost_readme.py --uptime-hours 30   # if running time can't be read

Writes, in the same folder:
  report.md            the summary
  ram_all_runs.png     RAM over every monitored run (needs matplotlib)
  uptime_by_boot.csv   each boot of the VM, its running time and cost

Where the numbers come from:
  * specs:     Google Cloud metadata server, /proc, lsblk, os-release
  * uptime:    the system journal's list of boots (every start/stop of the VM)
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


# =================================================================== RAM
def find_ram_logs():
    logs = []
    for dirpath, dirnames, files in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if not d.startswith(".") and d != "cost_analysis"]
        for f in files:
            if f == "ram_log.csv":
                logs.append(os.path.join(dirpath, f))
    return sorted(logs)


def load_ram(logs):
    rows, seen = [], {}
    for path in logs:
        with open(path, newline="") as f:
            for rec in csv.reader(f):
                if not rec or rec[0] == "timestamp":
                    continue
                try:
                    ts = datetime.strptime(rec[0].strip(), TS_FMT)
                    sysgb = float(rec[1])
                except (ValueError, IndexError):
                    continue
                key = (rec[0], rec[1])
                src = os.path.relpath(path, ROOT)
                if key in seen:
                    seen[key]["srcs"].add(src)  # same sample saved in another copy
                    continue
                try:
                    tree = float(rec[2]) if rec[2].strip() else None
                except (ValueError, IndexError):
                    tree = None
                row = {"ts": ts, "sys": sysgb, "tree": tree,
                       "cmd": rec[5] if len(rec) > 5 else "", "srcs": {src}}
                seen[key] = row
                rows.append(row)
    rows.sort(key=lambda r: r["ts"])
    return rows


def split_runs(rows, limit=600):
    runs, cur = [], []
    for r in rows:
        if cur and (r["ts"] - cur[-1]["ts"]).total_seconds() > limit:
            runs.append(cur)
            cur = []
        cur.append(r)
    if cur:
        runs.append(cur)
    return runs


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
    fig, axes = plt.subplots(n, 1, figsize=(11, 2.6 * n + 0.6), squeeze=False)
    for i, rr in enumerate(runs):
        ax = axes[i][0]
        t0 = rr[0]["ts"]
        hrs = [(r["ts"] - t0).total_seconds() / 3600 for r in rr]
        ax.fill_between(hrs, [r["sys"] for r in rr], color="#2563eb", alpha=0.25, lw=0)
        ax.plot(hrs, [r["sys"] for r in rr], color="#2563eb", lw=1.1)
        if total_ram:
            ax.axhline(total_ram, color="#9ca3af", ls="--", lw=1)
        peak = max(rr, key=lambda r: r["sys"])
        srcs = sorted(set(os.path.dirname(x) or "." for r in rr for x in r["srcs"]))
        ax.set_title("%s  |  %s  |  peak %.1f GB  |  log: %s" % (
            t0.strftime("%Y-%m-%d %H:%M"),
            fmt_dur((rr[-1]["ts"] - t0).total_seconds()), peak["sys"], ", ".join(srcs)),
            loc="left", fontsize=9)
        ax.set_ylabel("RAM (GB)")
        ax.set_ylim(0, (total_ram or peak["sys"]) * 1.08)
        ax.grid(alpha=0.3)
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
    axes[-1][0].set_xlabel("hours since start of monitoring")
    fig.suptitle("Whole-system RAM in every monitored run (dashed line = machine RAM)",
                 x=0.01, ha="left", fontsize=10)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)
    return True


# =================================================================== main
def main():
    ap = argparse.ArgumentParser(description="Specs, resources used and cost of the VM.")
    ap.add_argument("--price", type=float, default=2.10, help="USD per hour (default 2.10)")
    ap.add_argument("--uptime-hours", type=float, default=None,
                    help="override the total running time, in hours")
    args = ap.parse_args()

    specs = collect_specs()
    spans, method = boots()
    if args.uptime_hours is not None:
        total_up = args.uptime_hours * 3600
        method = "given with --uptime-hours"
    else:
        total_up = sum(max(0.0, b - a) for a, b in spans)
    cost = total_up / 3600 * args.price

    with open(os.path.join(HERE, "uptime_by_boot.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["boot", "start", "end", "hours", "cost_usd"])
        for i, (a, b) in enumerate(spans):
            w.writerow([i + 1, datetime.fromtimestamp(a).strftime(TS_FMT),
                        datetime.fromtimestamp(b).strftime(TS_FMT),
                        "%.3f" % ((b - a) / 3600), "%.2f" % ((b - a) / 3600 * args.price)])

    logs = find_ram_logs()
    rows = load_ram(logs)
    runs = split_runs(rows)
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
    L.append("Generated %s by `cost_analysis/build_cost_readme.py`."
             % datetime.now().strftime("%Y-%m-%d %H:%M"))
    L.append("")
    L.append("## At a glance")
    L.append("")
    glance = [("VM running time", fmt_dur(total_up)),
              ("Estimated compute cost", "**$%.2f** (at $%.2f/hour)" % (cost, args.price))]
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
    L.append("Running time comes from %s. Price: **$%.2f per hour**." % (method, args.price))
    L.append("")
    if spans and args.uptime_hours is None:
        brows = []
        for i, (a, b) in enumerate(spans):
            brows.append((i + 1, datetime.fromtimestamp(a).strftime(TS_FMT),
                          datetime.fromtimestamp(b).strftime(TS_FMT)
                          + (" (still running)" if i == len(spans) - 1 else ""),
                          fmt_dur(b - a), "$%.2f" % ((b - a) / 3600 * args.price)))
        brows.append(("**Total**", "", "", "**%s**" % fmt_dur(total_up), "**$%.2f**" % cost))
        L.append(md_table(["Boot", "Started", "Ended", "Running time", "Cost"], brows,
                          right=[3, 4]))
        L.append("")
    L.append("- The VM is billed while it runs, so this total keeps growing until it is "
             "stopped: at this price, **$%.2f per day**." % (args.price * 24))
    L.append("- Covers compute (CPU and RAM) only. Disk storage is billed separately, even "
             "while the VM is stopped, and free-trial credits are not subtracted.")
    L.append("- For the exact amount, see **Billing > Reports** in the Google Cloud console "
             "(updated within about a day).")
    L.append("")

    L.append("## RAM")
    L.append("")
    if rows:
        sysv = [r["sys"] for r in rows]
        tree = [r["tree"] for r in rows if r["tree"] is not None]
        peak = max(rows, key=lambda r: r["sys"])
        L.append("Merged from %d `ram_log.csv` file(s) written by `ram_monitor.py` "
                 "(%d samples, duplicates removed). Monitoring did not cover the whole "
                 "running time, so these values describe the monitored periods."
                 % (len(logs), len(rows)))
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
        for i, rr in enumerate(runs):
            rrows.append((i + 1, rr[0]["ts"].strftime(TS_FMT),
                          fmt_dur((rr[-1]["ts"] - rr[0]["ts"]).total_seconds()),
                          "%.1f" % max(r["sys"] for r in rr),
                          ", ".join(sorted(set(x for r in rr for x in r["srcs"])))))
        L.append(md_table(["Run", "Monitoring started", "Monitored for", "Peak GB", "Log file"],
                          rrows, right=[3]))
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
    with open(os.path.join(HERE, "report.md"), "w") as f:
        f.write(text)
    print(text)
    print("Saved report.md%s and uptime_by_boot.csv in %s"
          % (", ram_all_runs.png" if has_chart else "", HERE))


if __name__ == "__main__":
    main()