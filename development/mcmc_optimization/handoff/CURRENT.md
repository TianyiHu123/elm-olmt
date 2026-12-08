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
  This amendment alone did not authorize Iter014 runtime work; the subsequent
  consolidated Iter014 contract was separately approved and executed.

## Live State

- Current status: `closed`; last completed iteration: `iter015`; phase `closed`;
  closed `2026-12-07T20:33:45-07:00`. Active Slurm job: none. The staged
  closed state takes effect after static four-record validation, independent
  closeout review and the approved local no-push commit.
- Acceptance `pass_with_scientific_limits`; decision
  `ppe2_four_site_production_calibration_candidates_released`. The [Iter015
  report](../iterations/iter015.md) and [compact summary](../summaries/iter015/summary.md)
  contain the full contract, chronological failures/corrections, site outcomes,
  limits and exports. Plan SHA-256
  `c3fdf7b8cd9ee4e158b4221056a6d673d0d3a4d1e5e43ee329d18be38d12aea8`;
  workflow SHA-256 `5d55cbfd76aeee00d36f5e98629a2f41815c84ed324f8de41ecb3bc8b7547b10`;
  alignment `aligned`, deviation `none`.
- Final compute-node validator `ITER015_FINAL_INTEGRITY_PASS` report SHA-256
  `454fc747ecc8d9980681e629a2d9534af12e7146ecc7c0f51386417d7998698c`;
  independent final-result review SHA-256
  `0d21cab418540a62c530f0b8fe3c4ab812a7f42e9331e9581b44a8bca875bf6b`.
  All 13 submissions are terminal; the 13-file manifest SHA-256
  `4d0e8d15abea2d8d54d2b9f8361027bc5820c766ee174e49ccb2980d8d48596f`
  verifies 255 rows. All-attempt work is 48,189/60,000 nonproposal vectors,
  8,192/16,384 fixture proposals and 6,291,456/7,340,032 production
  proposals; 6/6 retries, 0 ELM. Root apparent size after final monitoring
  34,735,561,785 bytes below 64 GiB. Final-job batch MaxRSS had only 2,200
  KiB headroom below Slurm 20G; retain this resource caveat.
- Four independent site-specific candidate inventories, 60 F01–F11 figure
  pairs, 36 directed transfers and four three-row ELM-compatible parameter
  exports are available at the approved external root
  `/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter015_ppe2_four_site_production_calibration`.
  These are explored calibration candidates; poor ABBY/SOAP SR fit,
  unresolved OSBS tail validity, cross-population disagreement and SOAP's
  heuristic DT-only GPP error remain. No converged posterior, credible
  interval, global MAP or improved full-ELM performance is claimed.
- Immutable validator-time ledger SHA-256
  `1cde34cec280c2a50a7d2363e5d3d3598c70170de1a6f182b3bbe22300fca5d7`
  and post-terminal ledger SHA-256
  `8bba8372927bdd15c747e0150c91914b61ecda157f10f1f91adb0160d00af000`
  differ only because final-job terminal fields were appended after validation;
  preserve both identities. Static four-record validation passed
  `ITER015_FOUR_RECORD_VALIDATE_PASS jobs=13 rows=255 figures=60 exports=4`;
  validator source SHA-256
  `9937522ca1841ede821c66d41e2d0aae143fbac0a330599ea1be1c8c46be7947`
  and preserved command/output/result record SHA-256
  `c68fcd87a21ed3c3318c88eb67e96681cc82fbb37943fdfa94f50da9b05a853a`.
- Independent read-only closeout review passed, record SHA-256
  `31671967f537ec7b09f53ef02a5ea8ff0b84a4e29a3538d7e512c0d3f75e3461`.
- Terminal declaration: no ELM verification, chain extension, new scientific
  release, push, merge or next iteration is initiated or authorized by this
  closeout. New work requires a separate request and reviewed contract.

## Historical Handoff Trace (before Iter015 closeout)

- Current status: `in_progress`; active iteration `iter015`; phase `final_integrity_running`.
  User response `Approved.` authorized the consolidated Iter015 kickoff contract
  on 2026-12-07, after the read-only bootstrap. The user also confirmed the
  shared `/xdisk` allocation will remain valid. The [Iter015 report](../iterations/iter015.md)
  records the exact finite contract, scientific identities, WU1-WU7 gates,
  resources, retries, cancellation, review and closeout authority.
- Primary is sole writer and scheduler operator; independent reviewers remain
  distinct and read-only. WU1/WU2 source and numerical gates, WU3 initialization,
  and WU4 actual-target restart/resource gates passed independent review. The
  approved production array **24985435** (`0-47`, four CPUs, 24h/leaf, no
  concurrency throttle) completed from clean package_007. Exact prior job identities,
  failures, corrections, terminal accounting and reviews are in the
  [Iter015 report](../iterations/iter015.md) and external `accounting/`/`reviews/`.
  Submissions **13/13** (planned **7/7**, shared additional **6/6**);
  nonproposal evaluations **48,189/60,000**; fixture proposals **8192/16,384**;
  production proposals **6,291,456/7,340,032**; ELM simulations **0**.
- Approved external root:
  `/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter015_ppe2_four_site_production_calibration`,
  64 GiB apparent-size cap including retries. Root and scoped stage directories
  were created under the approved contract; the unsubmitted package_001 is
  preserved as superseded review evidence. Puma
  `chopinsong/standard/qual_qos_chopinsong`, four CPUs/CPU-derived 20 GB/task,
  `OLMT_puma`; the 48-leaf production array is `--array=0-47` without an
  explicit throttle. The 2026-12-07 bootstrap found no user jobs, qualified
  hours 141352:32 remaining, `/xdisk/chopinsong` 8.3/19.5 TB used, and the
  user confirmed allocation validity. Exact expiration is not available to
  this non-PI account. Recheck before submissions.
