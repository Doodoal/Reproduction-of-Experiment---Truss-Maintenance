# Experiment resource report

Generated 2026-12-04 16:40:43 on `instance-20261204-000613` for `/home/lab/Reproduction-of-Experiment---Truss-Maintenance/reproduce-exp-result`.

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
| Total VM running time | 15h 53m 04s (system journal (all boots), 1 boot(s)) |
| First boot | 2026-12-04 00:47:38 |

Disks:

| Device | Size | Model |
|---|---|---|
| nvme0n1 | 50.00 GB | nvme_card-pd |

## 2. Disk usage

Root filesystem: **38.64 GB used** of 47.39 GB (82%), 8.74 GB free. Measured when this report was generated, not the peak during the run.

Repository folder: **34.12 GB**

| Folder | Size |
|---|---|
| data | 33.98 GB |
| .venv | 127.10 MB |
| code | 11.13 MB |
| initial_run_results | 507.51 KB |
| N_5_run | 38.47 KB |
| N_10_run | 33.32 KB |
| Exp-II | 32.74 KB |
| failed_N_100_run | 19.52 KB |
| failed_N_10_run | 10.66 KB |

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

29 samples (about every 5 s) in 1 monitored window(s), 0h 02m 20s of monitoring in total.

| Overall (GB) | Average | Lowest | 95th pct | Highest | Peak at |
|---|---|---|---|---|---|
| Whole system (like `free`) | 20.82 | 5.84 | 34.66 | 37.90 | 2026-12-04 16:39:06 |
| master.sh + children (sum of RSS) | 14.91 | 0.01 | 28.89 | 32.88 | 2026-12-04 16:39:06 |

Peak use was **15%** of the machine's 252 GB.

### Per run

| Run | Start | End | Duration | System avg GB | System peak GB | master.sh peak GB |
|---|---|---|---|---|---|---|
| 1 | 2026-12-04 16:37:01 | 2026-12-04 16:39:21 | 0h 02m 20s | 20.82 | 37.90 | 32.88 |

### By step

Based on the largest process in each sample. "Time" is roughly how long that step was the main RAM user.

| Step | Peak GB | Avg GB | Time | Peak at |
|---|---|---|---|---|
| insertion experiment (ballsIns.out) | 32.88 | 15.46 | 0h 02m 15s | 2026-12-04 16:39:06 |
| other (bash) | 0.00 | 0.00 | 0h 00m 05s | 2026-12-04 16:37:56 |
| (idle / none) | 0.00 | 0.00 | 0h 00m 05s | 2026-12-04 16:37:01 |

### By step and dataset

| Step | Dataset | Peak GB | Time | Command at peak |
|---|---|---|---|---|
| insertion experiment (ballsIns.out) | Wise | 32.88 | 0h 01m 25s | `../ballsIns.out ../data/Wise_sample.myG ../data/Wise_query/private_1.txt ../data/Wise_quer...` |
| insertion experiment (ballsIns.out) | Orkut | 14.08 | 0h 00m 25s | `../ballsIns.out ../data/Orkut_sample.myG ../data/Orkut_query/private_1.txt ../data/Orkut_q...` |
| insertion experiment (ballsIns.out) | LJ | 4.67 | 0h 00m 10s | `../ballsIns.out ../data/LJ_sample.myG ../data/LJ_query/private_1.txt ../data/LJ_query/quer...` |
| insertion experiment (ballsIns.out) | Patents | 1.84 | 0h 00m 05s | `../ballsIns.out ../data/Patents_sample.myG ../data/Patents_query/private_1.txt ../data/Pat...` |
| insertion experiment (ballsIns.out) | Pokec | 1.82 | 0h 00m 05s | `../ballsIns.out ../data/Pokec_sample.myG ../data/Pokec_query/private_1.txt ../data/Pokec_q...` |
| insertion experiment (ballsIns.out) | Skitter | 1.06 | 0h 00m 05s | `../ballsIns.out ../data/Skitter_sample.myG ../data/Skitter_query/private_1.txt ../data/Ski...` |

![ram_timeline.png](ram_timeline.png)

![ram_by_step.png](ram_by_step.png)

## 4. Cost estimate

Total VM running time 15h 53m 04s x $2.1000/h = **$33.36** for compute.

This counts every hour the VM was running (setup, downloads, failed attempts and idle time included), which is what Google bills. It runs up to the moment this report was generated, so the final bill grows until the VM is stopped. Disk storage and any free-trial credits are not included.

## Notes

- RAM was sampled by `ram_monitor.py`; short spikes between samples can be missed.
- "master.sh + children" adds up each process's RSS; shared memory can be counted twice, so it may slightly exceed real use. The whole-system figure is MemTotal - MemAvailable.
- Steps and datasets are inferred from the command line of the largest process.
- Gaps longer than 60 s between samples are treated as separate runs.
