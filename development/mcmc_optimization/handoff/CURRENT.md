# MCMC Optimization Development - Current Handoff

## Campaign Plan

- Campaign: `MCMC Optimization Development`.
- Plan: `development/mcmc_optimization/MCMC_OPTIMIZATION_PLAN.md`.
- Current local plan SHA-256: `c3fdf7b8cd9ee4e158b4221056a6d673d0d3a4d1e5e43ee329d18be38d12aea8`.
- Previous local plan SHA-256 (Iter012--013): `73b4771779f0fc8e5c74123aa25c4ff061770b3825f40f9017633e9daeae59f8`.
- Previous pushed plan SHA-256: `b7dc29ae67e2d0225409f4ecc1be15de09366bad3639355f352133fda223d250`.
- Historical locked plan identities remain: Iter001
  `46775c71d8fa333024be592673b1b3dcbfe4c7577c5656289ff4ad6465eaafc6`; Iter002--003
  `b302ee65fe8938abd6a5e1bf4d0931c43a298b336acc4c4e1afd120fa2f175ab`.
- Iter011's historical plan identity remains
  `fbdf858b7254ac81962ddd81942e8f74ce8eb81f52cedad6d51838a34a8872f2`.
- Alignment: `aligned`; approved deviation `none`. The independent four-observable-first amendment
  and the separately approved 2026-12-04 fixed-likelihood/candidate amendment remain historical
  authorities. The 2026-12-05 Phase 0 amendment and the 2026-12-06 PPE2 integration amendment
  are authoritative prospectively. Completed iterations retain their historical plan identities
  and decisions.
- 2026-12-04 user authorization: apply the exact fixed temporal-correlation, C/N-weight and
  calibration-candidate plan amendment in a separate local commit, then proceed to the separately
  approved consolidated Iter011 runtime contract. The approved text was placed after existing
  section 3.3 as section 3.4 to preserve section numbering; no scientific wording changed.
- 2026-12-05 user authorization: apply the exact reviewed Phase 0 prospective amendment and
  resulting plan identity in one separate local plan-amendment commit. This approval does not
  initialize Iter012 or authorize Python execution, scheduler actions, new scientific artifacts,
  push or merge.
- 2026-12-05 user-approved planning revision: the correction retains L0 as
  the historical baseline, selects L1/W8 for production with an explicit L0 fallback when neither
  flux group qualifies, replaces individual C/N selection errors with marginal-standardized
  absolute log-stock ratios, and preserves `ppe1_prior_unit_logit_boundary_v2`. The approved
  amendment is committed locally without push; it is not an Iter012 runtime contract.
- 2026-12-06 user response `Approved.` authorized the exact prospective PPE2 plan diff and
  narrow workflow clarification presented during the Iter014 read-only bootstrap, handoff
  reconciliation, and one scoped local no-push amendment commit. Resulting plan SHA-256 is
  `c3fdf7b8cd9ee4e158b4221056a6d673d0d3a4d1e5e43ee329d18be38d12aea8`;
  workflow SHA-256 is `5d55cbfd76aeee00d36f5e98629a2f41815c84ed324f8de41ecb3bc8b7547b10`.
  This amendment does not authorize Iter014 initialization, repository Python, branch merge,
  output-root creation, scheduler operations, observation publication, runtime retries, or
  an Iter014 closeout commit. The next action is one consolidated Iter014 runtime approval package.

## Live State

- Current status: `closed`.
- Current phase: `closed` for Iter013; prospective Iter014 is `ready_for_kickoff_approval` and
  remains uninitialized.
- Active iteration: none. Active Slurm job: none. Last completed iteration: `iter013`.
- Iter013 decision `ppe1_products_finalized_parameter_exports_validated_and_ppe2_integration_plan_ready`; acceptance `pass_with_scientific_limits`; plan SHA-256 `73b4771779f0fc8e5c74123aa25c4ff061770b3825f40f9017633e9daeae59f8`, aligned, deviation none. The [authoritative report](../iterations/iter013.md), [compact summary](../summaries/iter013/summary.md) and [PPE2 integration report](../summaries/iter013/PPE2_INTEGRATION_READINESS.md) record the result. External root `/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter013_ppe1_finalization_ppe2_readiness` has published corrected PPE1 F01–F11 products, ABBY/JERC parameter exports and the primary integration report. Final integrity SHA-256 `677f93a4cda775c678990c4fecd21c8ed089eede9c71475b40e0fce3e6ea850c` passed. All nine submissions are terminal `COMPLETED 0:0`, 33 accounting rows SHA-256 `2d776eee00073a48693029c1c4eb737d7fb84270ec218c128d2c64a1ff4a02ed`; submissions 9/10, shared retries 2/3, root at the final-integrity checkpoint 698,355,273 bytes under 4 GiB. Independent staged science/export/report review and static `ITER013_FOUR_RECORD_VALIDATE_PASS jobs=9 rows=33 figures=30 exports=2` passed. Four-site source audit found zero SOAP QC-accepted finite nighttime GPP, blocking unchanged release_0003 production. **Terminal declaration:** no push, merge, Iter014 initialization, release_0003 publication, ELM run or PPE2 calibration is authorized. Only the approved scoped local no-push Iter013 closeout commit remains after independent closeout-record review.
- Iter012 decision `reusable_pipeline_and_two_site_calibration_candidates_released`; acceptance
  `pass_with_scientific_limits`; plan SHA-256
  `73b4771779f0fc8e5c74123aa25c4ff061770b3825f40f9017633e9daeae59f8`,
  aligned, deviation none. The [authoritative report](../iterations/iter012.md),
  [versioned summary](../summaries/iter012/summary.md) and external `summary.md` record the
  scientific results. The external root is
  `/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter012_reusable_pipeline_production`.
- All 24 four-thread L1/W8 M3 production chains and both site post-processing jobs completed.
  The final F11 technical correction job `24972304` completed after preserving the original
  scientifically blocked synthesis output. The corrected 74-file output manifest SHA-256 is
  `f588784207defaf7e8c207caef8b8015c89d22b16e1a8a5de0e0b60b787435b9`; the scientific
  summary SHA-256 is `db99f07772facb1e42baf3be9d1190e4fdd98b69a27b613ef7d77515e5af1718`.
  Independent final result review `pass_with_limits`, SHA-256
  `deb99efc334223d48aa9690af017703a16e6140a5344307c04ee74c59afa2d23`.