- Independent read-only WU5 review passed (corrected record SHA-256
  `7d21e487e9335b2263483610f377ad3613b3b4ba88ff9aa5acf8f8190c38f594`),
  as did the package_009 post-processing review (record SHA-256
  `d248ca40b85249765adf44451f6e2caca5d6293103884a695306854dca886c41`).
  Four-site post-processing array **24992587** was submitted with `--array=0-3`,
  four CPUs/20 GB and 8h/leaf; the exact `scontrol` submit identity matches
  package_009 and the approved account, partition and QoS. Command SHA-256
  `cf91bee97ffb4775eaed2ae8efe043b3d2f18e0e4d39eb403285672ff9a1b9a6`.
  Package_008 is preserved as unsubmitted
  review evidence because its historical-null-row label predicate was too broad.
  Package_009 source/package manifest SHA-256 values are
  `b24fea45878fe21e0612d3149d8aa50b590e32b6e6876fccbf5256da3a44ddc1`
  and `d3a5690a3455a6f186329a4a1e241940aacf88210a972904a94dbb8694d3be95`.
  Next action: monitor exact array 24992587 at five-minute intervals, obtain
  complete terminal accounting and product hashes, then independent site
  selection reviews before synthesis/export.
  Five-minute read-only post-processing monitor completed in session `86691`,
  writing `accounting/postprocess_monitor.tsv`. At `2026-12-08T02:24:59Z`,
  all four leaves were running at about four minutes, no terminal accounting
  or published site products yet, with root apparent size 33,828,260,532 bytes.
  At `2026-12-08T02:30:02Z`, all four leaves were still running at about nine
  minutes; the four site-specific staging directories existed but had not
  published files, root apparent size 33,828,260,762 bytes.
  At `2026-12-08T02:35:05Z`, all four leaves remained running at about 14
  minutes with no published products, root 33,828,260,992 bytes. Read-only
  `sstat` showed about 45 CPU minutes and 7,828,540 KiB MaxRSS per batch,
  below the 20 GB allocation.
  At `2026-12-08T02:40:08Z`, all four leaves remained running at about 19
  minutes, with no published products and root 33,828,261,226 bytes. The
  unchanged staged product size is expected while chain collection and
  candidate prediction execute before file publication.
  Array `24992587` reached terminal state with four published site products.
  Twelve leaf/batch/extern accounting rows all `COMPLETED 0:0`, SHA-256
  `75b8601c8fd02ff29cde06173eb79e7b287285a4fd7e53e9d45b81383dbce19c`;
  eight-log evidence manifest SHA-256
  `1607208b674caacea159011d119e053fe11afdcff2e60d4bbc76b89d56c9eb4e`,
  five-minute monitor SHA-256
  `9df565cdf4387588c2b9cf2065ab2ad895254282a73a3d36559c84cf9dcb5d88`.
  Maximum leaf elapsed 00:22:30, maximum batch MaxRSS 8,339,684 KiB.
  Four reports record 6,336 retained origins/site, 6,284/6,229/6,128/6,328
  unique candidates at ABBY/JERC/OSBS/SOAP, and 25,097 total new evaluations
  including 32 bounded development diagnostics/site. The ledger now charges
  48,153/60,000 nonproposal evaluations. Root apparent size was
  34,695,261,836 bytes after evidence capture, below 64 GiB. Independent
  site-selection reviews passed with scientific limits; exact review-record
  SHA-256 values are ABBY `3680c10624a24814a9089df47d332e0860210830eb04cc4be799e8d76cb38e54`,
  JERC `ef28db335205a116900faefb2bfed3268e49880d882372c8401233d61848dc02`,
  OSBS `d3929d16dbd900dacdfecf239e679f2a39be836ca6b985b8aca3ee8dd037b309`,
  SOAP `db6f7be272a124b1b7acc4d5f8a3db22266be40e8fbf63920e90c54f1a0d05ec`.
  Each binds its candidate inventory, selection and product manifest; the
  live readiness checks passed and the one planned combined synthesis/export
  job **24992757** was submitted from package_009. Exact `scontrol` identity
  confirms `chopinsong/standard/qual_qos_chopinsong`, four CPUs/20 GB and
  four hours; command SHA-256
  `6e7664dcbb2b02415640f6fed138eec46d733dcd4d7da3d60c0fa8a47db4089e`.
  Five-minute exact-job monitor session `31758` completed and wrote
  `accounting/synthesis_export_monitor.tsv`.
  Job `24992757` reached terminal `FAILED 1:0` (batch failed, extern
  completed); synthesis itself passed with exactly 36 directed transfer
  evaluations and immutable `synthesis/attempt_001/COMPLETE.json` SHA-256
  `d5391c80746ced3540cd60c6cd6e2f35041707177363279499b997c176413dd2`.
  No export configuration or product was created. Terminal accounting SHA-256
  `54c1594c87906f07028b0fca70cbc04c00c42e16c15f4911175536fe24803f8d`,
  two-log manifest SHA-256
  `c43d9799736dec928ef4101bdee3336c958960228a9aecffc5635fadedaf21eb`,
  monitor SHA-256 `7de8297ed75c2bbc6f8aec54c08d91fee093b662c11ab0d134cea7bb6bba505c`.
  The preparer incorrectly required a `site` key absent from the published
  selection schema; exporter already accepts its absence while rejecting
  explicit mismatches. Package_011 corrects that one condition and adds an
  export-only stage bound to the exact completed synthesis, without replay.
  Source/package manifest SHA-256 values are
  `8971cde77f797c4783c176309037f0e9a63c7c13281d6d454ebfe303f7eb9ede` /
  `54bd8d662e9f17027b59a288cf58d276d2da14c67180bdc30491b4e6862b04ae`.
  Correction diff SHA-256 `1ce7490d9d5986623e41cef611c6e917025b3dea3b4a52138837a5905e5888de`;
  independent read-only retry review passed, record SHA-256
  `a871cfa63f8f8f1418f3640c23078c02918905067f9ee81fdb22e6a62cd91efd`.
  The sole remaining shared retry will be submission attempt 2 for the
  combined stage, producing the first export output at `exports/attempt_001`.
  Live capacity, `/xdisk` headroom and account/QoS entitlement rechecked;
  `sbatch --parsable` returned **24992816**, immediately recorded. Exact
  `scontrol` identity verifies package_011, four CPUs/20 GB, four hours and
  `chopinsong/standard/qual_qos_chopinsong`. Command SHA-256
  `e05e41d63eca78ed1a22360eea20c93b8def39d324cea8ae1e485c133be310d2`.
  Submission count is now 12/13, shared retries 6/6; the sole remaining
  submission is the planned final integrity job. Exact-job five-minute monitor
  session `33622` completed and wrote `accounting/export_retry_monitor.tsv`.
  Independent synthesis review passed with scientific limits (record SHA-256
  `327856589afd6dbd047dc0f59651a1355c14e5c0a66beeb9d0052c0dc5021693`),
  binding the transfer table and eight supplemental JSON files not directly
  listed in synthesis COMPLETE. After export terminal state, add a
  contract-preserving check for that review to the planned final validator,
  freeze/review its package, then submit final integrity only after independent
  export review.
  Export-only retry `24992816` reached complete terminal state: job/batch/extern
  all `COMPLETED 0:0`, elapsed 00:00:30 and batch MaxRSS 510,640 KiB.
  Accounting SHA-256 `e795af709b8a476d32987c845c2ea89134349f50efe9bd52204d79e22fb0d362`,
  two-log manifest SHA-256 `4ceeb038e86a6bb965924a2b3cb4b8272cbd4554fc6479a74674ea172c7c4f89`,
  five-minute monitor SHA-256
  `b8aa720ea1a2729560bad19f0a4ff06027ce743e93ba36c12652058832b4cc60`.
  The exporter reports pass for all four sites with three actual candidates/site,
  balanced winner row 1, physical-vector round-trip and unrelated NetCDF
  elements unchanged. Independent read-only export review passed (record
  SHA-256 `cf3aa15cd2df78b0b052b216b852ec10273384397bf6e24937efcf91ff8f8ba9`),
  with the explicit limit that the reviewer inspected immutable hashes and
  validation reports rather than rerunning a separate NetCDF reader. Root
  apparent size after export evidence was 34,727,609,588 bytes below 64 GiB.
  Final validator source now additionally checks the exact independent
  synthesis/export review records and nine supplemental science files.
  Package_012 source/package SHA-256 values are
  `bbc85ce04387f68e824be8f99b2f37514672ff5810fd86106917ad41e1eed168` /
  `640d201e7bcedd92c89fc4f104ea22cffb841515bf294378510788b3720467e5`;
  exact correction diff SHA-256
  `617243edd261ec3d6226b21d629cada1cc448c23b8bb2da018d8748b1f92bd6c`.
  Independent package review was required before the final-integrity submission.
  Independent package_012 review passed, record SHA-256
  `f183d104f7e48793b540ad02a76b2ba3e06fa8a2dcde6ff5c2d839f05ee1169a`.
  Live partition, account/QoS and `/xdisk` checks passed. The final planned
  job **24992946** was submitted once with `--begin=now+2minutes` so its ID
  could enter the ledger before validation. Exact `scontrol` identity matches
  frozen job name `iter015-integrity`, package_012, four CPUs/20 GB, two hours
  and `chopinsong/standard/qual_qos_chopinsong`; command SHA-256
  `556ca6faa4d7b0033d53db2daa7371a2f08875e428be50c921fc00199472cd61`.
  The first verification shell used a wrong expected job-name string and exited
  after successful submission; the primary immediately verified the actual
  script name and registered the same job ID. No duplicate submission occurred.
  Ledger now has 13/13 submissions and 6/6 retries, with no further job
  authority. Five-minute exact-job monitor session `93886` writes
  `accounting/final_integrity_monitor.tsv`; follow terminal accounting and
  four-record closeout validation before the approved local commit.
  Read-only monitor session `99292` ran the exact-job script recorded at
  `accounting/monitor_production.sh` (SHA-256
  `969a97600818fa9ee018e4bd6e84944bff6cce73320a29c867037c1cf0d96beb`)
  and appends five-minute snapshots to `accounting/production_monitor.tsv`.
  First snapshot `2026-12-07T12:18:26Z`: 48 running, zero pending, 48 identities,
  no checkpoints or sample reports yet, root 1,053,321,938 bytes, zero error traces.
  At `2026-12-07T18:37:52Z`, 29 leaves were terminal with completed reports,
  19 remained running, all 48 had step-512 checkpoints, 47 had step-1024
  checkpoints, 46 had step-1536 checkpoints, and 29 had step-2048 checkpoints.
  Apparent root size was 31,949,827,034 bytes with zero error traces. A
  completed-report spot check found exact 2048 steps, 131072 proposals, four
  numerical threads, finite states and walker movement in every inspected leaf;
  two sampled leaf/batch/extern Slurm identities completed `0:0`. Full 48-leaf
  terminal accounting was subsequently captured below.
  At `2026-12-07T21:14:41Z`, 47 leaves had complete reports and the sole
  remaining leaf was OSBS L1 population 4. A read-only check of all 47 reports
  found exact 2048 steps, 131072 proposals, four threads, finite states and
  movement in all 64 walkers; they account for 6,160,384 planned proposals.
  The last leaf continued advancing through step 1315 at the preceding direct
  ledger check. Apparent root size was 33,535,333,896 bytes with zero error
  traces. Keep source package_007 frozen and post-processing gated.
  Production terminal accounting is `accounting/production_001_terminal.psv`,
  SHA-256 `b82b3339f3342b523826f6b0f2561d305203a356d053258f31b187d2025315db`:
  48 leaves, 48 batch and 48 extern rows, all `COMPLETED 0:0`; Slurm does not
  expose a separate array-parent accounting row, and the submitted parent
  identity is retained in `production_001_scontrol_submit.txt`. All 48 run
  reports and all four checkpoint manifests/leaf are present; exact production
  proposals 6,291,456, 3,072 startup evaluations, no leaf repeat. Maximum
  leaf elapsed 13:49:12 versus 24 h cap; maximum batch MaxRSS 2,297,096 KiB
  versus CPU-derived 20 GB. Completed root apparent size 33,812,052,650 bytes
  below 64 GiB. The 96-log hash manifest is
  `f2a0192e4f6a894f59486303750378b2dfc76827d023fac41e55aa7b9eea8615`;
  five-minute monitor log SHA-256
  `b3552d4730fec413e883877eea2b5e5c36ea3d405c4dbd1baf3a0aea34eacbcd`.
  The monitor session was stopped after exact terminal accounting. The budget
  ledger now charges 23,056 nonproposal evaluations, 8,192 fixture proposals
  and 6,291,456 production proposals at 9/13 submissions and 5/6 shared
  retries. WU6 remains gated on independent production review.
  Preserve old resource reports and JERC failure evidence. All eight exact
  restart fixtures and four corrected resource reports pass. Aggregate
  30%-allowance storage projection is 66,515,084,876 bytes versus 64 GiB cap;
  maximum leaf time is 21.105 h versus 24 h. The all-attempt ledger holds
  19,984 nonproposal evaluations and 8192 fixture proposals.
  Independent WU1/WU2 result review passed and its record is retained externally.
  Independent review passed clean, bytecode-free package_006 and the scoped
  two-site OSBS/SOAP `--array=2-3` retry. Terminal accounting and two passing
  site reports from `24984266` are preserved; the budget ledger charges 1948
  cumulative nonproposal vectors before the final two-site retry. This submission
  consumed shared retry slot 4/6 and brought the all-attempt total to 2576.
  The apparent Slurm controller failure was an inside-sandbox wrapper failure;
  outside-sandbox live partition, account/QoS, quota and job checks passed.
  Preserve package_003 failure evidence. Independent review passed submitted
  package_005 with the frozen PPE2 policy JSON and corrected identity-smoke summary.
  Keep PPE2 execution from the immutable submitted package; the separately
  validated PPE1 regression uses its hash-verified worktree exception. A new
  four-site preflight submission would consume shared retry slot 2/6.
  Failure/retry accounting, exact correction diff and package identities are
  under the Iter015 external `accounting/` and `reviews/` directories.

