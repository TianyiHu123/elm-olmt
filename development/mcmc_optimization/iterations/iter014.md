# iter014 — PPE2 branch integration, configuration-driven calibration framework, and four-site validation

## Status and authority

- Iteration ID `iter014`; status `completed`; phase `closed`; started 2026-12-06T04:57:17-07:00; closed 2026-12-06T21:55:03-07:00.
- The completed/closed fields in this staged closeout record become effective only after four-record validation, independent closeout review and the authorized local closeout commit are verified. Until then the live lifecycle remains at closeout review.
- Work type `implementation | branch integration | observation release | numerical validation | benchmark`.
- User response `approved` to the consolidated Iter014 runtime contract, observed before the recorded start time above. No narrower approval is inferred from the preceding plan-amendment response.
- Primary agent is the sole writer, scheduler operator, decision maker, and closeout owner. All reviewers are distinct and read-only.
- Branch `feature/mcmc-optimization`; kickoff HEAD `b90c28631e5dcd42a02ac8911f61d553634e7fe8`; clean at kickoff; remote branch at `124e8385546530d3a18eca3662c4b9e46db9bed8`. No push authority.
- Campaign plan `development/mcmc_optimization/MCMC_OPTIMIZATION_PLAN.md` SHA-256 `c3fdf7b8cd9ee4e158b4221056a6d673d0d3a4d1e5e43ee329d18be38d12aea8`; WORKFLOW SHA-256 `5d55cbfd76aeee00d36f5e98629a2f41815c84ed324f8de41ecb3bc8b7547b10`; alignment `aligned`; deviation `none`. Historical iteration hashes are unchanged.
- System University of Arizona Puma; login host `junonia.hpc.arizona.edu`; profile `development/hpc/puma_mcmc_worktree.md` inheriting `development/hpc/puma.md`; account `chopinsong`; partition `standard`; QoS `qual_qos_chopinsong`; environment `OLMT_puma`. Compute-node environment identity is a preflight gate.
- Run slug `mcmc_optimization_iter014_ppe2_integration_validation`; output root `/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter014_ppe2_integration_validation`; publication root `/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/observation_products/release_0003`. Both were absent before approved initialization. User confirmed `/xdisk` validity through Iter014.

## Frozen dependencies and scientific scope

- PPE1 regression: prior `ppe1`, coordinate `ppe1_prior_unit_logit_boundary_v2`, ABBY/JERC, coupled surrogate manifest `4bdc91e2eed6ad8b8228bbc814767fe739a649599c197fade4bf9256ceab543a`, observation release_0002 catalog/manifest/validation `19bdc16534942d74595dfd1545fb20deff135005abc1a5287ab9e64bc1349027` / `46db205dffea320333666e9e5b237ae4ec8ed948077f55284f6931335191796e` / `d07c1fafaa366710940d4caf851f1ff07ca93f34ede06fad4d6010432ea69004`, Iter015 uncertainty manifest `293277a89bfa55bed100bf2e00476d26c39614e22dfb1a81eb3953c823df77e9`, and published PPE1 depth. Frozen scientific-input manifest `development/mcmc_optimization/slurm/iter006/scientific_inputs.json` SHA-256 `faae90d71f1d141474c60883eb4cf83436f4211cd96af1fff7b7d390f8f1a90c`; Iter007 selection SHA-256 `e8414e4ad9b5ed4e76fdc7ba428c570a975fd28999f528d11d9e75eb4e430caa`.
- Selected surrogate source branch `feature/three-stage-surrogate`, exact commit `502c362de12b110fb51e297d208e5cea483d3437`. PPE2 stable release `/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/NEON_ppe2_vertc/surrogate_products/three_stage_abby_jerc_osbs_soap/release_0001`: release manifest `be9950efeb8644e2226df23be3c3fecb656880e40bafc3a11deac63628acc3ff`, parent catalog `fb46b29747343fc96044edb384a0361656ea8ac2d1cb5000d9973d12211103d3`, snapshot `469bd37871f1ba88bf74b7fd670291c8645548b1cbec550017d63f339cbcd334`, split `27ac2e43bc531b73359233a56c5cc57a139531626db17f2b3247c50381216936`. Its 76 manifest payloads passed read-only hashes at kickoff. Use actual inner artifact manifest, inference contract, source and feature schemas; output policy `hard_zero_v1`.
- PPE2 design root `/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/NEON_ppe2_vertc/params`. The seven authoritative file hashes in `model_ELM/mcmc_prior.py:EXPECTED_FILE_HASHES[PPE2]` matched read-only SHA-256 at kickoff. The canonical 18 physical columns are `k_l1,k_l2,k_l3,k_s1,k_s2,k_s3,k_s4,k_frag,rf_l1s1,rf_l2s2,rf_l3s3,rf_s1s2,rf_s2s3,rf_s3s4,act25,leaf_long,leafcn,frootcn`; PPE2 conditional `k_s4` is `[8e-5,min(1e-3,k_s3)]` with normalized log-uniform density. Preserve conditional leaf/root C:N density and exact support.
- PPE2 Iter023 development-only uncertainty handoff SHA-256 `d21b5b73a25d8af788d895960900fdabdf8577a851bdc473606bd57917c86178`; products manifest `9beec32fd523262b4f80b4571542ac7bc81490e253a06b6f307d2eb59983d703`. Retain 819 development members/site, 20 overlapping held-out repetitions, member-level aggregation, equal weighting and surrogate C/N covariance `ddof=0`. The 205 protected fixed-test members never estimate surrogate uncertainty.
- Independent sites ABBY/JERC/OSBS/SOAP have indices 0/1/2/3. No-leap origin `2018-01-01 00:00:00`, model window `[720,61320)`, 720 antecedent hours, site-specific separate GPP/SR observation masks, daily primary GPP/SR, fixed C/N observation CV 0.30 with 0.20/0.50 supported, member chunk 16. Full-profile stocks are depth-adjusted using a PPE-specific operator. PPE2 depth estimation uses the complete eligible 1,024-member/site preprocessing ensemble for fractions, residual mean and paired covariance `ddof=1` only; protected members cannot be independent combined-operator evaluation data. Retain the fixed bias sign and `Sigma_total=Sigma_obs+Sigma_sur+Sigma_depth` including C–N off-diagonal.
- SOAP GPP uses QC-accepted DT only: `raw=DT`, `gated=max(0,raw)`, hourly observation sigma `max(0.10*abs(raw),0.05)` in gC/m2/day, daily RMS of hourly sigmas. NT and half-difference remain missing. This is a fixed heuristic observation-error fallback, separate from PPE2 surrogate uncertainty. ABBY/JERC observation-only files are copied byte-identically from release_0002; OSBS and SOAP SR/soil follow established release_0002 methodology.

## Approved finite work units and gates

1. **WU1 controlled merge:** deterministically choose 32 valid historical Iter012 Sobol vectors/site and capture exact PPE1 physical parameters, predictions, observation-space stocks, prior densities, L0/L1/W8 components, physical scores and coordinate mappings under four threads before merge. Merge only source commit `502c362...`; preserve a file-level conflict-resolution ledger and historical campaign records. Keep a byte-identifiable PPE1 legacy numerical path or an independently validated compatibility implementation; never blindly replace or bypass source hashes. Independently review the merge and pass compute-node PPE1 regression and checkpoint compatibility before one local merge commit.
2. **WU2 configuration, inference and coordinate architecture:** all reusable stages consume one validated scientific configuration, with deterministic backward compatibility for PPE1. Register historical PPE1 and selected `load_general_release` / `GeneralCoupledInference.predict_to_arrays` PPE2 adapters; validate manifests, support, schemas, sites, forcing/calendar/history, units, sequential target-free prediction and GPP gating. Register `ppe1_prior_unit_logit_boundary_v2` and `ppe2_prior_unit_logit_boundary_v1` with forward/inverse maps, analytic Jacobian and independently validated finite-precision policies. Test generator parity, conditional transitions, exact support, extreme logits, geometry, numerical events and fatal cross-prior/cross-coordinate restarts. A release number alone never selects science.
3. **WU3 observation release_0003:** verify release_0002 identities; copy ABBY/JERC `flux_hourly.nc`, `flux_daily.nc`, `soil_cn.json`, `qc_report.json` byte-for-byte, not PPE1 `uncertainty.nc`; independently hash source/destination. Build OSBS by Iter007 GPP and Iter002 SR/soil rules and SOAP DT-only GPP with the same temporal/QC/history rules. Reproduce SOAP 122,736 native halves, zero finite NT, 34,221 QC-accepted finite DT, 252 eligible days, 729 interpolated eligible hours and annual counts 69/4/36/36/27/18/62; discrepancy blocks publication. Derive OSBS actual coverage. Reuse released PPE2 surrogate uncertainty; derive site-specific full-precision depth means/fractions and `ddof=1` covariance; validate total covariance symmetry, finiteness and positive definiteness. Independent staged review precedes catalog-last publication; verify published manifest and old→new→old loading before PPE2 posterior preflight.
4. **WU4 reusable stages:** adapt `preflight_calibration.py`, `initialize_calibration.py`, `sample_calibration.py`, `validate_calibration_restart.py`, `postprocess_calibration.py`, `synthesize_calibration.py`, `export_calibration_parameters.py` and supporting modules. Correct F02 isolated-day markers and color continuity; integrate corrected F10 estimation-harmonic assessment; retain raw/detrended/innovation diagnostics, L0 fallback, production family gates and small-linkage supplements. Test zero/multiple families, representatives, outliers, missing transfers, invalid harmonic, different counts and release names, and single/two/four sites. A two-population integration fixture is not assessable for the production family gate; separately test the actual six-population method synthetically. Verify three-row text and NetCDF fixture exports at all four sites, untouched templates/metadata and no ELM run.
5. **WU5 four-site validation:** after WU3 publication, pass each site's prior/adapter/observation/depth/likelihood preflight, direct released-inference comparison, chunk invariance, deterministic replay and fail-closed identity fixtures. Draw exactly 1,024 fresh Sobol/site, two disjoint 64-walker populations/site, actual L1-or-L0-fallback and W8 targets/site, then 16 eight-step primary M3 chains and 16 exact four-plus-four restart replays from matched starts/seeds. Checkpoints at steps 4/8; invalid restarts start zero proposals. Retain all walkers at steps 5–8 plus at most 16 best states/chain, maximum 4,352 selected origins before deduplication; evaluate at most 36 cross-site transfers. Publish fixture-only common errors, Pareto, rank-minimax, family and export products without convergence or optimized-parameter claims.
6. **WU6 performance:** after scientific dependencies and before initialization, use a deterministic valid 16-member/site batch; compare threads 1/2/4 in separate processes with one warm-up and two timed repeats, chunks 1/2/4/16 within the evaluation cap, cold/warm loading, stage/feature/posterior cost, peak RSS, storage and M3 throughput. Sampling remains four threads/chunk 16. Stop for fresh authority if fixed walltime, memory or storage cannot support the approved scope.
7. **WU7 assessment and closeout:** publish `PPE2_INTEGRATION_VALIDATION.md`, compact evidence and a proposed later production configuration; apply every immutable gate and independent review. Close with exactly one registry row, one cumulative-summary section, reconciled report/summary/registry/handoff, retained four-record validator command/output/identity, terminal accounting, independent closeout review, and at most one scoped local closeout commit. The next record contains one complete planning-only production proposal or terminal declaration. No push or automatic production iteration.

