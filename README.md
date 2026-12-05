# Reproducing Exp-II of "Efficient Star-based Truss Maintenance on Dynamic Graphs"


**Original Paper:** Zitan Sun, Xin Huang, Qing Liu, and Jianliang Xu. *Efficient Star-based Truss Maintenance on Dynamic Graphs.* Proc. ACM Manag. Data (SIGMOD 2023), 1(2), Article 133. [https://doi.org/10.1145/3589278](https://doi.org/10.1145/3589278)

> **Authors' code:** [github.com/jinrdfh/TrussMaintenance](https://github.com/jinrdfh/TrussMaintenance/tree/master)


---

We reproduce **Experiment II** (Evaluation of two phases of Star): the time of Phase I and Phase II of a star insertion, on each of the paper's nine datasets.

**Original:** Figure 5 of the paper, Sun et al. (SIGMOD 2023) [[1]](#reference)

![Figure 5 of the paper: Phase I and Phase II time of Star per dataset](comparison/paper_results/figure_5.png)

<sub>Figure 5 from Sun et al. (SIGMOD 2023) [[1]](#reference). © 2023 Copyright held by the owner/author(s). Publication rights licensed to ACM. Reproduced for comparison.</sub>

**Ours:** the same experiment, reproduced on a Google Cloud VM

![Our Exp-II result](comparison/assets/exp2_phases.png)

As this experiment only needs a Star index, the authors' repository was trimmed and modified so that it builds resources and runs **only for the Star method**.

## Results

**Paper vs ours** (total insertion time; the paper gives Phase I / Phase II only as a chart, its Fig. 5, so we compare Phase I + Phase II with Table 3's Star insertion times):

![Exp-II: paper vs ours](comparison/assets/exp2_comparison.png)

| Metric | Ours / paper (typical) | Datasets within 0.8x-1.25x |
|---|---:|---:|
| Exp-II total insertion time (Phase I + II) | 0.15x | 1 of 9 |
| Star indexing time | 1.20x | 5 of 9 |
| Star index size | 1.07x | 8 of 9 |

Index size and indexing time match the paper closely, while our insertions are faster than the paper's. Full comparison: [`comparison/README.md`](comparison/README.md).

## Machines

### Local attempt (with Kaggle to filter the largest datasets)
We first ran the experiment on a laptop, where the authors' `filter.py` ran out of memory while preparing the LJ and Orkut datasets.

We filtered those two on Kaggle's free tier instead (Orkut needed our GPU rewrite of `filter.py`, using cuDF and `int32`).

Back on the laptop, building the Star index then ran out of memory even on datasets smaller than Orkut. Indexing clearly needed far more memory than we had, and working around it on Kaggle was not sustainable, so the final run used a Google Cloud VM.

This attempt, including the Kaggle notebook, is in the [`local_experiment`](../../tree/local_experiment) branch.

### Comparison

| | **Paper (authors' server)** | Local machine | Kaggle | **Google Cloud VM (final run)** |
|---|---|---|---|---|
| **Machine** | **Linux server** | Laptop, Windows + WSL2 | Kaggle notebook (free tier) | **`n4-highmem-32`, northamerica-northeast1-a** |
| **CPU** | **Intel Xeon E5-2630 v4 @ 2.2GHz** | Intel Core i7-11800H @ 2.30GHz | Intel Xeon @ 2.00GHz | **Intel Xeon Platinum 8581C @ 2.10GHz** |
| **Cores / threads** | **2 sockets x 10 cores** | 8 cores / 16 threads | 4 (2 cores x 2 threads) | **32 vCPUs** |
| **RAM** | **256 GB (+ 128 GB swap)** | 12 GiB (+ 3 GiB swap) | 30 GB | **256 GB** |
| **GPU** | - | - | 2x NVIDIA Tesla T4 (15 GB each) | - |
| **Disk** | - | 256 GiB (WSL2 virtual disk) | 57.6 GB | **50 GB** |
| **OS** | **Oracle Linux 8.7 (64-bit)** | Ubuntu 22.04.1 LTS (WSL2) | Kaggle notebook image | **Ubuntu 24.04.5 LTS** |
| **C++ compiler** | **gcc 8.5.0** | gcc 11.4.0 | - (not used) | **gcc 13.3.0** |
| **Python** | **3.8.17** | 3.10.12 | 3.13.16 | **3.8.20** |
| **Outcome** | **Reference results** | Failed: `filter.py` ran out of memory (LJ, Orkut); Star indexing ran out of memory on datasets smaller than Orkut | Used only to filter LJ and Orkut (Orkut via a GPU rewrite of `filter.py`) | **Completed** |

More detail on the VM, its RAM and disk use, and its cost: [`cost_analysis/README.md`](cost_analysis/README.md).

## Repository

| Folder | Contents |
|---|---|
| [`reproduce-exp-result/`](reproduce-exp-result) | Trimmed experiment: `master.sh` runs everything (download, Star index, Exp-II). Also holds the Star source code (`code/`), our RAM monitor and earlier runs (`results/`) |
| [`comparison/`](comparison) | Paper vs our final results, and the comparison report |
| [`cost_analysis/`](cost_analysis) | VM specs, resources used and cost |

`.gitignore` excludes datasets, indexes (`*.myG`), logs, compiled binaries and `*.txt` files, so some files named in the reports are not in the repository. `master.sh` recreates them.

## Reproduce

**Requirements:** Ubuntu 24.04, 50 GB of disk and 256 GB of RAM. With the settings below, Exp-II alone took about 40 minutes and peaked at about 206 GB of RAM on our VM.

The authors' code sets the number of repeats `N` (in `repeat.txt`) to `1` by default. In the paper, however, `N` is `100`: each reported time is the average over 100 stars. We therefore changed two settings:

- `repeat.txt` = `100`, as in the paper.
- `poolSize.txt` = `6`, because the default (`20`) made our machine run out of memory with `N` = `100`. Each of the parallel insertion processes loads its own copy of the index (about 32 GB for Wise).

> **Indexing is done once, not `N` times.** We changed `buildAllIndex.sh` so that it ignores `repeat.txt` and builds each Star index only once. Our goal was Experiment II; the index is only a means to that end, and averaging the indexing time over `N` builds would have been time-consuming without being essential.
>
> Instead, `master.sh` calls `genQueries.sh`, our script that generates the `N` query sets from `repeat.txt` and rebuilds only the small sample index they need, without rebuilding the full indexes `N` times.
>
> To go back to repeated indexing, uncomment the `repeat.txt` line in `buildAllIndex.sh` (line 5) and comment out the `genQueries.sh` call in `master.sh` (line 71).

```bash
# 1. System packages: C++ compiler, download tools, tmux, bc
sudo apt update
sudo apt install -y build-essential git wget curl unzip tar gzip tmux htop bc python3

# 2. Python 3.8 with numpy and matplotlib (the version the authors used)
curl -LsSf https://astral.sh/uv/install.sh | sh && source ~/.local/bin/env
git clone https://github.com/Doodoal/Reproduction-of-Experiment---Truss-Maintenance.git
cd Reproduction-of-Experiment---Truss-Maintenance/reproduce-exp-result
uv venv --python 3.8 .venv && source .venv/bin/activate
uv pip install numpy matplotlib

# 3. Run inside tmux so it survives disconnects (detach: Ctrl+B then D)
tmux new -s job
cd ~/Reproduction-of-Experiment---Truss-Maintenance/reproduce-exp-result
source .venv/bin/activate
bash master.sh 2>&1 | tee master.log

# Optional, in a second tmux session: record RAM use
tmux new -s mon
cd ~/Reproduction-of-Experiment---Truss-Maintenance/reproduce-exp-result
python3 ram_monitor.py
```

Reattach with `tmux attach -t job`. Results end up in `reproduce-exp-result/Exp-II/Exp-II.csv` and `reproduce-exp-result/Exp-II/Exp-II.jpg`.

## Reference

[1] Zitan Sun, Xin Huang, Qing Liu, and Jianliang Xu. 2023. Efficient Star-based Truss Maintenance on Dynamic Graphs. *Proc. ACM Manag. Data* 1, 2, Article 133 (June 2023). [https://doi.org/10.1145/3589278](https://doi.org/10.1145/3589278). Figure 5 (`comparison/paper_results/figure_5.png`) is a screenshot from this paper, reproduced here with attribution to compare it with our results. © 2023 Copyright held by the owner/author(s). Publication rights licensed to ACM.