- All 15 submissions have 111 terminal job/leaf/batch/extern rows (105 completed, six from three
  classified failed submissions), combined accounting SHA-256
  `28938efcd8608108861aa3d068e77e64e86d77d92ff65cec905ad40d4c691b03`; no active or
  unaccounted job. Submission slots 15/17, shared retries 4/6, production-leaf repeats 0/4.
  Non-MCMC calls 18,446/26,000, fixture proposals 16,384/20,480, production proposals
  3,145,728. New-root apparent size 17,574,776,869 bytes under 64 GiB.
- Scientific limits: explored calibration candidates only, no converged posterior or credible
  intervals; neither site has a qualifying discrete parameter family, and ABBY SR absolute fit
  is weak. PPE2 requires a separately approved compatible scientific integration contract.
- Four-record validator passed `ITER012_FOUR_RECORD_VALIDATE_PASS`; source SHA-256
  `0db4854a7319c872a7c347e13b6f8c22ff1ab69a2d6fc6f50d8ec182645b8448`, retained
  validation record SHA-256 `b6aa711c5df974d2d395d9a2c794b5e44fd1dca0a2078cf01a6f3e9e4f03e292`.
  Independent closeout-record review passed after stale live and ledger corrections, record
  SHA-256 `d5518b81299eb00469431bda01ba1e386c324e69bd91f5889a9a791a70528a3f`.
- Terminal declaration: no next iteration, automatic production extension, PPE2 integration,
  ELM verification, merge or push is proposed or authorized. The approved one scoped local
  no-push Iter012 closeout commit is the final lifecycle action after four-record validation
  and independent closeout-record review.
- Active Iter009 job: none. Seven submissions, including approved pooled-IQR validation `24915285`, have complete job/leaf/batch/extern accounting: 195 rows, all `COMPLETED 0:0`, in `accounting/all_iter009_jobs_final.psv` SHA-256 `1b9a750fabfba95e965079edbce24ef67e13a00ecd4ef3614a409e76b20023ac`; sampler repeats 0/20. Scheduler checks and submission were performed outside the sandbox as requested. Exact approved-gate report `validation/pooled_iqr_attempt_001.json` SHA-256 `2695b394f2ab09dfe642bdf2036ce885f3d8de73c82abca2f3c3b631d68aeeae` validates 7,864,320 primary physical samples, per-run parity, pooled cross-run agreement and final-window stability. Maximum pooled-IQR ratios ABBY `3.912/3.352/3.322` and JERC `1.446/1.153/1.369` all exceed `0.25`; frozen independent R-hat/tau gates fail everywhere, so ranking is inconclusive. Frozen comparison SHA-256 `336fb53855691f81a0b8a9e95cb49bad9543e46afc8ab5214d599a3b3c2bb05a` and original attempt summary SHA-256 `090e9eb152460e4d16c18d656a9976423069176a436f66c0774ac0377f353827` remain intact; final published human summary SHA-256 `e6ee00ea241e003be9c6e7f48060c098c52e130919c9eee87a8fbe2b57f1fc42` reports the contracted gate. Independent read-only final result review `pass`, SHA-256 `51ba1415fcfc55d2bc63fd8bb49d6cd26a852ad9e82fb915ebd41b81e510916a`, removed the initial block. Original diagnostics batch MaxRSS `20971064K` approached its 20G allocation; no resource failure occurred.
- Preflight `24888605`, archive `24888741`, and preparation `24888793` each completed `0:0` with terminal three-row accounting. Preflight projected elapsed 52.14 h ABBY and 25.39 h JERC below the 80%-walltime gates. Archive manifest SHA-256 `af05683cf43bca97e38d55dc7797a390bf0361783e793b22fc5739943d6b7b62`, independent review SHA-256 `3f5cc59c4e0899e3012cd935d57f2f8f818754c0251ed1536addbcd2358bc1b3`, and deletion record SHA-256 `730dd26c0d4e00967a5ee0a70c53f343a1f281ed5cd4acff466a711366cca22a` document removal of only sixty original ledgers and 8,306,370,712 bytes reclaimed. All sixty archives remain; historical validators and preflight retry require restoration. Preparation report SHA-256 `6d750f96889751589ff5043628b194487eb236362fe81f87d290e10f7cf74c2f` confirms ten saved populations/site and zero target-score difference; independent post-delete/preparation review passed and `validation/approved_preparation_gate.json` SHA-256 is `35adad0e7b3828caceb6b1426454ca420df03a5658fb17d4f88d630e47c79995`. Corrected source/package SHA-256 `d41bb43d729af951137093ea3ef5ea6bf92030890cdccc2ed72cd0828f85d886`/`e66e180a564306de13cdb3b256300ccc5158540bcfb51bc68577de294e35655c` passed independent package review. Output root `/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter009_extended_mcmc_comparison`; new-root cap 160 GiB.
- Active Iter008 job: none. All eight submitted jobs/arrays and 207 job/leaf/batch/extern rows are terminal/accounted; all 60 final sampler leaves and diagnostics completed `0:0`, while prior preflight/preparation failures remain preserved. Combined accounting SHA-256 `4a129259fc9def5b1dcf5604f40c8c26c3c6b19be410ed9d3876be37b66a51ae`. Total submissions 8/15, repeated sampler leaves 0/20.
- Historical checkpoint after Iter011: Iter010, Iter009, Iter008, Iter007 and the completed Iter006 continuation remain historical.
- Active Iter007 job: none. All eleven submitted jobs and 33 job/batch/extern rows are terminal and accounted: two preserved application failures and nine completions; combined accounting SHA-256 `a3063e3b987cb4c5a565e981dfb57398f8910e7c8569084779db2114d8207e68`. Dual-release integration `24851532` completed `0:0` all steps, result SHA-256 `193b469c1406777662f084d1163453f17a36f0ecdd77bbdffddf921515e1fde5`, independent result review `pass` SHA-256 `452c3fc9c203548ee6646537fe5d73ac3e9b6f793f204c6fea9d3263a90bdb48`. Immutable release_0002 catalog/manifest/validation fingerprints remain `19bdc165...`/`46db205d...`/`d07c1faf...`. Five infrastructure retries unused; no future runtime authority follows from this closeout.
- Active Iter006 job: none. F `24848482` completed `0:0` for job/batch/extern;
  its evidence-only output is `diagnostics/attempt_002` and both independent
  result reviews passed.
  ABBY D `24847977` and JERC E `24847981`
  are terminal `COMPLETED 0:0`, each with 64 walkers x 128 steps, separate
  fresh backends and independently reviewed reports `pass`. C3
  `24847731` passed both-site scientific/parity/restart gates and is terminal
  `COMPLETED 0:0`; C1 `24841160` and C2 `24847546` failed and remain preserved.
  All 12 Iter006 jobs are terminal and accounted. Total submissions 12;
  additional correction retry budgets used 2/10. F source and submitted
  package hashes were independently reviewed; static four-record reconciliation
  passed with preserved output SHA-256 `e696e6a7e0d8878b9b0b1d4266b0f5e3c2d9e2d823e4ae742ec3ed4ac0a22137`.
