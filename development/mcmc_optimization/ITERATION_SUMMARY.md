# MCMC Optimization Iteration Summary

## iter001 - Dual-Prior Contract and Coupled Inference Preflight

- Closed `2026-11-23T00:56:47-07:00`; `completed`; implementation, validation, and benchmark.
- Implemented an exact 18-parameter PPE1/PPE2 prior interface and validated support, physical
  density, conditional normalization, inverse maps, sampling coordinates, and Jacobians. PPE2
  remains incompatible with PPE1 surrogate science.
- Validated target-free ABBY/JERC sequential inference against published PPE1 coupled
  `release_0001` manifest `4bdc91e2...543a`, including exact hard-zero GPP, unclipped SR,
  deterministic replay, schema/units, and fail-closed incompatibility handling.
- Completed all 18 bounded throughput cells and repeats. Process peak was 329336 KiB; linear
  surrogate-only projections were 232.509 s for 1,024 and 22,705.939 s for 100,000 two-site full
  evaluations. These are not approved production budgets.
- Acceptance: all seven gates `pass`; independent review `pass`; recommendation `A`; decision
  `continue_existing_inference_path`.
- Jobs: `24759169` failed harness, `24759238` completed recovery, `24773888` failed strict
  serialized comparison, `24773997` completed approved tolerance recovery, and `24773889`,
  `24774027`, `24774088` completed. No job remains active or unaccounted.
- Plan SHA-256 `46775c71...afc6`; aligned; no amendment. No protected fixed-test use and no change
  to published artifacts, history, or plan.
- Evidence: `development/mcmc_optimization/summaries/iter001/`; output root
  `/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter001_dual_prior_coupled_preflight`.
- Limitation and terminal direction: no likelihood/posterior was evaluated; rebenchmark complete
  posterior-call throughput after a likelihood adapter exists. No next iteration is proposed or
  authorized.

## iter002 - NEON Observation Preparation and Fixed-Uncertainty Release

- Closed `2026-11-24T04:26:44-07:00`; `completed`; audit, implementation, integration, validation,
  and release.
- Published immutable ABBY/JERC GPP, SR, TOTSOMC, and TOTSOMN observation `release_0001` with
  catalog `cefc9666...6bd8`, manifest `460c01d9...0fe2`, and validation report
  `19effdb0...8fef`; decision `observation_release_0001_published`.
- After the 720-hour history gate, daily coverage is ABBY/JERC GPP 514/699 days at at least 18
  paired hours and SR 1,095/2,114 days at at least 22 valid hours. Exact masks, timestamps, and
  source-hour indices are published independently for GPP and SR.
- The hourly post-average GPP zero gate changed 4,043 ABBY and 5,223 JERC hours while retaining raw
  negatives and signed DT/NT half-differences. Daily gating comparisons and coverage sensitivities
  are preserved in tables and figures.
- Integrated established 2.0-m soil C/N stocks, complete 1,024-member PPE1 depth fractions and
  covariance, unchanged Iter015 development-only flux/CN surrogate uncertainty, fixed bias
  correction, and positive-definite total C/N covariance for CV 0.20, 0.30, and 0.50. Protected
  fixed-test members were not used to estimate surrogate uncertainty.
- All nine gates pass; independent pre-publication and post-publication reviews pass; final reload
  validated 18 products and 12,243,802 combined bytes. Three diagnostic figures and their source
  tables are published.
- Jobs: preflight `24794462`/`24794655` failed and `24794902` passed; source audit
  `24794997`/`24795247` failed and `24795589` passed; `24795706` flux and `24795812` uncertainty
  passed; publication `24795941`/`24796001` failed pre-write and `24797797` passed after explicit
  correction authority; final validation `24797845` passed. No job remains active or unaccounted.
- Plan SHA-256 `b302ee65...75ab`; aligned. Iter001 retains its historical plan identity. Existing
  upstream releases and historical records were not rewritten.
- Evidence: `development/mcmc_optimization/summaries/iter002/`; release root
  `/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/observation_products/release_0001`.
- Limitations: original Perlmutter processing logs are unavailable on Puma; Iter015 daily flux
  surrogate errors use full 24-hour model days while observations may use 18--23 hours; fixed-test
  members are not independent evaluation data for the combined surrogate-plus-depth operator.
- Next direction is planning-only Iter003, **Complete Four-Observable Posterior Adapter and
  Validation**. No Iter003 initialization, execution, optimization, or MCMC chain is authorized.

## iter003 - Complete Four-Observable Posterior Adapter and Validation

- Closed `2026-11-25T03:24:53-07:00`; `completed`; implementation, integration, numerical
  validation, and bounded benchmark.
- Implemented a strict general three-stage release interface, immutable observation contexts, pure
  Gaussian/joint-CN kernels, and reusable physical/sampling-coordinate scalar/batch posterior APIs.
  The validated PPE1 loader remains as a temporary compatibility layer; PPE2 science fails closed.
- Both ABBY and JERC pass daily/daily, hourly/hourly, daily/hourly, and hourly/daily evaluation
  with exact variable-specific alignment, component isolation, target-free replay, and complete
  provenance. Full counts are ABBY GPP 15,437/514 and SR 26,264/1,095 hourly/daily; JERC GPP
  19,844/699 and SR 51,162/2,114.
- Eight independent flux references and six joint-C/N references across CV 0.20/0.30/0.50 pass;
  posterior component-sum error is zero. Prior/support/Jacobian, scalar/batch ordering,
  determinism, failure handling, PPE2 rejection, and legacy compatibility pass.
- The benchmark completed 72 warm cells, 24 cold measurements, and five repeats/cell. Annual
  scalar medians span 0.0711--0.2950 s; batch-16 improves all annual configurations; peak is
  504888 KiB. No material performance blocker applies and projections are not execution budgets.
- All ten gates pass; independent package and result reviews pass after preserved corrections;
  decision `four_observable_posterior_validated`.
- Jobs: preflight `24811598` failed identity transcription and `24811617` passed; component
  `24811658` failed missing pytest and authorized `24811705` passed; integrated `24811719` exposed
  incomplete Gate 5 reference evidence and authorized `24812674` passed; benchmark `24811738` and
  final `24812698` passed. All attempts are terminal; no shared scheduler retry was consumed.
- Plan SHA-256 `b302ee65...75ab`; aligned; no amendment. Evidence is under
  `development/mcmc_optimization/summaries/iter003/` and runtime root
  `/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter003_four_observable_posterior`.
