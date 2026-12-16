# Iter021 resource characterization

Measured on Puma Qualified `standard/chopinsong/qual_qos_chopinsong`; Slurm memory requests use 5 GB per CPU. All jobs and array leaves completed `0:0`; `MaxRSS` is Slurm batch-step accounting, and retained sizes are approximate `du` values.

| Work unit | Job | Allocation | Elapsed | Batch MaxRSS | Retained attempt |
| :--- | :--- | :--- | :--- | ---: | ---: |
| Preflight | `24910285` | 2 CPU, 10 GB, 1 h | 0:32 | 2031604K | included in output root |
| Screen, 24 leaves `%8` | `24910363_[0-23]` | 1 CPU, 5 GB, 2 h each | 1:03–10:40 each | 306488K peak | 41 MB |
| Aggregate | `24910882` | 1 CPU, 5 GB, 1 h | 0:32 | 513768K | included in output root |
| Attribution | `24911004` | 8 CPU, 40 GB, 3 h | 7:08 | 4258156K | 514 MB |

The observed spinup screen and frozen attribution fit comfortably within approved compact allocations. The largest screen leaf used about 0.30 GB reported batch RSS, and attribution about 4.06 GB, while keeping their exact approved allocation for reproducibility. Last pre-submission `uquota` reported xdisk `8.1/19.5 TB`; the user confirmed xdisk validity through Iter021. No conditional benchmark or full-chain job ran, so this iteration adds no production fit timing evidence or basis for changing the approved future 20 CPU/100 GB/24 h initial fit or 28 CPU/140 GB/36 h retry ceiling. Retain all source, result, review, mapping and accounting evidence; no scratch cleanup is needed for this closeout.