- Last updated: `2026-12-06` for the prospective PPE2 plan/workflow amendment and Iter014
  kickoff handoff. All five Iter005 and all 16 Iter004 submissions remain terminal and reconciled.
- Selected profile: `development/hpc/puma_mcmc_worktree.md`, inheriting
  `development/hpc/puma.md`.
- Last closed decision: `ppe1_products_finalized_parameter_exports_validated_and_ppe2_integration_plan_ready` (Iter013).
- Current authority: planning-only. The prospective PPE2 plan/workflow amendment was applied and
  committed locally without push under the 2026-12-06 approval. Iter013 is closed; no active job
  or Iter014 scaffold exists. PPE2 integration, observation release_0003 generation, repository
  Python, scheduler operations, branch merge, Iter014 closeout commit, push, ELM runs, and later
  calibration require separate runtime authorization. The consolidated Iter014 kickoff package
  must bind the new plan identity.

## Iter011 Closeout

- Status `completed`; acceptance `pass`; decision `scientific_calibration_production_prepared_with_jerc_walltime_caveat`; plan SHA-256 `fbdf858b7254ac81962ddd81942e8f74ce8eb81f52cedad6d51838a34a8872f2`, aligned, no deviation. The [versioned numeric summary](../summaries/iter011/summary.md) and [frozen external hypothesis summary](/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter011_likelihood_production_preparation/summary.md) SHA-256 `61282e60a1a2591e4b88aeaffb27be1950537c6cbf4e21fdecc36a51ba834715` jointly contain the scientific result.
- Fourteen representative states, 824 parameter perturbations, 163,840 M3 proposal-window rows, actual-date residual diagnostics and fixed empirical AR(1) screening produced L0/L1/W8 routing at ABBY/JERC; W4 remains offline. ABBY GPP and JERC GPP/SR qualify for L1; ABBY SR stays independent. Six valid populations/site, six exact target/restart fixtures and twelve 128-step M3 chains passed. These are technically valid calibration-candidate preparation results without a convergence, global-MAP or credible-interval claim.
- The approved numerical recovery passed full-inventory replay for 489/485 states. Two original site application failures remain preserved; all later jobs/array leaves were successful. Combined 66-row accounting SHA-256 `519a58d017f5adcab58c71da03c47e8ad16890b8ff43953dc89266abfccc3e93` confirms all terminal; 12/14 submissions, 4/6 shared retries, 1,935/2,500 non-MCMC full-chain calls, 98,304 short-chain and 6,144 fixture proposals, no repeated leaf, root below 8 GiB. Final independent result review `pass`, SHA-256 `c3591b34502f8c3e13b066eb677758870838b167c8308137775a63d1c25ac10c`.
- Static four-record validator `development/mcmc_optimization/slurm/iter011/validate_closeout_iter011.sh` source SHA-256 `7677d4d6d9ee7f5b1959ccf2bdf0074ff49bfde91f24731dc70224a9ed01a03c` passed `ITER011_FOUR_RECORD_VALIDATE_PASS`; corrected validation record SHA-256 `73001e899f03b49879afa18407012de2c624ff44a63cfe9924338dc2187854ce`. Two validator-only field parsing corrections and one top-status validation strengthening are documented; the first independent closeout record review block is preserved, SHA-256 `28bd356cad1f2feee1d6f36312a91bf8e3539f6d5ff294756d2f8dcee9ee2a5b`. Independent closeout-record re-review passed (review artifact SHA-256 `a64200d416fe5d52edc1f5cfdef4a9869485c830f1c5b092a9615529aef3d417`). Approved closeout is one local no-push commit with parent `1e36e033dbd1e282671af191d7a4d010ddc0a4a9` and subject `Complete MCMC optimization Iter011 likelihood production preparation`.
- Planning-only Iter012: two 18-task site arrays of fresh 64-walker×2,048-step M3 chains over six prepared populations and three retained targets/site, checkpoints every 512, 4 CPUs/20 GB per task, proposed 36 h ABBY and 18 h JERC. The slowest short JERC chain gives a 19.9 h projection with a 1.3× allowance, so revisit that walltime at a separately approved kickoff. The seven other sites still need site-specific published observations, coupled surrogate support, uncertainties, depth products and validated forcing/history. No production job is authorized.

## Iter010 Closeout

- Status `completed`; acceptance `pass`; decision `posterior_topology_equifinality_characterized`; plan SHA-256 `5ee74c5208f489c540f21a8c13ce0fbe0ed84ea1d6c9043d6eece2293a0860c0`, alignment `aligned`, deviation `none`. Compact summary `development/mcmc_optimization/summaries/iter010/summary.md`; final external human summary SHA-256 `a6a1e3b72cd9274ef9b2867867f3cce0d8b749a7f387cf1970b14fe747445062`; independent final result review `pass`, SHA-256 `dcb5d80de7db8498520c6ed9af6b0951976a4eb0de7b54086fd007aee0121abe`.
- All sixty completed Iter009 walker-level backends were reused under frozen PPE1 18-parameter release_0001 surrogate, release_0002 observations, daily GPP/SR and joint C/N CV 0.30; four preflight and fourteen selected full-chain evaluations used 18/24. ABBY has separated descriptive candidate families but family-wide equivalence and local convergence remain unresolved; JERC's weak region split is compatible with a correlated ridge, and selected-pair equivalence does not establish family-wide equivalence. Neither site has a converged posterior.
- The 819-member development-only PPE1 envelope is matched to observation support. No compatible archived default ELM four-observable simulation was verified; no fixed-test data, new ELM runs, chains, extensions, likelihood changes or posterior promotion entered. Text-only synthesis attempts 1 and 2 and both independent review blocks are preserved under `failed_attempts/` and `reviews/`; final attempt 3 passes all six output manifests and independent review.
- Eight Slurm submissions have twenty-four terminal job/batch/extern `COMPLETED 0:0` rows, combined SHA-256 `aee22413ddb0ecd4f908ded6f9b89fa18c81a00cdec93b65e8827c3d1cb752a7`. Two of six shared retries and eight of twelve total submissions used; no active or unaccounted job. Root size 3,563,521 bytes under 8 GiB. The earlier priority-wait checkpoint was superseded by the user's continuous-monitoring correction; monitoring continued through terminal accounting.
- Static four-record validator `validate_closeout_iter010.sh` source SHA-256 `c3a87cda3175c99ede8c5f0e82785a8f3527e48f5db08f681bd73de89cc1b9b8` passed `ITER010_FOUR_RECORD_VALIDATE_PASS evaluations=18 jobs=8`; output SHA-256 `aecff95a086ddf66ed81dfc4d46c1bbab52474e86d7c0643f35d84c2ad92a5ec`. An initial validator-only relative-path error was corrected; no scientific product or gate changed. Independent read-only closeout review passed, record SHA-256 `6e382db358f7a6f36c6ab85d3894c228249924c985199035aadfa94fc25ca760`. The approved local no-push closeout commit completed the lifecycle.
- Recommendation is advisory: prioritize region-informed initialization and improved global exploration for ABBY, resolve JERC ridge/local mixing, and separately evaluate daily residual dependence and C/N weighting. Terminal declaration: no next iteration or automatic execution, posterior promotion, plan amendment, push or merge is authorized. Iter010 is closed.