- Unresolved: `pytest` is absent from locked `OLMT_puma`; later work must install/lock it or use a
  supported alternative. Deferred: retain the PPE1-specific loader until full-pipeline cleanup is
  separately authorized.
- Next direction is planning-only **Initial Candidate Search and MCMC Pilot Planning**, using the
  validated daily/daily, include-C/N, CV 0.30 baseline. No Iter004 work is authorized.

## iter004 - Initial Candidate Search and Four-Observable MCMC Pilot

- Closed `2026-11-26T01:18:00-07:00`; `completed`; implementation, integration, candidate search,
  sampling pilot, and numerical validation. Amended plan SHA-256 `5ee74c52...60c0`.
- WU1 passed full-window four-observable references and resources. Both scrambled-Sobol searches
  retained 1,024/1,024 unique finite candidates without Stage 2. Deterministic 256-member pools and
  64-walker sets pass support, diversity, rank 18, replay, and exact split/restart continuation.
- Corrected pilots ran exactly 128 steps. ABBY numerical rejection was 7,079/8,192
  (`0.8641357421875`); JERC was 7,350/8,192 (`0.897216796875`); both had a worst-walker rate of
  1.0. All were classified `outside_prior_support`. The locked fatal limits were 0.50 overall and
  0.90 per walker, so neither site continued to 256.
- State geometry, identity, checkpoints, memory, runtime, and storage remained valid: 64 unique
  states, rank 18, condition 4.599/3.498, peak RSS about 1.55/1.56 GiB, and exact step-64/128
  snapshots. The result is not a convergence claim.
- Failure-compatible diagnostics and independent result review pass. Final verification evidence
  SHA-256 is `c344218b...6763`; runtime evidence is about 55.7 MB against 10 GiB.
- All 16 submissions are terminal and reconciled; no job is active or unaccounted. Decision:
  `iter004_validation_failed`. This fatal numerical gate is not a nonfatal mixing limitation.
- Missing `pytest` and PPE1-specific-loader cleanup remain deferred. Iter005 is planning-only:
  audit proposal geometry and transformed-to-physical support before any corrected pilot or longer
  chain. No Iter005 initialization, execution, push, or merge is authorized.

## iter005 - Prior-Aware Bounded Sampler Reconstruction and Corrected Four-Observable Pilot

- Closed `2026-11-27T01:41:00-07:00`; `completed`; implementation, integration, numerical
  validation, and planned bounded sampling pilot. Plan SHA-256
  `5ee74c5208f489c540f21a8c13ce0fbe0ed84ea1d6c9043d6eece2293a0860c0`; aligned.
- Added focused PPE1 prior-unit/logit coordinates and full Jacobian to the existing three-stage
  posterior and `emcee` sampler. Elementwise prior/surrogate bounds and conditional C:N metadata
  were compared only in development preflight; ordinary prior, release, schema, support and
  provenance checks remain. The frozen four-observable scientific target and older closed
  iterations were not changed.
- The corrected compute-node preflight passed 41/41 explicit tests with zero skips. The first
  preflight's two new test-fixture errors were preserved and fixed under the one approved narrow
  correction opportunity. The first density job exposed an overly strict cross-vector absolute
  comparison; the user's conditional authorization was used once to apply the already locked
  scalar/batch tolerance while retaining strict same-vector density and Jacobian checks.
- ABBY's 64 reused physical walkers passed identity, support, physical target and corrected
  density checks: maximum prior/Jacobian cancellation `5.68e-14`, normalized same-vector residual
  `1.82e-12`, and archived/reconstructed difference `1.20e-5` within its separate tolerance.
  The subsequent 16-step restart failed at step 2 when a proposal's prior inverse produced a
  physical value outside a marginal bound and raised an uncaught mapping error. The partial
  128-row ledger has 28 saturation rejections and 41 accepted moves; it is not a validated chain.
- This fatal mapping/restart gate blocked JERC validation and both 128-step pilots. The planned
  diagnostics job recorded `iter005_validation_failed`, missing pilot reports, and no convergence
  claim. Decision: `iter005_validation_failed`, not a mixing limitation. Movement and calibrated
  parameter estimates were not assessed.
- Five actual Slurm submissions are terminal and accounted; active/unaccounted jobs zero.
  Diagnostics SHA-256 `d1d1ec631f4d4620f4345e30ac0515010c5f2f7e40f71541211f4cec68e0479e`,
  final accounting `80cb77f33c54106521278b851c620ea34c8ab837763fd403fb3da1062762b891`,
  independent result review `06009889d7667c19f606bb34eb7877df86ed6fcf4275f1a1953c5a4f1fe0fcd6`.
  Four-record validation `ITER005_FOUR_RECORD_VALIDATE_PASS` artifact SHA-256
  `8412993640011ecbab5f0990a271eddc56856c44bd0e09606c08b21b5666f9c6`.
  Final config/checksum/execution manifest hashes are
  `4cefd55f3aa8f6f348d22463740b00a882c9ca470f0d235b797932848d7c9021` /
  `2b414218813fbdbc93957f321222e3b144058595ca226a61dc40f5dd386abddc` /
  `7507fa14751efac64389655be9aea14c1cc8b4f218fea5ce2d8cfa0b2d5ea0e9`.
  Evidence root: `/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter005_prior_unit_sampler_pilot`.
  Diagnostics measured 1,857,767 file bytes and final accounting measured 1,908,394 bytes
  including directory metadata, both below 2 GiB.
- Missing `pytest` and PPE1-specific-loader cleanup remain deferred. Planning-only Iter006
  proposal: **Boundary-Safe Prior-Unit Mapping and Restart Feasibility**. Diagnose the
  extreme-coordinate marginal escape and move-specific saturation, make only an evidence-backed
  boundary classification correction, and revalidate ABBY/JERC exact restart with fresh backends
  before seeking a separately approved pilot. No Iter006 initialization, execution, push or merge.

## iter006 - Sampler Correction and Boundary-Event Diagnostics

- Closed `2026-11-27T05:17:54-07:00`; status `completed`; acceptance `fail`;
  decision `iter006_validation_failed`. User kickoff revised the historical Iter005
  planning-only proposal. Plan SHA-256
  `5ee74c5208f489c540f21a8c13ce0fbe0ed84ea1d6c9043d6eece2293a0860c0`;
  frozen PPE1 four-observable science and release identities were preserved.
- Exact old-source/state replay recovered the Iter005 ABBY fatal event at step 3,
  uncorrected snooker split 0, walker 40: `k_s2` was two directional ULPs below
  its `0.003` lower bound, while independent higher precision is inside support.
  Bounded corrected move/map numerical fixtures passed with frozen policy SHA-256
  `931a323a0a98641e539945e5060b3b54284569a8bbd5fc7c6e5e44eba491191e`.
