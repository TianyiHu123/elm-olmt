# Iter019 four-site PPE2 resource estimate

Status: Iter019 source dimensions, eligibility, scientific validation, and snapshot reader reload confirmed. The future fitting shapes remain provisional until a separately approved full-convergence pilot. This document authorizes no fitting, robustness array, fixed-test evaluation, or release.

## Resolved source dimensions

The four independently decoded transient pickles (ABBY, JERC, OSBS, SOAP) each declare 1,024 mapped members, no-leap origin `2018-01-01T00:00:00`, 61,320 hourly records, and complete-day model window `[720,61320)` = 60,600 hours. The raw 2018-2024 forcing files and timestamps are retained separately. The four-site model site-hours total `H=242400`. All 1,024 members passed the source-to-prepared checks and full scientific-validation gate.

| Member scope | Validated rows | Purpose |
| --- | ---: | --- |
| 655 training members | 158,772,000 | One development fold |
| 164 validation members | 39,753,600 | Same fold held-out validation |
| 819 development members | 198,525,600 | Future all-development refit |
| 205 fixed-test members | 49,692,000 | Structural input count here; later frozen evaluation only |

These rows are 1.1739% below the Iter018 illustrative four-site 61,320-hour model-window estimate, because actual model windows start at hour 720. One 655-member float32 mapped matrix is 27.309 GB (43 GPP features) or 27.944 GB (44 SR features). One 819-member matrix is 34.146 GB / 34.941 GB. The SR matrix plus one float32 target and gated-GPP vector is 29.214 GB per 655-member leaf or 36.529 GB for 819 members. Sequential stages and mapped-file cleanup remain required; scikit-learn allocations may exceed mapped bytes.

## Proposed future Puma shapes, requiring a separate pilot and contract

| Work unit | CPUs / derived memory | Walltime | Peak scratch reservation | Reason |
| --- | --- | --- | --- | --- |
| One four-site 655/164 baseline | 32 / 160 GB | 24 h | 100 GiB | Only 1.17% fewer rows than Iter018's illustrative case; Iter015 two-site fit reached 36.70 GiB and full-convergence four-site memory remains unmeasured. |
| One full-chain robustness leaf | 32 / 160 GB | 24 h | 100 GiB | Same fit shape as baseline. Start with at most two concurrent leaves in a separately approved pilot; allow `%4` only after real four-site peak memory, scratch and queue limits are confirmed. `%4` reserves 128 CPUs, 640 GB and 400 GiB aggregate scratch. |
| All-819 development refit | 40 / 200 GB | 24 h | 100 GiB | Iter016 two-site refit reached 41.63 GiB over 7:14:12; full four-site convergence unmeasured. |
| Separate 205-member fixed-test inference | 16 / 80 GB | 8 h | 20 GiB | 49.692M potential inference rows; no fixed-test fitting/tuning. |
| Robustness aggregation | 24 / 120 GB | 8 h | 30 GiB | Historical two-site aggregate reached 26.74 GiB; four-site product layout unmeasured. |
| Release validation | 16 / 80 GB | 4 h | 10 GiB | Historical two-site final validation reached 18.63 GiB; four-site replay unmeasured. |

The Iter018 2M/16M-row, two-iteration synthetic fit benchmark consumed about one effective CPU and 7.23 GiB Slurm MaxRSS at 16M rows; it does not establish full-convergence memory or time. Iter019 conversion used 24 CPUs/120 GB and reached 93,133,524K Slurm batch MaxRSS in 4:04, while `/usr/bin/time` reported 18,611,232K process RSS. That gap is consistent with file-cache accounting from four 18.59-GB pickle reads, so it is a data-preparation memory observation, not a fit benchmark. Validation attempt 1 used 16 CPUs/80 GB, took 4:03 and reached 38,020,260K batch MaxRSS before a corrected surface-unit metadata expectation was needed; successful attempt 2 took 5:14, TotalCPU 3:38.960, and reached 38,180,956K batch MaxRSS (~36.4 GiB). The source-to-prepared checks bounded scratch at 4,608,198,520 bytes, below the approved 40 GiB cap. The retained run and published dataset roots are 1,767,688,552 and 1,767,528,863 bytes, respectively, below their 16 GiB limits. Puma Qualified group limits observed at preflight are 3,290 CPUs and 16,998 GB with a 10-day individual walltime; shared current use and scratch availability must be rechecked before any later pilot or array. The 5 GB per CPU rule makes these CPU counts primarily memory-driven.