## Iter009 Closeout

- Status `completed`; acceptance `pass`; decision `extended_sampling_complete_ranking_inconclusive`; plan SHA-256 `5ee74c5208f489c540f21a8c13ce0fbe0ed84ea1d6c9043d6eece2293a0860c0`, alignment `aligned`, deviation `none`. Report `development/mcmc_optimization/iterations/iter009.md`; compact summary `development/mcmc_optimization/summaries/iter009/summary.md`; external root `/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter009_extended_mcmc_comparison`.
- Sixty 64-walker × 4,096-step runs reused twenty exact approved Iter008 populations and generated/examined/completed 15,728,640 proposals. All six settings passed late movement but failed the approved pooled-IQR cross-run agreement and independent-ensemble convergence criteria. Final pooled validation SHA-256 `2695b394f2ab09dfe642bdf2036ce885f3d8de73c82abca2f3c3b631d68aeeae`; independent final result review `pass`, SHA-256 `51ba1415fcfc55d2bc63fd8bb49d6cd26a852ad9e82fb915ebd41b81e510916a`. No converged posterior or defensible site-specific move winner.
- Seven jobs/arrays and 195 rows are terminal `COMPLETED 0:0`, final accounting SHA-256 `1b9a750fabfba95e965079edbce24ef67e13a00ecd4ef3614a409e76b20023ac`. Zero active or unaccounted job and zero sampler repeat. The approved Iter008 ledger cleanup reclaimed 8,306,370,712 apparent bytes after independently verified lossless archival; restore archives at original paths before unchanged historical validators. The external archives and results remain on temporary `/xdisk`.
- Static four-record validator source SHA-256 `5e3a4ebec1ef07e4b51c0cbefe996007bf0de560446873134852ca894c43e8fe` passed with `ITER009_FOUR_RECORD_VALIDATE_PASS`; preserved output SHA-256 `5534a03654c465124a6cad5b300d3c3eded4209fd395955b2c47a9efb08f7e07`. Independent read-only closeout review `pass`, SHA-256 `bd0a7c6f4e764399dfe6ce98d932ec7aa4e73e74528933eb96c3717c6eae5cac`; the approved local no-push commit is the remaining step.
- Terminal declaration: no next iteration is proposed or authorized by this closeout. Further sampler work, chain extension, production calibration or plan/science changes require new direction and approval; no push or merge is authorized.

## Iter008 Human Monitoring Checkpoint (resolved)

- At `2026-11-28T21:40:00-07:00`, the user stopped agent monitoring and requested a human checkpoint. The last successful combined expanded `squeue` query at approximately `21:23-07:00` showed ABBY `0-18` running and `19-29` pending, with JERC `0-29` pending. No scheduler query, cancellation or retry occurred between the stop request and the user's completion ping.
- The user's `2026-11-30` ping ended that checkpoint. The primary re-read the handoff and ledger, verified the frozen hashes, queried both parents, saved complete terminal `sacct` accounting, reconciled all sixty task reports and completion markers, and published the accounting gate before diagnostics. The JERC early launch-health check was skipped during the user-requested pause because no running wave had been observed before it. This section records history; the closed state and next planning-only proposal are in `## Iter008 Closeout`.

## Iter008 Closeout

- Status `completed`; acceptance `pass`; decision `fixed_screen_complete_ranking_inconclusive`; plan SHA-256 `5ee74c5208f489c540f21a8c13ce0fbe0ed84ea1d6c9043d6eece2293a0860c0`, alignment `aligned`, deviation `none`. Report `development/mcmc_optimization/iterations/iter008.md`; compact summary `development/mcmc_optimization/summaries/iter008/summary.md`; runtime root `/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter008_initialization_move_matrix`.
- The frozen PPE1 ABBY/JERC release_0002 screen produced twenty reviewed populations and sixty complete 64-walker × 512-step chains, 1,966,080 proposals. Comparison `diagnostics/comparison.json` SHA-256 `f239c543a6faf90208d8e207db795eba8fa12e7b2025534c9df74d46a99da280`; independent result review `pass_with_concerns` SHA-256 `29b3b249a34f236642d0c30e7d9a50077862474e1d39f2075737764d8e667f22`. JERC M0 fails sustained movement; other eligible settings have unresolved cross-run differences and no defensible ESS/MCSE/ESS-per-runtime. I2's user-approved post-hoc separation amendment remains exploratory. No convergence claim or efficiency winner.
- All eight submissions are terminal; combined 207-row accounting SHA-256 `4a129259fc9def5b1dcf5604f40c8c26c3c6b19be410ed9d3876be37b66a51ae`. Sampling-accounting gate SHA-256 `efd6195b25e361c251466349b78c6c631ad745967456d5fb6782b6b04c35ae9f`; run size about 10.05 GB under 24 GiB. No active or unaccounted work, no sampler repeat, no automatic chain extension or post-result tuning.
- Static four-record validator source SHA-256 `8d1e328df49170fb438a451f6e8500bdc30674e9a6071da1ec6c1c2ac7dc6447` passed with marker `ITER008_FOUR_RECORD_VALIDATE_PASS`; preserved output SHA-256 `29cc785cd1ac8dbbc148edde1e3d0cdbc3dd4dd0ab8f91da4993958f34ba322f`. Independent read-only closeout review `pass`, record SHA-256 `f4a54031d55a4b95d4fa60239b15bb51e315b663787b2d816dcb14b4cf3cc622`; one local no-push closeout commit completes the approved branch.
- Planning-only next proposal: separately review and approve Iter009 longer independent-ensemble confirmation of ABBY M1 and JERC M1/M2 with both I1 and exploratory I2, five starts each, the unchanged release_0002 target and a prospective 4096-step/30-chain/7,864,320-proposal design. Recheck measured runtime/storage and freeze convergence gates before kickoff. No next iteration is initialized or authorized here.