- Stage B's mandatory test gate failed with two errors among 50 tests: an existing
  fixture compatibility regression and a wrong test working directory. Exhausted
  correction authority barred Stage C and both pilots. Stage F's own evidence
  driver failed on truthiness of empty glob iterators; no F result JSON was produced.
  Both are explicit hard-gate failures, not infrastructure retries. Five Slurm
  jobs `24840516`, `24840555`, `24840587`, `24840823`, `24840903` are terminal
  and accounted; no active job. C/D/E unsubmitted. Final accounting SHA-256
  `1863332a2246a9d7db29ad032d2966310804ee70c38e6d285b9bd5d88445c7b9`.
  Static four-record reconciliation passed for the failed closeout, SHA-256
  `c53d74570bce3d588e4939941d7aa44c95d23917ce1872736dad94643427321f`;
  Stage F in-job validation itself did not pass.
- No corrected chain, step-zero/per-step/block/cumulative boundary time history,
  retained endpoint occupancy, movement result, or convergence assessment exists;
  convergence is unassessed. Runtime evidence root:
  `/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter006_sampler_boundary_diagnostics`;
  compact summary `development/mcmc_optimization/summaries/iter006/summary.md`.
  Planning-only next proposal: fix legacy test dispatch, test cwd and F empty-glob
  check; seek a fresh bounded kickoff for B/C before any pilot.

## iter006 reopened continuation - sampler boundary validation completed

- The user reopened the premature failed closeout preserved above and in commit
  `9f81aa9d2065339c59d86f5933231b89b7b9df2a`, authorized completion of
  the planned work units, and granted ten additional focused correction retries.
  Reopened Iter006 final decision: `bounded_sampler_pilot_validated`; acceptance `pass`.
  Plan SHA-256 `5ee74c5208f489c540f21a8c13ce0fbe0ed84ea1d6c9043d6eece2293a0860c0`;
  frozen PPE1 18-parameter ABBY/JERC daily-GPP/daily-SR/joint-C/N science unchanged.
- Exact old-source/state replay identified the Iter005 ABBY step-3 uncorrected
  snooker `k_s2` lower-bound escape of two directional ULPs. The corrected
  snooker, locked physical policy `931a323a0a98641e539945e5060b3b54284569a8bbd5fc7c6e5e44eba491191e`,
  B2 52-test numerical gate, C3 both-site strict target and exact restart gates,
  and synthetic accepted endpoint/original-z restart passed independent reviews.
  C1/C2 application failures remain preserved; only 2/10 new correction retries
  were consumed.
- ABBY D `24847977` and JERC E `24847981` each completed exactly 64 walkers x
  128 steps with checkpoints 64/128, 8192 fully accountable proposals/site and
  zero corrected-run mapping failures. Acceptance was `0.10888671875` ABBY and
  `0.083251953125` JERC; all declared descriptive movement checks passed.
  Stage F `24848482` produced separate legacy/restart/pilot step-zero,
  per-step, 16-step-block, cumulative and grouped histories and site figures.
  F report SHA-256 `143f4b1ab4e063a76d3aab5ecb8b2b7ea99ff8f4ca534ccde2fcacd13d5d034e`;
  independent F result reviews passed.
- Pilot physical repairs were zero. Natural physical endpoints/unit saturations
  occurred only in rejected proposals: ABBY 22/48 vectors, JERC 26/125.
  No exact physical endpoint was accepted or retained. Descriptive original-z
  near-boundary retained occupancy rose from 34/64 to 64/64 ABBY and 31/64 to
  62/64 JERC. Final 16-step acceptance fell to 50/1024 and 18/1024.
  These short-run patterns motivate a later independent-initialization
  boundary/mixing sensitivity assessment; convergence and calibrated posterior
  intervals remain unassessed.
- All 12 jobs and 36 Slurm job/batch/extern rows are terminal/accounted, with
  seven preserved failed attempts and five completions. Combined accounting
  SHA-256 `9aaa24d1988c3b645360e064a87395ec99e7a09c98d0b9b9423e9f28b27d1509`;
  output root `/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter006_sampler_boundary_diagnostics`
  used `179569612` bytes after static validation, below 2 GiB. The reviewed
  shell/text four-record validator passed after one compact-text marker fix;
  output SHA-256 `e696e6a7e0d8878b9b0b1d4266b0f5e3c2d9e2d823e4ae742ec3ed4ac0a22137`.
  One scoped local append commit completes this continuation.
- Planning-only next proposal: design a separately approved ABBY/JERC
  independent-initialization convergence and boundary-sensitivity iteration
  under the same frozen science/move/policy, with finite resources derived from
  pilot throughput and predeclared prior-unit occupancy, late-block movement,
  autocorrelation/ESS and component/posterior-predictive diagnostics. No next
  iteration is initialized or authorized here.

## iter007 - observation release_0002 and configurable loading completed

- Status `completed`; work type `release | integration`; acceptance `pass`;
  decision `observation_release_0002_published_and_dual_loader_validated`.
  The user-directed observation package superseded Iter006's planning-only next
  proposal. Campaign plan SHA-256
  `5ee74c5208f489c540f21a8c13ce0fbe0ed84ea1d6c9043d6eece2293a0860c0`
  remained aligned and unchanged. No MCMC chain, surrogate/prior change or
  historical checkpoint retargeting occurred.
- Catalog-last immutable release_0002 contains rebuilt Task A `q0_n02_g02`
  GPP, Iter002-rule full-day SR, inherited C/N and fixed uncertainty arrays,
  established diagnostics and three release-comparison assessments. ABBY/JERC
  GPP pre-fill counts 335/471 and released counts 333/463; released SR counts
  1083/2046. Every eligible daily group has exactly 24 unique canonical hours.
  Catalog/manifest/validation SHA-256s are
  `19bdc16534942d74595dfd1545fb20deff135005abc1a5287ab9e64bc1349027`,
  `46db205dffea320333666e9e5b237ae4ec8ed948077f55284f6931335191796e`,
  and `d07c1fafaa366710940d4caf851f1ff07ca93f34ede06fad4d6010432ea69004`.
  Published final reload passed.
