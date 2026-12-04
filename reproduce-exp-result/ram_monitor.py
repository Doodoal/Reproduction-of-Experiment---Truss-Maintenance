#!/usr/bin/env python3
"""
ram_monitor.py - watch RAM usage while master.sh runs.

Every few seconds it records:
  * system RAM in use (MemTotal - MemAvailable, same idea as `free`)
  * RAM (RSS) of every process started by master.sh, grouped by command line

It keeps a CSV log of every sample and rewrites a human-readable summary file
regularly, so you can `cat ram_summary.txt` at any time while it runs.
It stops by itself when master.sh finishes (or press Ctrl+C), and writes a
final summary either way.

Standard library only; works on Python 3.8+.

Usage:
    python3 ram_monitor.py                      # watch master.sh, sample every 5 s
    python3 ram_monitor.py --interval 10
    python3 ram_monitor.py --match buildAllIndex.sh
    python3 ram_monitor.py --keep               # don't stop when master.sh ends
"""

import argparse
import csv
import os
import signal
import sys
import time
from datetime import datetime

PAGE_KB = os.sysconf("SC_PAGE_SIZE") // 1024


# ---------------------------------------------------------------- /proc helpers
def read_meminfo():
    """Return (total_kb, used_kb) where used = MemTotal - MemAvailable."""
    info = {}
    with open("/proc/meminfo") as f:
        for line in f:
            key, rest = line.split(":", 1)
            info[key] = int(rest.split()[0])
    total = info["MemTotal"]
    return total, total - info.get("MemAvailable", info.get("MemFree", 0))


def list_processes():
    """Return {pid: (ppid, rss_kb, cmdline)} for all readable processes."""
    procs = {}
    for name in os.listdir("/proc"):
        if not name.isdigit():
            continue
        pid = int(name)
        try:
            with open("/proc/%d/stat" % pid) as f:
                stat = f.read()
            # comm may contain spaces/parens: split after the last ')'
            after = stat[stat.rfind(")") + 2:].split()
            ppid = int(after[1])
            rss_kb = int(after[21]) * PAGE_KB
            with open("/proc/%d/cmdline" % pid, "rb") as f:
                raw = f.read()
            cmd = raw.replace(b"\0", b" ").decode("utf-8", "replace").strip()
            if not cmd:  # kernel threads / zombies
                cmd = "[" + stat[stat.find("(") + 1:stat.rfind(")")] + "]"
            procs[pid] = (ppid, rss_kb, cmd)
        except (FileNotFoundError, ProcessLookupError, PermissionError,
                IndexError, ValueError):
            continue  # process vanished or unreadable; skip it
    return procs


def find_roots(procs, match, self_pid):
    """PIDs whose command line contains `match` (excluding this monitor)."""
    roots = []
    for pid, (_, _, cmd) in procs.items():
        if pid == self_pid or "ram_monitor" in cmd:
            continue
        if match in cmd:
            roots.append(pid)
    return roots


def descendants(procs, roots):
    """All PIDs in the process trees under `roots` (roots included)."""
    children = {}
    for pid, (ppid, _, _) in procs.items():
        children.setdefault(ppid, []).append(pid)
    seen, stack = set(), list(roots)
    while stack:
        pid = stack.pop()
        if pid in seen:
            continue
        seen.add(pid)
        stack.extend(children.get(pid, []))
    return seen


# ---------------------------------------------------------------- formatting
def gb(kb):
    return kb / 1024.0 / 1024.0


def short(cmd, width=110):
    return cmd if len(cmd) <= width else cmd[:width - 3] + "..."


def fmt_dur(seconds):
    seconds = int(seconds)
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return "%dh %02dm %02ds" % (h, m, s)


def stats(values):
    if not values:
        return None
    return sum(values) / len(values), min(values), max(values)


