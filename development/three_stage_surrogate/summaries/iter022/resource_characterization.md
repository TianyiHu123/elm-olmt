# Iter022 resource characterization and next-campaign recommendations

Puma `standard/chopinsong/qual_qos_chopinsong`, CPU-only `OLMT_puma`; derived memory is 5 GB per requested CPU. All four job scopes and all 30 screen leaves completed `0:0` without retry. `MaxRSS` is Slurm batch-step accounting; trial RSS is process high-water.

| Iter022 unit | Job | Allocation | Elapsed | Batch MaxRSS | Retained evidence |
| --- | --- | --- | --- | --- | --- |
| Preflight | `24913052` | 2 CPU / 10 GB / 1 h | 0:40 | 2013424K | 1.1 MB attempt |
| Screen, unthrottled 30 leaves | `24913126_[0-29]` | 1 CPU / 5 GB / 2 h each | 0:28–1:41 each | 312056K peak | complete candidate results |
| Aggregate | `24913339` | 1 CPU / 5 GB / 1 h | 0:19 | 284604K | 140 KB results |
| Thread benchmark | `24913455` | 8 CPU / 40 GB / 4 h | 2:57 | 2048032K | 90 MB results/input sample |

External Iter022 root was approximately 146 MB retained after all work, far below the 50 GiB attempt and 5 GiB successful-product limits. Live pre-submission xdisk quota remained 8.1/19.5 TB, with about 12 TB filesystem free; Qualified usage was 8/3290 CPUs and 40 GB/16998 GB. No scratch cleanup is needed; all hashes, source copies, logs, trial outputs, job mappings and decision evidence remain under the external root.

The 262000-row, two-epoch per-stage benchmark recorded 24 separate-process trials, maximum trial fit time 2.139 seconds and process RSS 450572 KiB. Median GPP fit seconds for 1/2/4/8 threads were `1.4612/1.4806/1.5753/1.5850`; SR `1.8140/2.0927/1.9364/2.0401`. No alternate passed the locked speedup gate. Keep one numerical-library thread independently for GPP and SR. The small sampled fit is a threading diagnostic, not a measured acceleration of the 158772000-row full production stage; selected spinup ID 27 also changes deployed upstream predictions relative to the benchmark's frozen Iter020 inputs.

## Subsequent 20-repetition full-chain robustness campaign — recommendation only

- **Initial leaf:** 20 CPUs, derived 100 GB, 24 h walltime and 50 GiB scratch reservation; one process, with `OMP_NUM_THREADS=OPENBLAS_NUM_THREADS=MKL_NUM_THREADS=NUMEXPR_NUM_THREADS=1` for both flux fits. The CPU count is primarily a memory allocation: Iter020's comparable 655-member full-chain fit used 12:29:59, batch MaxRSS `68100260K` (about 65 GB) and peak allocated scratch 29,214,064,640 bytes (about 27.2 GiB), while optimizer CPU use was effectively one core. Iter022's 262000-row benchmark does not justify reducing production memory or walltime.
- **Concurrency:** Start with two synchronized leaves (40 CPUs, derived 200 GB and 100 GiB reserved scratch aggregate). Review both complete full-chain, site/pooled and resource results before expanding to at most four simultaneous leaves (80 CPUs, 400 GB and 200 GiB reserved scratch). Recheck Qualified account, per-user limits, xdisk quota and filesystem capacity before each submission. The first leaf must provide full-chain confirmation for selected spinup ID 27 and one-thread GPP/SR; no separate confirmation fit is recommended.
- **Prospective same-science resource retry ceiling for a future package:** at most 28 CPUs/derived 140 GB/36 h/70 GiB scratch per failed leaf, only if a separately approved robustness contract grants it after diagnosis and independent review. This is a recommendation, not Iter022 scheduler or retry authority.

The first robustness leaf may differ in elapsed time or optimizer convergence because its selected spinup predictions differ from Iter020. Retain that measured evidence before altering future concurrency or resource advice. Full-chain robustness and the later four-site release each require separate kickoff approval.