### Historical Iter014 closeout and superseded proposal

- Iter014 status: `closed`; last completed iteration: `iter014`; phase `closed`
  at `2026-12-06T21:55:03-07:00`
  under the 2026-12-06 approved consolidated Iter014 runtime contract.
  These are staged final-state fields, effective only after four-record validation,
  independent closeout review and verification of the authorized local commit.
  [Authoritative iteration report](../iterations/iter014.md),
  [compact summary](../summaries/iter014/summary.md) and
  [integration validation report](../summaries/iter014/PPE2_INTEGRATION_VALIDATION.md)
  record the decision. Iter013 remains closed.
- Acceptance `pass_with_scientific_limits`; decision
  `ppe2_four_site_calibration_framework_integrated_and_validated`. Plan SHA-256
  `c3fdf7b8cd9ee4e158b4221056a6d673d0d3a4d1e5e43ee329d18be38d12aea8`,
  aligned, deviation none. Observation release_0003 manifest SHA-256
  `599b3151e07e8904d3dcdeed698be559186011d97d005772b2f7e5f979474f60`
  is immutable and validated;
  PPE1 regression and four-site PPE2 integration gates passed. SOAP's DT-only
  10% observational-error fallback is heuristic; thread4/chunk16 is the
  accepted numerical setting; eight-step chains provide no convergence claim.
