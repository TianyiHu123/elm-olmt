# Iter020 production resource characterization

Development-only four-site PPE2 baseline. The locked 655 training members generated 158,772,000 hourly rows per flux stage; the 164 held-out validation members generated 39,753,600 hourly rows. Jobs used Puma `standard/chopinsong/qual_qos_chopinsong` and `OLMT_puma`.

| Work | Observed elapsed | Optimizer iterations | Process CPU | Process high-water RSS | Observed allocated scratch |
| --- | ---: | ---: | ---: | ---: | ---: |
| Spinup C/N | 12.6 s | 800 each | 12.3 s | 0.29 GiB | none |
| GPP mapped fit | 8 h 53 m 58 s | 75 | 8 h 50 m 44 s | 59.2 GiB | 26.0 GiB |
| GPP training prediction and gate | 2 m 51 s | n/a | 2 m 48 s | 59.2 GiB | 0.59 GiB gate map |
| SR mapped fit | 3 h 32 m 28 s | 24 | 3 h 30 m 22 s | 63.8 GiB | 27.2 GiB, including gate map |

The stage values come from `fit_acceptance.json`; allocated mapped-file peak was 29,214,064,640 bytes. The successful scaled matrices and gate scratch were removed after fitting. Both spinup models reached the frozen L-BFGS 800-iteration limit with convergence warnings; GPP and SR had no convergence warnings. The reloadable artifact package, resolved configuration, and fit report occupy 448 KiB.

Fit job `24890246` completed `0:0` in 12:29:59 with batch MaxRSS `68100260K` (64.95 GB in `seff`) under 32 CPUs, derived 160 GB and 24 h. TotalCPU was 12:24:14; `seff` CPU efficiency was 3.1% of allocated core-walltime. The measured fit was effectively single-core despite the memory-derived 32 CPU allocation. Evaluation job `24906585` completed `0:0` in 6:29 with batch MaxRSS `3155712K` (3.01 GB), TotalCPU 5:19.293, and CPU efficiency 5.13% under 16 CPUs, derived 80 GB and 8 h. Its production computation reported 261.5 s, including 32.5/31.8/31.6/31.8 s for ABBY/JERC/OSBS/SOAP prediction. Retained evidence and plots occupy 711 MiB; no `.dat` scratch remains. The 20 GiB evaluation scratch cap was not approached.

## Prospective allocation guidance

- **Robustness leaves:** Start a separately approved campaign with 20 CPUs/derived 100 GB, 24 h, and a 50 GiB scratch reservation per 655-member leaf. The observed 65 GB batch RSS and 27.2 GiB allocated scratch leave explicit headroom. Trial two leaves first, then allow at most four concurrent leaves only after both finish within caps and live Qualified and xdisk aggregate headroom supports 80 CPUs, 400 GB and 200 GiB reserved scratch. Allow a bounded 28 CPU/140 GB/36 h/70 GiB same-scope resource retry in that future contract; iteration counts can change by split. These are proposed limits, not current scheduler authority.
- **All-development refit:** A separate 819-member refit has 1.25 times the hourly rows. Linear row scaling suggests about 81 GiB peak RSS, 34 GiB mapped scratch, and 15.6 h at the observed iteration counts, but optimizer convergence can change. Propose 28 CPUs/derived 140 GB, 36 h and 70 GiB scratch for its first reviewed attempt, with a future explicit retry ceiling. The fixed-test partition remains excluded from fitting and configuration choice.
- **Release evaluation:** After an independently approved all-development refit, 205 fixed-test members would have 1.25 times this evaluation's rows. An initial 8 CPU/derived 40 GB, 4 h and 10 GiB scratch allocation has large measured headroom for the same bounded evaluator; recheck implementation and retained-output sizes in that future package. This Iter020 validation split supplies neither fixed-test performance nor release-qualified uncertainty.

These reductions address observed over-allocation of CPUs for essentially single-core sklearn fitting and evaluation. They do not change the selected model configurations or authorize the 20-leaf campaign, refit, fixed-test evaluation, or publication.
