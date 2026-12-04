# Star: paper vs our reproduction

Generated 2026-12-04 17:11 by `build_report.py`. Only the **Star** method is compared.

Ratios are **ours / paper**: 1x means identical, below 1x means ours is lower (faster or smaller), above 1x means higher.

## Summary

| Metric | Typical ratio (geometric mean) | Lowest | Highest | Within 0.8x-1.25x |
|---|---:|---:|---:|---:|
| Exp-II Phase I | 0.10x | 0.008x | 0.71x | 0/9 |
| Exp-II Phase II | 0.061x | 0.009x | 0.84x | 1/9 |
| Star indexing time | 1.20x | 0.83x | 2.22x | 5/9 |
| Star index size | 1.07x | 0.96x | 1.61x | 8/9 |

![ratio overview](ratio_overview.png)

## Exp-II: Star insertion time

Average time per query in milliseconds, from `Exp-II.csv` (paper: `paper_results/`, ours: the final run in `our_results/`).

| Dataset | Phase I paper | Phase I ours | Ratio | Phase II paper | Phase II ours | Ratio |
|---|---:|---:|---:|---:|---:|---:|
| Deezer | 0.026 | 0.007 | 0.27x | 0.026 | 0.001 | 0.038x |
| Amazon | 0.038 | 0.005 | 0.13x | 0.049 | 0.001 | 0.020x |
| DBLP | 0.048 | 0.024 | 0.50x | 0.050 | 0.042 | 0.84x |
| Skitter | 1.13 | 0.009 | 0.008x | 0.096 | 0.001 | 0.010x |
| Patents | 0.130 | 0.092 | 0.71x | 0.076 | 0.051 | 0.67x |
| Pokec | 0.430 | 0.029 | 0.067x | 0.210 | 0.021 | 0.10x |
| LJ | 0.510 | 0.050 | 0.098x | 0.510 | 0.038 | 0.075x |
| Orkut | 6.35 | 0.083 | 0.013x | 3.56 | 0.033 | 0.009x |
| Wise | 0.490 | 0.075 | 0.15x | 0.027 | 0.001 | 0.037x |

![exp2](exp2_comparison.png)

![exp2_style](exp2_side_by_side.png)

Reading these numbers:

- The script writes times with 3 decimals (0.001 ms = 1 microsecond). Many of our values are at or near that limit, so they're only accurate to about ±0.001 ms, and values written as `0` have no ratio (`n/a`).
- Exp-II averages over `repeat.txt` queries (1 in both the paper and our final run), so each number comes from a single random query and can vary a lot from run to run.
- Different hardware (CPU, memory speed) also shifts absolute times.

### All our runs

Every Exp-II run we made, against the paper (black line). Only the final run is used in the tables above; the others are shown to illustrate the run-to-run variation.

![all runs](exp2_all_runs.png)

**\* Invalid runs.** The query folders (`data/<Dataset>_query/`) only contain 1 query set(s) (`private_1.txt`, `queryN_1.txt`), because the queries were generated with `repeat.txt` = 1 when the indexes were built. The N = 5 and N = 10 run(s) asked for more queries than exist: the extra runs found no query file, added nothing to the total, but `avgMul.sh` still divided by N. Their averages are therefore about 1/N of the real value, which is exactly what the table shows. To run with N > 1, regenerate the queries with the new `repeat.txt` first (`randomPs.sh` in `data/buildAllIndex.sh`).

| Dataset | Paper (I / II) | Initial run (I / II) | N = 5 run (invalid*) (I / II) | N = 10 run (invalid*) (I / II) | Final run (our_results) (I / II) |
|---|---:|---:|---:|---:|---:|
| Deezer | 0.026 / 0.026 | 0.008 / 0.001 | 0.002 / 0 | 0 / 0 | 0.007 / 0.001 |
| Amazon | 0.038 / 0.049 | 0.004 / 0 | 0.001 / 0 | 0 / 0 | 0.005 / 0.001 |
| DBLP | 0.048 / 0.050 | 0.022 / 0.040 | 0.006 / 0.011 | 0.002 / 0.004 | 0.024 / 0.042 |
| Skitter | 1.13 / 0.096 | 0.009 / 0.001 | 0.002 / 0 | 0.001 / 0 | 0.009 / 0.001 |
| Patents | 0.130 / 0.076 | 0.069 / 0.048 | 0.016 / 0.010 | 0.008 / 0.005 | 0.092 / 0.051 |
| Pokec | 0.430 / 0.210 | 0.027 / 0.021 | 0.006 / 0.004 | 0.002 / 0.002 | 0.029 / 0.021 |
| LJ | 0.510 / 0.510 | 0.049 / 0.030 | 0.011 / 0.006 | 0.006 / 0.003 | 0.050 / 0.038 |
| Orkut | 6.35 / 3.56 | 0.113 / 0.024 | 0.018 / 0.004 | 0.010 / 0.002 | 0.083 / 0.033 |
| Wise | 0.490 / 0.027 | 0.092 / 0.002 | 0.018 / 0 | 0.008 / 0 | 0.075 / 0.001 |

## Star indexing time

> **Unit correction.** `data/buildAllIndex.sh` divides the program's timer by 1000 but still writes "ms", so the numbers in our `data/*.log` are seconds. They are multiplied by 1000 here. The file timestamps confirm this (last column): the time between writing `<Dataset>_sample.myG` and `<Dataset>.myG` matches our value in seconds. Run with `--our-index-unit ms` to turn the correction off.

| Dataset | Paper | Ours | Ratio | Check: gap between index files |
|---|---:|---:|---:|---:|
| Deezer | 0.07 s | 0.07 s | 0.94x | 0.38 s |
| Amazon | 1.05 s | 0.87 s | 0.83x | 3.87 s |
| DBLP | 2.50 s | 2.42 s | 0.97x | 11 s |
| Skitter | 53 s | 44 s | 0.83x | 2.5 min |
| Patents | 21 s | 25 s | 1.20x | 29 s |
| Pokec | 46 s | 59 s | 1.28x | 61 s |
| LJ | 76 s | 2.1 min | 1.65x | 2.2 min |
| Orkut | 5.2 min | 11.5 min | 2.22x | 11.7 min |
| Wise | 41.0 min | 57.7 min | 1.41x | 58.1 min |

The timestamp check is approximate: for the first datasets, the original script also built other methods' indexes between the two files, which makes the gap longer than the Star build alone.

![indexing time](index_time.png)

## Star index size

Paper: `Index-Size.csv`. Ours: size of `data/<Dataset>.myG` (the index of the full graph), in MiB (1,048,576 bytes).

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

Datasets more than 5% off the paper: **LJ, Orkut**. Since the index stores the graph, a larger index usually means our copy of that dataset has more edges than the one the paper used (a different version or different preprocessing).

![index size](index_size.png)

## Appendix: our run

These charts come from `our_results/` and have no equivalent in the paper. See `our_results/report.md` for the machine and resource details.

**Exp-II as drawn by the project's drawFig.py**

![Exp-II.jpg](ours_Exp-II.jpg)

**RAM over time**

![ram_timeline.png](ours_ram_timeline.png)

**Peak RAM by step**

![ram_by_step.png](ours_ram_by_step.png)

**Disk usage**

![disk_usage.png](ours_disk_usage.png)