- Iter014 active Slurm job at closeout: none. All **19/21** submitted Iter014 jobs have terminal
  accounting, complete 19-file terminal manifest SHA-256
  `5cbf5d8338887835e750fe98b51ed772840df0538c1bb1289d25a0fe0913029d`.
  Shared retries used **8/10**; nonproposal surrogate vectors **13,524/30,000**;
  M3 fixture proposals **16,384/32,768**; production proposals and ELM runs zero.
  Final integrity SHA-256 `95643bb783b1a6c8732ea262be07cc0de0289c41c99925a18d367af407f3c274`
  passed independent result review SHA-256
  `376609b40d0a9b0b8aaa418474d48198206974ff773af2fecdbb8dfde87696c4`.
- Static four-record validator SHA-256
  `c7f29b6b70405f7cff5c01524a35e60f71d54fdb9238de4497aa01490d3a8cb0`
  passed `ITER014_FOUR_RECORD_VALIDATE_PASS jobs=19 rows=129 figures=60 exports=4`;
  exact command/output record SHA-256
  `d7312e0f20b2d0a18819ac4547470f525af29df522698a36651ad2063fb267f4`.
- Independent closeout-record re-review passed after correction of the
  complete planning-only proposal, record SHA-256
  `27006da6e3a83dd497fe7752ecc51dae5d4f628fb0213ac43c6a1afd9b92e7b5`.
  The scoped local no-push commit remains the final lifecycle gate.
### Superseded planning-only proposal — Iter015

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
- Planned final read-only integrity job **24980935** was submitted once after
  independent exact-package review; four CPUs, CPU-derived 20 GB, two hours,
  standard/chopinsong/qual_qos_chopinsong. All three parent/batch/extern rows
  are terminal `COMPLETED 0:0`, accounting SHA-256
  `4874d244dc987f6a8c93ea947c901542ce3585f21921ea61d0d4de7f92f9bb28`.
  Source/package SHA-256
  `97ded431910220ff8ce537beef49791ce3a8d70b41b8894c6667a4ce633154a5`
  / `4955b2b0a501e04285bceb528e14fc0a79e6912e7a4198133e12f5b8b787d9a8`;
  independent package-review SHA-256
  `5ce83af50a8a158f008416b075412831d44f6a9d57bfc3866424e79d2dd0e791`.
  Exact job ID, command, resources and logs are recorded at
  `accounting/final_integrity_001_submission.txt`. Output SHA-256
  `95643bb783b1a6c8732ea262be07cc0de0289c41c99925a18d367af407f3c274`;
  independent read-only result review `pass` SHA-256
  `376609b40d0a9b0b8aaa418474d48198206974ff773af2fecdbb8dfde87696c4`.