- One public inference-facing loader read ABBY/JERC old → new → old releases
  in one process under separate explicit fingerprinted configurations. Frozen
  release_0001 masks, values, groups, daily means/RMS sigmas and C/N passed;
  release_0002 exact-24 groups, values/sigmas and inherited C/N passed. Eight
  identity/hash, schema, compatibility and coverage/index rejection fixtures
  passed. Integration result SHA-256
  `193b469c1406777662f084d1163453f17a36f0ecdd77bbdffddf921515e1fde5`;
  independent result review SHA-256
  `452c3fc9c203548ee6646537fe5d73ac3e9b6f793f204c6fea9d3263a90bdb48`.
- All 11 jobs/33 Slurm rows are terminal and accounted, including two preserved
  application failures and nine completions. Combined accounting SHA-256
  `a3063e3b987cb4c5a565e981dfb57398f8910e7c8569084779db2114d8207e68`.
  The initial staged review blocked an incorrect QC pre-fill count; the
  separately approved correction and independent re-review passed before
  publication. Five infrastructure retries remain unused. Bulk evidence is in
  `/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter007_observation_release_0002`;
  the immutable publication is in
  `/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/observation_products/release_0002`.
  Independent full raw hourly recomputation was not performed; the audited
  source identities, Task A products, numeric validator and release manifests
  support this bounded decision. Static four-record validator source SHA-256
  `40842ca366799c38f7ac1e75096027245c6e261c79311a8aea42d398eac406eb`
  passed with output SHA-256
  `0b1bdfbb4f6629965e992b8c9982ca38f3750d5b28187c6e6fbbb602265b5abf`.
  Independent closeout review passed, record SHA-256
  `4bd170d4c8ad9e7a8267ae169d50659ad173aca9ff5ea32d6b0329257e6b75a5`.
  One scoped local no-push closeout commit.
- Planning-only next proposal: separately approve ABBY/JERC
  independent-initialization convergence and boundary sensitivity under frozen
  PPE1, coupled surrogate release_0001, corrected Iter006 sampler and explicit
  prospective release_0002 configuration. Before kickoff freeze seeds,
  independent starts, finite chain/resource budgets from Iter006 throughput,
  late-block movement, prior-unit occupancy, autocorrelation/ESS and
  component/posterior-predictive checks. Preserve historical release_0001
  runs/checkpoints; no next iteration is initialized or authorized here.

## iter008 - replicated initialization and move comparison completed

- Status `completed`; work type `implementation | validation | candidate search | sampling screen | diagnostics`; acceptance `pass`; decision `fixed_screen_complete_ranking_inconclusive`. The user-directed contract kept the campaign plan SHA-256 `5ee74c5208f489c540f21a8c13ce0fbe0ed84ea1d6c9043d6eece2293a0860c0` aligned and unchanged. Frozen PPE1 18-parameter ABBY/JERC daily GPP+SR+joint C/N, CV 0.30, full `[720,61320)`, coupled surrogate `release_0001`, fixed uncertainty/depth and explicit observation `release_0002` remained unchanged. I2's relative minimum-separation criterion was amended with user approval after two preserved preparation failures; all later I2 evidence is exploratory and does not establish superior overall coverage.
- Twenty independently reviewed, supported and finite current-target populations each paired M0/M1/M2 at exactly the same saved 64-walker coordinates. Both uncapped site arrays completed all sixty 512-step chains at 128/256/512 checkpoints; all 1,966,080 generated/examined/completed proposal transitions and 170,888 acceptances were accounted. The full comparison `diagnostics/comparison.json` SHA-256 `f239c543a6faf90208d8e207db795eba8fa12e7b2025534c9df74d46a99da280` retains predeclared blocks, paired contrasts, per-walker/parameter movement, dwell, boundary and numerical events, traces, component contributions and 240 bounded predictions. Runtime size about 10.05 GB, below 24 GiB.
- All three ABBY moves pass the four-of-five sustained-exploration count under both initializations. JERC M0 fails at I1 1/5 and I2 3/5; JERC M1 passes at 5/5 and 4/5, and M2 at 5/5 and 5/5. Late jump rates decline strongly from startup. All twelve policy-level ESS/MCSE/efficiency assessments are inadequate with zero qualifying parameters, and cross-run parameter medians differ materially; no R-hat or convergence claim is made. The primary therefore gives no credible efficiency or initialization ranking. A resource-prioritized longer confirmation may test ABBY M1 and JERC M1/M2 with both I1 and exploratory I2; ABBY M0/M2 are not scientifically excluded.
- Eight submissions and 207 job/leaf/batch/extern rows are terminal, including preserved failed preflight/preparation attempts and all 60 successful sampling leaves; combined accounting SHA-256 `4a129259fc9def5b1dcf5604f40c8c26c3c6b19be410ed9d3876be37b66a51ae`. No active or unaccounted job, no sampler repeat, no chain extension. Independent result review `pass_with_concerns`, SHA-256 `29b3b249a34f236642d0c30e7d9a50077862474e1d39f2075737764d8e667f22`, found no artifact defect and agreed that the ranking is inconclusive. Bulk evidence root `/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter008_initialization_move_matrix`.
- Static four-record validator source SHA-256 `8d1e328df49170fb438a451f6e8500bdc30674e9a6071da1ec6c1c2ac7dc6447` passed with marker `ITER008_FOUR_RECORD_VALIDATE_PASS`; preserved output SHA-256 `29cc785cd1ac8dbbc148edde1e3d0cdbc3dd4dd0ab8f91da4993958f34ba322f`. Independent read-only closeout review `pass`, record SHA-256 `f4a54031d55a4b95d4fa60239b15bb51e315b663787b2d816dcb14b4cf3cc622`.
- Planning-only next proposal: separately review and approve a bounded Iter009 longer independent-ensemble confirmation of ABBY M1 and JERC M1/M2, retaining both initialization policies, five starts each, fixed release_0002 target and a prospective 4096-step/30-chain/7,864,320-proposal design. Recheck measured walltime, storage and convergence gates before kickoff. No Iter009 work is initialized or authorized here.

## iter009 - extended MCMC comparison completed