# ---------------------------------------------------------------- main loop
def main():
    ap = argparse.ArgumentParser(description="Monitor RAM while master.sh runs.")
    ap.add_argument("--match", default="master.sh",
                    help="text in the command line of the top script (default: master.sh)")
    ap.add_argument("--interval", type=float, default=5.0,
                    help="seconds between samples (default: 5)")
    ap.add_argument("--log", default="ram_log.csv", help="CSV log of every sample")
    ap.add_argument("--summary", default="ram_summary.txt", help="summary file")
    ap.add_argument("--top", type=int, default=20,
                    help="how many processes to list in the summary (default: 20)")
    ap.add_argument("--keep", action="store_true",
                    help="keep running after the watched script ends")
    args = ap.parse_args()

    self_pid = os.getpid()
    total_kb, _ = read_meminfo()

    sys_used, tree_used = [], []          # per-sample values (kB)
    sys_peak = (0, None)                  # (kB, timestamp)
    tree_peak = (0, None, "")             # (kB, timestamp, biggest process then)
    per_cmd = {}                          # cmd -> dict(peak, peak_at, first, last, samples)
    start = time.time()
    seen_root = False
    stop = {"flag": False}

    def handle_stop(signum, frame):
        stop["flag"] = True
    signal.signal(signal.SIGINT, handle_stop)
    signal.signal(signal.SIGTERM, handle_stop)

    def write_summary(final=False):
        now = time.time()
        lines = []
        lines.append("RAM monitor summary (%s)" % ("FINAL" if final else "running"))
        lines.append("Updated:   %s" % datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        lines.append("Watching:  processes under '%s'" % args.match)
        lines.append("Duration:  %s   (%d samples, every %gs)"
                     % (fmt_dur(now - start), len(sys_used), args.interval))
        lines.append("Machine:   %.1f GB RAM total" % gb(total_kb))
        lines.append("")
        s = stats(sys_used)
        if s:
            lines.append("Whole system RAM in use (like `free`):")
            lines.append("  average %.2f GB | lowest %.2f GB | highest %.2f GB (at %s)"
                         % (gb(s[0]), gb(s[1]), gb(s[2]), sys_peak[1]))
        t = stats(tree_used)
        if t:
            lines.append("RAM used by master.sh and everything it started (sum of RSS):")
            lines.append("  average %.2f GB | lowest %.2f GB | highest %.2f GB (at %s)"
                         % (gb(t[0]), gb(t[1]), gb(t[2]), tree_peak[1]))
            if tree_peak[2]:
                lines.append("  biggest process at that moment: %s" % short(tree_peak[2]))
        elif not seen_root:
            lines.append("No process matching '%s' seen yet." % args.match)
        lines.append("")
        if per_cmd:
            lines.append("Processes by peak RAM (top %d):" % args.top)
            lines.append("  %9s  %9s  %-8s  %-8s  %s"
                         % ("PEAK GB", "AVG GB", "STARTED", "LAST", "COMMAND"))
            ranked = sorted(per_cmd.items(), key=lambda kv: kv[1]["peak"], reverse=True)
            for cmd, d in ranked[:args.top]:
                lines.append("  %9.2f  %9.2f  %-8s  %-8s  %s"
                             % (gb(d["peak"]), gb(d["total"] / d["samples"]),
                                d["first"][11:19], d["last"][11:19], short(cmd)))
        lines.append("")
        lines.append("Note: RSS can count shared memory more than once, so the sum")
        lines.append("can slightly exceed the real usage; the system figure is exact.")
        text = "\n".join(lines) + "\n"
        tmp = args.summary + ".tmp"
        with open(tmp, "w") as f:
            f.write(text)
        os.replace(tmp, args.summary)
        return text

    with open(args.log, "w", newline="") as logf:
        writer = csv.writer(logf)
        writer.writerow(["timestamp", "system_used_gb", "tree_rss_gb",
                         "n_processes", "biggest_process_gb", "biggest_process"])
        print("Monitoring RAM every %gs. Log: %s  Summary: %s  (Ctrl+C to stop)"
              % (args.interval, args.log, args.summary), flush=True)

        n = 0
        while not stop["flag"]:
            ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            _, used_kb = read_meminfo()
            procs = list_processes()
            roots = find_roots(procs, args.match, self_pid)

            if roots:
                seen_root = True
            elif seen_root and not args.keep:
                print("'%s' has finished; stopping." % args.match, flush=True)
                break

            tree_kb, biggest = 0, (0, "")
            pids = descendants(procs, roots) if roots else set()
            sample_cmd = {}
            for pid in pids:
                _, rss, cmd = procs[pid]
                tree_kb += rss
                sample_cmd[cmd] = sample_cmd.get(cmd, 0) + rss
                if rss > biggest[0]:
                    biggest = (rss, cmd)
            for cmd, rss in sample_cmd.items():
                d = per_cmd.get(cmd)
                if d is None:
                    d = per_cmd[cmd] = {"peak": 0, "first": ts, "last": ts,
                                        "samples": 0, "total": 0}
                d["last"] = ts
                d["samples"] += 1
                d["total"] += rss
                if rss > d["peak"]:
                    d["peak"] = rss

            sys_used.append(used_kb)
            if used_kb > sys_peak[0]:
                sys_peak = (used_kb, ts)
            if roots:
                tree_used.append(tree_kb)
                if tree_kb > tree_peak[0]:
                    tree_peak = (tree_kb, ts, biggest[1])

            writer.writerow([ts, "%.3f" % gb(used_kb),
                             "%.3f" % gb(tree_kb) if roots else "",
                             len(pids), "%.3f" % gb(biggest[0]), biggest[1]])
            logf.flush()

            n += 1
            if n % 12 == 0:  # refresh summary about once a minute at 5 s
                write_summary()

            # sleep in small steps so Ctrl+C is handled promptly
            end = time.time() + args.interval
            while not stop["flag"] and time.time() < end:
                time.sleep(min(0.5, end - time.time()))

    print()
    print(write_summary(final=True))


if __name__ == "__main__":
    main()