- Planned synthesis and four-site fixture-export job **24980889** was
  submitted once after independent exact-package review; four CPUs,
  CPU-derived 20 GB, two hours, standard/chopinsong/qual_qos_chopinsong.
  All three parent/batch/extern rows are terminal `COMPLETED 0:0`, accounting
  SHA-256 `a9be47b76c871533daeec52618bf368a22667f62762ab5a604a3c1bb65dbca96`.
  Source/package SHA-256 `09bda8097f244f27f343dfaf04c4a7b379f43c6ec6c292ce6f37e76689163850`
  / `6540247f11d667c36421ba65f355100c684abd8555666faf7ea5eb087b3c3406`;
  independent package review SHA-256
  `a8f8c756250728dbe7a37c56a274a8f8013ad69dd62feff4a52d5a45e7c80516`.
  Exact job ID, command, resources and logs are recorded at
  `accounting/synthesis_001_submission.txt`. All 36 directed cross-site
  fixture evaluations, 60 F01–F11 figure pairs and four site-specific
  three-row text/NetCDF fixture exports passed. Output/log manifests SHA-256
  `92209e25ba83d5df057feec441c86c48f5651be76834668fcff80503c6914767`
  / `ac83b759d84c4a9962552133af1695010a2c47d4b5bf5c9c6ab528be7379e41d`;
  aggregate SHA-256 `05a373d6070ca56e4fce440c79ac45f8304e7d0dc316bc2f47010a6577c97427`.
  Independent read-only result review `pass` SHA-256
  `8ad8fe1e012d9bb473f6f21fab77227c322122fbfae619d7da9984a116150d6d`.
  Current counters: **18/21 submissions, 8/10 shared retries, 13,524/30,000
  nonproposal vectors, 16,384/32,768 fixture proposals**. No active
  Iter014 job. Final integrity requires its own reviewed exact package.
- Planned four-site post-processing array **24980835** was submitted once
  after independent exact-package review; four leaves `0-3%4`, four CPUs
  and CPU-derived 20 GB per leaf, four hours/leaf,
  standard/chopinsong/qual_qos_chopinsong. All 12 leaf/batch/extern rows are
  terminal `COMPLETED 0:0`, accounting SHA-256
  `6e8a9f97e0e276913f731e08fd149667413efe7761bbbf57c831fd1092c70246`.
  Source/package SHA-256
  `b8893a45080bc92ad742b3eb22b9c9336dbb899600a972640fd2a024d6e9f8c8`
  / `f8425eb386e037f9ea2f5c92dca4fa19ebc12f4dbab5eeb341008b1609bb7ddd`;
  package review SHA-256 `6d43581779efea9fc52c7787d0148d044dca168462d824f8fdfe70473af83def`.
  Exact job ID, command, resources and log paths are recorded at
  `accounting/postprocess_001_submission.txt`. Four site products contain
  4,352 retained origins and 2,344 unique reevaluated vectors; all four
  two-population family assessments are `not_assessable`. Output/synthetic/log
  manifest SHA-256 `0713ccfa332ad5d4383bdf062c00a29919c6ba83e7e5127b5b9015340ef4a8ce`
  / `80f5d09819fa75c61be0b24ba0d0df4d6afe2535deb858954b3e335eedb65e5c`
  / `51eebbec76eaa55b999fa9a0fde0ee70426d5db4aa5d7415c9d3d3be689973f0`;
  aggregate SHA-256 `5569749c4a42025a52a288638e924d3be544509edb584c95894a2098f8e3c030`.
  Independent read-only result review `pass` SHA-256
  `31d1a5e5f877a072e2f02a730e4f65b83c88a14be807e1cef3e435fd8d85a973`.
  Current counters: **17/21 submissions, 8/10 shared retries, 13,488/30,000
  nonproposal vectors, 16,384/32,768 fixture proposals**. No active
  Iter014 job. Synthesis/export requires its own reviewed exact package.
- Planned M3/restart fixture array **24980725** was submitted once after exact
  package review; four leaves `0-3%4`, standard/chopinsong/qual_qos_chopinsong,
  four CPUs and CPU-derived 20 GB per leaf, six hours/leaf. All 12 leaf,
  batch and extern rows are terminal `COMPLETED 0:0`, accounting SHA-256
  `2b79e56cbcbb05884c796242d0e3843bbfec8787a078dd95810501214ace2e6e`.
  Reviewed package
  source/package SHA-256 `4a11e3762632126be1effc84ef608b27bbbe8186e72540e8bb5ddb47d2f2c8f3`
  / `39855f63a6a0c24a2270d1691ccaca6ab3bba70c107a430178e22cd51a1d94ac`;
  independent read-only package-review SHA-256
  `8ecacf7c3fba1a6a8673844f065afee385d1c00d29aaea020d66a7bc6c346dc7`.
  Exact job ID, command, resources and log paths are at
  `accounting/m3_fixture_001_submission.txt`. All 16 site/target/population
  fixtures passed exact eight-step versus four-plus-four restart, all eight
  incompatible restart identity rejections, finite-state and movement gates.
  Output/log manifests SHA-256 `970d6171df5585dee5c1262b1946eaf67c4b18055ab8fd56d0329a8c72679cfb`
  / `bb675a8057e194270c77803a0ba19caa23c9af271ea80f1c72bb9d114693afc9`;
  aggregate SHA-256 `a28950bad2e5f41dc97080cf0d46fa17654627e33552cc0731736e4c6c550be6`.
  Independent read-only result review `pass` SHA-256
  `b7227327d6c9ce570c6b65a843f15d51d14e8aadd7eea70b07a90f42b8aba181`.
  Current counters: **16/21 submissions, 8/10 shared retries, 11,144/30,000
  nonproposal vectors, 16,384/32,768 fixture proposals**. No active Iter014
  job. Short fixture chains provide no convergence evidence. Post-processing
  requires its own reviewed exact package and live pre-submit gates.
- Four-site initialization array **24980696** is terminal and passed:
  all four leaves, batch and extern steps `COMPLETED 0:0`; 12-row accounting
  SHA-256 `cf38a368b2479568c3f3166ec5f01e9fd6d586e30d58b0e908fbf0bb10f7b92c`.
  Every site has 1,024 fresh Sobol physical vectors and two disjoint 64-walker
  populations passing recorded geometry gates. Pool sizes ABBY/JERC/OSBS/SOAP
  are 500/291/296/380; actual routes are L1/W8 at all sites. SOAP's later
  GPP adjacent-coverage warning remains diagnostic under the approved
  estimation-only qualification rule. Output/log manifests cover 32/8 files,
  SHA-256 `95b30ec210bd85e2cac9a5204e50d53ad1d3b945e7505155faa2570e143061a2`
  / `0328d08bce3193bbe10d43cdcb56d0ef06762d820967628bae1bfbd24d02e12d`.
  Independent read-only result review `pass` SHA-256
  `acc889c34bc1886743450b19d1c683d141c5e2281dca77ebb36764156f7fef55`.
  Current counters: **15/21 submissions, 8/10 shared retries,
  9,096/30,000 nonproposal vectors, 0/32,768 fixture proposals**. No active
  Iter014 job. M3 fixtures require an independently reviewed exact package
  and live pre-submit gates.