- Status `completed`; work type `implementation | validation | sampling experiment | diagnostics`; acceptance `pass`; decision `extended_sampling_complete_ranking_inconclusive`. The user-directed contract superseded only Iter008's planning-only proposal. Campaign plan SHA-256 `5ee74c5208f489c540f21a8c13ce0fbe0ed84ea1d6c9043d6eece2293a0860c0` remains aligned and unchanged. Frozen PPE1 18-parameter ABBY/JERC daily GPP+SR+joint C/N CV 0.30, coupled surrogate `release_0001`, observation `release_0002`, and boundary-v2 mapping were preserved.
- Twenty approved Iter008 populations were reused exactly; ABBY M0/M1/M3 and JERC M1/M2/M3 each used I1 and exploratory I2 with five realizations, 64 walkers and 4,096 fresh steps. Both 30-task arrays completed all sixty chains and 15,728,640 generated/examined/completed proposals. Forty repeated configurations passed exact first-512 parity. Frozen comparison `diagnostics/attempt_001/comparison.json` SHA-256 `336fb53855691f81a0b8a9e95cb49bad9543e46afc8ab5214d599a3b3c2bb05a` retains the original diagnostics and 60 unfavorable as well as favorable run histories.
- Initial independent result review blocked closeout because the frozen comparison normalized cross-run differences by the median of ten within-run IQRs rather than the approved pooled-sample IQR. A separately reviewed, bounded compute-node validation of all 7,864,320 primary physical walker-step samples passed, SHA-256 `2695b394f2ab09dfe642bdf2036ce885f3d8de73c82abca2f3c3b631d68aeeae`, leaving original artifacts intact. Approved maximum cross-run median-range/pooled-IQR ratios were ABBY M0/M1/M3 `3.912/3.352/3.322` and JERC M1/M2/M3 `1.446/1.153/1.369`, all above `0.25`. All six settings passed late movement 5/5 in both policies, but failed cross-run agreement, independent-ensemble R-hat, tau adequacy and pooled-scale final-window stationarity. ESS, MCSE and cost metrics remain descriptive. Neither site has a converged or defensibly more efficient move.
- Independent final result re-review `pass`, SHA-256 `51ba1415fcfc55d2bc63fd8bb49d6cd26a852ad9e82fb915ebd41b81e510916a`. The approved cleanup archived then removed exactly sixty original Iter008 proposal ledgers after independent verification, reclaiming 8,306,370,712 bytes; originals must be restored from temporary `/xdisk` archives to rerun historical validators unchanged. All final backends, checkpoints, population provenance and failures remain. Published human summary `diagnostics/summary.md` SHA-256 `e6ee00ea241e003be9c6e7f48060c098c52e130919c9eee87a8fbe2b57f1fc42` gives exact definitions, site-level evidence, figure and table paths.
- Seven submissions, including the contract-preserving validation job `24915285`, have 195 terminal `COMPLETED 0:0` job/leaf/batch/extern rows, SHA-256 `1b9a750fabfba95e965079edbce24ef67e13a00ecd4ef3614a409e76b20023ac`. No active or unaccounted job, sampler retry, chain extension, tuning or production calibration. Runtime root is about 93.64 GB, under 160 GiB. The diagnostics batch approached its derived 20G allocation; future work must budget independently. Static four-record validation passed `ITER009_FOUR_RECORD_VALIDATE_PASS`, output SHA-256 `5534a03654c465124a6cad5b300d3c3eded4209fd395955b2c47a9efb08f7e07`; independent closeout review `pass`, SHA-256 `bd0a7c6f4e764399dfe6ce98d932ec7aa4e73e74528933eb96c3717c6eae5cac`. Terminal declaration: no next iteration is proposed or authorized by this closeout, and no push or merge is authorized.

## iter010 - posterior topology, equifinality and likelihood assessment completed

- Closed `2026-12-03T02:22:41-07:00`; `completed`; diagnostics, validation and scientific assessment; acceptance `pass`; decision `posterior_topology_equifinality_characterized`.
- Reused all 60 completed Iter009 walker-level backends under the frozen PPE1 18-parameter four-observable target, release_0001 coupled surrogate, release_0002 observations, daily GPP/SR and joint C/N CV 0.30. Eighteen of 24 allowed full-chain evaluations were used; no new chains, ELM runs, protected fixed-test use, target change or posterior promotion.
- ABBY has three descriptive candidate regions with run counts 9/4/17, between/within 4.004 and 98 walker transitions; separated candidate families are supported, but disconnected modes and global convergence are not. JERC's 2/28 split has between/within 1.011 and 758 transitions, leaving separate regions versus a correlated ridge unresolved. Local late-window stability is descriptive in only ABBY 11/30 and JERC 14/30 runs.
- ABBY selected maximum-score region pairs are partial/partial/full, with high-C versus lower-C C/N predictive Mahalanobis 4.188/4.591. JERC's one selected maximum-score cross-region pair is fully equivalent, while family-wide equivalence remains unresolved. Actual C/N Q is driven mainly by common stock-magnitude errors in the representative high-C states. Strong lag-1 daily residual dependence limits independent-flux likelihood interpretation.
- Offline C/N weights 1/2/4/8 shift the best explored ABBY region from 0 to 2 only at 8; JERC remains region 1. Descriptive flux-per-observation normalization switches JERC to region 0. Named balance states improve GPP/joint C/N but worsen SR versus named high-score states. These finite-state comparisons do not define an alternative posterior or likelihood change.
- A compatible archived default ELM four-observable simulation was unavailable; the 819-member development-only PPE1 envelope was compared on matched support, and incompatible historical archives were not substituted. Earlier spinup-forcing coupling findings are contextual because their target differs.
- Eight Slurm submissions, including two independently reviewed text-only synthesis corrections, have 24 terminal `COMPLETED 0:0` accounting rows, combined SHA-256 `aee22413ddb0ecd4f908ded6f9b89fa18c81a00cdec93b65e8827c3d1cb752a7`; root size 3,563,521 bytes under 8 GiB. Final external human summary SHA-256 `a6a1e3b72cd9274ef9b2867867f3cce0d8b749a7f387cf1970b14fe747445062`; independent final result review `pass` SHA-256 `dcb5d80de7db8498520c6ed9af6b0951976a4eb0de7b54086fd007aee0121abe`. Preserved originals and review blocks show the correction history.
- Static four-record validator passed `ITER010_FOUR_RECORD_VALIDATE_PASS evaluations=18 jobs=8` after a validator-only relative-path repair; source SHA-256 `c3a87cda3175c99ede8c5f0e82785a8f3527e48f5db08f681bd73de89cc1b9b8`, output SHA-256 `aecff95a086ddf66ed81dfc4d46c1bbab52474e86d7c0643f35d84c2ad92a5ec`. Independent read-only closeout review passed, record SHA-256 `6e382db358f7a6f36c6ab85d3894c228249924c985199035aadfa94fc25ca760`.
- Plan SHA-256 `5ee74c52...60c0`; alignment `aligned`, deviation `none`. Evidence: `development/mcmc_optimization/summaries/iter010/summary.md` and `/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter010_topology_equifinality`.
- Advisory recommendation: region-informed initialization and stronger global exploration for ABBY, JERC ridge/local-mixing characterization, and prospective review of daily dependence and C/N weighting. Terminal declaration: no next iteration or automatic runtime, posterior promotion, plan amendment, push or merge is authorized.