## Numerical, initialization and scientific-work contract

- Prediction parity: flux `abs(delta)<=1e-5+1e-10*abs(reference)`; soil stock `<=1e-8+1e-10*abs(reference)`. Absolute flux/physical-target score `<=5e-5`, prior/C/N score `<=1e-10`, component sum `<=1e-9`; rank inversion beyond a `1e-4` score tie fails. Same-setting deterministic replay and stricter applicable release gates remain binding. Do not weaken any gate under retry authority.
- Sobol seed `140000+site_index`; population seed `141000+100*site_index+population_id`; sampler seed `142000+1000*site_index+100*target_index+population_id`. Design seed 2026 is distinct. Pool: union target top quartiles, each target top 128 retained, maximin fill to at most 640; two disjoint populations with 16 anchors/target plus 32 diversity walkers. Exact uniqueness/support/finiteness, prior-unit span `>1e-6`, centered singular ratio `>1e-6`, positive separation and actual emcee independence gate. No adaptive Sobol expansion.
- AR(1): first `floor(2N/3)` eligible dates for estimation, eight estimation-only representative states, mean plus first annual harmonic for diagnostics, at least 30 actual adjacent-day pairs, valid harmonic fit and median rho in `(0.20,1)`. Later assessment uses the estimation harmonic; discrepancy `>0.20` or inadequate later coverage is a warning. L0 replaces L1 only if neither flux qualifies. W8 uses independent flux and joint C/N weight 8.
- M3 DE weight 0.50, gamma0 `0.19833333333333333`, sigma `1e-5`; corrected snooker weight 0.50, gammas `1.7`. Planned primary proposals 8,192 and exact-restart replay proposals 8,192, total 16,384. Keep target scores separate.
- Planned fresh Sobol vectors exactly 4,096. Planned nonproposal surrogate-vector evaluations at most 15,000, additional retry allowance 15,000, absolute cap 30,000. Planned M3 fixture proposals 16,384, additional retry allowance 16,384, absolute cap 32,768. Count every evaluated vector and every proposal including rejection/replay. Production proposals, new ELM simulations and surrogate fits are zero.

## HPC submissions, storage and review authority

| Stage | Planned submissions | CPUs/task | CPU-derived memory | Walltime |
| --- | ---: | ---: | ---: | ---: |
| Pre-merge PPE1 reference | 1 | 4 | 20 GB | 1 h |
| Merged PPE1 regression | 1 | 4 | 20 GB | 2 h |
| Observation/scientific-input preparation | 1 | 4 | 20 GB | 2 h |
| Staged observation validator | 1 | 4 | 20 GB | 1 h |
| Reviewed observation publication | 1 | 2 | 10 GB | 1 h |
| Four-site PPE2 preflight/benchmark array | 1 | 4/leaf | 20 GB/leaf | 2 h/leaf |
| Four-site initialization array | 1 | 4/leaf | 20 GB/leaf | 4 h/leaf |
| Four-site M3/restart array | 1 | 4/leaf | 20 GB/leaf | 6 h/leaf |
| Four-site post-processing array | 1 | 4/leaf | 20 GB/leaf | 4 h/leaf |
| Cross-site synthesis | 1 | 4 | 20 GB | 2 h |
| Final integrity/regression validator | 1 | 4 | 20 GB | 2 h |

- Eleven planned submissions, ten additional shared retry submissions, total cap 21. Each site array has four identified leaves and at most four concurrent leaves. Omit explicit memory directives. Use `qual_qos_chopinsong` consistently.
- Shared retries cover unchanged scheduler/node/transport failures and independently re-reviewed contract-preserving preflight, narrow API/interface, plotting/logging, derived metadata/bookkeeping, gate-preserving validator or exporter corrections. Every additional `sbatch` uses a retry and total slot, including dependent validation/publication. Preserve failed evidence, exact diff, refreshed hashes, re-review and affected reruns. Scientific methodology, source/schema outside the approved interface, masks, uncertainty, numerical gates, resources or published products require fresh approval.
- Combined new iteration-root plus published release apparent-size cap 16 GiB including failed attempts; published release cap 256 MiB. Layout `manifests/`, `submitted/`, `preflight/`, `regression/`, `integration/`, `staging/release_0003/`, `benchmarks/`, `initialization/`, `fixtures/`, `products/`, `figures/`, `validation/`, `reviews/`, `accounting/`, `failed_attempts/`, `summary.md`. Historical bulk products stay in place, read-only. No cleanup or overwrite.
- Before each submission verify physical worktree/branch/plan/head+diff, exact source and submitted-copy manifests, dependencies, environment, account/QoS, headroom, predecessor gates and all remaining caps. Submit only exact reviewed copies with `sbatch --parsable` outside sandbox, immediately verify and record job identity, then monitor every five minutes until complete parent/leaf/batch/extern terminal `sacct` accounting. Empty `squeue` is insufficient. Unknown state grants no retry or cancellation.
- Independent read-only reviews gate pre-merge/merge package, merged implementation, staged observation science, publication integrity, four-site preflight readiness, initialization/restarts, final products/benchmark, and closeout records. Reviewer block requires preservation, correction within authority and passing re-review.
- Outside-sandbox `scancel` applies only to exact recorded Iter014 scopes after verified identity mismatch, duplicate execution, unauthorized scope or imminent storage/scientific-work cap violation, followed by terminal accounting. No cancellation for unknown state.
- Git authority: one controlled local merge commit only after independently reviewed merge/PPE1 gates; at most one scoped Iter014 closeout commit after final gates. No push, destructive reset, force update or unrelated branch change.

## Acceptance and current ledger