- Four-site PPE2 preflight retry array **24980654** is terminal and passed
  under the separately approved `four_thread_scientific_acceptance_v1` policy:
  all four leaves, batch and extern steps `COMPLETED 0:0`; exact 12-row
  accounting SHA-256 `54155b1d996a340809664dc380a7eab4403c5b7d3ba5625f300aaaefdbf6cf95`.
  All four site aggregates report `pass`, with chunk 16 and four-thread
  direct-source, chunk, score, component, observation loader and replay gates
  unchanged. One-/two-thread GPP and target differences remain measured
  diagnostics, with no cross-thread parity claim. Output/log hash manifests
  cover 32/8 files, SHA-256 `b2489f39109b0c2136388ee36cc1bfffc8f9d2306c4b06bb05fd576d67ec2ffe`
  / `5f518d07862b7a300013c7a22b58756281699387ae994a84b827e1a7466e0f63`.
  Independent read-only result review `pass_with_thread_sensitivity_limit`
  SHA-256 `3a687e7b30d137dd17a3289af0db604a0f5384a26f90d98d6f6bddac730c7ef8`.
  Current counters: **14/21 submissions, 8/10 shared retries,
  5,000/30,000 nonproposal vectors, 0/32,768 fixture proposals**. No active
  Iter014 job. Initialization requires its own reviewed exact package and live
  pre-submit gates.
- 2026-12-06 user reply `A` separately authorized the narrow Iter014 scientific
  acceptance revision: four numerical-library threads are the scientific
  setting with `member_chunk=16`; one- and two-thread comparisons are retained
  as measured performance/thread-sensitivity diagnostics. All existing
  four-thread direct-source, chunk, score, component, replay, restart and
  likelihood tolerances remain unchanged. This authorization does not permit
  weaker gates, changed scientific dependencies or extra runtime budgets.
  The next action is independent review and one exact-package preflight retry;
  dependent initialization/M3 jobs still require a passing preflight.
- 2026-12-06 continuation checkpoint: the primary agent is preparing WU4 reusable
  fixture integration source while the PPE2 cross-thread scientific decision is
  pending. Static AST parsing and `git diff --check` passed for the changed
  calibration modules; no WU4 repository Python or compute-node execution has
  occurred. Post-processing now binds the frozen Sobol cache and completed chain
  files before candidate re-evaluation, stages each site product by attempt and
  publishes its product directory only after completion. Synthesis validates
  each site product/config identity and the accepted preflight before any
  transfer evaluation, and writes an attempt-scoped completion package.
  M3 fixture reports now include measured proposal walltime. Independent read-only
  static review identified and rechecked these concrete corrections. These
  source changes remain unreviewed as an exact submitted compute package; they
  do not satisfy the outstanding numerical gate or authorize a dependent job.
- Active iteration: `iter014`. No active Iter014 Slurm job. Corrected preflight
  array **24980479** is terminal: four leaves and batch steps `FAILED 1:0`,
  four extern steps `COMPLETED 0:0`. Exact 12-row terminal accounting at
  `accounting/ppe2_preflight_002_terminal.psv` SHA-256
  `d360f6f7f60579e21c34a90930f21ce1a20ee7be8fe2ba0b4cb3c01ea9337c7b`.
  All four sites passed old→new→old observation loading and each of the
  one-, two- and four-thread probes. The four-thread probe checked adapter
  chunks 16/1/2/4; the one- and two-thread probes checked chunk 16. Each
  passed direct selected-source chunk-1, 16-versus-2 companion-batch and matched
  coordinate checks. Each leaf failed the final cross-thread raw-GPP parity
  comparison at the unchanged `1e-5+1e-10*abs(reference)` gate. Read-only
  inspection of the saved reference arrays measured 1-versus-4-thread maximum
  raw-GPP differences ABBY `1.068115234375e-4`, JERC
  `1.7547607421875e-4`, OSBS `1.41143798828125e-4`, SOAP
  `2.2029876708984375e-4`; maximum L0 component differences are
  `1.3667740768141812e-4`, `5.1149345381418243e-5`,
  `1.6708231123629957e-4`, `3.6089915374759585e-4` respectively.
  Saved inspector/result evidence is at `validation/ppe2_preflight_002_saved_*`;
  independent read-only result review passed evidence integrity and classified
  the scientific gate failed at `reviews/ppe2_preflight_002_result_review.json`
  SHA-256 `7f2bb179ca56f789d14848f459710a7cadcf7a0385ba1f410aee3a18639181f6`.
  The scoped 28-output hash manifest SHA-256 is
  `a92fd536d34d0dddcb82660de766dcf34aff1e60e59fdc4fe8392ceffd8327e1`.
  All 12 probes completed their exact
  100/100/244 vector scope, so counters are **13/21 submissions, 7/10 shared
  retries, 3,224/30,000 nonproposal vectors, 0/32,768 proposals**. Do not
  submit initialization or fixtures while cross-thread parity fails. The
  selected released chunk-1 source is thread-sensitive under this full-window
  workload, so the conflict between direct-source and cross-thread gates needs
  independent classification and a concrete next decision.
