# Star: paper vs our reproduction

Generated 2026-12-05 06:59 by `build_report.py`. Only the **Star** method is compared. Figures and the merged numbers (`comparison.csv`) are in `assets/`.

Ratios are **ours / paper**: 1x means identical, below 1x means ours is lower (faster or smaller), above 1x means higher.

## Summary

| Metric | Typical ratio (geometric mean) | Lowest | Highest | Within 0.8x-1.25x |
|---|---:|---:|---:|---:|
| Exp-II total insertion time (N = 100 vs 100) | 0.35x | 0.10x | 0.98x | 2/9 |
| Star indexing time (full graph, same code) | 1.20x | 0.83x | 2.22x | 5/9 |
| Star index size | 1.07x | 0.96x | 1.61x | 8/9 |
| Exp-II run time (40m 43s vs about 8 h*) | 0.085x | - | - | - |

\* The authors' estimate, from a comment in their `master.sh`; the paper itself gives no run time.

![ratio overview](assets/ratio_overview.png)

## Exp-II: Star insertion time

Both sides average the same number of star insertions per dataset: the paper inserts 100 random stars (Section 7), and our run used `repeat.txt` = **100**. The paper gives exact numbers only for the **total** time per star insertion (Table 3, "Star Insertions"); its Phase I / Phase II split is only drawn (Fig. 5). We therefore compare our **Phase I + Phase II** with that total.

| Dataset | Ours Phase I (ms) | Ours Phase II (ms) | Ours total (ms) | Paper total (ms) | Ratio |
|---|---:|---:|---:|---:|---:|
| Deezer | 0.008 | 0.002 | 0.010 | 0.026 | 0.38x |
| Amazon | 0.013 | 0.010 | 0.023 | 0.038 | 0.61x |
| DBLP | 0.020 | 0.027 | 0.047 | 0.048 | 0.98x |
| Skitter | 0.073 | 0.041 | 0.114 | 1.13 | 0.10x |
| Patents | 0.019 | 0.008 | 0.027 | 0.130 | 0.21x |
| Pokec | 0.061 | 0.143 | 0.204 | 0.430 | 0.47x |
| LJ | 0.048 | 0.094 | 0.142 | 0.510 | 0.28x |
| Orkut | 0.507 | 5.54 | 6.05 | 6.35 | 0.95x |
| Wise | 0.057 | 0.007 | 0.064 | 0.490 | 0.13x |

![exp2](assets/exp2_comparison.png)

![phases](assets/exp2_phases.png)

- Times are written with 3 decimals (0.001 ms = 1 microsecond), so the smallest values are only accurate to about ±0.001 ms.
- Our VM's CPU (Xeon Platinum 8581C) is several generations newer than the paper's Xeon E5-2630 v4, which lowers absolute times.

## Run time and memory

Exp-II ran for **40m 43s**, from 2026-12-05 01:15:36 to 2026-12-05 01:56:19 (first and last sample of `our_results/ram_log.csv`). The authors' `master.sh` estimates Exp-II at about **8 h**.

| Dataset | Time in Exp-II | Peak RAM, whole machine (GB) |
|---|---:|---:|
| Amazon | 0m 04s | 8 |
| DBLP | 0m 09s | 12 |
| Skitter | 0m 37s | 30 |
| Patents | 1m 45s | 34 |
| Pokec | 1m 37s | 36 |
| LJ | 3m 05s | 49 |
| Orkut | 7m 46s | 96 |
| Wise | 25m 01s | 206 |

![Exp-II RAM](assets/exp2_ram.png)

Peak memory of the two stages. They ran at different times, so they are shown as separate bars rather than one timeline.

| Stage | Peak RAM, whole machine (GB) | Peak RAM, largest process (GB) | Largest process |
|---|---:|---:|---:|
| Index build | 22.4 | 18.3 | `index.out (Wise)` |
| Exp-II | 205.5 | 33.8 | `ballsIns.out (Wise)` |

Index-build monitoring started while `master.sh` was already running, so it covers only the later datasets. It does include Wise, by far the largest graph, so its peak stands for the peak of the whole index build.

Exp-II needs far more memory than indexing because `avgMul.sh` runs several insertion processes at once (`poolSize.txt`), each loading its own copy of the index.

![RAM peaks](assets/ram_peaks.png)

## Query generation (genQueries.sh)

Before Exp-II, `data/genQueries.sh` drew 100 random stars per dataset and rebuilt only the **sample** index (the graph without those stars); the full indexes were not rebuilt. Its console output was lost, so these times come from the timestamps of the files it wrote (`our_results/genQueries_times.csv`, VM clock in UTC).

It ran for **2h 00m 54s**, from 2026-12-04 22:16:08 to 2026-12-05 00:17:02.