## iter011 - likelihood assessment and calibration production preparation completed

- Status `completed`; work type `diagnostics | likelihood implementation | short sampling validation | scientific assessment`; acceptance `pass`; decision `scientific_calibration_production_prepared_with_jerc_walltime_caveat`. The prospective fixed-likelihood and calibration-candidate plan amendment was committed separately as `1e36e03`; plan SHA-256 `fbdf858b7254ac81962ddd81942e8f74ce8eb81f52cedad6d51838a34a8872f2`, aligned, no deviation.
- All fourteen Iter010 representative states supported 824 two-scale prior-unit perturbations and fourteen references. The fixed windows of twenty historical M3 runs contained 163,840 proposal rows, with raw ABBY GPP/SR and JERC SR proposal influence, while per-observation local parameter sensitivities often favored C/N. The calendar-gap fixed AR(1) screen qualified ABBY GPP and JERC GPP/SR; ABBY SR remained independent because the later eligible period had zero adjacent pairs. Both sites retained L0/L1/W8, with W4 assessed offline; W4/W8 remain generalized calibration objectives.
- The approved bounded `5e-5` source replay passed for all references and 489/485 inventory states, without baseline/weight-rescore rank changes. Six distinct-source valid populations/site, six exact same-target restart fixtures and twelve short M3 chains passed; 98,304 validation and 6,144 fixture proposals were accounted. Scientific family and four-error non-dominated candidate products retain the best explored physical-target state within each family and target. ABBY high-C versus lower-C families show partial equifinality; JERC's descriptive split remains compatible with a ridge. Neither selected candidates nor short chains establish convergence, global MAP or calibrated credible intervals.
- The [external hypothesis summary](/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter011_likelihood_production_preparation/summary.md) SHA-256 `61282e60a1a2591e4b88aeaffb27be1950537c6cbf4e21fdecc36a51ba834715` and [versioned numeric scientific summary](summaries/iter011/summary.md) jointly report target-specific actual GPP/SR predictions, individual C/N stock errors, Q, parameter-family contrasts, temporal bias/dependence, figures and seven-site readiness dependencies. No cross-target absolute posterior score comparison is made.
- Non-MCMC calls `1,935/2,500`; twelve of fourteen submission slots, four of six shared retries, zero sampler leaf repeats. All 66 job/leaf/batch/extern accounting rows are terminal: two preserved original site application failures and all subsequent work accounted; SHA-256 `519a58d017f5adcab58c71da03c47e8ad16890b8ff43953dc89266abfccc3e93`. Output is below 8 GiB. Independent read-only result review `pass`, SHA-256 `c3591b34502f8c3e13b066eb677758870838b167c8308137775a63d1c25ac10c`.
- Corrected static four-record validator source SHA-256 `7677d4d6d9ee7f5b1959ccf2bdf0074ff49bfde91f24731dc70224a9ed01a03c` passed `ITER011_FOUR_RECORD_VALIDATE_PASS`; validation record SHA-256 `73001e899f03b49879afa18407012de2c624ff44a63cfe9924338dc2187854ce`. Two validator-only field parsing attempts and the independently blocked first closeout record review (SHA-256 `28bd356cad1f2feee1d6f36312a91bf8e3539f6d5ff294756d2f8dcee9ee2a5b`) exposed a stale top-level status; it was corrected and the validator strengthened. Scientific/runtime artifacts remained frozen. Independent closeout-record re-review passed (review artifact SHA-256 `a64200d416fe5d52edc1f5cfdef4a9869485c830f1c5b092a9615529aef3d417`); the approved one scoped local no-push closeout commit remains.
- The only next direction is the **planning-only Iter012 proposal**: 36 fresh M3 chains, 64 walkers, 2,048 steps, six populations/site and three retained targets/site, with scientific family processing and explicit convergence limitations. Proposed 4-CPU/20-GB, 36-hour ABBY and 18-hour JERC tasks require a separate kickoff; the slowest JERC short chain gives a conservative 19.9-hour production projection under a 1.3× allowance, so reassess JERC walltime before approval. No Iter012 submission, ELM simulation, retraining, prior change, historical modification, push or merge occurred.

## iter012 - reusable calibration pipeline and ABBY/JERC production completed

- Status `completed`; work type `implementation | benchmark | initialization | sampling | scientific assessment`;
  acceptance `pass_with_scientific_limits`; decision
  `reusable_pipeline_and_two_site_calibration_candidates_released`. Phase 0 prospective plan
  correction was committed separately as `9f506e4`; plan SHA-256
  `73b4771779f0fc8e5c74123aa25c4ff061770b3825f40f9017633e9daeae59f8`, aligned,
  deviation none. Historical Iter011 records and plan identity remain unchanged.
- The reusable configuration-driven PPE1 pipeline freezes coupled surrogate `release_0001`,
  Iter007 observation `release_0002`, Iter015 uncertainty, 18-parameter prior, depth operator,
  C/N CV 0.30 and daily GPP/SR window. Both fluxes/site qualified for fixed AR(1). Two 2,048-state
  fresh Sobol inventories, 12 valid starting populations, four exact target/restart fixtures and
  24 complete four-thread M3 production chains yielded 3,145,728 proposals. All chains moved 64
  walkers; no production leaf was repeated.
- Deduplicated common scientific candidates numbered 6,304 ABBY and 6,120 JERC. Balanced
  winners `abby_c05703` and `jerc_c05803` have four-errors
  `[0.445,1.732,0.334,0.105]` and `[0.570,0.627,0.067,0.038]`; site Pareto sizes are 426/182.
  Fresh pre-calibration Sobol comparisons, descriptive K=2–6 outlier inventories, six cross-site
  transfers, full parameter/stoichiometric diagnostics and all eleven PNG/SVG figure groups are
  published. No discrete parameter-family partition passed the frozen criteria; singleton
  selected-IQR restriction is uninterpretable as identifiability. ABBY SR remains weak in absolute
  standardized terms. The corrected F11 centers scores within each target.
- Four threads were explicitly user approved after a documented flux-prediction tolerance
  revision; the paired eight-step M3 median gains over one thread were 13.6% ABBY and 22.8% JERC.
  Non-MCMC calls total 18,446/26,000, fixture proposals 16,384/20,480. Fifteen of 17 submission
  slots and four of six shared retries were used; all 111 accounting rows terminal, with three
  classified failed submissions and no active job. Combined accounting SHA-256
  `28938efcd8608108861aa3d068e77e64e86d77d92ff65cec905ad40d4c691b03`;
  new-root apparent size 17,574,776,869 bytes under 64 GiB.