## Iter007 Closeout

- Report `development/mcmc_optimization/iterations/iter007.md`; compact summary `development/mcmc_optimization/summaries/iter007/summary.md`; decision `observation_release_0002_published_and_dual_loader_validated`; acceptance `pass`; plan SHA-256 `5ee74c5208f489c540f21a8c13ce0fbe0ed84ea1d6c9043d6eece2293a0860c0`, alignment `aligned`, deviation `none`.
- Immutable release `/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/observation_products/release_0002`: catalog SHA-256 `19bdc16534942d74595dfd1545fb20deff135005abc1a5287ab9e64bc1349027`, manifest `46db205dffea320333666e9e5b237ae4ec8ed948077f55284f6931335191796e`, validation `d07c1fafaa366710940d4caf851f1ff07ca93f34ede06fad4d6010432ea69004`. ABBY/JERC GPP pre-fill 335/471 and released 333/463; SR released 1083/2046; every eligible daily product uses exactly 24 canonical hours. Inherited C/N and uncertainty numerical arrays, established diagnostics and three comparison assessments passed staged review. Published reload passed.
- Runtime `/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter007_observation_release_0002` preserves historical failures and reviews, submitted configurations, terminal accounting and postpublication integration evidence. Public loader old-new-old integration passed for ABBY/JERC through `load_three_stage_posterior`; release_0001 old GPP/SR days 514/1095 ABBY and 699/2114 JERC, release_0002 days 333/1083 ABBY and 463/2046 JERC; eight rejection fixtures passed. No MCMC runs or artificial-gap/filter/uncertainty studies were performed. Independent full raw native hourly recomputation was not performed, and integration JSON aggregates each release selection; these limits do not change the validated gates.
- Static four-record validator `development/mcmc_optimization/slurm/iter007/validate_closeout_iter007.sh` source SHA-256 `40842ca366799c38f7ac1e75096027245c6e261c79311a8aea42d398eac406eb` passed with output SHA-256 `0b1bdfbb4f6629965e992b8c9982ca38f3750d5b28187c6e6fbbb602265b5abf`, marker `ITER007_FOUR_RECORD_VALIDATE_PASS`; independent closeout review `pass`, record SHA-256 `4bd170d4c8ad9e7a8267ae169d50659ad173aca9ff5ea32d6b0329257e6b75a5`. One local no-push commit records this closeout. Planning-only next proposal: design a separately approved ABBY/JERC independent-initialization convergence and boundary-sensitivity iteration under frozen PPE1, coupled surrogate release_0001, corrected Iter006 sampler and explicit prospective release_0002 configuration. Freeze independent seeds, initial states, finite chain/resource budgets from Iter006 throughput, late-block movement, prior-unit occupancy, autocorrelation/ESS and component/posterior-predictive checks before kickoff. Preserve historical release_0001 runs/checkpoints; no next iteration is initialized or authorized here.

## Iter004 Closeout

- Report: `development/mcmc_optimization/iterations/iter004.md`.
- Compact summary: `development/mcmc_optimization/summaries/iter004/summary.md`.
- Runtime root:
  `/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter004_candidate_search_mcmc_pilot`.
- Starting HEAD: `4ed771d270559cf4cb5fc2c8f54b5d099d51ecb8`.
- Scientific baseline: PPE1, 18 parameters, ABBY/JERC independent, daily GPP, daily SR, C/N included,
  CV 0.30, full eligible 2018--2024 no-leap window, frozen releases and uncertainty.
- WU1 passed full-window Iter003 references, failure classification, deterministic replay, exact
  physical/sampling target separation, and resources. The separately locked scalar/batch tolerance
  was `rtol=1e-7`, `atol=1e-8`; strict scientific-reference and component-sum gates remained.
- Candidate search generated 1,024/1,024 unique finite eligible Stage-1 candidates per site; Stage 2
  was not triggered. Both 256-member pools and 64-walker sets pass support, uniqueness, rank 18,
  spread, condition, replay, target identity, and exact split/restart validation.
- Corrected pilots ABBY `24827188` and JERC `24827189` ran exactly 128 steps and stopped at the
  immutable fatal gate. Overall recognized out-of-support rejection was 7,079/8,192
  (`0.8641357421875`) ABBY and 7,350/8,192 (`0.897216796875`) JERC; worst-walker rate was 1.0 at
  both sites. Fatal limits were 0.50 overall and 0.90 per walker.
- No 256-step continuation occurred. No completed-backend marker or checkpoint after step 128
  exists. No scientific settings or move weights were tuned from the result. These are exploratory
  engineering pilots; no posterior convergence or calibrated credible interval is claimed.
- Diagnostics job `24827442` and final verification `24827522` completed `0:0`. Independent package
  and result reviews pass. Final validation SHA-256 is
  `c344218bd58f460f73217c0b0e75c89cf842c618dc7ac80f27710063bdf76763`.
- Final accounting SHA-256 is
  `20fe9fe77f2a81f25f07e566c3c1e5f7da9d5677f195420c15f236300d6184e8`;
  active or unaccounted jobs: zero. The absolute 16-submission ceiling was reached exactly.
- Final package identities: config `050e7405...af6cf`, checksum manifest `bf7f2080...2b760`,
  execution manifest `7bb308f1...eba4`, driver `5ae814af...67a9f`.

## Deferred Items

- Missing `pytest` in `OLMT_puma` remains unresolved. Iter004 used the proven explicit 27-test
  `unittest` inventory with zero unexpected skips.