- Success decision `ppe2_four_site_calibration_framework_integrated_and_validated`; acceptance `pass_with_scientific_limits` when all required integration gates pass with the SOAP heuristic uncertainty and short-chain non-convergence explicitly disclosed. Any failed required gate prevents four-site production readiness. Classify scientific, technical and infrastructure failures separately.
- At initialization: 0/21 submissions, 0/10 retries, 0/30,000 nonproposal evaluations, 0/32,768 fixture proposals, no active Iter014 job. Exact work-unit scripts/configs, package hashes, job IDs, monitoring, reviews, results and closeout evidence will be appended here as they exist.
- Initial external layout and `slurm/iter014/` and `summaries/iter014/` were created under approval; publication root remains absent until its staged gate. Independent read-only design reviews found that the Iter012 config embeds the historical plan hash and its Sobol cache lacks raw hourly flux, so WU1 uses a new Iter014 identity-bound reference config and fresh four-thread inference without editing Iter012. They also identified the shared inference/spinup source-hash changes and PPE1-only observation/release loader bindings, and the need to branch SOAP GPP only by validated observation policy. These are preparation findings, not the prepared-package approval.
- WU1 attempt 001 prepared under `submitted/premerge_reference_001/`: canonical `slurm/iter014/premerge_reference.py`, `premerge_reference_config.json`, `run_premerge_reference.sh`, `premerge_reference.slurm`; submitted config and scripts are byte-identical. Source manifest SHA-256 `730fdf28a71ce3e7f5882d6921020eb6a566433372002b488cb6548b84bb9319` (67 files); submitted package manifest SHA-256 `8dbdc3915981f59f1d6421ff3465bd0fdc946b2ef0` (six files); submitted Git patch `02f21be9e7b0bad36d14e9b09bcd5662df82647a3f85314f3b85ce133364ef22`. Static Bash syntax, JSON schema/count, `git diff --check`, manifests and canonical-copy checks passed. Independent read-only package review `pass_with_concerns` is retained at external `reviews/premerge_reference_package.json`, SHA-256 `4be74d1f2aaf397f4d86c841f89de0723159c0bce6bf0162011311322be9e4fe`; its two pre-submission concerns were closed by live Git-diff comparison and binding all hashes in `accounting/premerge_reference_001_presubmit.txt`. Planned output `preflight/ppe1_reference/attempt_001/{ABBY,JERC}/reference.npz` and summaries; at most 64 nonproposal evaluations and zero proposals.
- Submitted exact reviewed copy with `sbatch --parsable` on 2026-12-06T05:44:06-07:00; returned job ID **24974339**. `scontrol show job 24974339 -o` immediately verified command, account `chopinsong`, `standard`, `qual_qos_chopinsong`, one task, four CPUs, CPU-derived 20 GB, one-hour limit, compute node `r7u02n2`, and logs `preflight/ppe1_reference/logs/reference_24974339.{out,err}`. Submission count 1/21, retries 0/10. Exact command is recorded in the pre-submission ledger. Job was RUNNING at first identity verification; terminal accounting is pending.
- Job `24974339` is terminal: parent and batch `FAILED 1:0` after 42 s, extern `COMPLETED 0:0` after 43 s; batch MaxRSS 2,091,660 KiB on `r7u02n2`. Exact three-row accounting is retained at `accounting/premerge_reference_001_terminal.psv`; no active job. Failure was `RuntimeError: cache GPP parity` at the first site's comparison before output publication. The reviewed harness sent all 32 selected ABBY members in one inference call, while the Iter012 cache builder predicted in 16-member batches. This is a candidate batch-shape numerical mismatch; its magnitude is not yet measured. Attempt 001 consumed 32 nonproposal surrogate vectors, zero proposals, one planned submission; counters 1/21 submissions, 0/10 retries, 32/30,000 nonproposal vectors, 0/32,768 proposals. Preserve the empty attempt directory and logs. No numerical threshold or scientific input has changed.
- Attempt 002 contract-preserving correction uses two 16-member calls per site, matching the historical cache's call size, while retaining the exact 32 selected cache indices/site. It uses mapped physical vectors consistently for predictions, prior and transformed score; archived original cache vectors remain separate comparison evidence. It records measured cache deltas and failing-element counts before the unchanged parity gate. Two independent review blocks exposed and corrected physical-vector/score and transformed-score consistency issues. Final independent read-only re-review `pass_with_concerns` is retained at `reviews/premerge_reference_retry_002.json`, SHA-256 `4e639a53f271cef3691127a824d967851614624dec8fdcd7f09c058e62e38891`; the concern is that differing batch companions and remapped bits leave cache parity empirical. Source/package/patch SHA-256 `f18afaa431b4c62b48aa19bf25f769ee77aa6c4e9559bac16c47992a962ce0fe` / `272befeb48e848e2400e612550e3786053db110d07b02d011d623613dcad5722` / `74e55f7a3e41d2d69dbb285f0d15edbc49df2250e3923a8ba29a20c1f8f1cb89`; all pre-submit checks and live Git diff comparison passed. Exact correction and pre-submit gate are in `submitted/premerge_reference_002/` and `accounting/premerge_reference_002_presubmit.txt`.
- Submitted reviewed retry with `sbatch --parsable` on 2026-12-06T05:55:56-07:00; returned job ID **24975166**. Immediate `scontrol` verification showed exact submitted script, account `chopinsong`, `standard`, `qual_qos_chopinsong`, one task, four CPUs, CPU-derived 20 GB, one-hour limit, compute node `r6u19n2`, and logs `preflight/ppe1_reference/logs/reference_24975166.{out,err}`. Counters now 2/21 submissions, 1/10 retries, at most 96/30,000 nonproposal vectors if this attempt completes, zero proposals. Job was RUNNING at first identity verification.
- Retry job `24975166` is terminal: parent/batch `FAILED 1:0`, extern `COMPLETED 0:0`, 52 s, batch MaxRSS 2,198,740 KiB. Exact accounting is retained at `accounting/premerge_reference_002_terminal.psv`. The unchanged cache GPP parity gate failed on ABBY: three daily elements exceeded `1e-5+1e-10*abs(reference)`; maximum absolute difference `1.1344750724617825e-05`. ABBY SR maximum delta `1.3510386147608244e-06` and full-stock maximum `4.0745362639427185e-10` passed their respective gates. Derived evidence is at `preflight/ppe1_reference/attempt_002/ABBY_cache_parity.json`. JERC was not evaluated. The attempt consumed 32 ABBY nonproposal vectors and zero proposals. Cumulative counters: 2/21 submissions, 1/10 retries, 64/30,000 nonproposal evaluations, 0/32,768 proposals; no active job. Neither the threshold nor scientific inputs were changed.
- Independent read-only contract review confirmed that the failed cache comparison was an additional, inapplicable comparator: Iter012's `1e-5` thread gate compared thread four versus thread one on the same fixed Iter011 batch, whereas Iter014 selects Sobol-cache vectors for a fresh four-thread baseline and requires later postmerge-to-premerge parity. Attempt 002's three failed ABBY cache elements and maximum delta remain immutable evidence; the threshold is unchanged. The narrow attempt 003 validator correction records cache values/deltas/failed counts as diagnostics, leaves mapping/support/score gates intact and preserves the approved future parity requirement. Independent read-only package re-review `pass_with_concerns` is retained at `reviews/premerge_reference_retry_003.json`, SHA-256 `07e9ab3fa3f590d7f2d949b696ad3ca95cd1e6b71f25a0c48ee180037ad4ee43`. Source/package/patch SHA-256 `c3a24718322d8edd00ee9ee5decb8f8573aa1f2fe5200a48a1492613e5918f41` / `5381e397cfa5459ceff73d3c08d75e539fa4ce900002f53eab770d67d047463c` / `2900c88445a1dfcc4282fb2634065255b1090aa4649377c3dcbe2514141c0829` all passed static pre-submit checks. The reviewer requires the later post-merge harness to enforce exact-reference parity under the original tolerances.
- Submitted exact attempt 003 package via `sbatch --parsable` on 2026-12-06T06:03:22-07:00; returned job **24975347**. Immediate `scontrol` verification showed account `chopinsong`, `standard`, `qual_qos_chopinsong`, one task/four CPUs/CPU-derived 20 GB/one hour, node `r7u04n2`, exact `submitted/premerge_reference_003/premerge_reference.slurm`, and logs `preflight/ppe1_reference/logs/reference_24975347.{out,err}`. Counters 3/21 submissions, 2/10 retries, at most 128/30,000 nonproposal evaluations if complete, zero proposals. Job was RUNNING at first identity check.
- Job `24975347` completed `0:0` for parent/batch/extern after 1m55s on `r7u04n2`; batch MaxRSS 2,031,136 KiB. Terminal three-row accounting is retained at `accounting/premerge_reference_003_terminal.psv`. Compute-node log reports `ITER014_PPE1_PREMERGE_REFERENCE_PASS evaluations=64 proposals=0`. Manifest `preflight/ppe1_reference/attempt_003/manifest.json` binds base commit, plan, submitted config, Python 3.11.15, NumPy 1.26.4 and actual four-thread OpenBLAS/OpenMP pools. It records 32 vector evaluations/site, no proposals, ABBY GPP/SR counts 333/1,083 and JERC 463/2,046, with output archive SHA-256 `0012046c29e048c70230faae94eeefa09cc9fa307f96a8ba4a74eab37e12e050` / `e47a64abe13b5d5b92201f9c45650296c76dcfb8396caab37081a4fddea365ec`. Cache-only diagnostics remain failed: ABBY 3 GPP elements, maximum `1.1344750724617825e-05`; JERC 2, maximum `1.0649363199277673e-05`; SR and stocks have zero failed elements. Mapped versus original physical maxima are `1.7763568394002505e-15` / `3.552713678800501e-15`. These measured failures remain visible and do not change the future post-merge gate. Cumulative counters 3/21 submissions, 2/10 retries, 128/30,000 nonproposal evaluations, 0/32,768 proposals; no active or unaccounted job.
- Independent read-only completed-reference evidence review passed, retained at `reviews/premerge_reference_evidence.json` (SHA-256 `2f8d2b5aefe3a380992f06a5a8888f316d521c5267ca64926a40e5c7883632ff`). The file-level `slurm/iter014/merge_resolution_ledger.md` SHA-256 `3a1d68b4ac3e303e035114ef2a1646b8edff61640b9e76998511af87e1fc14b3` passed independent read-only review. `git merge --no-commit --no-ff 502c362de12b110fb51e297d208e5cea483d3437` staged the exact selected source without a commit or unmerged path; destination HEAD remained `b90c286...`. The selected inference/spinup hashes match the ledger. PPE1 adapter provisionally recognizes only the complete historical source-hash set or complete exact selected set, binds source_file to the imported worktree implementation and rejects mixed/unknown sets; historical hashes remain explicit.
- Planned merged PPE1 regression package `submitted/postmerge_regression_001/` passed independent read-only static review `reviews/postmerge_regression_package.json`, SHA-256 `fe04da8f93fecac2b4559e739e6545229a4029a530b028fb0b5f97262c610e86`. Source/package/Git-HEAD-diff SHA-256 `fe7671934c13aa507d042e3244b7c4b9791b2368c5bb5841dae4b2616412eb49` / `85229ed1d4fe79d42413fab5940a34de4cc6bd77631a1ef832f154b5151ced9b` / `7d26909aae2362356a9157dd1db11150e395c717c172c387b8cd2dda0ef5f5de`; pre-submit checks and exact source/package manifests passed. The script verifies every pre-merge reference payload hash before evaluation, compares all approved PPE1 numerical classes and tests mixed/wrong source and historical checkpoint identity rejection without proposals.
- Submitted exact regression package with `sbatch --parsable` on 2026-12-06T06:24:37-07:00; returned job **24975385**. Immediate `scontrol` verification showed exact command `submitted/postmerge_regression_001/postmerge_regression.slurm`, account `chopinsong`, `standard`, `qual_qos_chopinsong`, one task/four CPUs/CPU-derived 20 GB/two hours, node `r7u14n2`, and logs `regression/ppe1_postmerge/logs/regression_24975385.{out,err}`. Counters now 4/21 submissions, 2/10 retries, at most 192/30,000 nonproposal evaluations if complete, zero proposals. Job was RUNNING at first identity check. No merge commit yet.
- Job `24975385` completed `0:0` for parent/batch/extern in 2m05s on `r7u14n2`; batch MaxRSS 2,040,740 KiB. Terminal accounting is retained at `accounting/postmerge_regression_001_terminal.psv`. Compute-node log reports `ITER014_PPE1_POSTMERGE_REGRESSION_PASS evaluations=64 proposals=0`. The immutable result `regression/ppe1_postmerge/attempt_001/regression_report.json`, SHA-256 `3236460a578b993da01ab796ba17432f9d5368272526e72fce5d6ef5206ddcd3`, records *zero* numerical delta for both ABBY/JERC across hourly raw/gated GPP, hourly SR, eligible daily GPP/SR, full/depth C/N stocks, physical prior and all L0/L1/W8 components. Each post-merge `reference.npz` is byte-identical to its reviewed pre-merge archive; component and sampling-target identity gaps and rank inversions are zero. The exact selected source-pair compatibility ID was observed; mixed source hashes and a wrong source root were rejected. Historical ABBY/JERC Iter012 checkpoint identities and backends were verified, with original identities accepted and six incompatible fields rejected/site before proposals. Cumulative counters 4/21 submissions, 2/10 retries, 192/30,000 nonproposal evaluations, 0/32,768 proposals; all four Iter014 jobs have terminal accounting, no active job. Independent numerical result review is pending before merge commit.
- Independent merged PPE1 numerical result review passed with a commit-scope concern, retained at `reviews/postmerge_regression_result.json`. The concern was closed by a second read-only exact-index review: exactly 128 selected-source changed paths plus `model_ELM/mcmc_coupled_adapter.py` and the reviewed merge ledger were staged, with no other Iter014 report, handoff or script staged. The exact staged 130-path list and diff have SHA-256 `fd4ad45d720214bd1d2425dcbbd209ee0b9191d26aedb3777be800d23a5f859c` / `f530d3af44078ab22d051c22de93f61d171cc9635a38e50e441d33978bed9226` and are retained under `manifests/`; index review is retained at `reviews/merge_commit_index.json`. `git diff --cached --check` and unmerged-path checks passed.
- Created the single authorized controlled local merge commit **`7659b5f77d062a2f73e6f9c0d284547ba101d57d`** with parents `b90c28631e5dcd42a02ac8911f61d553634e7fe8` and exact selected source `502c362de12b110fb51e297d208e5cea483d3437`. Its first-parent diff has exactly the reviewed 130 paths; no push. The Iter014 handoff/report and remaining canonical execution files remain unstaged/untracked for the at-most-one scoped closeout commit. A local `git ls-remote origin` check after the commit failed with `No user exists for uid 49065`; the last independently verified remote branch remains `124e838...`, and no remote modification was attempted.
- WU2 implementation drafts now include a separate hash-locked PPE2 conditional prior-unit boundary geometry, a registered coordinate loader, and a selected generalized `predict_to_arrays` release adapter. Independent read-only static review passed with dynamic numerical and direct-inference gates still outstanding. The historical PPE1 path remains explicit; no PPE2 scientific posterior is active before release_0003.
- WU3 observation source package `submitted/observation_prepare_001/` passed independent read-only review of 89 repository source hashes, seven submitted package hashes, canonical copies, source identities, four-thread two-hour Slurm profile, and empty staged root. Source/package SHA-256 are `5521545de56dd09c089e1fc2621d48517bc456e03adfa286f92d6a14abfb55aa` / `70d6bc492e6febe411c0f8a0487cb53e3e8de67dc7d3f46f6a700590430b7d07`. The package copies ABBY/JERC observation-only payloads byte-for-byte and constructs OSBS paired and SOAP DT-only GPP plus new four-site PPE2 uncertainty/depth products. A separate staged validator independently reconstructs OSBS/SOAP native QC, gap filling, SR error, soil, and PPE2 depth/uncertainty from source; it has not run. Publication root remains absent.
- Submitted planned WU3 observation-preparation job **`24975461`** with `sbatch --parsable` after live source/package, branch/HEAD/plan/workflow, empty-stage, storage, account/QoS and partition checks. `scontrol` immediately verified exact submitted command, `standard`/`chopinsong`/`qual_qos_chopinsong`, four CPUs, CPU-derived 20 GB, two hours, and log paths under `integration/observation_preparation/logs/`. Pre-submit and exact command/ID records are at `accounting/observation_prepare_001_{presubmit,submission,job_id}.txt`.
- At the five-minute monitor point, `sacct` supplied terminal three-row accounting for job `24975461`: parent/batch `FAILED 1:0`, extern `COMPLETED 0:0`, elapsed 1m48s, batch MaxRSS 364,888 KiB on `r7u04n2`. The exact accounting SHA-256 is `42ed36ecee463d0472cfc22e2238d32dbef66e6debe0deeb896458d9c0e26806`. Source hashes and ABBY/JERC copying passed; OSBS files were staged. SOAP reconstruction reached the unchanged composite benchmark gate but did not expose which of the 252 daily, 729 interpolated or annual count checks differed. No observation preparation `pass` marker or uncertainty file exists. The partial stage (manifest SHA-256 `e1fd188a4eb4f4a5da596cb0176bc29392abaec25fd21772aa1170a2bc4dbc99`) was preserved at `failed_attempts/observation_prepare_001_partial`; the active staging root is empty. This is an application validation failure with its numerical cause still unclassified. A logging-only correction prints the measured SOAP quantities before the identical gate and is under independent read-only review for a bounded diagnostic retry. Cumulative counters remain 5/21 submissions, 2/10 retries, 192/30,000 nonproposal evaluations and 0/32,768 fixture proposals; no active job. Dependent staged validation/publication are blocked until the original scientific benchmarks pass or a separately approved change is made.
- Independent read-only review passed the narrow logging-only diagnostic retry: only the SOAP pre-gate print/error detail and submitted package-path bookkeeping changed; scientific inputs, policy, predicates, resources and uncertainty code are unchanged. Exact attempt 002 source/package SHA-256 are `32cde66c512877e9bd46a889c78bb8bbe1dd576b6e749af7abbd8f1e3fab9d3c` / `b0fdb2db9c8f9b0ebeb3a71f61d5caada8cf401dbba43a629cd9f1616057da8b`. Submitted **`24975471`** via `sbatch --parsable` after live plan/branch/source/package, empty-stage, storage, account/QoS and no-active-job checks; immediate `scontrol` confirmed exact script, four CPUs, CPU-derived 20 GB, two hours, `standard`/`chopinsong`/`qual_qos_chopinsong`, and logs `integration/observation_preparation/logs/prepare_24975471.{out,err}`. Exact pre-submit/command/ID records are in `accounting/observation_prepare_002_*.txt`. Initial state `PENDING`. Cumulative counters 6/21 submissions, 3/10 retries, 192/30,000 nonproposal evaluations, 0/32,768 proposals. A repeated SOAP discrepancy remains a scientific-dependency block; no weakening or publication is authorized by this retry.
- Job `24975471` is terminal: parent/batch `FAILED 1:0`, extern `COMPLETED 0:0`, elapsed 43 seconds, batch MaxRSS 373,480 KiB on `r7u01n1`. Its three-row accounting is preserved at `accounting/observation_prepare_002_terminal.psv`, SHA-256 `6cbe1507a3c0e99b9ef68de033a953025951c699010e80a676f94c55a8652a86`. The compute-node diagnostic logged SOAP QC-accepted finite DT 34,221, finite NT zero, eligible post-history days 252, annual eligible days 69/4/36/36/27/18/62, 729 interpolated eligible hours after history exclusion, and 736 interpolated hours over the retained noleap/Gregorian chronology. The composite check incorrectly compared the approved 729 eligible-hour benchmark to the full 736 hours, which include seven antecedent-history hours. No observation-preparation pass marker or uncertainty product exists. The partial stage and its file hashes are preserved at `failed_attempts/observation_prepare_002_partial` and `accounting/observation_prepare_002_partial_sha256.txt`; the active stage was recreated empty.
- A narrow benchmark-scope correction changes the preparation check to compare 729 against post-history interpolation; the staged and independent validators now report and gate that same scope while retaining full-chronology array/flag reconstruction. No interpolation, observation mask, uncertainty, time, stock, or product computation changed. Independent read-only review passed this as an approved gate-preserving validation correction; the reviewer explicitly confirmed that the seven extra hours are antecedent history and that full-chronology validation remains intact. The correction still requires refreshed exact source/package hashes, submitted-package review and live pre-submit gates before a shared retry. Current counters remain 6/21 submissions, 3/10 shared retries, 192/30,000 nonproposal evaluations, 0/32,768 proposals; all six jobs are terminal and none is active.
- Exact attempt 003 package `submitted/observation_prepare_003/` passed independent read-only review and live pre-submit gates. Source/package SHA-256 are `c85a37d8f40f3bb52339e895daa0ebdf6049cbe75ec9a990a4694ba22b02a5e5` / `eebda8236290b426ed879e54bbecc1442ac692322105fb000993d300d9d2d4a7`, with 89 source and seven package hashes passing. The exact attempt-002-to-003 diffs and source-manifest changes are preserved under `accounting/`; reviewer decision SHA-256 `b988fa7df98b12727ec4978a56adbcca5976cd9b42d8ab95cb4362de35ae058b`. Live checks verified the branch/merge HEAD, locked plan/workflow, exact canonical/submitted copies, empty stage, absent publication, 12 TB available `/xdisk`, 111,739,484-byte run root, account/QoS entitlement and standard partition UP. Pre-submit evidence SHA-256 `3538dec99ac822a18bcb91b4903a2c331e2daa6db855cdfdb44b858a42b41c0f`.
- Submitted **`24975481`** via `sbatch --parsable` using the exact reviewed `_003` Slurm file. Immediate `scontrol` verified `PENDING`, exact command and log paths, `standard`/`chopinsong`/`qual_qos_chopinsong`, one task/four CPUs/CPU-derived 20 GB/two hours. Job ID and exact command are retained at `accounting/observation_prepare_003_{job_id,submission}.txt`; five-minute monitoring and terminal parent/batch/extern accounting remain required. Cumulative counters 7/21 submissions, 4/10 shared retries, 192/30,000 nonproposal evaluations, 0/32,768 proposals. No dependent staged validator or publication has been submitted.
- Job `24975481` completed `0:0` for parent/batch/extern in 66 seconds on `r7u06n1`; batch MaxRSS 371,452 KiB. Terminal accounting SHA-256 `5de11cf3a8cb4c26508575caf0076ffa24b0ab32d118f6f78a3d1f144ec6d694`. The compute-node log reports `pass` for copied ABBY/JERC observations, reconstructed OSBS GPP 414 eligible daily observations and SOAP 252, and four-site PPE2 uncertainty/depth preparation. The SOAP diagnostic independently records 729 interpolated eligible hours after history and 736 full-chronology fills, preserving both counts. Stage currently contains four sites with five required payloads/site and two preparation diagnostics, 9,388,209 bytes after uncertainty generation. Independent staged validation, review and publication remain pending; no PPE2 posterior preflight is active. All seven submitted jobs have terminal accounting and none is active.
- Exact staged-validator package `submitted/observation_validate_001/` passed independent read-only review, reviewer record SHA-256 `d4e8120e102d1a7982b37c8073bb74c81d9b340aad2c70c7d17d9fef76c81680`. Its 91 source and seven submitted package hashes passed, with manifest SHA-256 `a01c5e95b41b1260c54764131e5b7a994d9d6ced323e7547a63294c2d67df7da` / `98afa37c3b64c61eb1e5895c2ae60c398a833c0ef8c615c597c0eaee89193945`. The validator checks byte-identical inherited ABBY/JERC payloads, independent OSBS/SOAP native reconstruction, all-site PPE2 uncertainty/depth and C/N covariance, SOAP post-history benchmark and release cap. Live pre-submit gates passed with 9,402,545-byte staged root and 121,202,069-byte run root; exact record SHA-256 `22c2d511a517757209fff9cbeb1889113a9a6b712d5001228d8100d253af9108`.
- Submitted planned WU3 staged-validator job **`24975503`** via `sbatch --parsable`. Immediate `scontrol` verified `PENDING`, exact submitted `_001` script and log paths, `standard`/`chopinsong`/`qual_qos_chopinsong`, one task/four CPUs/CPU-derived 20 GB/one hour. Job ID and command are preserved at `accounting/observation_validate_001_{job_id,submission}.txt`. Counters now 8/21 submissions, 4/10 shared retries, 192/30,000 nonproposal evaluations, 0/32,768 proposals. Five-minute monitoring and terminal accounting are pending; publication is not submitted.
- Job `24975503` completed `0:0` for parent/batch/extern in 21 seconds on `r7u03n1`; batch MaxRSS 295,068 KiB. Terminal accounting SHA-256 `1d87618dcacb1c861b9a3444ee3528ea49dea3f43372ea8c16e7bc41f6a8b986`. The validator produced `pass`, a complete staged manifest SHA-256 `599b3151e07e8904d3dcdeed698be559186011d97d005772b2f7e5f979474f60` and validation report SHA-256 `b46ca5d6d4e68538b1658baca52fe511502a9f5d7988cdfc4d80947589681f1b`. Independent native reconstruction confirmed OSBS GPP/SR daily counts 414/952 and SOAP 252/1068; SOAP accepted DT halves 34,221, zero NT, 729 post-history fills and 736 full-chronology fills. ABBY/JERC inherited GPP/SR counts are 333/1,083 and 463/2,046. Four-site depth fractions match full-precision diagnostic references; each uncertainty/depth validation reports 819 surrogate development members and 1,024 depth members. Covariance assembly and positive definiteness passed at C/N CV 0.20/0.30/0.50. The stage remains unpublished pending independent staged-result review and separately reviewed publication package.
- Independent read-only staged-result review passed for manifest `599b3151e07e8904d3dcdeed698be559186011d97d005772b2f7e5f979474f60`, validation report `b46ca5d6d4e68538b1658baca52fe511502a9f5d7988cdfc4d80947589681f1b`, all 23 payload hashes/sizes and exact inventory. It reconfirmed all eight ABBY/JERC copied payloads, frozen source identities, OSBS/SOAP native reconstruction, four-site PPE2 uncertainty/depth and C/N covariance, catalog absence and 9,420,738-byte staged apparent size under 256 MiB. It retained the SOAP 10% heuristic, protected-depth-member and cross-source-independence caveats. The manifest-bound review record SHA-256 is `f7447439d6cc51f534d329d92012149a5b25950aa334afa86353b3f1ae73fa17` at `reviews/observation_stage_result.json`.
- Catalog-last publication package `submitted/observation_publish_001/` is materialized but not submitted. It binds staged manifest/review, locks plan/workflow/merge HEAD/source/package, requires absent publication root, and verifies staged, temporary and published payloads with the catalog written last. Source/package manifest SHA-256 are `07a9f3eda0814aa43bdaf1fd521d6fd71e45872567d9c5208ca7a19e7f693b87` / `3438fb99b3d39df337f8e9916d34d1eeef3a247a71a48c0aa60fdb3126730200`; independent exact-package review and live pre-submit gates remain pending. Planned profile: `standard`/`chopinsong`/`qual_qos_chopinsong`, one task/two CPUs/CPU-derived 10 GB/one hour.
- Independent exact-package publication review passed, record SHA-256 `80da847d2d63295b8c6c1271d0182b2e4f9d55b6578ef5cfff6d5cc32a0579ff`. All 93 source and seven package hashes matched; submitted publisher/config/review/wrapper/Slurm copies matched canonical/reviewed bytes. Live pre-submit checks passed branch/merge HEAD/plan/workflow, staged manifest/report/review hashes, absent published root, source/package equality, 9,420,738-byte stage, 121,263,178-byte run root, account/QoS entitlement, UP standard partition and storage headroom. Exact pre-submit record is `accounting/observation_publish_001_presubmit.txt`.
- Submitted planned WU3 catalog-last publication job **`24975518`** via `sbatch --parsable`. Immediate `scontrol` verified `PENDING`, exact submitted `_001` script and log paths, `standard`/`chopinsong`/`qual_qos_chopinsong`, one task/two CPUs/CPU-derived 10 GB/one hour. Exact command/ID are at `accounting/observation_publish_001_{job_id,submission}.txt`. Counters now 9/21 submissions, 4/10 shared retries, 192/30,000 nonproposal evaluations, 0/32,768 proposals. Five-minute monitoring and terminal accounting are pending; independently reviewed published integrity and old→new→old loading remain required before PPE2 posterior preflight.
- Job `24975518` completed `0:0` for parent/batch/extern in 51 seconds on `r7u01n2`; batch MaxRSS 245,600 KiB. Terminal accounting SHA-256 `627c2c3357609bbb1fa64d5da8773496ba8a2c8a3e298dc5eace25e1e85e88f6`. Its publication report records `pass`, catalog SHA-256 `749d3df4dafab255e4ff9f14225f6e3d479969ea3fa6786fd1722973a4aa6a2f`, manifest SHA-256 `599b3151e07e8904d3dcdeed698be559186011d97d005772b2f7e5f979474f60`, 9,405,798 published bytes and exact staged review SHA-256 `f7447439d6cc51f534d329d92012149a5b25950aa334afa86353b3f1ae73fa17`. A separate read-only shell hash check passed every one of the 23 manifest-listed published payloads; the published tree differs from stage only by catalog, with 25 files total and no apparent-size cap breach. Independent published-integrity review and compute-node old→new→old loader compatibility remain pending before PPE2 posterior preflight. All nine submitted jobs have terminal accounting; no job is active.
- Independent read-only published-integrity review passed, record SHA-256 `b096394dad985f950880eb2517f8cf9cf7fd11b23fa0016a011fec3d8613325d`. It checked catalog `749d3df4...`, manifest `599b3151...`, validation `b46ca5d6...`, all 23 payload size/hash records, staged-vs-published byte identity, eight inherited ABBY/JERC payloads, four-site scientific metadata and SOAP policy/QC. Catalog mtime follows manifest/validation; its path and manifest binding are correct. The publication report's 9,405,798 bytes are file-only; `du -sb` apparent size including directory overhead is 9,421,670 bytes, both below 256 MiB. Scientific caveats remain the SOAP fixed 10% heuristic, nonindependence of protected depth members for combined validation and approved cross-source covariance exclusion. Compute-node old→new→old same-process loader compatibility and incompatible-combination rejection remain outstanding before PPE2 posterior preflight.
- WU2/5 configuration and bounded sampler fixture drafts passed independent static review after requiring PPE2 actual-target, observation, prior, coordinate, site and configuration identities before proposals. The 16 planned site/target/population pairs use exact eight-step versus four-plus-four-step replay and seven incompatible-restart rejection cases per pair; no fixture proposals have run. The first PPE2 preflight/benchmark package `submitted/ppe2_preflight_001/` passed independent read-only review, preserved at `reviews/ppe2_preflight_001_readonly_review.json` (SHA-256 `13702f9cef1fca463f6d717016a6599343db8e6c7884abd7762941cfe7b904f8`). Its 73 source, seven package and two Git-evidence hashes passed. The exact source/package manifest SHA-256 are `01fc2c07e5a4efdcf1eb69ba263f84bd69f7cbc66811647e7248603d47e6a0d0` / `ccd1114b443f92f2627595837371b8815715406842a4fa905ae05d8596049200`. The planned array first validates old→new→old observation loading and incompatible combinations on each compute leaf, then compares threads 1/2/4 in separate processes and chunks 16/1/2/4 with direct released inference, raw/gated GPP, SR, C/N, likelihood and rank gates. Planned count is 98+98+242=438 nonproposal surrogate vectors/site, 1,752 total, zero proposals.
- Submitted the planned four-site PPE2 preflight/benchmark array with `sbatch --parsable`; job **24975597** was returned and immediately verified by `scontrol` as array `0-3%4`, `standard`/`chopinsong`/`qual_qos_chopinsong`, four CPUs/leaf, CPU-derived 20 GB/leaf, two hours/leaf, exact submitted script and log paths. Live branch/merge HEAD, locked plan/workflow, source/package/Git diff, allocation/QoS, 12 TiB `/xdisk` free space, release size and 16 GiB combined cap passed before submission. Exact command, job ID and paths are at `accounting/ppe2_preflight_001_submission.txt` (SHA-256 `0ebb00bc6dadd4f8da697efcf1a6da075ab07d618b61ec58d4c935dfd0b4e8c9`). Counters: 10/21 submissions, 4/10 shared retries, 192/30,000 completed nonproposal evaluations plus at most 1,752 active planned evaluations, 0/32,768 fixture proposals. Parent/leaf/batch/extern terminal accounting and independent result review remain pending; no dependent initialization may start.
- At the five-minute monitor, array **24975597** was fully terminal: all four site leaves and their batch steps `FAILED 1:0`, all extern steps `COMPLETED 0:0`, no queued leaf. Exact 12-row accounting is at `accounting/ppe2_preflight_001_terminal.psv` (SHA-256 `483e8e6b4f8b44c6c3bb66fc899363ef8df5048067335424cad4f043cebe7fb0`); failed stdout/stderr hashes are at `accounting/ppe2_preflight_001_evidence.sha256` (SHA-256 `be66cf10508ba9a3fed5f4a8cdebcffe27a78f0628a9cbf1613acb6bf86841c1`). Every leaf passed old→new→old same-process observation loading and incompatible-combination rejection before PPE2 posterior work. ABBY and OSBS completed thread-1 and thread-2 probes, then failed raw-GPP chunk parity during the thread-4 probe; JERC and SOAP completed thread-1 probes, then failed physical-versus-sampling target parity during thread-2 probes. Each completed probe used 98 nonproposal vectors, and each failed thread-4 chunk test used 96 before rejection; the failed thread-2 coordinate tests used the full 98. Thus the current execution-path count is 292+196+292+196 = **976** evaluated nonproposal vectors, yielding provisional campaign count **1,168/30,000**. No fixture proposals ran. These are application validation failures with unmeasured magnitudes; no tolerance or scientific acceptance change is authorized. Preserve failed outputs, quantify the differences on compute nodes within the retry budget, obtain independent read-only review and rerun all affected gates before initialization. Combined new-root apparent size was 186,680,204 bytes, within 16 GiB.
- An independent read-only reviewer reconciled the exact four failed logs and confirmed **976** nonproposal vectors and four old→new→old loader passes. Diagnostic-only retry package `submitted/ppe2_preflight_diagnostic_001/` passed exact independent review (record SHA-256 `d7a54a3ab8a853f97cf5740a96a7ce3e2682c150b8e16cfbd2510382d3f6fb6c`), with 73 source, seven package and two Git-evidence hashes and unchanged scientific config/preflight thresholds. Source/package manifest SHA-256 are `76a70bd6079bd34ab88f179051492825ea13fb2d0019a950b4c77c6734dbfee7` / `455aabde7282b05d9cbf52d3fb2e7c61067c88094278637c57b1d62f00d04a84`. The diagnostic measures raw/gated GPP, SR and stock chunk16-vs-chunk1 deltas plus original/mapped/sampling target deltas at ABBY/OSBS four threads and JERC/SOAP two threads; 38 vectors/site, 152 total, no proposals, no gate change.
- Submitted the diagnostic-only shared retry with `sbatch --parsable`, job **24975613**. Live source/package/Git diff, plan/workflow/merge HEAD, no-active-job, account/QoS, `standard` partition, 12 TiB `/xdisk` headroom and storage caps passed. `scontrol` immediately verified array `0-3%4`, four CPUs/leaf, CPU-derived 20 GB, two hours/leaf and exact command/log paths. Exact submission record SHA-256 `2755930bf318284e445ef4e33f75b9f0227ca36d5b6b39c046e0d9c44b1e6787` at `accounting/ppe2_preflight_diagnostic_001_submission.txt`. Counters: **11/21 submissions, 5/10 shared retries, 1,168/30,000 completed nonproposal vectors plus at most 152 active, zero fixture proposals**. Terminal accounting and independent result classification remain pending; no full-preflight retry or initialization may start.
- Diagnostic array **24975613** completed `0:0` for every site leaf, batch and extern step; 12-row terminal accounting SHA-256 `948e5eeaa18ba3f16625794cf0895598d1aaabcaf014d8c2f6a0fcbd833bb214`, report/log evidence manifest SHA-256 `5e08560f31657f93a1f3e4ed7c0d29fc76356725b8724fd55e6fdc3521653240`. Four reports at `validation/ppe2_preflight_diagnostic_001/{ABBY,JERC,OSBS,SOAP}.json` each record 38 evaluated vectors and zero proposals. With the same physical vectors, forcing, source, site and threads and only member chunk changed from 16 to 1, maximum raw GPP absolute differences were ABBY `1.964569091796875e-4`, JERC `1.7547607421875e-4`, OSBS `1.41143798828125e-4`, SOAP `2.40325927734375e-4`; locked flux limits at those points are approximately `1.0002e-5`. Raw GPP exceedance counts are 23,202/39,651/42,325/49,237; gated GPP exceedances 23,140/37,709/40,646/46,931. SR exceedances are 1/7/9/0; paired soil-stock differences and exceedances are zero. The diagnostic's matched two-member physical and sampling scores agree exactly; sampling-density identity residual is at most `1.31e-12`. The original JERC/SOAP target check had compared a two-member sampling batch with a sixteen-member physical batch, so its failure is consistent with the measured member-batch numerical difference; this does not remove the independent chunk-invariance failure. Counters are **11/21 submissions, 5/10 shared retries, 1,320/30,000 nonproposal evaluations, zero fixture proposals**; no active job. The Iter014 chunk-invariance gate remains failed, and no tolerance or numerical algorithm change is authorized. Independent read-only result review is pending; dependent initialization and M3 fixtures remain blocked.
- Independent read-only result review classified the diagnostic integrity `pass` and the Iter014 scientific preflight `blocked_chunk_invariance`; record `reviews/ppe2_preflight_diagnostic_result_review.json`, SHA-256 `7e59b28c140a996268867a84b4c49b10bc60cef1c9436fc7bd865656b3e87d4b`. It verified all site exceedance counts, 152 diagnostic vectors, zero proposals, all 12 terminal rows and report/log manifest. The adapter passes the configured chunk unchanged to the selected released `predict_to_arrays`; the observed dependence follows that inference path. The precise internal numerical cause remains unproven. The selected release's stricter `1e-6` absolute-plus-relative replay gate covered only two development members and 48 hours at chunks 1/2, so its pass does not establish full-window chunk1/chunk16 parity. No current approved Iter014 chunk gate passes. A contract-preserving numerical correction must pass the unchanged gate and fresh independent review, or the numerical acceptance policy requires fresh user authorization. Four-site readiness and all dependent initialization, M3, post-processing and production milestones remain blocked; no job is active.
- A bounded score-impact diagnostic was prepared solely to quantify consequences before any numerical-policy decision. Canonical `characterize_ppe2_chunk_scores.py` and its four-leaf wrapper/Slurm profile passed independent static review; exact package `submitted/ppe2_chunk_score_impact_001/` passed independent read-only review (`reviews/ppe2_chunk_score_impact_001_readonly_review.json`, SHA-256 `9c1e057b0a3ceadd4312389790e57933ba2928c7e7e1e62a2cd0aec1b0fcdc14`). Source/package manifest SHA-256 are `f75ff6fbea6b878116bd497a00345e8d4fddfb9dd7f2eefdb978f378c32ffc3f` / `84da1d581982f9fa374833fb69b94a91c7ad9847836ca0627b5cb07559dba678`; all 72 source, six package and two Git evidence hashes verify. It uses the same deterministic 16 PPE2 prior vectors/site, four threads, selected release/observation/config, and chunks 16/1, computing L0/W8 component/rank effects from the two predictions (32 new vectors/site, 128 total, zero proposals). It also reports how the selected release's historical tolerance applies to this new batch, without modifying that historical witness or any Iter014 gate.
- Submitted one diagnostic-only shared retry, array **24976617**, via `sbatch --parsable` after live branch/merge HEAD/plan/workflow, canonical/submitted/source/Git diff, predecessor review, account/QoS, storage, no-active-job and budget checks. Immediate `scontrol` showed the four-leaf `0-3%4` scope, `standard`/`chopinsong`/`qual_qos_chopinsong`, four CPUs/leaf, CPU-derived 20 GB/leaf, two hours/leaf, exact command/log paths; record `accounting/ppe2_chunk_score_impact_001_submission.txt` SHA-256 `972d4cb4d19b02d5ce66b174ce91ca9f1e99e67e81ae49e500c7e4ad05184784`. Counters: **12/21 submissions, 6/10 shared retries, 1,320/30,000 completed nonproposal vectors plus at most 128 active, zero fixture proposals**. Five-minute monitoring, terminal parent/leaf/batch/extern accounting and independent result review remain required; the scientific preflight remains blocked.
- Array **24976617** completed `0:0` for all four leaves, batch and extern steps; terminal accounting SHA-256 `7447cdacdc85cc1cf346739f977c37d951d65a8a8cd8ad83b92414fbadae61cd`, report/log evidence manifest SHA-256 `479a661925e4869429333cb1b24d0cf35d28323b43cfc06d3241d24904a87c7a`. Each of the four reports at `validation/ppe2_chunk_score_001/{SITE}.json` accounts for 32 nonproposal vectors and zero proposals. Maximum chunk16-vs-chunk1 GPP / SR / L0-and-W8 score differences were ABBY `1.36970e-4 / 1.27581e-5 / 1.34230e-4`, JERC `1.09648e-4 / 5.07167e-5 / 1.45112e-4`, OSBS `6.20037e-5 / 5.26892e-5 / 1.06025e-4`, SOAP `4.54876e-4 / 1.84474e-5 / 4.46262e-4`. Prior and joint C/N component scores were identical. L0/W8 rank inversions beyond the locked `1e-4` score tie were zero among the 16 sampled vectors/site. The selected release's historical `1e-6+1e-6*abs(reference)` witness tolerance is exceeded on this new full-window batch for GPP at every site, but the old two-member/48-hour chunk1/chunk2 acceptance itself remains historically valid. Independent read-only review classified evidence `pass`, scientific gate `blocked_prediction_and_score_chunk_parity`; record `reviews/ppe2_chunk_score_impact_001_result_review.json`, SHA-256 `23683b838d5b18aa68b14ab9f947d9cc6a002a783ee76e76a94cf898d4dacf19`. The locked `5e-5` GPP and physical-target score parity gates fail at **all four sites**, and the 16-vector rank result cannot justify a globally safe replacement tolerance for 4,096 later candidates. Counters: **12/21 submissions, 6/10 shared retries, 1,448/30,000 nonproposal vectors, 0/32,768 proposals**, no active job. All scientific dependency and reusable WU4 work may be inspected or prepared, but four-site readiness, initialization, M3 and dependent products remain blocked pending fresh numerical-policy authorization or a reviewed correction that passes unchanged gates.
- User direction on 2026-12-06 selected the contract-preserving numerical correction: keep PPE2 member chunk 16, four-thread validation sampling and all existing numerical tolerances. The new registered `general-coupled-canonical-member-batch-v1` adapter keeps the selected release's source implementation and artifact hashes unchanged, builds forcing and full-batch spinup once, and uses the configured 16-member outer feature chunk while calling the unchanged GPP and SR predictors on one member's 60,600 rows at a time. This targets the measured model-call batch-shape dependence; the new adapter is compared directly with the selected released implementation at chunk 1. The corrected preflight also checks adapter chunk 16/1/2/4 parity, 16-versus-2 companion-batch scores, matched two-member physical/sampling scores, cross-thread scores and same-setting replay under unchanged limits. Implementation ID and adapter source hash are bound to fixture restarts before proposals. Independent static design and submitted-package reviews passed; exact package `submitted/ppe2_preflight_002/` has source/package SHA-256 `57ae03b25f92924ef70916b1d60f5824ee6ad18934cb204c2ee24c9be867785c` / `1a97159411a3b87d588f490a5a5a4d5d1986728700fa0a822d7e4cc79914041c`. The reviewed bounded retry plans 100+100+244 = **444 nonproposal vectors/site, 1,776 total**, zero proposals. No numerical gate or scientific product changed before validation.
- After live pre-submit source/package/Git, plan/workflow, scientific release, account/QoS, storage, predecessor, no-active-job and budget checks, one `sbatch --parsable` submitted corrected four-site preflight array **24980479**. Independent `scontrol` verified `0-3%4`, `standard`/`chopinsong`/`qual_qos_chopinsong`, four CPUs and CPU-derived 20 GB per leaf, two hours per leaf, exact submitted script and log paths. Initial `squeue` showed all four leaves `PENDING Priority`. The operator script exited 2 *after* submission because `rg -Eq` treated `-E` as an encoding option; its saved job ID and `scontrol` record were independently reconciled, with no second submission. Exact scope, command, identity and operator error are retained under `accounting/ppe2_preflight_002_*`. Counters are **13/21 submissions, 7/10 shared retries, 1,448/30,000 completed nonproposal vectors plus at most 1,776 active, zero fixture proposals**. Five-minute monitoring, terminal accounting and independent result review are pending. Initialization and fixtures remain gated.
- Corrected preflight **24980479** reached terminal state after 2m45s–2m47s/site. All four leaves and batch steps are `FAILED 1:0`; all extern steps completed `0:0`; complete 12-row accounting SHA-256 is `d360f6f7f60579e21c34a90930f21ce1a20ee7be8fe2ba0b4cb3c01ea9337c7b`. Every site passed old→new→old observation loading and all three thread probes. The four-thread probe passed adapter chunks 16/1/2/4; one- and two-thread probes tested chunk 16. Every probe passed direct selected-source chunk-1, same-setting replay, companion-batch physical scores and matched coordinate targets under the existing gates. The final aggregate failed cross-thread raw-GPP parity for every site. A read-only inspector of the saved `.npz` references measured maximum one-versus-four-thread raw-GPP absolute differences ABBY `1.068115234375e-4` (23,098 exceedances), JERC `1.7547607421875e-4` (42,961), OSBS `1.41143798828125e-4` (43,587), SOAP `2.2029876708984375e-4` (50,188) against `1e-5+1e-10*abs(reference)`. Maximum L0 component differences are `1.3667740768141812e-4`, `5.1149345381418243e-5`, `1.6708231123629957e-4`, `3.6089915374759585e-4`, all above the `5e-5` flux/target gate. The saved inspector's L0/W8 exceedance counts use the flux prediction threshold and are not score-gate counts; score classification uses these maximum differences against `5e-5`. The selected original direct inference at chunk 1 matched the adapter separately within every thread, confirming that the selected released path itself is thread-sensitive on this full-window batch. This corrected path resolved four-thread chunk dependence but cannot satisfy the unchanged cross-thread gate and thread-specific direct-source parity together without further numerical-policy or implementation work. All probes completed: **1,776** additional nonproposal vectors, zero proposals. Current totals **13/21 submissions, 7/10 shared retries, 3,224/30,000 nonproposal vectors, 0/32,768 proposals**, no active job. Output and log hash manifests, exact terminal accounting, saved-array inspector and measured deltas are retained; independent result review passed with a scoped manifest correction. No dependent initialization or M3 fixture is authorized while this gate fails.
- Continued WU4 source preparation after terminal preflight, without new job or
  scientific evaluation: generalized post-processing/synthesis and the
  independent parameter exporter for explicitly labeled PPE2 validation
  fixtures; recorded measured M3 fixture timing; added completion-file and
  scientific-configuration identity checks; staged post-processing products
  and synthesis by attempt; added deterministic reusable-method fixtures and
  documented PPE1/PPE2 configuration examples. Static AST parsing and
  `git diff --check` passed. Independent read-only static review found and
  rechecked several fail-closed ordering and staging corrections. These edits
  remain unexecuted and require exact-package review and compute-node tests
  after a separately authorized resolution of cross-thread acceptance.
