# Cost and resource analysis

Generated 2026-12-05 03:16 by `cost_analysis/build_report.py`.

## At a glance

|  |  |
|---|---|
| VM running time | 24h 07m 11s (2 boots) |
| Compute cost | **CA$14.35** (average CA$0.595/hour) |
| Peak RAM used | 251.7 GB of 252 GB (100%) |
| Disk used now | 37.25 GB of 47.39 GB |
| Data downloaded (logged) | 2.08 GB |

## Server

| Item | Value |
|---|---|
| Cloud | Google Cloud Compute Engine |
| Instance name | instance-20261204-000613 |
| Machine type | n4-highmem-32 |
| Zone | northamerica-northeast1-a |
| Provisioning model | STANDARD |
| CPU | INTEL(R) XEON(R) PLATINUM 8581C CPU @ 2.10GHz |
| vCPUs | 32 |
| RAM | 251.7 GB |
| Disk | nvme0n1 50.00 GB |
| OS | Ubuntu 24.04.5 LTS |
| Kernel | 7.0.0-1018-gcp |
| g++ | g++ (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0 |
| Python (system) | 3.12.3 |
| Python (experiment .venv) | 3.8.20 |

## Running time and cost

Running time comes from `first_boot.csv` (saved before the restart) + system journal (every boot of the VM). Boots with a billed cost use it; the others are estimated at **CA$0.595 per hour**. All amounts are in Canadian dollars.

| Boot | Started | Ended | Running time | Cost | Cost basis | Source |
|---|---|---|---:|---:|---|---|
| 1 | 2026-12-04 00:47:38 | 2026-12-04 17:19:48 | 16h 32m 10s | CA$9.84 | billed | first_boot.csv |
| 2 | 2026-12-04 19:41:56 | 2026-12-05 03:16:57 (still running) | 7h 35m 01s | CA$4.51 | estimated | system journal |
| **Total** |  |  | **24h 07m 11s** | **CA$14.35** |  |  |

## RAM

From 8 RAM log(s) written by `ram_monitor.py` (6027 samples; logs that only repeat another log's samples are counted once). Monitoring did not cover the whole running time, so these values describe the monitored periods. Pool size = how many insertion processes `avgMul.sh` runs at once (`poolSize.txt`).

| GB | Average | Lowest | Highest |
|---|---:|---:|---:|
| Whole system | 85.79 | 3.39 | 251.69 |
| Experiment processes (master.sh and children) | 76.63 | 0.01 | 248.14 |

Highest RAM at 2026-12-04 08:31:22, while running: `../ballsIns.out ../data/Orkut_sample.myG ../data/Orkut_query/private_70.txt ../data/Orkut_query/queryN_70.txt`

| Run | Monitoring started | Monitored for | Peak GB | Log file |
|---|---|---|---:|---|
| 1. Initial run: mostly Wise index build + Exp-II, N = 1, pool size = 20 (monitoring started near the end) | 2026-12-04 06:34:17 | 1h 18m 45s | 38.7 | `reproduce-exp-result/results/initial_run/ram_log.csv` |
| 2. Exp-II, N = 100, pool size = 20 (failed: ran out of RAM) | 2026-12-04 08:25:20 | 0h 09m 10s | 251.7 | `reproduce-exp-result/results/failed_N_100_run/ram_log.csv` |
| 3. Exp-II, N = 10, pool size = 20 (failed: ran out of RAM) | 2026-12-04 08:36:02 | 0h 03m 56s | 247.1 | `reproduce-exp-result/results/failed_N_10_run/ram_log.csv` |
| 4. Exp-II, N = 10, pool size = 20 (invalid: only one query set existed) | 2026-12-04 09:31:43 | 0h 03m 01s | 247.8 | `reproduce-exp-result/results/N_10_run/ram_log.csv` |
| 5. Exp-II, N = 5, pool size = 20 (invalid: only one query set existed) | 2026-12-04 16:31:26 | 0h 04m 05s | 169.4 | `reproduce-exp-result/results/N_5_run/ram_log.csv` |
| 6. Exp-II, N = 1, pool size = 20 | 2026-12-04 16:37:01 | 0h 02m 20s | 37.9 | `reproduce-exp-result/results/N_1_run/ram_log.csv` |
| 7. Exp-II, N = 100, pool size = 6 (first valid run) | 2026-12-05 00:31:26 | 0h 42m 14s | 206.4 | `reproduce-exp-result/results/N_100_run/ram_log.csv` |
| 8. Exp-II, N = 100, pool size = 6 (final run) | 2026-12-05 01:15:36 | 0h 40m 43s | 205.5 | `comparison/our_results/ram_log.csv` |

> **Warning:** the index build (mostly Wise) was only monitored near its end, so its log is incomplete. Its peak is the highest value seen in that window, and the real peak of the whole build may have been higher.

![RAM in every run](ram_all_runs.png)

## Disk

|  | Size |
|---|---|
| Disk used now (whole VM) | 37.25 GB of 47.39 GB (79%) |
| Repository folder | 32.61 GB |
| Graph files (`data/*.txt`) | 14.76 GB |
| Index files (`data/*.myG`, `.order`, `.truss`) | 17.68 GB |
| Queries and other files in `data/` | 378.27 KB |

Measured when this file was generated; temporary files deleted during the run (compressed downloads, `temp.txt`) are not included.

## Downloads

Files that `wget` reported as saved in the logs kept in the repository. The datasets were downloaded more than once (the repository was reset), and not every attempt was logged, so the real total is higher.

| File | Size |
|---|---:|
| Wise.tar.gz | 2.08 GB |
| **Total** | **2.08 GB** |