- Removal of `load_ppe1_coupled_release()` remains deferred until separately authorized full MCMC
  pipeline finalization and general-loader equivalence validation.
- User guidance for future numerical/audit gates: predeclare evidence-based tolerances that admit
  expected floating-point reduction differences while retaining strict scientific-reference,
  component-sum, support, identity, and deterministic replay checks.

## Historical Planning-Only Iter005 Proposal

- Proposed title: **Sampler Geometry Audit and Corrected Four-Observable Pilot Planning**.
- Use immutable Iter004 proposal ledgers to determine why valid transformed walkers generated
  86--90% physical out-of-support proposals. Audit coordinate mapping, conditional C:N support,
  boundary/overflow behavior, ensemble scale, and `DEMove`/`DESnookerMove` geometry before choosing
  whether code, transformation, initialization, or move configuration needs correction.
- Require a new bounded contract, exact acceptance thresholds, independent package review, and fresh
  approval before any execution. Do not increase chain length to mask the fatal rejection behavior.
- Historical coupling MCMC used 64 walkers with 500-step early pilots, 4,000-step follow-up,
  frequently 8,000-step diagnostics, and 32,000-step production chains. This is context, not current
  authority; Iter004's fatal 128-step result must be resolved first.
- This was the closed Iter004 planning proposal. The later user direction approved direct prior-unit/logit
  reconstruction with bounded diagnostics, recorded in the active Iter005 report. Iter004 remains immutable.

## Iter005 Closeout

- Status `completed`; closed `2026-11-27T01:41:00-07:00`; acceptance `fail`;
  decision `iter005_validation_failed`. Report: `development/mcmc_optimization/iterations/iter005.md`;
  compact summary: `development/mcmc_optimization/summaries/iter005/summary.md`.
- Frozen PPE1 18-parameter four-observable target, ABBY/JERC independent, daily GPP/SR,
  include-C/N CV 0.30, window `[720,61320)`, coupled surrogate and observation `release_0001`,
  and Iter015 uncertainty remained unchanged. Development-only prior/surrogate bounds and
  conditional C:N checks passed; no elementwise operational bounds check was added.
- Preflight passed 41/41 tests after one reviewed test-fixture correction. ABBY's 64 reused
  physical walkers passed source, support, physical-target and strict prior/Jacobian density
  checks. The cross-vector validation tolerance was corrected once under the user's conditional
  authority and independent re-review. Same-vector prior/Jacobian cancellation peaked at
  `5.68e-14`; normalized density at `1.82e-12`; archived/reconstructed difference at `1.20e-5`
  for walker 63, inside the predeclared parity criterion.
- The ABBY 16-step restart fixture failed at step 2 when a proposed prior-unit/logit coordinate
  mapped outside a PPE1 marginal bound and raised an uncaught `RuntimeError`. The partial ledger
  has 128 proposals, 28 numerical saturations and 41 accepted moves. This is a fatal mapping and
  exact-restart gate. JERC validation and both 128-step pilots were not run; no movement or
  convergence result exists. The partial backend/ledger must not be resumed as a validated chain.
- All five actual Slurm submissions are terminal; active or unaccounted jobs: zero. The approved
  one preflight correction and one conditional tolerance correction were used, with zero
  infrastructure retries. The diagnostics job `24838734` completed `0:0` and recorded
  `iter005_validation_failed`, missing pilot reports, and no convergence claim.
- External evidence root:
  `/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter005_prior_unit_sampler_pilot`.
  Final config SHA-256 `4cefd55f3aa8f6f348d22463740b00a882c9ca470f0d235b797932848d7c9021`;
  checksum manifest `2b414218813fbdbc93957f321222e3b144058595ca226a61dc40f5dd386abddc`;
  execution manifest `7507fa14751efac64389655be9aea14c1cc8b4f218fea5ce2d8cfa0b2d5ea0e9`.
  Diagnostics SHA-256 `d1d1ec631f4d4620f4345e30ac0515010c5f2f7e40f71541211f4cec68e0479e`;
  final accounting `80cb77f33c54106521278b851c620ea34c8ab837763fd403fb3da1062762b891`;
  independent result review `06009889d7667c19f606bb34eb7877df86ed6fcf4275f1a1953c5a4f1fe0fcd6`;
  four-record validation `ITER005_FOUR_RECORD_VALIDATE_PASS` artifact
  `8412993640011ecbab5f0990a271eddc56856c44bd0e09606c08b21b5666f9c6`.
  Diagnostics counted 1,857,767 file bytes; later accounting `du -sb` counted 1,908,394 bytes
  including directory metadata. Both are under the 2 GiB cap.
- Historical failures, retries, logs, source copies, numerical residuals, partial backend and
  ledger, and terminal accounting remain in the external root. No push or merge occurred.

## Planning-Only Iter006 Proposal

**Boundary-Safe Prior-Unit Mapping and Restart Feasibility.** Reproduce the failed
extreme-coordinate proposal on a compute node and measure its physical-bound ULP distance.
Distinguish roundoff saturation from a larger prior mapping defect; preserve the physical
prior and avoid clipping, reflection or hidden resampling. Independently review a targeted
geometry correction, then validate strict mapping, Jacobian, density, release identity,
source hashes, and exact ABBY/JERC 16 versus 8+8 restart using fresh backends. Measure
move-specific saturation before deciding whether a later 128-step pilot is scientifically
feasible. A provisional three-job 2-CPU, 10-GB, 1-hour each plan needs a separately reviewed
kickoff package and explicit approval. Do not initialize, execute, retry, push or merge Iter006.

## Historical Premature Iter006 Closeout

- User-approved kickoff revised the historical planning-only Iter006 proposal. Frozen science
  and plan SHA-256 `5ee74c5208f489c540f21a8c13ce0fbe0ed84ea1d6c9043d6eece2293a0860c0`
  were preserved. Runtime root:
  `/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter006_sampler_boundary_diagnostics`.
- Stage A exact old-source/state ABBY replay identified the original fatal proposal:
  step 3, uncorrected snooker split 0, walker 40, `k_s2` two directional ULPs below its
  `0.003` lower bound. Higher precision places the original stored-unit mapping inside
  support. Stage B's bounded independent numerical report passed under policy SHA-256
  `931a323a0a98641e539945e5060b3b54284569a8bbd5fc7c6e5e44eba491191e`.