- The user replied `A` on 2026-12-06, authorizing the narrow Iter014
  four-thread scientific-acceptance policy while retaining one-/two-thread
  comparisons as diagnostics. `member_chunk=16` and every four-thread source,
  prediction, score, component, rank, same-setting replay, checkpoint and
  restart tolerance remain unchanged. The cross-thread measurements from
  failed array 24980479 remain preserved as evidence. The primary is
  preparing a reviewed exact-package retry; no dependent job starts until
  the revised four-site preflight passes.
- Reviewed preflight retry `ppe2_preflight_003` source/package manifest
  SHA-256 `a32c758115171bc5cdf2f177ba075ca2ac30113491dd74dcab19b41697f89b99`
  / `24c29c1cc23bcf26df0332a13a8a01999136abd534c1a1281225f185c9bcae9f`
  passed independent read-only exact-package review SHA-256
  `3a312071075fa4979349c1daedad431d1c13cd13209541717c708e3e3d0293d8`.
  One outside-sandbox `sbatch --parsable` submitted array **24980654**,
  `0-3%4`, standard/chopinsong/qual_qos_chopinsong, four CPUs and CPU-derived
  20 GB per leaf, two hours/leaf. Terminal parent, four leaves, batch and
  extern steps all `COMPLETED 0:0`; 12-row accounting SHA-256
  `54155b1d996a340809664dc380a7eab4403c5b7d3ba5625f300aaaefdbf6cf95`.
  Four old→new→old loaders, 12 probes and four aggregates passed. Every site
  used 444 nonproposal vectors, total 1,776; zero proposals. Four-thread
  chunk/source/score/replay gates passed at unchanged thresholds; one-/two-thread
  differences were retained as diagnostics. Scoped 32-output and eight-log
  hash manifests SHA-256 `b2489f39109b0c2136388ee36cc1bfffc8f9d2306c4b06bb05fd576d67ec2ffe`
  / `5f518d07862b7a300013c7a22b58756281699387ae994a84b827e1a7466e0f63`.
  Independent read-only result review passed with thread-sensitivity limit,
  SHA-256 `3a687e7b30d137dd17a3289af0db604a0f5384a26f90d98d6f6bddac730c7ef8`.
  Counters are **14/21 submissions, 8/10 shared retries, 5,000/30,000
  nonproposal vectors, 0/32,768 proposals**; no active job. This is a bounded
  integration preflight pass, not production-calibration or convergence evidence.