- Previous active-job checkpoint: user direction on 2026-12-06 retained PPE2
  `member_chunk=16`, four-thread validation sampling and all existing numerical
  tolerances, and authorized correction of inference. Registered adapter
  `general-coupled-canonical-member-batch-v1` keeps the selected release source
  byte-identifiable and the outer 16-member feature chunk, while calling the
  unchanged GPP/SR predictors one member at a time for a fixed model-call row
  shape. Corrected four-site preflight array **24980479**, leaves `0-3%4`
  (ABBY/JERC/OSBS/SOAP), was initially `PENDING Priority`.
  Reviewed exact package `submitted/ppe2_preflight_002/` has source/package
  SHA-256 `57ae03b25f92924ef70916b1d60f5824ee6ad18934cb204c2ee24c9be867785c` /
  `1a97159411a3b87d588f490a5a5a4d5d1986728700fa0a822d7e4cc79914041c`;
  independent read-only package review `reviews/ppe2_preflight_002_readonly_review.json`
  SHA-256 `6c1265c4f655faa343ae460cf0b399363c9546f80a20bc96e4885c524f4a9eca`
  passed. `accounting/ppe2_preflight_002_submission.txt` SHA-256
  `013726043bc2efd7399c1907f88d72229ddd76c523bf872b17d9ff86781ccc37`
  records exact scope/resources/logs and the independent Slurm identity check.
  The operator script exited after one successful `sbatch` because its final
  `rg -Eq` check was malformed; the job ID and `scontrol` evidence were already
  saved, no second submission occurred, and this bookkeeping error does not
  change the submitted job. Monitor the exact parent and four leaves at five
  minute intervals; terminal parent/leaf/batch/extern accounting was then
  obtained. At submission counters were **13/21 submissions, 7/10 shared retries,
  1,448/30,000 completed nonproposal vectors plus at most 1,776 active,
  0/32,768 proposals**. The corrected numerical gate remains pending.