- Stage B job `24840823` failed its mandatory test gate: 50 tests ran, two errors,
  including a modified-posterior legacy fixture regression and test working-directory
  error. The approved correction budget was exhausted. Stage C and both pilots were
  withheld. Stage F `24840903` also failed on its own truthy empty-glob check, falsely
  reporting an absent pilot backend; no F result JSON exists. Neither failure is an
  infrastructure interruption. Independent read-only result reviews agree.
- Final accounting `accounting/final_iter006_jobs.psv` SHA-256
  `1863332a2246a9d7db29ad032d2966310804ee70c38e6d285b9bd5d88445c7b9`;
  five terminal submissions and no active jobs. Runtime size 3,638,392 bytes under 2 GiB.
  Static four-record reconciliation passed (`ITER006_FOUR_RECORD_VALIDATE_PASS`, SHA-256
  `c53d74570bce3d588e4939941d7aa44c95d23917ce1872736dad94643427321f`) and records this failed decision separately from the failed
  Stage F in-job evidence validation. No corrected site boundary histories or movement
  assessment exist. The legacy replay does not establish convergence; convergence is unassessed.
- Planning-only next proposal: repair the legacy fixture dispatch, test launch cwd and F
  empty-glob check, then seek a new bounded kickoff for numerical, both-site restart and
  pilot gates in that order. Do not resume old backends, extend chains, tune moves, push,
  merge or initialize Iter007 under this handoff.

## Active Iter006 Reopening Resume Point

- User reopening direction at `2026-11-27T05:31:25-07:00` supersedes the historical
  premature closeout for the live iteration. `WORKFLOW.md` section 4.E requires fresh
  approval for application/code corrections; this user direction supplies it for the
  focused B and F fixes and completion of originally planned C, D and E work units.
- Preserve all five terminal jobs `24840516`, `24840555`, `24840587`, `24840823`,
  `24840903`, failed packages, accounting and old validator. Parent commit for an
  append closeout is `9f81aa9d2065339c59d86f5933231b89b7b9df2a`.
- Remaining planned submissions: B attempt 002, C attempt 001, ABBY D attempt 001,
  JERC E attempt 001, F attempt 002, in that gate order; maximum ten total jobs.
  No additional retry is reserved. Run repository Python only in reviewed Slurm jobs;
  preserve unchanged frozen science and numerical policy. Reconcile current package,
  site/account availability and independent reviews before submission. Stop for fresh
  user approval if a further application failure makes the five-job continuation
  impossible. The existing registry/cumulative closeout remains historical pending
  final four-record reconciliation.
- B attempt 002 package `submitted/b/attempt_002` is frozen with driver
  `2cd3d44a842972d1e603dd99f1be5b9656872f8be992aa608bb1cba7f6c82893`,
  script `963a1a6066cd4cec8abf5d26e108bc6a1ccc7b024f590565e2c05e77ee9523d7`,
  source manifest `2be3004ad18a5f9c7d87b8b14230d9e125d56fb03203a2c305bc62c53377fb5c`,
  package manifest `6ea85ec10ffb8312b24c5f3187e1822fe7b970f5246b21355142c65abee87c7f`.
  Two independent read-only B2 package reviews passed. B2 job `24841071`
  completed with 52/52 unit tests and bounded numerical validation pass;
  accounting `40d2945422532a7d78e65ffb3b860722f4a83fc717ca0601ccffdc77e308f68a`.
  Prepare and independently review C before submission. D/E/F remain gated.
- C attempt 001 package is frozen under `submitted/c/attempt_001`: driver
  `602b7ee8e75e7ff695901bdf4c9f47a4c402d3f9b5d5f5bf654c320142122567`,
  script `7b333bc391e603ff2ce5f806b95df47e9e63205655d85c5a8f401f5725541ace`,
  source manifest `39f8665228826eb9b501f337e66fe458a883be4959214b1cc4b745e44e35af97`,
  package manifest `cdf3c70333e384bf11d8acc5c572b8f277288b1eacc8f8ba73769b2ae5f94058`.
  Both independent frozen-package reviews passed. C job `24841160` is terminal
  `FAILED 1:0` after 12m11s, with batch failed and extern completed; saved
  accounting is `accounting/c_attempt_001_24841160.psv`. ABBY full and split
  restart output was generated, but the job stopped at JERC archived versus
  reconstructed `log_likelihood_sr` parity, walker 30. The combined assertion
  did not state which subcomparison failed or its magnitude. This is an
  application validation failure requiring diagnosis; no pilots are authorized
  to proceed. Seven submissions have been used. At least four more submissions
  (corrected C, D, E, F) are needed, exceeding the ten-job ceiling. Keep Iter006
  open, preserve C attempt 001, and seek a specific ceiling/correction approval
  before any further submission. Stage F source remains under static review.
- C attempt 002 is frozen at `submitted/c/attempt_002`, driver SHA-256
  `3f15beed3e900d6bd698146d0cddb9481d82f4ed103cb13fdc5c260d28770450`,
  script `245a6a53f11d815802d3d87a4fc4d307e62cf4c1c3a3661f006e760fb124f7a2`,
  source manifest `d51b92162a58eb568938b3fb7f2eb7849fb847337c94793901d1454c3dadefd4`,
  package manifest `d736b22b1cd610072095027de1ef22123fd3287518c59bdfecfa8c32a867b606`.
  It preserves C1 and writes separate same-vector/cross-vector JERC parity evidence
  before assertion. Both independent frozen-package reviews pass; the requested
  ceiling extension was subsequently approved as ten additional correction
  retry budgets; stop and ask again if all ten are consumed. C2 is the first
  correction retry. Original D/E/F gates, science, resources, review and
  accounting obligations remain. Live `standard` partition and
  `chopinsong/standard` association were reconfirmed; no duplicate queued job.
- C2 job `24847546` is terminal `FAILED 1:0` after 12m51s (batch failed,
  extern completed). Accounting `accounting/c_attempt_002_24847546.psv`
  SHA-256 `01ab4e7304179e27f3db35069ce788312369040bd013796bfd945d8d00a4be30`.
  JERC walker 30's archived and current SR log likelihood agree exactly at
  the archived physical vector (`-3157.038457662321`), but the z-reconstructed
  vector gives `-3157.039540711637`, a `0.001083049316` cross-vector difference
  above the locked tolerance. C2's separate diagnostics are preserved; no
  tolerance or science setting changed. Correction retry 1/10 is consumed;
  nine remain. Independently review the result and prepare a deterministic,
  physical-only initial-z refinement with fresh identities before any C3 job.
  D/E/F remain gated; do not create an approved C pointer yet.