- The first completed synthesis was scientifically blocked because F11 displayed absolute L1/W8
  target scores on one axis. Its 73-file output, gate and figure source were archived unchanged;
  one independently reviewed F11-only technical retry produced the corrected full-output gate
  SHA-256 `f588784207defaf7e8c207caef8b8015c89d22b16e1a8a5de0e0b60b787435b9`, with zero
  extra scientific evaluations/proposals. Independent final result review `pass_with_limits`,
  SHA-256 `deb99efc334223d48aa9690af017703a16e6140a5344307c04ee74c59afa2d23`.
- Evidence: [versioned summary](summaries/iter012/summary.md) and [external scientific summary](/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter012_reusable_pipeline_production/summary.md),
  SHA-256 `db99f07772facb1e42baf3be9d1190e4fdd98b69a27b613ef7d77515e5af1718`.
  The four-record validator passed `ITER012_FOUR_RECORD_VALIDATE_PASS`, source SHA-256
  `0db4854a7319c872a7c347e13b6f8c22ff1ab69a2d6fc6f50d8ec182645b8448`,
  validation record SHA-256 `b6aa711c5df974d2d395d9a2c794b5e44fd1dca0a2078cf01a6f3e9e4f03e292`.
  Independent closeout-record review passed after correcting stale live and ledger fields,
  record SHA-256 `d5518b81299eb00469431bda01ba1e386c324e69bd91f5889a9a791a70528a3f`.
  Results are explored calibration candidates only: no converged posterior, certified global
  MAP, posterior family probabilities or calibrated credible intervals. PPE2 requires its own
  validated site-specific scientific bindings. Terminal declaration: no automatic next
  iteration, production extension, PPE2 integration, ELM verification, merge or push.

## iter013 - PPE1 scientific-product finalization, parameter exports and PPE2 readiness

- Closed 2026-12-06; `completed`; acceptance `pass_with_scientific_limits`; decision `ppe1_products_finalized_parameter_exports_validated_and_ppe2_integration_plan_ready`. Plan SHA-256 `73b4771779f0fc8e5c74123aa25c4ff061770b3825f40f9017633e9daeae59f8`, aligned with no deviation.
- Corrected F02 calendar-gap/uncertainty and candidate-color presentation, made F10 estimation/assessment residual correlation processing consistent without changing frozen AR(1) likelihood coefficients, generalized outcome-dependent synthesis and reconciled candidate/selection/figure metadata. Published 30 F01–F11 figure pairs and 44 hashed plotting sources in `products/ppe1_derived/release_0001`. ABBY/JERC remain 6,304/6,120 explored candidates with balanced winners `abby_c05703`/`jerc_c05803`, actual L1/W8 routing and no qualified discrete families. The original F02 color-review block and independently approved correction are preserved.
- Exported exactly three selected physical OLMT vectors and one balanced-winner `clm_params_opt.nc` for each of ABBY/JERC. Independent validation confirmed all 18 values round-trip at target precision, unrelated NetCDF values and metadata remain unchanged, and site control templates retain SHA-256 `3876806bdaf2c432dde41db748b139b962068f6c1b0a1c86324c60eaf91042e9`.
- Primary [PPE2 integration-readiness report](summaries/iter013/PPE2_INTEGRATION_READINESS.md) locks selected surrogate commit `502c362de12b110fb51e297d208e5cea483d3437`, inventories integration work and places observation release_0003 before future posterior preflight. The read-only four-site source audit found zero finite SOAP nighttime GPP under established QC, a material release_0003 blocker. Final PPE2 depth covariance, release_0003 and PPE2 scientific activation remain future work requiring separate approval.
- Staged and final integrity reports passed 30 figure pairs, 44 source hashes, a deterministic gap/color fixture, exact candidate/text export identity and independent NetCDF readback, with zero new proposals or surrogate evaluations. Independent read-only product/export/report review passed. Nine Slurm submissions produced 33 terminal `COMPLETED 0:0` rows, accounting SHA-256 `2d776eee00073a48693029c1c4eb737d7fb84270ec218c128d2c64a1ff4a02ed`; two of three shared additional submissions used; root at the final-integrity checkpoint 698,355,273 bytes under 4 GiB; no active jobs. Static `validate_closeout_iter013.sh` passed `ITER013_FOUR_RECORD_VALIDATE_PASS jobs=9 rows=33 figures=30 exports=2`.
- Evidence: [compact summary](summaries/iter013/summary.md), [correction ledger](summaries/iter013/CORRECTIONS.md), [export guide](summaries/iter013/PARAMETER_EXPORT.md) and external root `/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter013_ppe1_finalization_ppe2_readiness`. Selected vectors remain calibration candidates, not converged posterior draws or verified ELM improvements. **Terminal declaration:** one scoped local no-push commit closes Iter013; no push, merge, Iter014 initialization, release_0003 publication, ELM run or PPE2 calibration is authorized.

## iter014 - PPE2 four-site framework integration and validation