- Planned initialization package `initialization_001` source/package SHA-256
  `6ce9b95368cce03bd4089ec6fa758926690efa1f3fc42e14a85a7e9e5e18d455`
  / `6d2f3ebc76e9f26465404483335c11a4b26b240c692b713b4002a084d7847155`
  passed independent exact-package review SHA-256
  `b6970a39c32fc9845730afe11209b40c4a8c723aa67c4a137d64803d7b0a0623`.
  One outside-sandbox planned `sbatch --parsable` submitted array **24980696**,
  `0-3%4`, standard/chopinsong/qual_qos_chopinsong, four CPUs, CPU-derived
  20 GB and four hours per leaf. All 12 parent/leaf/batch/extern accounting
  rows are `COMPLETED 0:0`; SHA-256
  `cf38a368b2479568c3f3166ec5f01e9fd6d586e30d58b0e908fbf0bb10f7b92c`.
  All four sites generated exactly 1,024 fresh Sobol physical vectors, each
  evaluated once, and two disjoint 64-walker populations. Pool sizes are
  ABBY 500, JERC 291, OSBS 296 and SOAP 380; all routed to actual L1/W8
  targets after site-specific estimation. SOAP GPP later-period adjacent
  coverage is a recorded diagnostic warning. Output/log hash manifests cover
  32/8 files, SHA-256 `95b30ec210bd85e2cac9a5204e50d53ad1d3b945e7505155faa2570e143061a2`
  / `0328d08bce3193bbe10d43cdcb56d0ef06762d820967628bae1bfbd24d02e12d`.
  Independent read-only result review `pass` SHA-256
  `acc889c34bc1886743450b19d1c683d141c5e2281dca77ebb36764156f7fef55`.
  Counters: **15/21 submissions, 8/10 shared retries, 9,096/30,000
  nonproposal vectors, 0/32,768 fixture proposals**. No active job.
