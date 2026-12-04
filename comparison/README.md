# Star: paper vs our reproduction

Generated 2026-12-04 14:15 by `build_report.py`. Only the **Star** method is compared. Figures and the merged numbers (`comparison.csv`) are in `assets/`.

Ratios are **ours / paper**: 1x means identical, below 1x means ours is lower (faster or smaller), above 1x means higher.

## Summary

| Metric | Typical ratio (geometric mean) | Lowest | Highest | Within 0.8x-1.25x |
|---|---:|---:|---:|---:|
| Exp-II total insertion time | 0.15x | 0.009x | 1.38x | 1/9 |
| Star indexing time | 1.20x | 0.83x | 2.22x | 5/9 |
| Star index size | - | - | - | 0/9 |

![ratio overview](assets/ratio_overview.png)

## Exp-II: Star insertion time

The paper shows the Phase I / Phase II split only as a chart (Fig. 5), without numbers. Its exact numbers are the **total** time per star insertion, in Table 3 ("Star Insertions", Star column). We therefore compare our **Phase I + Phase II** with that total. In `paper_results/Exp-II.csv`, the first column holds these Table 3 insertion times; the second column holds Table 3's *deletion* times and is not used.

| Dataset | Paper total (ms) | Ours Phase I | Ours Phase II | Ours total (ms) | Ratio |
|---|---:|---:|---:|---:|---:|
| Deezer | 0.026 | 0.007 | 0.001 | 0.008 | 0.31x |
| Amazon | 0.038 | 0.005 | 0.001 | 0.006 | 0.16x |
| DBLP | 0.048 | 0.024 | 0.042 | 0.066 | 1.38x |
| Skitter | 1.13 | 0.009 | 0.001 | 0.010 | 0.009x |
| Patents | 0.130 | 0.092 | 0.051 | 0.143 | 1.10x |
| Pokec | 0.430 | 0.029 | 0.021 | 0.050 | 0.12x |
| LJ | 0.510 | 0.050 | 0.038 | 0.088 | 0.17x |
| Orkut | 6.35 | 0.083 | 0.033 | 0.116 | 0.018x |
| Wise | 0.490 | 0.075 | 0.001 | 0.076 | 0.16x |

![exp2](assets/exp2_comparison.png)

Reading these numbers:

- The paper averages 100 star insertions per dataset (Section 7). Our final run averages **1** (`repeat.txt`), so each of our numbers comes from a single random star and can vary a lot from run to run.
- The scripts write times with 3 decimals (0.001 ms = 1 microsecond). Many of our values are at or near that limit, so they're only accurate to about ±0.001 ms.
- Different hardware (CPU, memory speed) also shifts absolute times.

### All our runs

Total insertion time of every Exp-II run we made, against the paper (black line). Only the final run is used in the tables above.

![all runs](assets/exp2_all_runs.png)

**\* Invalid runs.** The query folders (`data/<Dataset>_query/`) only contain 1 query set(s) (`private_1.txt`, `queryN_1.txt`), because the queries were generated with `repeat.txt` = 1 when the indexes were built. The N = 5 and N = 10 run(s) asked for more queries than exist: the extra runs found no query file, added nothing to the total, but `avgMul.sh` still divided by N. Their averages are therefore about 1/N of the real value. To run with N > 1, regenerate the queries with the new `repeat.txt` first (`randomPs.sh` in `data/buildAllIndex.sh`, which `master.sh` runs).

## Star indexing time

Paper: Table 3, "Indexing Time", Star column.

> **Unit correction.** `data/buildAllIndex.sh` divides the program's timer by 1000 but still writes "ms", so the numbers in our `data/*.log` are seconds. They are multiplied by 1000 here. The file timestamps confirm this (last column): the time between writing `<Dataset>_sample.myG` and `<Dataset>.myG` matches our value in seconds. Run with `--our-index-unit ms` to turn the correction off.

| Dataset | Paper | Ours | Ratio | Check: gap between index files |
|---|---:|---:|---:|---:|
| Deezer | 0.07 s | 0.07 s | 0.94x | - |
| Amazon | 1.05 s | 0.87 s | 0.83x | - |
| DBLP | 2.50 s | 2.42 s | 0.97x | - |
| Skitter | 53 s | 44 s | 0.83x | - |
| Patents | 21 s | 25 s | 1.20x | - |
| Pokec | 46 s | 59 s | 1.28x | - |
| LJ | 76 s | 2.1 min | 1.65x | - |
| Orkut | 5.2 min | 11.5 min | 2.22x | - |
| Wise | 41.0 min | 57.7 min | 1.41x | - |

The timestamp check is approximate: for the first datasets, the original script also built other methods' indexes between the two files, which makes the gap longer than the Star build alone.

![indexing time](assets/index_time.png)

## Star index size

Paper: Table 3, "Index Size (MB)", Star column. Ours: size of `data/<Dataset>.myG` (the index of the full graph), in MiB (1,048,576 bytes).

| Dataset | Paper (MiB) | Ours (MiB) | Ratio |
|---|---:|---:|---:|
| Deezer | 2.50 | - | n/a |
| Amazon | 18.00 | - | n/a |
| DBLP | 44.00 | - | n/a |
| Skitter | 212.0 | - | n/a |
| Patents | 316.0 | - | n/a |
| Pokec | 426.0 | - | n/a |
| LJ | 662.0 | - | n/a |
| Orkut | 1,387 | - | n/a |
| Wise | 4,985 | - | n/a |

![index size](assets/index_size.png)

## Appendix: our run

These charts come from `our_results/` and have no equivalent with numbers in the paper. See `our_results/report.md` for the machine and resource details.

**Exp-II as drawn by the project's drawFig.py (compare visually with the paper's Fig. 5)**

![Exp-II.jpg](assets/ours_Exp-II.jpg)

**RAM over time**

![ram_timeline.png](assets/ours_ram_timeline.png)

**Peak RAM by step**

![ram_by_step.png](assets/ours_ram_by_step.png)

**Disk usage**

![disk_usage.png](assets/ours_disk_usage.png)

