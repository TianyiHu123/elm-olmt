# Iter012 — reusable calibration pipeline and ABBY/JERC production

- Status `completed`; acceptance `pass_with_scientific_limits`; decision
  `reusable_pipeline_and_two_site_calibration_candidates_released`. Work type
  `implementation | benchmark | initialization | sampling | scientific assessment`. Campaign plan
  SHA-256 `73b4771779f0fc8e5c74123aa25c4ff061770b3825f40f9017633e9daeae59f8`, aligned,
  deviation `none`. The separately approved Phase 0 correction was committed locally as
  `9f506e49d197315c1ca5ff25e8f7fc45b161c80b`; historical plan identities remain intact.
- External root:
  `/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter012_reusable_pipeline_production`.
  Its final [hypothesis summary](/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter012_reusable_pipeline_production/summary.md)
  has SHA-256 `db99f07772facb1e42baf3be9d1190e4fdd98b69a27b613ef7d77515e5af1718`.
  The final full-output gate is `validation/figure_correction_pass.json`, with manifest SHA-256
  `f588784207defaf7e8c207caef8b8015c89d22b16e1a8a5de0e0b60b787435b9`.

## Pipeline and scientific products

- The independent configuration-driven initialization, M3 sampling, site post-processing and
  cross-site synthesis entry points use reusable code under `model_ELM/` and documented examples
  under `slurm/iter012/`. The exact PPE1/release_0001/release_0002/Iter015/depth identities,
  daily flux window and `ppe1_prior_unit_logit_boundary_v2` map remain frozen. Unsupported
  prior/release/site combinations fail closed; no PPE2 integration, new ELM run or surrogate
  training occurred.
- Exactly 2,048 fresh Sobol states/site were cached and scored once. Both GPP and SR qualified
  for fixed gap-aware AR(1) at both sites, so the actual targets were L1 and W8. Six disjoint
  64-walker starting populations/site passed geometry; all four site/target combinations passed
  exact eight-step versus four-plus-four-step restart and cross-target rejection.
- Twenty-four M3 chains (12/site; six/target) each completed 64 walkers × 2,048 steps, four
  checkpoints and full proposal ledgers: 3,145,728 production proposals. Every run had 64 moved
  walkers and finite retained states. The 6,336 selected origins/site deduplicated to 6,304
  ABBY and 6,120 JERC actual parameter vectors. Site Pareto fronts contain 426/182 candidates.
- Site-wide balanced winners are `abby_c05703` with common GPP/SR/C/N errors
  `[0.445, 1.732, 0.334, 0.105]` and `jerc_c05803` with
  `[0.570, 0.627, 0.067, 0.038]`. The stock errors use marginal-standardized absolute
  log-stock ratios; relative stock errors and joint Mahalanobis Q are reported separately.
  ABBY's SR standardized error remains poor in absolute terms. Both sites improve the fresh
  pre-calibration Sobol error distribution descriptively. No K=2–6 family passed the fixed
  silhouette/size/medoid/population/stability gates; small linkage groups are descriptive
  outliers, and selected-pair equifinality is not assessable from one site-wide representative.
- The six cross-site evaluations indicate poor flux transfer, especially SR, without supporting
  universal parameter–climate claims. All F01–F11 figure groups have PNG/SVG and underlying
  plotting data; selected physical vectors and full candidate provenance are published for
  later parameter-file generation. The corrected F11 centers each target's scores within that
  target so absolute L1/W8 scores are not compared.

## Numerical, operational and review evidence

- The user explicitly approved four numerical-library threads and revised GPP/SR fixed-batch
  prediction tolerance `1e-5+1e-10*abs(reference)` after the original stricter class failed.
  Other score, rank, support, component and deterministic-replay gates remained unchanged.
  Four threads reduced median eight-step paired M3 time by 13.6% ABBY and 22.8% JERC versus one
  thread, with both timing pairs improved/site. Four-thread identities are frozen in production.
- Final non-MCMC calls were 18,446/26,000, including 960 preflight retry calls; fixture
  proposals 16,384/20,480; production proposals 3,145,728, no production-leaf repeat. Fifteen
  of 17 submission slots and four of six shared retries were used. All 111 job/leaf/batch/extern
  rows are terminal, 105 `COMPLETED` and six `FAILED` rows from the two original preflight jobs
  and first JERC initialization job. The combined accounting SHA-256 is
  `28938efcd8608108861aa3d068e77e64e86d77d92ff65cec905ad40d4c691b03`.
  New-root apparent size at final scientific review was 17,574,776,869 bytes under 64 GiB.
- Independent read-only site reviews required derived Sobol/outlier/summary corrections. The
  first synthesis passed technically but its F11 absolute cross-target axis blocked scientific
  publication. The complete original 73-file output and exact source are archived. One reviewed
  F11-only shared technical retry completed with zero additional predictions or proposals;
  the final full-output gate passed. Independent final result review is `pass_with_limits`,
  record SHA-256 `deb99efc334223d48aa9690af017703a16e6140a5344307c04ee74c59afa2d23`.
- The static four-record validator passed `ITER012_FOUR_RECORD_VALIDATE_PASS` for 15 submissions,
  111 terminal rows, 12,424 unique site candidates and 32 figure pairs. Validator source SHA-256
  `0db4854a7319c872a7c347e13b6f8c22ff1ab69a2d6fc6f50d8ec182645b8448`; retained
  validation record SHA-256 `b6aa711c5df974d2d395d9a2c794b5e44fd1dca0a2078cf01a6f3e9e4f03e292`.
  Independent closeout-record review passed after correcting stale handoff and ledger fields;
  review record SHA-256 `d5518b81299eb00469431bda01ba1e386c324e69bd91f5889a9a791a70528a3f`.

The products are **explored calibration candidates**, not converged posterior samples, global
MAP certification, posterior family probabilities or calibrated credible intervals. The
singleton selected-IQR restriction is degenerate and cannot establish identifiability. Later
PPE2 integration requires compatible validated surrogate, observation, uncertainty, depth,
forcing and prior/release bindings. No next iteration, production extension, PPE2 integration,
ELM verification, branch merge or push is authorized by this closeout.