- Planned M3 fixture package `m3_fixture_001` source/package SHA-256
  `4a11e3762632126be1effc84ef608b27bbbe8186e72540e8bb5ddb47d2f2c8f3`
  / `39855f63a6a0c24a2270d1691ccaca6ab3bba70c107a430178e22cd51a1d94ac`
  passed independent exact-package review SHA-256
  `8ecacf7c3fba1a6a8673844f065afee385d1c00d29aaea020d66a7bc6c346dc7`.
  One outside-sandbox `sbatch --parsable` submitted array **24980725**,
  `0-3%4`, standard/chopinsong/qual_qos_chopinsong, four CPUs, CPU-derived
  20 GB and six hours per leaf. All 12 leaf/batch/extern rows are terminal
  `COMPLETED 0:0`, accounting SHA-256
  `2b79e56cbcbb05884c796242d0e3843bbfec8787a078dd95810501214ace2e6e`.
  All 16 site/target/population pairs passed exact uninterrupted eight-step
  versus four-plus-four-step restart and all eight incompatible restart
  identity rejection tests. Full/restart backend, proposal ledger and identity
  hashes agree within every pair. The 32 ledgers contain 16,384 accounted
  proposals; startup used 2,048 nonproposal vectors. All retained states are
  finite; each chain moved at least 54 of 64 walkers, with 163–226 accepted
  proposals per 512-proposal path. Uninterrupted throughput was 4.22–5.44
  proposals/s per chain. Batch peak MaxRSS was at most 1,930,848K, below
  CPU-derived 20 GB. Output/log manifests cover 272/8 files, SHA-256
  `970d6171df5585dee5c1262b1946eaf67c4b18055ab8fd56d0329a8c72679cfb`
  / `bb675a8057e194270c77803a0ba19caa23c9af271ea80f1c72bb9d114693afc9`.
  Aggregate SHA-256 `a28950bad2e5f41dc97080cf0d46fa17654627e33552cc0731736e4c6c550be6`;
  independent read-only result review `pass` SHA-256
  `b7227327d6c9ce570c6b65a843f15d51d14e8aadd7eea70b07a90f42b8aba181`.
  These short chains do not establish convergence, posterior distributions or
  calibrated parameter products. Counters: **16/21 submissions, 8/10 shared
  retries, 11,144/30,000 nonproposal vectors, 16,384/32,768 proposals**.
  No active job; post-processing remains gated on a reviewed exact package.
