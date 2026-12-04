# Experiment resource report

Generated 2026-12-04 08:12:22 on `instance-20261204-000613` for `/home/lab/Reproduction-of-Experiment---Truss-Maintenance/reproduce-exp-result`.

## 1. Machine

| Item | Value |
|---|---|
| Cloud | Google Cloud Compute Engine |
| Machine type | n4-highmem-32 |
| Zone | northamerica-northeast1-a |
| Provisioning | STANDARD |
| CPU | INTEL(R) XEON(R) PLATINUM 8581C CPU @ 2.10GHz |
| vCPUs | 32 |
| RAM (total) | 251.7 GB |
| OS | Ubuntu 24.04.5 LTS |
| Kernel | 7.0.0-1018-gcp |
| g++ | g++ (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0 |
| Python (this script) | 3.8.20 |
| Python (system) | 3.12.3 |
| Total VM running time | 7h 24m 42s (system journal (all boots), 1 boot(s)) |
| First boot | 2026-12-04 00:47:38 |

Disks:

| Device | Size | Model |
|---|---|---|
| nvme0n1 | 50.00 GB | nvme_card-pd |

## 2. Disk usage

Root filesystem: **38.49 GB used** of 47.39 GB (81%), 8.89 GB free. Measured when this report was generated, not the peak during the run.

Repository folder: **34.12 GB**

| Folder | Size |
|---|---|
| data | 33.98 GB |
| .venv | 127.10 MB |
| code | 11.13 MB |
| resource_report | 201.60 KB |
| Exp-II | 32.01 KB |

Datasets (`data/`): graph file and everything generated from it (samples, queries, indexes, logs):

| Dataset | Graph file (.txt) | Generated files |
|---|---|---|
| Deezer | 1.38 MB | 14.21 MB |
| Amazon | 12.00 MB | 110.18 MB |
| DBLP | 28.80 MB | 269.93 MB |
| Skitter | 142.20 MB | 1.29 GB |
| Patents | 251.79 MB | 1.45 GB |
| Pokec | 294.74 MB | 1.12 GB |
| LJ | 598.62 MB | 2.18 GB |
| Orkut | 1.65 GB | 6.01 GB |
| Wise | 4.32 GB | 14.06 GB |
| **Total** | **7.27 GB** | **26.49 GB** |

![disk_usage.png](disk_usage.png)

## 3. RAM usage

819 samples (about every 5 s) in 2 monitored window(s), 1h 08m 11s of monitoring in total.

Monitoring started while master.sh was already running in window(s) 1, 2, so the earlier part of those runs was not recorded. Durations below cover the monitored time only, not the full experiment; peak values are still valid for the steps that were monitored.

| Overall (GB) | Average | Lowest | 95th pct | Highest | Peak at |
|---|---|---|---|---|---|
| Whole system (like `free`) | 21.68 | 4.69 | 22.33 | 38.66 | 2026-12-04 07:52:47 |
| master.sh + children (sum of RSS) | 17.62 | 0.06 | 18.29 | 33.46 | 2026-12-04 07:52:47 |

Peak use was **15%** of the machine's 252 GB.

### Per run

| Run | Start | End | Duration | System avg GB | System peak GB | master.sh peak GB |
|---|---|---|---|---|---|---|
| 1 | 2026-12-04 06:34:17 | 2026-12-04 07:40:43 | 1h 06m 26s | 21.61 | 22.43 | 18.29 |
| 2 | 2026-12-04 07:51:17 | 2026-12-04 07:53:02 | 0h 01m 45s | 24.50 | 38.66 | 33.46 |

### By step

Based on the largest process in each sample. "Time" is roughly how long that step was the main RAM user.

| Step | Peak GB | Avg GB | Time | Peak at |
|---|---|---|---|---|
| insertion experiment (ballsIns.out) | 33.45 | 18.47 | 0h 01m 50s | 2026-12-04 07:52:47 |
| star index build (index.out) | 18.27 | 17.60 | 1h 06m 20s | 2026-12-04 07:24:42 |
| plotting (drawFig.py) | 0.06 | 0.06 | 0h 00m 05s | 2026-12-04 07:40:43 |

### By step and dataset

| Step | Dataset | Peak GB | Time | Command at peak |
|---|---|---|---|---|
| insertion experiment (ballsIns.out) | Wise | 33.45 | 0h 01m 30s | `../ballsIns.out ../data/Wise_sample.myG ../data/Wise_query/private_1.txt ../data/Wise_quer...` |
| star index build (index.out) | Wise | 18.27 | 1h 06m 20s | `../index.out Wise.txt Wise.myG` |
| insertion experiment (ballsIns.out) | Orkut | 14.44 | 0h 00m 20s | `../ballsIns.out ../data/Orkut_sample.myG ../data/Orkut_query/private_1.txt ../data/Orkut_q...` |
| plotting (drawFig.py) | - | 0.06 | 0h 00m 05s | `python drawFig.py` |

![ram_timeline.png](ram_timeline.png)

![ram_by_step.png](ram_by_step.png)

## 4. Cost estimate

Total VM running time 7h 24m 42s x $2.1000/h = **$15.56** for compute.

This counts every hour the VM was running (setup, downloads, failed attempts and idle time included), which is what Google bills. It runs up to the moment this report was generated, so the final bill grows until the VM is stopped. Disk storage and any free-trial credits are not included.

## Notes

- RAM was sampled by `ram_monitor.py`; short spikes between samples can be missed.
- "master.sh + children" adds up each process's RSS; shared memory can be counted twice, so it may slightly exceed real use. The whole-system figure is MemTotal - MemAvailable.
- Steps and datasets are inferred from the command line of the largest process.
- Gaps longer than 60 s between samples are treated as separate runs.