- Closed `2026-12-06T21:55:03-07:00`; status `completed`, phase `closed`; work type implementation, branch integration, observation release, numerical validation and benchmark. Acceptance `pass_with_scientific_limits`; decision `ppe2_four_site_calibration_framework_integrated_and_validated`.
- Controlled selected surrogate source `502c362de12b110fb51e297d208e5cea483d3437` merged locally at `7659b5f77d062a2f73e6f9c0d284547ba101d57d`. Historical PPE1 ABBY/JERC 32-vector/site predictions, priors, coordinates, likelihood components and checkpoint identities passed zero-difference post-merge regression.
- Published immutable four-site PPE2 observation release_0003 manifest `599b3151e07e8904d3dcdeed698be559186011d97d005772b2f7e5f979474f60`. ABBY/JERC observation-only payloads are byte-identical to release_0002; OSBS follows established methods; SOAP GPP uses accepted DT only and fixed 10% relative sigma with 0.05 floor. SOAP NT remains missing; this error model is heuristic. PPE2 surrogate uncertainty uses 819 development members/site; the depth operator uses all 1,024 eligible preprocessing members/site only for depth quantities, with the protected-member independence caveat.
- The configuration-driven 18-parameter prior, adapter, release, observation and coordinate interfaces passed four-site PPE2 preflight under the approved four-thread, member-chunk-16 setting and unchanged numerical tolerances. One-/two-thread output differences remain diagnostic. Four sites drew exactly 4,096 fresh Sobol vectors and formed eight independent 64-walker populations; actual targets were L1/W8.
- Sixteen eight-step M3 plus exact four-plus-four restart fixtures passed all identity, replay, movement and finiteness gates, accounting for 16,384 proposals. Post-processing retained 4,352 origins and 2,344 unique reevaluated vectors. Two-population production family assessment is `not_assessable`; separate synthetic six-population family tests passed. Synthesis produced 36 directed transfer fixtures and 60 F01–F11 PNG/SVG pairs. Four site-specific three-row text/NetCDF parameter exports are validation fixtures, not optimized ELM parameters.
- Final compute-node validator `ITER014_FINAL_INTEGRITY_PASS sites=4 figures=60 transfers=36` output SHA-256 `95643bb783b1a6c8732ea262be07cc0de0289c41c99925a18d367af407f3c274` passed independent review. All 19 submissions are terminal; complete accounting manifest SHA-256 `5cbf5d8338887835e750fe98b51ed772840df0538c1bb1289d25a0fe0913029d`; no active job. Cumulative scientific work was 13,524/30,000 nonproposal vectors and 16,384/32,768 fixture proposals, with 19/21 submissions and 8/10 shared retries. Preserved failed attempts are classified in the iteration report.
- Plan SHA-256 `c3fdf7b8cd9ee4e158b4221056a6d673d0d3a4d1e5e43ee329d18be38d12aea8`, aligned, deviation none. Evidence: [compact summary](summaries/iter014/summary.md), [integration report](summaries/iter014/PPE2_INTEGRATION_VALIDATION.md), external root `/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter014_ppe2_integration_validation` and immutable release root `observation_products/release_0003`.
- Static four-record validator SHA-256 `c7f29b6b70405f7cff5c01524a35e60f71d54fdb9238de4497aa01490d3a8cb0` passed `ITER014_FOUR_RECORD_VALIDATE_PASS jobs=19 rows=129 figures=60 exports=4`; exact command/output record SHA-256 `d7312e0f20b2d0a18819ac4547470f525af29df522698a36651ad2063fb267f4`.
- Independent closeout-record re-review passed after correction of the planning-only proposal, record SHA-256 `27006da6e3a83dd497fe7752ecc51dae5d4f628fb0213ac43c6a1afd9b92e7b5`; the scoped local no-push commit remains the final lifecycle gate.
- Scientific limits: SOAP heuristic observation error, four-thread selected-source sensitivity, protected members in the depth operator and no convergence/posterior inference from short fixture chains. **Next planning-only proposal:** separately approve four-site PPE2 production calibration with validated dependencies, explicit finite budgets, independent six-population starts if family qualification is intended, actual convergence gates and no automatic Iter015 initialization. No push or production sampling is authorized by Iter014 closeout.

## iter015 - four-site PPE2 production calibration candidates released

- Closed `2026-12-07T20:33:45-07:00`; status `completed`, phase `closed`; work type `implementation | initialization | production sampling | scientific assessment | parameter export`. Acceptance `pass_with_scientific_limits`; decision `ppe2_four_site_production_calibration_candidates_released`.
- Generalized production sampler, identities and derived products passed independent source review, four-site numerical preflight and PPE1 replay. Exactly 16,384 fresh Sobol vectors and six independent 64-walker populations/site yielded L1/W8 targets. Eight actual-target restart fixtures passed. All 48 production chains reached 2,048 steps with four checkpoints and 6,291,456 fully accounted proposals; all 64 walkers moved per chain.
- Four sites retained 25,344 origins and 24,969 unique candidates. Balanced GPP/SR/C/N errors: ABBY `[0.583,1.901,0.881,1.108]`, JERC `[0.528,0.551,0.032,0.134]`, OSBS `[0.431,0.363,0.158,0.391]`, SOAP `[0.434,4.796,0.114,0.379]`. Frozen six-population gates qualify two descriptive SOAP families, none elsewhere. ABBY SR underestimate worsens relative to archived PPE1; SOAP SR remains poor; OSBS selected-tail accuracy against ELM is unresolved. Independent-population differences preclude convergence claims.
- Synthesis assessed all eight PPE2 hypotheses, 32 low/high-SR development members/site, 36 directed transfer vectors and 60 F01–F11 figure pairs; 0/36 transfers improve all four errors relative to receiving local balanced winners. Four reviewed parameter exports contain the balanced winner first and two distinct actual alternatives/site, with exact-template and physical round-trip validation. No ELM simulation or full-ELM performance claim.
- Final compute-node validator `ITER015_FINAL_INTEGRITY_PASS sites=4 production_proposals=6291456`, SHA-256 `454fc747ecc8d9980681e629a2d9534af12e7146ecc7c0f51386417d7998698c`, passed independent result review SHA-256 `0d21cab418540a62c530f0b8fe3c4ab812a7f42e9331e9581b44a8bca875bf6b`. All 13 submissions are terminal; accounting manifest SHA-256 `4d0e8d15abea2d8d54d2b9f8361027bc5820c766ee174e49ccb2980d8d48596f` covers 255 rows (223 completed, 32 preserved failed). All-attempt work is 48,189/60,000 nonproposal vectors, 8,192/16,384 fixture proposals, 6,291,456/7,340,032 production proposals, 6/6 shared retries and zero ELM. Measured root is about 34.74 GB under 64 GiB; final-job MaxRSS has only 2,200 KiB headroom below Slurm 20G, a future resource-planning caveat.
- Static four-record validation passed `ITER015_FOUR_RECORD_VALIDATE_PASS jobs=13 rows=255 figures=60 exports=4`; validator source SHA-256 `9937522ca1841ede821c66d41e2d0aae143fbac0a330599ea1be1c8c46be7947`, preserved command/output/result SHA-256 `c68fcd87a21ed3c3318c88eb67e96681cc82fbb37943fdfa94f50da9b05a853a`.
- Independent read-only closeout review passed, record SHA-256 `31671967f537ec7b09f53ef02a5ea8ff0b84a4e29a3538d7e512c0d3f75e3461`.
- Plan SHA-256 `c3fdf7b8cd9ee4e158b4221056a6d673d0d3a4d1e5e43ee329d18be38d12aea8`, aligned, deviation none. Evidence: [compact summary](summaries/iter015/summary.md), [iteration report](iterations/iter015.md), external root `/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter015_ppe2_four_site_production_calibration`. Static four-record validation, independent closeout review and one scoped local no-push commit complete the lifecycle. No next iteration, ELM verification or chain extension is initiated.