- Post-processing package `postprocess_001` source/package SHA-256
  `b8893a45080bc92ad742b3eb22b9c9336dbb899600a972640fd2a024d6e9f8c8`
  / `f8425eb386e037f9ea2f5c92dca4fa19ebc12f4dbab5eeb341008b1609bb7ddd`
  passed independent exact-package review SHA-256
  `6d43581779efea9fc52c7787d0148d044dca168462d824f8fdfe70473af83def`.
  The 16 fixture report hashes are frozen in its gate manifest. The formal
  candidate reevaluation bound is 4,352 vectors before deduplication; an
  independent accepted-ledger bound is 2,368 unique vectors, keeping the
  cumulative planned nonproposal total at most 13,512. One outside-sandbox
  `sbatch --parsable` submitted planned four-site array **24980835**,
  `0-3%4`, standard/chopinsong/qual_qos_chopinsong, four CPUs, CPU-derived
  20 GB and four hours per leaf. Independent immediate Slurm verification
  found `PENDING Priority` with exact submitted script and log paths recorded
  under `accounting/postprocess_001_submission.txt`. Counters: **17/21
  submissions, 8/10 shared retries, 11,144/30,000 completed nonproposal
  vectors with at most 4,352 active, 16,384/32,768 fixture proposals**.
  Synthesis is gated on terminal accounting and independent result review.
- Four-site post-processing array **24980835** reached terminal state:
  all 12 leaf/batch/extern rows `COMPLETED 0:0`, accounting SHA-256
  `6e8a9f97e0e276913f731e08fd149667413efe7761bbbf57c831fd1092c70246`.
  The four published site products contain exactly 4,352 retained origins,
  2,344 unique reevaluated physical vectors (ABBY 611, JERC 552, OSBS 608,
  SOAP 573), and the four common errors with full origin provenance. All
  four two-population family assessments are `not_assessable`. Each site has
  13 PNG/SVG figure pairs, all explicitly fixture-labeled. Four compute-node
  synthetic validators passed six-population family/outlier, L0 fallback,
  transfer, alternate-release structural parse and 512/2,048-candidate pool
  cases with zero scientific evaluations or proposals. Output/synthetic/log
  manifest SHA-256 `0713ccfa332ad5d4383bdf062c00a29919c6ba83e7e5127b5b9015340ef4a8ce`
  / `80f5d09819fa75c61be0b24ba0d0df4d6afe2535deb858954b3e335eedb65e5c`
  / `51eebbec76eaa55b999fa9a0fde0ee70426d5db4aa5d7415c9d3d3be689973f0`;
  aggregate SHA-256 `5569749c4a42025a52a288638e924d3be544509edb584c95894a2098f8e3c030`.
  Independent read-only result review `pass` SHA-256
  `31d1a5e5f877a072e2f02a730e4f65b83c88a14be807e1cef3e435fd8d85a973`.
  Counters: **17/21 submissions, 8/10 shared retries, 13,488/30,000
  nonproposal vectors, 16,384/32,768 fixture proposals**. No active job;
  synthesis and parameter exports remain gated on a reviewed exact package.
- Synthesis/fixture-export package `synthesis_001` source/package SHA-256
  `09bda8097f244f27f343dfaf04c4a7b379f43c6ec6c292ce6f37e76689163850`
  / `6540247f11d667c36421ba65f355100c684abd8555666faf7ea5eb087b3c3406`
  passed independent exact-package review SHA-256
  `a8f8c756250728dbe7a37c56a274a8f8013ad69dd62feff4a52d5a45e7c80516`.
  It binds all 160 post-processing files, four report hashes, authoritative
  PPE2 parameter-list hash and four site-specific control template hashes;
  SOAP uses `clm_params_c211124_0.nc`. One outside-sandbox `sbatch --parsable`
  submitted planned job **24980889**, standard/chopinsong/qual_qos_chopinsong,
  four CPUs, CPU-derived 20 GB and two hours. Independent immediate Slurm
  verification found `PENDING Priority` and exact script/log identities.
  Cross-site synthesis is bounded at 36 fixture evaluations; four-site
  three-row text and NetCDF exports have no surrogate evaluations. Counters:
  **18/21 submissions, 8/10 shared retries, 13,488/30,000 completed
  nonproposal vectors with at most 36 active, 16,384/32,768 fixture proposals**.
  Final validation is gated on terminal accounting and independent result
  review.
- Synthesis and four-site fixture exports job **24980889** reached terminal
  state: all three parent/batch/extern rows `COMPLETED 0:0`, accounting SHA-256
  `a9be47b76c871533daeec52618bf368a22667f62762ab5a604a3c1bb65dbca96`.
  The synthesis selected three distinct fixture vectors for each source site
  and evaluated each against the other three sites, exactly 36 nonproposal
  surrogate vectors. F01–F11 has 60 PNG/SVG figure pairs; all 120 live hashes
  validated. Four site-specific PPE2 parameter exports passed exact 3×18
  physical text round trip, mapped NetCDF representable-value round trip and
  unchanged unrelated variables/elements; SOAP used its `_0` control file.
  All products explicitly reject production candidate, convergence and
  optimized-parameter claims. Output/log manifests SHA-256
  `92209e25ba83d5df057feec441c86c48f5651be76834668fcff80503c6914767`
  / `ac83b759d84c4a9962552133af1695010a2c47d4b5bf5c9c6ab528be7379e41d`;
  aggregate SHA-256 `05a373d6070ca56e4fce440c79ac45f8304e7d0dc316bc2f47010a6577c97427`.
  Independent read-only result review `pass` SHA-256
  `8ad8fe1e012d9bb473f6f21fab77227c322122fbfae619d7da9984a116150d6d`.
  Counters: **18/21 submissions, 8/10 shared retries, 13,524/30,000
  nonproposal vectors, 16,384/32,768 fixture proposals**. No active job;
  final integrity and closeout review remain.
