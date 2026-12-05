# Iter018 bounded resource characterization

This is a planning estimate for a future four-site Puma campaign, not production execution authority. The only Iter018 fit benchmark repeated 1,344 fixture-derived hourly rows to 2 million and 16 million rows per GPP/SR stage, limited each MLP to two iterations, and did not publish a scientific model. Its report SHA-256 is `a684b84b18bd2f051d4fc1c11dd15bc942a56216d29a1516bb9b5e841efa6c23`.

## Measured basis

Benchmark job `24887402` completed `0:0` in 5:03 with TotalCPU 4:28.913, 16 allocated CPUs/80 GB, and batch MaxRSS `7581868K` (7.23 GiB). The 16-million-row SR stage used 44 float32 features and a float32 target: 2.88 GB mapped scratch. Its sampled fit peak was `6956500` KiB (6.63 GiB), process high-water `6952412` KiB; prepare took 15.30 s wall/10.28 s CPU, two-iteration fit 112.16/111.60 s, and bounded prediction 0.38/0.37 s. The matching GPP 16-million-row fit reached `6529928` KiB sampled RSS and took 90.94/90.46 s. Overall peak scratch was 2.88 GB, below the locked 16 GiB cap, and mapped files were removed after use. The difference between mapped bytes and fit RSS shows that scikit-learn allocates substantial in-memory working data; mapping alone does not bound fitting RSS.

Iter015 two-site 655/164 full-chain leaves used up to `38478540K` (36.70 GiB) at 16 CPUs/80 GB and 3:51:31–6:56:13 per leaf. Its aggregation used `28039984K` (26.74 GiB) at 12 CPUs/60 GB; final validation used `19535548K` (18.63 GiB) at 8 CPUs/40 GB. Iter016 two-site all-819 refit used `43654448K` (41.63 GiB) at 16 CPUs/80 GB over 7:14:12. These are measured historical peaks, not four-site bounds.

For an illustrative 61,320-hour configured model window at each of four sites, the site-hour count is 245,280. A window beginning after the required 720-hour history needs at least 62,040 hours of complete forcing. A 655-member fold has 160,658,400 training rows and 164-member validation has 40,225,920 rows; all 819 development members have 200,884,320 fit rows and 205 fixed-test members have 50,282,400 inference rows. The 655-member GPP/SR mapped feature matrices are 27.63/28.28 GB; the 819-member matrices are 34.55/35.36 GB. During SR fit, its mapped matrix, mapped target, and gated GPP vector total about 29.56 GB per 655-member leaf or 36.96 GB for all development. Stages are fitted sequentially and their scaled matrices are removed after each successful stage. Actual rows and offsets come from the configured site windows and member populations; inspect them before any production contract.

## Recommended Puma shapes for a future contract

| Work unit | CPUs | Memory | Walltime | Peak scratch reservation | Basis and condition |
| --- | ---: | ---: | ---: | ---: | --- |
| One four-site 655/164 development baseline fit | 32 | 160 GB | 24 h | 100 GiB | Four-site fit may approach roughly twice the two-site 36.70 GiB peak; 16M-row SR fit RSS was about 2.5 times mapped X+target size. Includes validation and failed-attempt headroom. |
| Twenty full-chain robustness repetitions | 32 per leaf | 160 GB per leaf | 24 h per leaf | 100 GiB per leaf | One 655/164 fit per leaf; use array concurrency `%4` only with at least 128 allocated CPUs, 640 GB memory, and 400 GiB aggregate scratch available. Twenty leaves at `%4` require at least five scheduling waves, plus queue time. |
| All-development 819-member refit | 40 | 200 GB | 24 h | 100 GiB | 200.88M illustrative rows; two-site refit peak 41.63 GiB and 7:14:12, with four-site scaling and sklearn fit-copy margin. |
| Separate 205-member fixed-test evaluation | 16 | 80 GB | 8 h | 20 GiB | 50.28M illustrative inference rows, written/batched; no fixed-test fitting or tuning. |
| Robustness aggregation | 24 | 120 GB | 8 h | 30 GiB | Two-site historical aggregate peak 26.74 GiB; reserve for four-site products and temporary arrays. |
| Release validation | 16 | 80 GB | 4 h | 10 GiB | Two-site historical final peak 18.63 GiB; four-site metadata, inventory and replay headroom. No publication is authorized by Iter018. |

Puma derives approximately 5 GB requested memory per CPU under this account. The fit recommendations therefore allocate CPUs mainly to obtain memory. Benchmark TotalCPU/wall was 0.89 effective CPU despite 16 allocated; the MLP fit phase was about one effective CPU. Do not interpret 32 or 40 allocated CPUs as that many independent fitting workers. Aggregation and validation also need separate measurement under their eventual four-site implementations.

These shapes are provisional. The 1,344 unique fixture rows were repeated, only two MLP iterations were timed, and a 50 ms sampler can miss short phase peaks; the Slurm MaxRSS and cumulative process high-water are retained alongside sampled phase RSS. Full convergence, real forcing/target distributions, actual model windows, scikit-learn internal copies and validation subsets, network I/O, and aggregate product layout can change memory and walltime. Recheck all dimensions and storage availability, then run a separately approved bounded production pilot before the 20-leaf array or release package. No production training was performed here.