- Previous blocked checkpoint: four-site
  score-impact diagnostic array **24976617** completed `0:0` for all four
  leaves, batch and extern steps. Exact 12-row terminal accounting is at
  `accounting/ppe2_chunk_score_impact_001_terminal.psv` (SHA-256
  `7447cdacdc85cc1cf346739f977c37d951d65a8a8cd8ad83b92414fbadae61cd`).
  The unchanged 16-member/site chunk16/chunk1 comparison used 128
  nonproposal vectors and zero proposals. Maximum L0/W8 physical-target
  absolute differences were ABBY `1.34230e-4`, JERC `1.45112e-4`, OSBS
  `1.06025e-4`, SOAP `4.46262e-4`, all above the locked `5e-5` score gate.
  GPP score differences also exceed `5e-5` at all sites; prior/C/N are exact.
  No rank inversion beyond the `1e-4` tie was found among these 16 vectors/site,
  which does not establish full-inventory safety. Independent read-only
  review classified evidence `pass` and scientific gate
  `blocked_prediction_and_score_chunk_parity`; record
  `reviews/ppe2_chunk_score_impact_001_result_review.json` (SHA-256
  `23683b838d5b18aa68b14ab9f947d9cc6a002a783ee76e76a94cf898d4dacf19`).
  Its exact reviewed
  package is `submitted/ppe2_chunk_score_impact_001/`; independent package
  review `reviews/ppe2_chunk_score_impact_001_readonly_review.json` SHA-256
  `9c1e057b0a3ceadd4312389790e57933ba2928c7e7e1e62a2cd0aec1b0fcdc14`.
  Exact command, resources, log paths and job ID are in
  `accounting/ppe2_chunk_score_impact_001_submission.txt` SHA-256
  `972d4cb4d19b02d5ce66b174ce91ca9f1e99e67e81ae49e500c7e4ad05184784`.
  At that checkpoint counters were 12/21 submissions, 6/10 shared retries,
  **1,448/30,000** nonproposal vectors and 0/32,768 proposals. Source and
  numerical gates remain unchanged. No numerical threshold revision,
  additional PPE2 preflight retry, initialization or fixture could proceed
  before fresh user direction on the failed numerical acceptance contract.
  Diagnostic-only
  array **24975613** completed `0:0` for all four leaves, batch and extern
  steps; exact 12-row terminal accounting is at
  `accounting/ppe2_preflight_diagnostic_001_terminal.psv` (SHA-256
  `948e5eeaa18ba3f16625794cf0895598d1aaabcaf014d8c2f6a0fcbd833bb214`).
  Its four site reports used 38 vectors/site, 152 total, zero proposals.
  GPP chunk16-versus-chunk1 maximum absolute discrepancies are ABBY
  `1.964569091796875e-4`, JERC `1.7547607421875e-4`, OSBS
  `1.41143798828125e-4` and SOAP `2.40325927734375e-4`, each beyond the
  locked `1e-5+1e-10*abs(reference)` gate; gated GPP also exceeds it.
  SR has 0–9 exceedances/site; paired C/N stocks are exact. Coordinate
  mapped-versus-sampling physical target scores agree exactly in the
  diagnostic, and sampling density identities differ by at most `1.31e-12`.
  Independent read-only result review classified the evidence integrity
  `pass` and the scientific gate `blocked_chunk_invariance`; record
  `reviews/ppe2_preflight_diagnostic_result_review.json`, SHA-256
  `7e59b28c140a996268867a84b4c49b10bc60cef1c9436fc7bd865656b3e87d4b`.
  The selected inference implementation shows full-window member-chunk
  dependence on the fresh 16-member site batches; the release's earlier
  two-member, 48-hour chunk1/chunk2 witness does not establish this gate.
  No tolerance weakening, full-preflight retry, initialization or fixture
  is authorized by this evidence alone. A contract-preserving numerical fix
  that passes the existing gate or fresh numerical-policy authorization is
  required. Counters are 11/21 submissions,
  5/10 shared retries, **1,320/30,000** nonproposal evaluations and
  0/32,768 fixture proposals. Submitted
  package `submitted/ppe2_preflight_diagnostic_001/` passed independent
  read-only review at `reviews/ppe2_preflight_diagnostic_001_readonly_review.json`
  (SHA-256 `d7a54a3ab8a853f97cf5740a96a7ce3e2682c150b8e16cfbd2510382d3f6fb6c`).
  Exact command/ID/resources/log paths are at
  `accounting/ppe2_preflight_diagnostic_001_submission.txt` (SHA-256
  `2755930bf318284e445ef4e33f75b9f0227ca36d5b6b39c046e0d9c44b1e6787`).
  Diagnostic report/log hashes are at
  `accounting/ppe2_preflight_diagnostic_001_evidence.sha256`. Planned four-site
  PPE2 preflight/benchmark array **24975597**, leaves `0-3%4` for
  ABBY/JERC/OSBS/SOAP, is terminal `FAILED 1:0` for all four leaves and
  batch steps; all four extern steps completed `0:0`. Exact 12-row terminal
  accounting is at `accounting/ppe2_preflight_001_terminal.psv`, SHA-256
  `483e8e6b4f8b44c6c3bb66fc899363ef8df5048067335424cad4f043cebe7fb0`.
  The old→new→old same-process observation loader gate passed on every leaf
  before PPE2 posterior evaluation. ABBY/OSBS then failed raw GPP chunk
  parity at four threads; JERC/SOAP failed physical-versus-sampling target
  parity at two threads. Independent review confirmed 976 evaluated
  nonproposal vectors across this failed array. No initialization
  or dependent fixture may start until diagnostic classification, reviewed
  contract-preserving correction if applicable, and a passing re-run.
  Submitted exact package `submitted/ppe2_preflight_001/` passed independent
  read-only review (`reviews/ppe2_preflight_001_readonly_review.json`, SHA-256
  `13702f9cef1fca463f6d717016a6599343db8e6c7884abd7762941cfe7b904f8`).
  The source/package manifest hashes are `01fc2c07e5a4efdcf1eb69ba263f84bd69f7cbc66811647e7248603d47e6a0d0`
  and `ccd1114b443f92f2627595837371b8815715406842a4fa905ae05d8596049200`.
  `sbatch --parsable` returned 24975597; `scontrol` immediately confirmed
  `standard`/`chopinsong`/`qual_qos_chopinsong`, four CPUs/leaf,
  two hours/leaf and the four-leaf array. Exact command, resources and log
  paths are in `accounting/ppe2_preflight_001_submission.txt`. Its first
  compute-node gate is old→new→old observation loading; no PPE2 posterior
  inference preceded that gate. Planned work was 1,752 nonproposal vectors;
  execution stopped after 976 and used zero proposals. Current counters are
  10/21 submissions, 4/10 shared retries, provisionally 1,168/30,000
  nonproposal evaluations, and 0/32,768 fixture proposals. Catalog-last
  publication job `24975518` completed `0:0` for parent/batch/extern; exact
  command, ID and terminal accounting are at
  `accounting/observation_publish_001_{submission,terminal}.txt`/`.psv`.
  Immutable observation `release_0003` is published with catalog SHA-256
  `749d3df4dafab255e4ff9f14225f6e3d479969ea3fa6786fd1722973a4aa6a2f`
  and manifest SHA-256 `599b3151e07e8904d3dcdeed698be559186011d97d005772b2f7e5f979474f60`;
  independent published-integrity review passed and is retained at
  `reviews/observation_published_integrity.json`; old→new→old same-process
  loader compatibility and incompatible-combination rejection passed on all
  four failed preflight leaves, with independent result review pending.
  Staged four-site
  observation validator `24975503` completed `0:0` for parent/batch/extern;
  exact scope and terminal accounting are at
  `accounting/observation_validate_001_{submission,terminal}.txt`/`.psv`.
  The validator produced a `pass` report and staged release manifest SHA-256
  `599b3151e07e8904d3dcdeed698be559186011d97d005772b2f7e5f979474f60`.
  Independent staged-result review passed, bound to that exact manifest;
  catalog-last publication package passed independent read-only review and
  live pre-submit gates.
  WU3 preparation retry
  `24975481` completed `0:0` for parent/batch/extern in 66 seconds; exact
  submitted scope and terminal accounting are at
  `accounting/observation_prepare_003_{submission,terminal}.txt`/`.psv`.
  The staged four-site observation and PPE2 uncertainty products have preparation
  `pass` markers; independent staged validation and review are pending.
  WU3 retry `24975471`
  is terminal `FAILED 1:0` for parent/batch after 43 seconds; extern completed.
  Exact scope and three-row accounting are at
  `accounting/observation_prepare_002_{submission,terminal}.txt`/`.psv`.
  Its diagnostic reproduced every approved SOAP benchmark when the 729
  interpolated eligible hours are counted after the 720-hour history exclusion:
  736 full-chronology fills include seven history hours. A narrow benchmark-scope
  correction passed independent read-only review; the failed partial stage is
  preserved at `failed_attempts/observation_prepare_002_partial`. Original WU3 observation
  preparation job `24975461` is terminal `FAILED 1:0` for parent/batch after 1m48s;
  extern completed. Its exact scope and three-row accounting are recorded under
  `accounting/observation_prepare_001_{submission,terminal}.txt`/`.psv`. The
  unchanged SOAP composite expected-count gate rejected; its partial stage was
  preserved at `failed_attempts/observation_prepare_001_partial`, and the staged
  root was recreated empty. No dependent job may run until the discrepancy is
  measured and classified. Controlled local merge commit
  `7659b5f77d062a2f73e6f9c0d284547ba101d57d` has parents `b90c286...` and the exact
  selected source `502c362...`; independent PPE1 regression/result/index reviews passed.
  ABBY/JERC four-thread archives are byte-identical to the pre-merge reference, with zero
  component deltas and passing checkpoint identity rejection. No push occurred. WU2/WU3
  implementation is in progress. Current Iter014 counters are 9/21 submissions,
  4/10 shared retries, 192/30,000 nonproposal evaluations and 0/32,768 fixture
  proposals. Exact retry package review and all live pre-submit gates passed.
  Terminal accounting is complete for all nine submitted jobs. No PPE2
  posterior preflight precedes old→new→old loader compatibility and
  incompatible-combination rejection on a compute node.
  No dependent validator or publication may run before successful preparation.
  Last completed
  iteration: `iter013`.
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
- Current authority: the 2026-12-06 approved Iter014 consolidated runtime contract in
  `iterations/iter014.md`, binding plan SHA-256
  `c3fdf7b8cd9ee4e158b4221056a6d673d0d3a4d1e5e43ee329d18be38d12aea8`.
  One primary writer/operator owns the exact bounded preparation, independent review, compute-node
  preflight, eleven planned and at most ten additional shared submissions, job-scoped monitoring,
  terminal accounting, observation release_0003, one controlled local merge commit and at most
  one local closeout commit. No push, ELM simulation, surrogate retraining or PPE2 production
  calibration is authorized. Next action: prepare and independently review the pre-merge PPE1
  numerical reference package before the first submission.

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
