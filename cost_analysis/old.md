# Cost and resource analysis

Generated 2026-12-04 17:19 by `cost_analysis/build_cost_readme.py`.

## At a glance

|  |  |
|---|---|
| VM running time | 16h 32m 10s |
| Estimated compute cost | **$34.73** (at $2.10/hour) |
| Peak RAM used | 251.7 GB of 252 GB (100%) |
| Disk used now | 38.65 GB of 47.39 GB |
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

Running time comes from system journal (every boot of the VM). Price: **$2.10 per hour**.

| Boot | Started | Ended | Running time | Cost |
|---|---|---|---:|---:|
| 1 | 2026-12-04 00:47:38 | 2026-12-04 17:19:48 (still running) | 16h 32m 10s | $34.73 |
| **Total** |  |  | **16h 32m 10s** | **$34.73** |

- The VM is billed while it runs, so this total keeps growing until it is stopped: at this price, **$50.40 per day**.
- Covers compute (CPU and RAM) only. Disk storage is billed separately, even while the VM is stopped, and free-trial credits are not subtracted.
- For the exact amount, see **Billing > Reports** in the Google Cloud console (updated within about a day).

## RAM

Merged from 6 `ram_log.csv` file(s) written by `ram_monitor.py` (1092 samples, duplicates removed). Monitoring did not cover the whole running time, so these values describe the monitored periods.

| GB | Average | Lowest | Highest |
|---|---:|---:|---:|
| Whole system | 38.88 | 3.39 | 251.69 |
| Experiment processes (master.sh and children) | 33.83 | 0.01 | 248.14 |

Highest RAM at 2026-12-04 08:31:22, while running: `../ballsIns.out ../data/Orkut_sample.myG ../data/Orkut_query/private_70.txt ../data/Orkut_query/queryN_70.txt`

| Run | Monitoring started | Monitored for | Peak GB | Log file |
|---|---|---|---:|---|
| 1 | 2026-12-04 06:34:17 | 1h 06m 26s | 22.4 | reproduce-exp-result/initial_run_results/ram_log.csv |
| 2 | 2026-12-04 07:51:17 | 0h 01m 45s | 38.7 | reproduce-exp-result/initial_run_results/ram_log.csv |
| 3 | 2026-12-04 08:25:20 | 0h 14m 38s | 251.7 | reproduce-exp-result/failed_N_100_run/ram_log.csv, reproduce-exp-result/failed_N_10_run/ram_log.csv |
| 4 | 2026-12-04 09:31:43 | 0h 03m 01s | 247.8 | reproduce-exp-result/N_10_run/ram_log.csv |
| 5 | 2026-12-04 16:31:26 | 0h 07m 55s | 169.4 | comparison/our_results/ram_log.csv, reproduce-exp-result/N_5_run/ram_log.csv |

![RAM in every run](ram_all_runs.png)

## Disk

|  | Size |
|---|---|
| Disk used now (whole VM) | 38.65 GB of 47.39 GB (82%) |
| Repository folder | 34.15 GB |
| Graph files (`data/*.txt`) | 14.76 GB |
| Index files (`data/*.myG`, `.order`, `.truss`) | 19.22 GB |
| Queries and other files in `data/` | 4.98 KB |

Measured when this file was generated; temporary files deleted during the run (compressed downloads, `temp.txt`) are not included.

## Downloads

Files that `wget` reported as saved in the logs kept in the repository. The datasets were downloaded more than once (the repository was reset), and not every attempt was logged, so the real total is higher.

| File | Size |
|---|---:|
| Wise.tar.gz | 2.08 GB |
| **Total** | **2.08 GB** |