| Dataset | Queries + sample graph | Sample index rebuild | Total | Full index build (ours) | Sample / full |
|---|---:|---:|---:|---:|---:|
| Deezer | 9.00 s | < 1 s | 9.00 s | 0.07 s | n/a |
| Amazon | 5.00 s | 1.00 s | 6.00 s | 0.87 s | 1.14x |
| DBLP | 10 s | 3.00 s | 13 s | 2.42 s | 1.24x |
| Skitter | 48 s | 49 s | 97 s | 44 s | 1.11x |
| Patents | 82 s | 31 s | 113 s | 25 s | 1.23x |
| Pokec | 105 s | 67 s | 2.9 min | 59 s | 1.14x |
| LJ | 3.4 min | 2.4 min | 5.8 min | 2.1 min | 1.13x |
| Orkut | 9.1 min | 13.0 min | 22.2 min | 11.5 min | 1.13x |
| Wise | 26.0 min | 60.1 min | 86.2 min | 57.7 min | 1.04x |
| **All datasets** | **42.8 min** | **78.1 min** | **2.02 h** | **73.5 min** | **1.06x** |

- *Queries + sample graph* = time from the previous dataset's last file to `<Dataset>_sample.txt`; *sample index rebuild* = from `<Dataset>_sample.txt` to `<Dataset>_sample.myG` (timestamps have 1-second resolution).
- The full-graph indexes are only used for the indexing time and index size we compare with the paper; Exp-II needs only the sample index. Running `genQueries.sh` instead of the whole `buildAllIndex.sh` therefore skips the full-graph builds (73.5 min in total) when only the queries change.

![genQueries timeline](assets/genqueries_timeline.png)

![genQueries time](assets/genqueries_time.png)

The sample index is built from almost the same graph as the full one, so both builds should take about as long. The full build time is the program's own timer (indexing log); the sample time also includes loading the graph and writing the index file, so it can come out a little longer.

![sample vs full index](assets/sample_vs_full_index.png)

## Star indexing time

Paper: Table 3, "Indexing Time", Star column. Ours: the time to build the Star index of the **full graph**, measured by the same program (`G2Ours.sh`, in the deletion part of `data/buildAllIndex.sh`), one build per dataset.

The two are directly comparable: `N` (`repeat.txt`) only sets how many query sets are drawn, and each index is built once whatever `N` is, so the number of repeats plays no part in this time. What can still differ:

- **Hardware and compiler:** Xeon Platinum 8581C and gcc 13.3 (ours) against Xeon E5-2630 v4 and gcc 8.5 (paper).
- **Run-to-run variation:** each of our values comes from a single build.
- **Dataset versions:** where our index is larger than the paper's (see Star index size), our copy of the graph has more edges, so it takes longer to index.

> **Unit correction.** `data/buildAllIndex.sh` divides the program's timer by 1000 but still writes "ms", so the numbers in our `data/*.log` are seconds; they are multiplied by 1000 here. The indexing RAM log confirms it: the Wise index build was visible for 58.0 min, against 57.7 min in its log.

| Dataset | Paper | Ours | Ratio |
|---|---:|---:|---:|
| Deezer | 0.07 s | 0.07 s | 0.94x |
| Amazon | 1.05 s | 0.87 s | 0.83x |
| DBLP | 2.50 s | 2.42 s | 0.97x |
| Skitter | 53 s | 44 s | 0.83x |
| Patents | 21 s | 25 s | 1.20x |
| Pokec | 46 s | 59 s | 1.28x |
| LJ | 76 s | 2.1 min | 1.65x |
| Orkut | 5.2 min | 11.5 min | 2.22x |
| Wise | 41.0 min | 57.7 min | 1.41x |
| **All datasets** | **49.5 min** | **73.5 min** | **1.48x** |

![indexing time](assets/index_time.png)

## Star index size

Paper: Table 3, "Index Size (MB)", Star column. Ours: size of `data/<Dataset>.myG` (the index of the full graph), in MiB (1,048,576 bytes).

| Dataset | Paper (MiB) | Ours (MiB) | Ratio |
|---|---:|---:|---:|
| Deezer | 2.50 | 2.40 | 0.96x |
| Amazon | 18.00 | 17.66 | 0.98x |
| DBLP | 44.00 | 43.58 | 0.99x |
| Skitter | 212.0 | 211.6 | 1.00x |
| Patents | 316.0 | 315.1 | 1.00x |
| Pokec | 426.0 | 425.4 | 1.00x |
| LJ | 662.0 | 817.3 | 1.23x |
| Orkut | 1,387 | 2,235 | 1.61x |
| Wise | 4,985 | 4,984 | 1.00x |

More than 5% off the paper: **LJ, Orkut**. The index stores the graph, so a larger index usually means our copy of the dataset has more edges than the one the paper used.

![index size](assets/index_size.png)

## Appendix: our Exp-II chart

Drawn by the project's `drawFig.py`, in the same style as the paper's Fig. 5, for a visual comparison of the phase split.

![our Exp-II](assets/ours_Exp-II.jpg)