- Final read-only integrity package `final_integrity_001` source/package SHA-256
  `97ded431910220ff8ce537beef49791ce3a8d70b41b8894c6667a4ce633154a5`
  / `4955b2b0a501e04285bceb528e14fc0a79e6912e7a4198133e12f5b8b787d9a8`
  passed independent exact-package review SHA-256
  `5ce83af50a8a158f008416b075412831d44f6a9d57bfc3866424e79d2dd0e791`.
  The validator rehashes the immutable observation release and copied PPE1
  payloads, PPE1 regression, four-thread PPE2 preflight, initialization, M3,
  post-processing, F01–F11 figures, four-site fixture exports, accounting and
  storage; it runs no model prediction or sampler proposal. One outside-sandbox
  `sbatch --parsable` submitted planned job **24980935** with four CPUs,
  CPU-derived 20 GB, two hours, standard/chopinsong/qual_qos_chopinsong.
  Immediate independent Slurm verification found `PENDING Priority` and
  exact script/log identities. Counters: **19/21 submissions, 8/10 shared
  retries, 13,524/30,000 nonproposal vectors, 16,384/32,768 fixture
  proposals**; no scientific work is planned for this job. Closeout records
  remain gated on terminal accounting and independent final result review.

## Final scientific and operational closeout

- Final read-only integrity job **24980935** is terminal, with parent/batch/extern
  `COMPLETED 0:0`; accounting SHA-256
  `4874d244dc987f6a8c93ea947c901542ce3585f21921ea61d0d4de7f92f9bb28`.
  Its stdout is `ITER014_FINAL_INTEGRITY_PASS sites=4 figures=60 transfers=36`;
  `validation/final_integrity.json` SHA-256
  `95643bb783b1a6c8732ea262be07cc0de0289c41c99925a18d367af407f3c274`.
  Independent read-only result review `pass` SHA-256
  `376609b40d0a9b0b8aaa418474d48198206974ff773af2fecdbb8dfde87696c4`.
  The validator rechecked 23 immutable observation-release files, eight
  byte-identical PPE1 observation copies, SOAP 252-day DT-only coverage,
  two-site PPE1 regression, four-site PPE2 preflight/initialization, all M3,
  post-processing, 36 transfer, 60 figure-pair and four fixture-export gates.
- **Acceptance `pass_with_scientific_limits`; decision
  `ppe2_four_site_calibration_framework_integrated_and_validated`.** Controlled
  selected-source merge and PPE1 compatibility passed. Scientific product
  dispatch is configuration-driven with registered PPE1/PPE2 adapter and
  coordinate algorithms. PPE2 conditional prior, observation release_0003,
  site-specific uncertainty/depth/covariance, four-site posterior,
  initialization, exact M3 restart, post-processing, synthesis and exporter
  gates passed. All products are labeled integration-validation fixtures.
  No PPE2 production proposals, ELM simulation, surrogate retraining, source
  substitution or historical product modification occurred.
- All **19/21** submitted jobs have terminal accounting, including six
  preserved failed submissions (24 failed accounting rows) and 13 completed
  submissions (105 completed rows). The 19-file terminal-accounting hash
  manifest SHA-256 is
  `5cbf5d8338887835e750fe98b51ed772840df0538c1bb1289d25a0fe0913029d`.
  Pre-merge reference and observation-preparation failures were technical
  harness/interface corrections. PPE2 preflight failures exposed chunk-shape
  and selected-source thread sensitivity; chunk-16 inference was corrected at
  unchanged four-thread tolerances, and the user separately approved
  four-thread scientific acceptance with one-/two-thread diagnostics only.
  All failed source/output evidence and re-review records remain preserved.
  No infrastructure failure or unknown job state remains.
- Shared retries used **8/10**; nonproposal surrogate-vector evaluations
  **13,524/30,000**, within the 15,000 planned allowance; M3 fixture proposals
  **16,384/32,768**; production proposals zero. The final validator recorded
  865,504,227 iteration-file bytes plus 9,405,798 release-file bytes, below
  the combined 16 GiB and release 256 MiB caps. Live Slurm queue inspection
  found no active Iter014 job. No push is authorized.
- Scientific limits: SOAP's GPP 10% relative observation-error fallback is a
  fixed heuristic, the selected surrogate inference has measured thread
  sensitivity, all 1,024 preprocessing members contribute to the approved
  depth operator (so protected members are not independent combined
  surrogate-plus-depth evaluation data), and eight-step chains are not
  convergence or posterior evidence. Production family qualification was
  not assessable with two populations. The selected vectors are validation
  fixtures, not calibrated scientific parameter products.
- Compact [summary](../summaries/iter014/summary.md) and detailed
  [PPE2 integration validation report](../summaries/iter014/PPE2_INTEGRATION_VALIDATION.md)
  preserve implementation, release and scientific evidence. Static four-record
  validator `development/mcmc_optimization/slurm/iter014/validate_closeout_iter014.sh`
  SHA-256 `c7f29b6b70405f7cff5c01524a35e60f71d54fdb9238de4497aa01490d3a8cb0`
  ran as `bash development/mcmc_optimization/slurm/iter014/validate_closeout_iter014.sh --active-job-count 0`.
  It exited zero with `ITER014_FOUR_RECORD_VALIDATE_PASS jobs=19 rows=129 figures=60 exports=4`;
  validation record SHA-256 `d7312e0f20b2d0a18819ac4547470f525af29df522698a36651ad2063fb267f4`.
  The first static attempt and its corrected assertion are preserved. Independent
  closeout-record review initially blocked the abbreviated next proposal; after
  a complete verbatim report/handoff proposal and revalidation, the review passed.
  Initial block/final pass SHA-256
  `67f31bef2938eb2436aaf5eb39a15cbdb9fce5d22d5f982606b619a05eec84e2`
  / `27006da6e3a83dd497fe7752ecc51dae5d4f628fb0213ac43c6a1afd9b92e7b5`.
  The one authorized scoped local no-push commit remains the final gate.
### Next planning-only proposal — Iter015

- **Identity and alignment:** propose `iter015`, work type
  `production calibration | sampling | scientific assessment`, under campaign
  plan SHA-256 `c3fdf7b8cd9ee4e158b4221056a6d673d0d3a4d1e5e43ee329d18be38d12aea8`,
  aligned with no proposed deviation. The objective is independent four-site
  PPE2 production calibration and an evidence-based assessment of candidate
  quality, family qualification and convergence. Iter014 establishes validated
  integration, not production inference.
- **Frozen scientific dependencies:** use the 18-parameter PPE2 prior and seven
  authoritative design hashes in `model_ELM/mcmc_prior.py`; selected source
  `502c362de12b110fb51e297d208e5cea483d3437`; PPE2 surrogate
  `release_0001` manifest
  `be9950efeb8644e2226df23be3c3fecb656880e40bafc3a11deac63628acc3ff`,
  catalog `fb46b29747343fc96044edb384a0361656ea8ac2d1cb5000d9973d12211103d3`,
  snapshot `469bd37871f1ba88bf74b7fd670291c8645548b1cbec550017d63f339cbcd334`
  and split `27ac2e43bc531b73359233a56c5cc57a139531626db17f2b3247c50381216936`.
  Retain Iter023 uncertainty handoff
  `d21b5b73a25d8af788d895960900fdabdf8577a851bdc473606bd57917c86178`,
  immutable observation `release_0003` manifest
  `599b3151e07e8904d3dcdeed698be559186011d97d005772b2f7e5f979474f60`,
  its four-site PPE2 uncertainty/depth products, and
  `ppe2_prior_unit_logit_boundary_v1` policy SHA-256
  `eed030f78d57c6ee35def17c7e9d117a226cb529f90a2c33bd67f29c9dbd8d88`.
  The reviewed Iter014 four-site configuration example SHA-256
  `20732191447c8a39a42313d6c9df6d7f22dacd0fd36dd5604bcc07edec9a4982`
  is the dependency inventory, not a production runtime configuration.
- **Site and time scope:** ABBY/JERC/OSBS/SOAP retain separate 18-parameter
  calibrations, site indices 0/1/2/3, no-leap origin
  `2018-01-01 00:00:00`, window `[720,61320)`, 720 antecedent hours,
  site-specific GPP/SR masks, daily flux likelihoods, C/N CV 0.30,
  L1 with qualified AR(1) or explicit L0 fallback, and W8. Retain the SOAP
  DT-only 10%/0.05 observation-error policy and the approved depth/fixed-test
  independence caveat. Use four numerical-library threads and member chunk
  16. No ELM run, surrogate retraining, new observation release, protected-test
  uncertainty estimate or historical-product modification is proposed.
- **Tentative finite work:** propose 4,096 new Sobol candidates/site (16,384
  total), six independent 64-walker populations/site, two actual targets/site
  and 2,048 M3 steps/chain: 48 chains and 6,291,456 planned proposals.
  Propose at most 60,000 nonproposal physical-vector evaluations, including
  Sobol, preflight, post-processing, transfer and any retries; at most
  12,582,912 proposals including one equal-size retry allowance. Preserve
  exact checkpoint/restart identities and separate target scores. Production
  candidate selection, parameter export and posterior claims depend on the
  existing scientific gates; no minimum result is assumed.
- **Tentative HPC and storage:** use Puma worktree
  `/xdisk/chopinsong/tianyihu/elm-olmt-mcmc`, profile
  `development/hpc/puma_mcmc_worktree.md`, environment `OLMT_puma`,
  `standard`/`chopinsong`/`qual_qos_chopinsong`. Propose root
  `/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter015_ppe2_four_site_production_calibration`
  and a 32 GiB apparent-size cap, including failures; verify root absence,
  storage headroom, allocation expiry and entitlement at kickoff. Propose
  four CPUs/task and CPU-derived 20 GB, no explicit memory directive:
  four-leaf preflight (2 h/leaf), four-leaf initialization (4 h/leaf),
  48-leaf production array (24 h/leaf, at most four concurrent),
  four-leaf post-processing (8 h/leaf), synthesis (4 h) and final validator
  (2 h). These six planned submissions plus six shared retry submissions
  would cap sbatch invocations at 12.
- **Tentative execution and decision gates:** require a fresh read-only
  bootstrap, exact submitted-source/configuration hashes, independent
  preflight/package/science/product/closeout reviews, compute-node numerical
  parity and exact restart, valid geometry and likelihood components, finite
  counters and storage, five-minute job monitoring, complete terminal
  parent/leaf/batch/extern accounting, and the existing six-population family
  and candidate-selection methodology. Evaluate convergence and posterior
  support from actual production chains; release calibration candidates only
  at the strength supported by those gates. A failed required gate prevents
  a production-readiness claim. Proposed retries cover only unchanged-scope
  infrastructure or independently reviewed contract-preserving technical
  corrections, each consuming one of the six shared slots. Proposed
  cancellation is limited to exact recorded Iter015 job scopes for verified
  identity mismatch, duplicate execution, unauthorized scope or imminent
  cap violation; unknown state alone is not a cancellation reason.
- **Evidence and authority boundary:** propose an Iter015 report, one registry
  row, cumulative summary, handoff, hashed external artifacts, independent
  four-record validation and at most one scoped local no-push closeout commit.
  Stop at any scientific, resource or authorization limit and classify the
  result. This proposal grants no initialization, repository Python,
  scheduler, retry, cancellation, publication, commit, push, ELM or production
  sampling authority. A complete Iter015 kickoff package and fresh user
  approval are required first.