- C3 canonical source is in static review. It uses a uniform physical-only
  bounded search for initial z from archived theta, records each refinement,
  then reruns unchanged support, scientific parity, endpoint and restart gates
  in fresh attempt-003 outputs. The locked map, K, tolerances, science and
  seeds remain fixed. Both independent C3 frozen-package reviews passed.
  Job `24847731` was submitted as ninth total job and correction retry 2/10;
  eight correction budgets remain. It is terminal `COMPLETED 0:0` for job/batch/
  extern after 23m10s; accounting SHA-256
  `ce049f1d76a45fab88a7da73ba39b3bfd7d1c04d0a9e47dcbc632845aa10203c`.
  C3 report SHA-256 `8eb51642d0c94bc9baff11a416be3980205e5998b35b1625eb491e2c9127b044`
  reports both-site strict scientific parity, exact 16-vs-8+8 backend/logical
  restart, zero failed/unexamined proposals, and synthetic accepted endpoint.
  Both independent C3 result reviews pass, including all 320/site component
  rows, effective-map bit equality, exact backend/logical restart and full
  generated proposal accounting. One JERC unit saturation in the restart
  fixture was explicitly recorded and rejected. The C scientific gate is open;
  create and independently review the immutable approved-C pointer, then
  freeze/review D/E packages before pilot submission.
- The exclusive approved-C pointer `validation/approved_c_gate.json` now exists,
  SHA-256 `b991f8ce81903270a5dadf7b987e982e3886f316facd8eadecbf8d776514f7ee`.
  It selects C3 and preserves C1/C2 failed provenance. Both independent
  pointer reviews pass against live bytes and terminal Slurm steps. D/E remain
  unsubmitted. Separate D/E attempt-001 packages are now frozen, shared driver
  SHA-256 `72a4568a76b6855c530bc4388d34a33689abd8694befe81cb98b42e2a297fa4d`,
  package manifests D `84cee2e6b3f9b59c80beba46efc6efaa4751169686e81f776401b1d5116c2b27`
  and E `c14f065097c5020751eb93b9f2002b87d2116a7f6e901c5965d5e8d5226e7cb1`.
  Both independent frozen-package reviews passed. ABBY D job `24847977` is
  submitted as the tenth total job (planned pilot, no correction retry). JERC
  E remains to be submitted from its separate reviewed package; at most two
  site pilots may run concurrently. Monitor both exact jobs to terminal.
- JERC E job `24847981` is also submitted, eleventh total submission and the
  second planned pilot. D `24847977` and E `24847981` have separate output
  roots; neither uses a correction retry. Monitor both through job/batch/extern
  terminal `sacct` and preserve complete pilot reports before F preparation.
  Correction retries used remain 2/10.
- Both D `24847977` and E `24847981` transitioned from scheduler priority
  queue to `RUNNING` with separate 4-CPU/20G allocations. Monitor to terminal
  job/batch/extern accounting; queue departure alone is not completion. Keep
  F and closeout gated on both complete 128-step results.

## Iter006 Reopened Final Closeout

- The user's reopening direction superseded the premature failed closeout in
  parent commit `9f81aa9d2065339c59d86f5933231b89b7b9df2a` and authorized
  ten additional focused correction retries; 2/10 were used. Historical
  failures and packages remain preserved. The current report, registry,
  cumulative summary and compact summary record the corrected final decision.
- Exact old-source replay identified the Iter005 ABBY snooker step-3/split-0/
  walker-40 `k_s2` escape by two directional ULPs below `0.003`. Corrected
  snooker and physical mapping policy SHA-256
  `931a323a0a98641e539945e5060b3b54284569a8bbd5fc7c6e5e44eba491191e`
  passed bounded numerical references. B2 52 tests and C3 both-site strict
  target, exact restart and synthetic accepted-endpoint/original-z tests passed.
- Fresh ABBY/JERC 64-walker, 128-step pilots both passed with checkpoints at
  64/128 and 8192 generated/examined/completed proposals each. Acceptance was
  `0.10888671875`/`0.083251953125`; no declared movement check failed.
  Pilot physical repairs, accepted physical endpoints, retained exact
  endpoints and corrected-run material mapping failures were zero. Natural
  endpoint/unit saturation proposal vectors were ABBY 22/48 and JERC 26/125.
  Descriptive original-z near-boundary occupancy rose 34/64 to 64/64 ABBY
  and 31/64 to 62/64 JERC. Late-block acceptance declined to 50/1024 and
  18/1024. These short-run findings warrant later sensitivity review;
  convergence and calibrated posterior intervals remain unassessed.
- F `24848482` completed evidence-only aggregation; both independent result
  reviews passed all separate legacy, restart and pilot histories, figures,
  frozen identities and counts. Final F report SHA-256
  `143f4b1ab4e063a76d3aab5ecb8b2b7ea99ff8f4ca534ccde2fcacd13d5d034e`.
  All 12 jobs/36 Slurm rows are terminal, including seven preserved failed
  attempts and five completions. Combined accounting SHA-256
  `9aaa24d1988c3b645360e064a87395ec99e7a09c98d0b9b9423e9f28b27d1509`;
  post-validation root size `179569612` bytes <2 GiB. No active or unaccounted job remains.
- Static continuation validator source SHA-256
  `5699f004fc2f35f3f63af7829c4aadd4ec60005ba5d6237d9a15c02812250714`
  passed two independent read-only source reviews. Its first static run
  caught a compact-summary punctuation marker mismatch; the trace is
  preserved externally. After the text correction it produced
  `ITER006_CONTINUATION_FOUR_RECORD_VALIDATE_PASS`, output SHA-256
  `e696e6a7e0d8878b9b0b1d4266b0f5e3c2d9e2d823e4ae742ec3ed4ac0a22137`.
  The static check also passed against final record text; the one authorized
  scoped local append commit records this closeout. Do not push, merge, edit the
  campaign plan or initialize Iter007.
- One planning-only next proposal: seek a separately approved ABBY/JERC
  independent-initialization convergence and boundary-sensitivity iteration
  under the same frozen science, corrected move and numerical policy. Derive
  finite chain/resource budgets from measured pilot throughput, and predeclare
  independent seeds, prior-unit occupancy, late-block movement,
  autocorrelation/ESS where estimable and component/posterior-predictive
  diagnostics. Assess whether early near-boundary occupancy and declining
  late-block acceptance persist. This proposal grants no runtime authority.
