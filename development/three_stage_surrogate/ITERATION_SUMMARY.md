# Three-Stage Surrogate Iteration Summary

## iter001 - ABBY/JERC data initialization

- Closed: `2026-10-27T05:39:17-07:00`
- Status/work type: `completed` / `data_initialization`
- Objective: initialize and validate reusable ABBY/JERC surrogate input data without training.
- Bounded scope: exact declared parameter design, ABBY/JERC transferred transient pickles and
  spinup targets, 2018--2024 forcing, site surface data, named-variable NetCDF preparation,
  deterministic 819/205 global member split, independent validation, and catalog-last publication.
- Acceptance result: `pass`.
- Decision: publish immutable snapshot `r0001` for ABBY/JERC and proceed only to the planning-only
  Iter002 direct three-stage prototype proposal. No training or fixed-test use occurred.
- Output root:
  `/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/NEON_ppe_vertc/surrogate_input_data`.
- Headline evidence: ABBY and JERC each contain 1,024 members and 61,320 aligned no-leap hours;
  18 named parameter variables; development/fixed-test counts 819/205; validation result
  `VALIDATE_SURROGATE_INPUT_OK`; catalog references snapshot `r0001`.
- Accounting: preflight `24430059`, preparation `24430075`, and validation `24430091` completed
  `0:0`; two rejected preflight submissions were cancelled before execution and terminally
  accounted.
- Summary evidence: `development/three_stage_surrogate/summaries/iter001/`.
- Limitations: two sites only; no models trained; published `/xdisk` data are temporary storage;
  later additions require immutable new artifacts plus a new snapshot revision.
- Campaign-plan amendment recommendation: `none`.
- Next iteration: planning-only Iter002 two-site prototype using development members exclusively;
  fresh consolidated kickoff approval is required.

## iter002 - ABBY/JERC spinup baseline

- Closed: `2026-10-29T05:40:50-07:00`.
- Status/work type: `completed` / `implementation`.
- Objective/result: implement and validate a development-only pooled spinup C/N baseline; `pass`.
- Final baseline: fixed 25-feature schema, separate natural-log-target `(32,)` MLPs, 655/164
  development split, positive physical predictions, and non-release artifact
  `4c42e818e124a2f72ed54635ae02979afeb7ec10518c15be187b8775e6947064`.
- Performance: pooled validation R2 C/N is `0.6704/0.6696` physical and `0.6880/0.6857` log;
  JERC log R2 is `0.5914/0.5901`, with negative pooled physical bias.
- Validation/accounting: flexible 1/7/20/164 prediction, fresh reload, identity, positivity,
  package, fixed-test-exclusion, and corrected-test gates passed. Jobs `24450843`, `24450974`,
  `24451007`, `24453838`, and `24453852` completed `0:0`; failed smoke `24450877` is preserved.
- Decision: `optimization_recommended`; no all-819 fit/prediction, release, GPP/SR work, fixed-test
  use, or push occurred.
- Evidence: `development/three_stage_surrogate/summaries/iter002/`.
- Campaign-plan amendment recommendation: `none`.
- Next direction: planning-only Iter003 bounded spinup-configuration experiment; fresh consolidated
  kickoff approval is required.

## iter003 - ABBY/JERC spinup MLP configuration experiment

- Closed: `2026-10-30T15:15:56-07:00`.
- Status/work type: `completed` / `experiment`.
- Objective/result: select and freeze a spinup MLP configuration from 96 candidates using 20
  shared 655/164 development-only splits; `pass`.
- Decision: freeze candidate 74—`(64,32)`, `tanh`, alpha `10`, L-BFGS, `max_iter=800`, seed
  `42`—for an all-819 development refit and artifact handoff.
- Performance: winner median mean pooled validation log R2 is `0.8910`, versus `0.8015` for the
  Iter002 baseline; paired mean improvement is `+0.07655`; all four site/target median deltas are
  positive. Its 27 convergence warnings are nonfatal but remain explicit release evidence.
- Validation/accounting: all 96 production leaves, preflight `24472427`, smoke `24472428`,
  aggregation `24475235`, and independent validation `24475275` completed `0:0`; both aggregation
  and validation selected candidate 74; no retries occurred.
- Boundary/evidence: no fixed-test access, all-819 fit, or model artifact; compact evidence is in
  `development/three_stage_surrogate/summaries/iter003/` and full ranking/logs remain under the
  external run root.
- Campaign-plan amendment recommendation: `none`.
- Next direction: planning-only Iter004 frozen all-819 development refit, artifact publication, and
  predicted-C/N handoff; fresh consolidated kickoff approval is required.

## iter004 - ABBY/JERC spinup robustness and release

- Closed: `2026-10-31T04:59:22-07:00`.
- Status/work type: `completed` / `implementation`.
- Objective/result: characterize frozen candidate 74 on fresh development-only splits, publish its
  surrogate-error component, refit on all 819 development members, and release its artifact plus
  predicted-C/N GPP handoff; `pass`.
- Robustness: 20 synchronized 655/164 splits; 6,560 paired observations; 168 metric rows; 22/40
  nonfatal convergence warnings. Cross-repetition log R2 is ABBY C/N `0.8931/0.8899` and JERC C/N
  `0.8053/0.8011`; full distributions and quantiles are retained.
- Uncertainty: member-balanced `1/k`, normalized, population-`ddof=0` site-specific paired log-error
  products passed finite/symmetry/PSD gates. C/N correlations are `0.9775` for ABBY and `0.9883`
  for JERC; minimum covariance eigenvalues are `0.00298/0.00287`.
- Release: artifact `9abb342d...a809`; 819-member predicted-C/N handoff `9e2d5be4...fdb5`;
  independently validated 14-file manifest `69f840f7...f2dc`; fixed-test access false.
- Publication: stable catalog-last `release_0001` under
  `/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/NEON_ppe_vertc/surrogate_products/spinup_abby_jerc`.
  Run and release copies are distinct but share temporary unbacked `/xdisk` and are not backups.
- Accounting: preflight `24479223`, successful robustness `24480121`, uncertainty `24480153`,
  release fit `24480174`, and validation `24480199` completed `0:0`. Failed robustness attempt
  `24479279` stopped before fitting; its non-scientific indexing correction and exact provenance
  passed independent re-review.
- Boundary/evidence: no fixed-test, GPP/SR fitting, full-chain robustness, observation, likelihood,
  MCMC, or push. Compact evidence is in `development/three_stage_surrogate/summaries/iter004/`.
- Campaign-plan amendment recommendation: `none`.
- Next direction: planning-only Iter005 GPP input/inference-interface materialization, stopping
  before GPP fitting; fresh consolidated kickoff approval is required.

## iter005 - ABBY/JERC fixed-upstream GPP baseline

- Closed: `2026-10-31T22:17:39-07:00`.
- Status/work type: `completed` / `implementation`.
- Objective/result: implement, fit, and independently validate one hourly-trained ABBY/JERC GPP
  baseline using the first 655 development members for fitting and the remaining 164 for
  validation; `pass` under the user-approved batch-aware reload contract.
- Model/scope: fixed 43-feature `(128,)` ReLU/Adam MLP, physical-target standardization, 29
  iterations, zero convergence warnings, 100,442,160 total rows, zero fixed-test access, and zero
  spinup execution. Validation is `fixed_upstream_gpp_stage` because published predicted C/N is
  in-sample upstream input for all 819 development members.
- Validation performance: pooled hourly R2/RMSE/MAE/bias is
  `0.911104/4.025672/2.151374/0.087570`; pooled daily is
  `0.860052/2.366163/1.393406/0.087570`. ABBY/JERC hourly validation R2 is
  `0.918870/0.904396`; daily is `0.886994/0.819122`. Full train/validation hourly/daily metrics are
  recorded in `development/three_stage_surrogate/summaries/iter005/summary.md`.
- Artifact/evidence: artifact `09820737...c31b`, predictions `74b2b133...4024`, metrics
  `5b7a40bf...172d`; revised validation `24488737` replayed three original chunks within unchanged
  `1e-6`, verified finite exact same-batch repeatability for 1/7/1,000 rows, and independently
  matched all 12 metric rows.
- Accounting: preparation `24485863`, smoke `24485909`, baseline `24485952`, and revised validation
  `24488737` completed `0:0`. Failed validation jobs `24488350`, `24488401`, `24488434`, and
  `24488468` are preserved and classified; they exposed float32 cross-batch sensitivity, leading to
  the user-approved batch-aware replay contract.
- Decision: `freeze_baseline`; perform fixed-configuration robustness next and reconsider
  optimization only if robustness evidence is poor.
- Limitations: two sites, one split, fixed in-sample upstream C/N, temporary unbacked storage, and
  no fixed-test, repeated robustness, all-819 GPP release, SR, full-chain, observational,
  likelihood, or posterior evidence.
- Campaign-plan amendment recommendation: `none`.
- Next direction: planning-only Iter006 20-repeat fixed-upstream GPP robustness; fresh consolidated
  kickoff approval is required.

## iter006 - ABBY/JERC fixed-upstream GPP robustness

- Closed: `2026-11-01T04:58:32-07:00`.
- Status/work type: `completed` / `implementation`.
- Objective/result: test the frozen Iter005 GPP configuration on 20 balanced 655/164
  development-member splits and conditionally release only on immutable gate pass; `fail`.
- Robustness: all 20 fits and reload validators passed with zero convergence warnings, complete
  coverage, and no fixed-test access, but R2 q10 and RMSE q90 failed for ABBY/JERC at both hourly
  and daily resolution. Bias ceilings passed.
- Gate evidence: ABBY hourly/daily R2 q10 is `0.7084/0.1937` and RMSE q90 is `7.0410/6.0718`;
  JERC hourly/daily R2 q10 is `0.7560/0.0288` and RMSE q90 is `7.2607/5.9397`.
- Uncertainty: independently validated 240-row metric table, 84-row uncertainty table, and compact
  four-field `gpp_uncertainty.nc`; member-balanced hourly RMSE is `5.3187` ABBY and `5.8212` JERC.
- Decision: `optimization_required`. Preserve diagnostic products only; no all-819 GPP fit,
  artifact, predicted-GPP SR handoff, stable release, catalog, or push occurred.
- Accounting: prepare `24489883`, smoke `24489912`, all 20 robustness leaves under `24489937`,
  and final aggregate validation `24491301` completed `0:0`. Failed validator attempts `24491172`
  and `24491252` are preserved; two user-approved numerical-validation corrections were
  independently re-reviewed.
- Boundary/evidence: fixed published C/N is in-sample upstream, so claims are GPP-stage
  conditional. Compact evidence is in `development/three_stage_surrogate/summaries/iter006/` and
  full diagnostic products remain under the external Iter006 run root.
- Campaign-plan amendment recommendation: `none`.
- Next state: explicit terminal declaration; any GPP configuration-optimization iteration requires
  a separate planning discussion and consolidated kickoff approval.

## iter007 - ABBY/JERC pooled GPP MLP configuration experiment

- Closed: `2026-11-02T22:28:22-07:00`.
- Status/work type: `completed` / `experiment`.
- Objective/result: select the best pooled ABBY/JERC GPP MLP configuration from a locked
  24-candidate matrix using development-only evidence; `pass`.
- Decision: `configuration_selected_gate_pass`. Freeze candidate 21—`(64,32)`, `tanh`, alpha
  `1e-4`, otherwise frozen Adam controls—for separately approved fresh robustness.
- Evidence: 24 candidates completed eight screening fits; finalists `[18,21,19,2,8,13]` completed
  all 20 fits; 120 selected leaves and 480 pooled metric rows passed independent validation and
  review. Final order is `21,18,19,2,8,13`; candidate 18 also passed but lost the worst-margin
  tie-break.
- Gate: candidate 21 hourly R2 q10/RMSE q90/median absolute bias is
  `0.904205/4.260999/0.135299`; daily is `0.829424/2.675357/0.135299`; every pooled threshold
  passes.
- Accounting: jobs `24494841`, `24494873`, all 192 leaves under `24494900`, `24506893`, all 72
  leaves under `24507062`, and `24512103` completed `0:0`. One redundant dependency submission
  was rejected before a job ID and retried unchanged; no workload failure or cancellation.
- Boundary/evidence: no fixed-test use, all-819 GPP fit, artifact, uncertainty/SR handoff, stable
  release, catalog, or push. Compact evidence is in
  `development/three_stage_surrogate/summaries/iter007/`; evidence remains fixed-upstream-stage.
- Limitations: two sites, pooled masking, fixed in-sample upstream C/N, reused selection splits,
  finite matrix, temporary unbacked storage, and no fresh-split release-qualified robustness.
- Campaign-plan amendment recommendation: `none`.
- Next direction: planning-only Iter008 fresh robustness of candidate 21 on 20 new balanced splits;
  fresh consolidated kickoff approval is required and no runtime authority is granted.

## iter008 - ABBY/JERC GPP robustness and release

- Closed: `2026-11-04T01:12:26-07:00`.
- Status/work type: `completed` / `implementation`.
- Objective/result: characterize candidate 21 on 20 fresh balanced development splits, publish
  descriptive uncertainty, fit all 819 development members, and release the GPP artifact plus
  predicted-GPP downstream handoff; `pass`.
- Decision: `gpp_release_published`. Stable catalog-last `release_0001` contains artifact
  `67214897...8ec9`, handoff `c905fc60...98bb`, and release manifest `57cc18b0...70d1`.
- Evidence: all 20 robustness fits/reloads passed with zero warnings and fixed-test access false;
  240 metric rows and 84 uncertainty rows passed independent aggregation. Descriptive ABBY/JERC
  hourly R2 q10 is `0.908730/0.909111`; daily is `0.873134/0.811444`.
- Correction: failed final `24523438` exposed scaler replay dtype order. Reviewed diagnostics
  localized the interface defect; the correction mirrors scikit-learn float32 statistic casting.
  Corrected final `24523529` passed all 100,442,160 predictions without changing science content.
- Accounting: `24512852`, all leaves under `24513943`, `24520151`, `24523514`, and `24523529`
  completed `0:0`; failed jobs `24523438` and `24523491` are preserved and classified.
- Boundary/evidence: no fixed-test or SR fitting; upstream C/N and all-819 release predictions are
  in-sample; metrics are repeated-split descriptive rather than a release gate. Compact evidence
  is in `development/three_stage_surrogate/summaries/iter008/`.
- Limitations: two sites, fixed in-sample upstream C/N, temporary unbacked `/xdisk`, and no
  full-chain uncertainty, observations, likelihood, MCMC, or push.
- Campaign-plan amendment recommendation: `none`.
- Next state: explicit terminal declaration. No next iteration is authorized; downstream SR or
  later work requires a separate planning discussion and consolidated kickoff approval.

## iter009 - ABBY/JERC SR implementation and configuration selection

- Closed: `2026-11-06T02:35:17-07:00`.
- Status/work type: `completed` / `implementation`.
- Objective/result: implement the fixed-upstream pooled hourly SR stage and select a configuration
  from the locked 24-candidate development-only design; `pass`.
- Decision: `sr_configuration_selected`. Freeze candidate 21: `(64,32)`, `tanh`, alpha `1e-4`,
  with the frozen Adam controls; no all-819 fit or release is authorized.
- Evidence: Unit1 passed the 44-feature physical-SR interface and raw-cache gates; all 192 screen
  and 72 finalist leaves completed `0:0` with zero production warnings and no fixed-test access.
  Fresh final validation recomputed 240 rows and reproduced candidate 21.
- Ranking: candidate 21 achieved worst/mean ordinal scores `1.0/1.0`; hourly R2 q10/RMSE q90/
  median absolute bias was `0.736201/1.119896/0.027569`, and daily was
  `0.737210/1.098576/0.027569`. No absolute performance gate was applied.
- Accounting: `24524508`, array `24524587`, array `24536618`, and `24548424` completed `0:0`;
  no retry submission was consumed. Pre-submission review blocks were corrected before execution.
- Boundary/evidence: fixed upstream C/N and GPP are in-sample; no fixed-test, all-819 SR fit,
  uncertainty, release, catalog, likelihood/MCMC, or push. Compact evidence is in
  `development/three_stage_surrogate/summaries/iter009/`.
- Campaign-plan amendment recommendation: `none`.
- Next state: explicit terminal declaration. No next iteration is authorized; later SR robustness,
  release, fixed-test evaluation, or downstream work requires separate planning and approval.

## iter010 - ABBY/JERC SR configuration refinement

- Closed: `2026-11-10T01:04:21-07:00`.
- Status/work type: `completed` / `experiment`.
- Objective/result: refine the Iter009 SR configuration using a locked 33-candidate matrix and 20
  fresh development-only splits; `pass`.
- Decision: `sr_refined_configuration_selected`. Freeze candidate 19—`(96,48)`, `tanh`, alpha
  `1.0`, otherwise frozen Adam controls—for separately approved later work.
- Evidence: 264 screen and 72 finalist leaves passed technical and scope gates; finalists
  `[0,23,19,26,11,15]` ranked `19,23,15,26,11,0`. Fresh validation recomputed 240 rows and
  reproduced candidate 19.
- Gate: candidate 19 improved all 6/6 components over control, with no both-worse resolution.
  Hourly R2 q10/RMSE q90/median absolute bias is `0.773460/1.025263/0.035658`; daily is
  `0.790604/0.967047/0.035658`.
- Accounting: Unit1 `24578833` failed before substantive work; corrected Unit1 `24578853`, screen
  array `24579541`, finalist array `24590678`, and final `24595272` completed `0:0`.
- Boundary/evidence: fixed upstream C/N and GPP are in-sample; no fixed-test, all-819 SR fit,
  uncertainty, release, catalog, likelihood/MCMC, or push. Compact evidence is in
  `development/three_stage_surrogate/summaries/iter010/`.
- Campaign-plan amendment recommendation: `none`.
- Next state: explicit terminal declaration. No next iteration is authorized; later SR robustness,
  release, fixed-test evaluation, or downstream work requires separate planning and approval.

## iter011 - Focused SR capacity versus regularization experiment

- Closed: `2026-11-11T18:37:48-07:00`.
- Status/work type: `completed` / `experiment`.
- Objective/result: compare five locked SR capacity/regularization configurations on 20 new matched
  development-only splits; `pass`.
- Decision: `sr_capacity_regularization_configuration_selected`. Select B—`(96,48)`, `tanh`,
  alpha `0.01`, otherwise frozen Iter010 Adam controls—as a development candidate for separately
  approved fresh robustness; no release is authorized.
- Evidence: all 100 production fits passed. Mean pooled daily validation RMSE ranks B, D, C, A, E
  at `0.7692`, `0.7961`, `0.8640`, `0.8657`, `0.8895`; fresh validation recomputed 600 rows.
- Effects: weaker regularization is supported by B/A (18/20 RMSE wins) and D/C (16/20); capacity
  is not supported because C/A is nearly neutral and D loses to B. Alpha `0.1` is non-monotonic.
- Diagnostics: B improves mean daily RMSE at both ABBY and JERC versus A and D, with no site-cost
  flag, but has larger train-validation gaps and greater split variability than A/C.
- Accounting: Unit1 `24607609` failed pre-substantively and corrected `24607628` completed `0:0`;
  array `24607646_0-99` completed `0:0`; final `24617562` failed at a Matplotlib keyword and the
  exactly corrected final `24617685` completed `0:0`. Both corrections had independent re-review.
- Boundary/evidence: fixed predicted upstream C/N and GPP, two sites, and development-only splits;
  no fixed-test, all-819 SR fit, uncertainty, release, catalog, likelihood/MCMC, or push.
- Campaign-plan amendment recommendation: `none`.
- Next state: explicit terminal declaration. No next iteration is authorized; fresh B robustness
  requires a separate planning discussion and consolidated kickoff approval.

## iter012 - SR surrogate GPP-input ablation

- Closed: `2026-11-12T15:37:51-07:00`.
- Status/work type: `completed` / `experiment`.
- Objective/result: test SR dependence on same-hour GPP using no-GPP A, published predicted-GPP B,
  and true-ELM-GPP diagnostic C with the frozen `(96,48)` tanh alpha `0.01` model; `pass`.
- Decision: `deployable_arm_B_selected`. Retain B and its predicted-GPP dependency; C remains
  non-deployable and is not a mathematical upper bound.
- Primary evidence: mean pooled daily validation RMSE is A/B/C
  `0.835770/0.771187/0.751254`. B versus A improves by `7.727%`, median absolute improvement
  `0.052538`, with `19/20` wins and no meaningful site deterioration.
- Diagnostic evidence: C versus B improves only `2.585%`, median `0.017654`, with `12/20`
  wins, failing the frozen 5%/14-win threshold. C versus A improves `10.112%` with `19/20`
  wins, so GPP carries useful information but remaining GPP error is not a substantial limiter.
- Sites: daily RMSE A/B/C is `0.607712/0.562874/0.558255` at ABBY and
  `1.010602/0.931282/0.901905` at JERC. B loses to A on only `5/20` and `2/20` site splits.
- Accounting: Unit1 `24618587` and `24621652` failed pre-substantively; corrected Unit1
  `24623717`, all 60 leaves under `24623755`, and final `24630916` completed `0:0`.
  Independent validation reproduced all 360 validation rows and the decision.
- Boundary/evidence: fixed-upstream, two-site, development-only validation; no fixed-test,
  upstream retraining, cross-fitting, all-819 SR fit, release, architecture change, performance
  gate, MCMC change, or push. Compact evidence is in
  `development/three_stage_surrogate/summaries/iter012/`.
- Campaign-plan amendment recommendation: `none`.
- Next state: explicit terminal declaration. No next iteration is authorized; separately approved
  fresh SR robustness is recommended instead of another GPP-input or architecture experiment.

## iter013 - ABBY/JERC SR robustness and release

- Closed: `2026-11-16T08:18:45-07:00`.
- Status/work type: `completed` / `implementation`.
- Objective/result: characterize frozen Iter012 arm B on 20 fresh fixed-upstream development
  splits, publish descriptive uncertainty, fit all 819 development members, and publish validated
  SR `release_0001`; `pass`.
- Decision: `sr_release_published`; artifact `8dd06c29...3fb2`, 819-member handoff
  `3704cab6...d3a1`, and 17-file release manifest `3a3d3faf...ed4c` passed complete scaled/raw
  replay and catalog-last publication.
- Robustness: pooled validation hourly/daily mean R2 `0.839425/0.845276`, mean RMSE
  `0.832632/0.800984`, and mean bias `0.024049/0.024049`. The release retains all ABBY, JERC,
  pooled, hourly/daily metrics, residual quantiles, gaps, and 84 uncertainty rows.
- Boundary: `fixed_upstream_sr_stage`, not end-to-end uncertainty; no performance gate, fixed-test
  access, upstream retraining, full-chain robustness, coupled inference, MCMC, or push.
- Publication: stable catalog-last `sr_abby_jerc/release_0001`; exact published spinup and GPP
  release/handoff identities; 100,442,160 finite all-development predictions.
- Accounting: `24666357`, all 20 tasks under `24666388`, `24667839`, `24667881`, and `24668984`
  completed `0:0`; no retry or cancellation occurred.
- Evidence: `development/three_stage_surrogate/summaries/iter013/`.
- Limitations: two sites, overlapping repeated validation sets, fixed in-sample upstream features,
  in-sample release predictions, and temporary unbacked `/xdisk` storage.
- Campaign-plan amendment recommendation: `none`.
- Next direction: explicit terminal declaration; no next iteration is proposed or authorized.

## iter014 - ABBY/JERC coupled inference engine and diagnostics

- Closed: `2026-11-17T15:21:18-07:00`.
- Status/work type: `completed` / `integration`.
- Objective/result: implement and validate the frozen spinup -> GPP -> SR engine and four
  development-only scientific diagnostics without fitting any model; `pass`.
- Decision: `three_stage_inference_ready_for_robustness`; the callable engine passed exact schema,
  provenance, validation, bounded handoff replay, strict direct/chunk, and serialization gates.
- Integration: nine locked development members, ABBY/JERC, and early/middle/late 48-hour windows;
  counts C/N `18/18`, GPP/SR `2592/2592`; maximum handoff differences C `2.037268e-10`, N
  `1.818989e-11`, GPP `5.340576e-05`, SR `4.768372e-06`.
- Diagnostics: exact all-development descriptive metrics, pooled/ABBY/JERC density parity,
  GPP-SR joint density/Pearson structure, and paired locked-bin conditional summaries with separate
  night/near-zero accounting; four figures passed independent visual and numerical validation.
- Accounting: preflight `24678619`, `24678718`, `24678814` failed and `24678875` passed;
  integration `24678937`, `24680350` failed and `24680395` passed; diagnostics `24680459` and
  `24680504` and final `24691748` completed `0:0`. Every failure is classified; no cancellation.
- Boundary: no training, fixed-test access, full-819 engine chain, full-chain robustness or
  uncertainty, release edit, extra site, MCMC, plan amendment, or push.
- Evidence: `development/three_stage_surrogate/summaries/iter014/`.
- Limitations: two sites; frozen in-sample development releases; diagnostics are descriptive, not
  causal confirmation, held-out end-to-end performance, or full-chain uncertainty; temporary
  unbacked `/xdisk` storage.
- Campaign-plan amendment recommendation: `none`.
- Next direction: explicit terminal declaration; no next iteration is proposed or authorized.

## iter015 - ABBY/JERC full-chain robustness with hard-zero GPP

- Closed: `2026-11-19T03:42:13-07:00`.
- Status/work type: `completed` / `experiment`.
- Objective/result: train and evaluate 20 synchronized fold-specific ABBY/JERC spinup -> GPP ->
  SR chains with physical-unit `hard_zero_v1`; `pass`.
- Decision: `full_chain_robustness_characterized`; publish the validated development-only
  robustness and uncertainty handoff. No all-development refit or release is authorized.
- Performance: pooled held-out mean GPP hourly/daily R2 `0.929685/0.897078` and RMSE
  `3.668057/2.063302`; SR hourly/daily R2 `0.802874/0.808664` and RMSE
  `0.919953/0.887979`. No performance threshold was applied.
- Gate: mean pooled hourly/daily gated-minus-raw R2 `+0.004582/+0.011979` and
  raw-minus-gated RMSE `+0.115088/+0.111132`; some daily split comparisons are slightly negative.
- Uncertainty: equal-member pooled C/N--GPP, C/N--SR, and GPP--SR error correlations are
  `0.468836/0.530589/0.769234`; exactly three approved figures and the complete covariance,
  propagation, gate, gap, depth, and joint-density products passed final validation.
- Accounting: jobs `24700507`, `24700675`, all 19 leaves under `24711922`, `24717714`, and
  `24717815` completed `0:0` without retry or cancellation. Twenty-three non-failing spinup
  max-iteration warnings were retained; GPP/SR had none.
- Boundary/evidence: ABBY/JERC development-only repeated held-out predictions; no fixed-test,
  all-development fit, tuning, cross-fitting, release edit, MCMC change, plan amendment, or push.
  Compact evidence is in `development/three_stage_surrogate/summaries/iter015/`.
- Campaign-plan amendment recommendation: `none`.
- Next state: Iter015 is terminal. No next iteration is proposed or authorized.

## iter016 - frozen all-development coupled release and fixed test

- Closed: `2026-11-20T15:31:57-07:00`.
- Status/work type: `completed` / `release`.
- Objective/result: refit the frozen ABBY/JERC chain on all 819 development members, evaluate once
  on the 205 fixed-test members, and publish the versioned coupled bundle; `pass`.
- Decision: `coupled_release_published`; stable catalog-last `three_stage_abby_jerc/release_0001`
  contains 26 payloads, manifest `4bdc91e2...543a`, and catalog `89a636b9...85da`.
- Fixed test: pooled physical C/N R2 `0.841217/0.846365`, log C/N R2 `0.857511/0.857951`,
  GPP hourly/daily R2 `0.925137/0.887714`, and SR hourly/daily R2 `0.831429/0.837068`.
  No performance threshold or post-hoc tuning was applied.
- Gate/limitation: `hard_zero_v1` improves pooled hourly GPP R2 `0.923012 -> 0.925137`.
  Separately, 128,246 SR values (`0.5101%`) are negative, minimum `-2.2393017 gC/m^2/day`;
  this is disclosed without adding an unapproved SR gate.
- Integrity: fitting/scaling used only 819 development members; fixed-test inference was target-free
  and evaluation separate; direct/chunk replay, exact physical GPP gating, byte-identical staging/
  stable publication, historical-release immutability, and Iter015 uncertainty linkage passed.
- Accounting: `24725402`, `24729103`, `24729214`, `24729323`, and `24740188` completed `0:0`;
  refit `24725445` failed after substantive outputs and was accepted without refit by the approved
  validation-only recovery. Every job is terminal and independently reviewed.
- Evidence: `development/three_stage_surrogate/summaries/iter016/`.
- Limitations: two sites; direct in-sample upstream fitting; one campaign fixed test; development-
  only empirical uncertainty; temporary unbacked `/xdisk` storage.
- Campaign-plan amendment recommendation: `none`.
- Next direction: Iter016 is terminal. No next iteration is proposed or authorized.

## iter017 - generalized surrogate configuration and MCMC compatibility handoff

- Closed: `2026-11-30T15:47:29-07:00`; status/work type `completed` / `implementation`.
- Objective/result: generalize the active preparation, direct sequential fit, evaluation,
  release and inference paths for configured site/time/member campaigns while preserving
  PPE1 behavior; `pass`.
- Decision: `generalized_implementation_validated`. The separately approved prospective
  campaign-plan amendment has SHA-256 `5d2ef1572cf7d3643fa270ad8f65e10820eba70b44a59215046c35c918c5e2d5`;
  completed historical records were preserved.
- PPE1 parity: 45 comparisons across ABBY/JERC, two held-out members, two 48-hour windows,
  five outputs and the production CLI had zero failures and zero maximum absolute difference
  at fixed `rtol=atol=1e-6`; exact snapshot, release, artifact and fixed-test oracle hashes
  passed.
- Four-site technical fixture: ABBY/JERC/OSBS/SOAP had separate 48/72/96/120-hour selected
  periods after five-year no-leap climatology prefixes. Two bounded development-only 4/2
  repetitions, preparation/reload, 24-row validation reports, serialized inference, release
  inventory, production CLI, GPP gate, target-free provenance, and 22 negative cases passed.
- Independent read-only reviews passed for package, preflight, parity, fixture and MCMC handoff.
  Runtime source manifest `926b06a5619ad876c005180e835c80d3d366ab53f23e7e3b920c733e206a9121`.
  Compact evidence and implementation-profile handoff are in `summaries/iter017/`.
- Accounting: jobs `24872456`, `24872514`, `24872547` all completed `0:0`; no retry or
  cancellation. External root uses 26,411,611 bytes, below the approved caps.
- Boundary: technical validation only; no production PPE2 preparation or refit, robustness,
  MCMC merge/change/run, historical release edit, push, or Iter018 authority. PPE2 conditional
  `k_s4` and MCMC PPE1-only prior/release/observation-time restrictions remain separate.
- Campaign-plan amendment recommendation: `none` beyond the approved prospective revision.
  Iter017 is terminal. Production PPE2 preparation may be proposed as Iter018 only through
  a fresh consolidated package and approval.

## iter018 - generalized surrogate hardening and resource characterization

- Status/work type `completed` / `implementation`; objective: harden v2 scientific input,
  artifact/configuration binding, bounded memory, and MCMC-facing prediction while preserving
  PPE1 behavior; result `pass`, decision `generalized_hardening_validated`.
- The separate durable campaign-plan consolidation was completed before locking Iter018 SHA-256
  `4c1856e1ec9979b6ecb95f27e26f1717b0c8617c0f504410617f696d875b9ec0`;
  alignment `aligned`, deviation `none`; historical iteration identities remain unchanged.
- Four-site fixture scanned 4,037,548 scientific values, passed 22 prior and 12 new negative
  cases, and matched 20/20 array predictions at `member_chunk=16`. PPE1 oracle reproduced
  the exact Iter017 report hash: 45/45 comparisons, zero maximum difference at fixed
  `rtol=atol=1e-6`; a 16-member array extension matched all five outputs.
- Bounded 2M/16M fixture-derived GPP/SR benchmark used at most two MLP iterations;
  batch MaxRSS `7581868K`, 2.88 GB peak scratch. Resource recommendations in
  `summaries/iter018/resource_characterization.md` combine these observations with
  Iter015/016 accounting; baseline and each robustness leaf 32 CPU/160 GB/24 h/100 GiB
  scratch, `%4` only with 640 GB/400 GiB aggregate capacity; all-development refit
  40/200/24 h/100 GiB. Allocated CPU counts mainly obtain Puma memory; effective fitting
  used about one CPU. Full-convergence and production-row scaling remain unmeasured.
- Independent package, fixture, parity, benchmark, resource and MCMC handoff reviews cleared
  the gates with benchmark limitations recorded. Reviewed source manifest
  `66074f4034dbcb691afb5fc6639ec10382611509bcd0e1aec622a5fa100573bf`.
  Additive MCMC profile and preserved PPE1 release identities are in `summaries/iter018/`.
- Jobs `24887259`, `24887289`, `24887363`, and `24887402` all completed `0:0` with
  parent/batch/extern accounting; no retry or cancellation. No production PPE2 work,
  stable release publication, MCMC merge/change/run, historical release change, push or next runtime was
  authorized. The technical fixture does not establish production PPE2 skill.
- Campaign-plan amendment recommendation: `none` after the separately completed revision.
  Iter018 is terminal; no subsequent iteration is proposed or authorized.

## iter019 - four-site PPE2 data initialization and snapshot publication

- Status/work type `completed` / `data_initialization`; result `pass`; decision `ppe2_four_site_snapshot_validated`. Campaign plan SHA-256 `4c1856e1ec9979b6ecb95f27e26f1717b0c8617c0f504410617f696d875b9ec0`, alignment `aligned`, deviation and amendment `none`.
- ABBY/JERC/OSBS/SOAP each have 1,024 eligible PPE2 members and independently resolved no-leap 61,320-hour source axes with complete-day model window `[720,61320)` (60,600 hours). Four-site `H=242400` gives 158,772,000 training rows for 655 members, 39,753,600 validation rows for 164, 198,525,600 all-development rows for 819, and 49,692,000 fixed-test structural rows for 205.
- Original monthly forcing records/timestamps, portable auxiliary C/N files, ordered 18-parameter matrix and explicit member mapping were retained. Source-to-prepared checks passed; complete v2 scientific scan covered 504,077,036 values. Low positive stock members passed simulation-quality and restart reconstruction checks without a NEON-distance filter. Fixed-test targets were not used for fitting, selection, uncertainty or performance evaluation.
- Published immutable PPE2 catalog and snapshot `r0001` SHA-256 `469bd37871f1ba88bf74b7fd670291c8645548b1cbec550017d63f339cbcd334`; scientific scan SHA-256 `27f3bcf5ee5275887ed8a4f16f1a15c2868e2d48c401235b85a71f85e06a6b9f`. Distinct PPE2 split SHA-256 `27ac2e43bc531b73359233a56c5cc57a139531626db17f2b3247c50381216936` binds matrix `fc552490...` while retaining deterministic 819/205 member IDs. Generalized reader reload passed. PPE1 snapshot/releases remain unchanged.
- Independent read-only review passed with the documented limitation that original ELM history files and their raw flux unit attributes were not transferred to Puma; locked postprocessing provenance and pickles support the inherited units. Jobs `24888738` and `24888890` failed on diagnosed preflight and metadata-contract errors; `24888767`, `24888812`, and `24889200` completed `0:0`. All five were terminally reconciled; one minimal preflight and one shared operational retry were used, no cancellation.
- [Resource estimates](summaries/iter019/resource_estimate.md) use actual site windows and successful validation accounting; future fitting shapes/concurrency remain provisional. Published and retained run roots are each below 16 GiB. No training, robustness, search, fixed-test performance evaluation, release, MCMC integration, push or next runtime. Iter019 is terminal; a new kickoff is required for future work. Four-record validator and one authorized local no-push closeout commit record the result.

## iter020 - four-site PPE2 full-chain baseline and production resources

- Status/work type `completed` / `experiment`; result `pass`; decision `four_site_ppe2_baseline_characterized`. Campaign plan SHA-256 `4c1856e1ec9979b6ecb95f27e26f1717b0c8617c0f504410617f696d875b9ec0`, alignment `aligned`, amendment `none`.
- Locked PPE2 `r0001` snapshot, distinct global split and exact Iter015 split-0 655/164 development members. ABBY/JERC/OSBS/SOAP used `[720,61320)`, full antecedent forcing, 158,772,000 training and 39,753,600 held-out hourly rows per flux stage. Frozen 25/43/44 features, train-only scalers, direct predicted upstream inputs and physical `hard_zero_v1` GPP gate were preserved; no 205-member fixed-test performance access.
- Pooled validation physical C/N R² 0.824/0.854 and log R² 0.522/0.544. Pooled low-stock physical R² -5.098/-6.024 for C/N on 30 members/target; positive low-stock bias recurred at all sites. Pooled hourly/daily GPP R² 0.931/0.910 and SR R² 0.822/0.829; SOAP/ABBY hourly SR R² 0.579/0.639. Exact GPP gate clipped 16,343,157 hourly negatives; negative SR remained at 270,185 hourly rows (0.680%). All site/pool metrics, residual quantiles, four NetCDF prediction/truth/residual files, parity and joint figures are retained.
- Independent metric replay passed 1084 fields at `rtol=atol=1e-6`, and read-only fit/evaluation reviewers passed with concerns. Fit job `24890246` completed in 12:29:59, MaxRSS `68100260K`, peak allocated scratch 29,214,064,640 bytes; GPP 75 and SR 24 optimizer iterations. Both spinup C/N models reached the frozen 800-iteration limit with warnings. Evaluation `24906585` completed in 6:29, MaxRSS `3155712K`; [resource characterization](summaries/iter020/resource_characterization.md) refines future allocation guidance.
- Failed preflight `24890064` and approved corrected retry `24890206` are preserved; all four submissions have terminal parent/batch/extern accounting, one of eight retries used, no cancellation. Technical/provenance/scope/resource gates passed with no absolute performance threshold or post-result tuning. [Compact summary](summaries/iter020/summary.md) and the external run root retain hashes and evidence.
- Low-stock C/N errors, spinup warnings and weaker SOAP/ABBY SR support a separately approved, predeclared optimization experiment before unchanged 20-fold robustness. One split is not release-qualified uncertainty. No all-development refit, fixed-test evaluation, release, MCMC integration, historical edit, push, merge or subsequent runtime authority. Iter020 is terminal after four-record validation and one scoped local no-push commit.

## iter021 - four-site PPE2 spinup configuration screen and frozen SR attribution

- Closed `2026-12-02T00:08:24-07:00`; status/work type `completed` / `experiment`; acceptance `pass`, screen result `no_winner`, decision `iter021_screen_no_winner_baseline_retained`. Campaign plan SHA-256 `4c1856e1ec9979b6ecb95f27e26f1717b0c8617c0f504410617f696d875b9ec0`, alignment `aligned`, amendment `none`.
- Immutable Iter019 PPE2 `r0001` snapshot and global 819/205 split, exact first five synchronized Iter015 655/164 development splits, and Iter020 four-site `[720,61320)` evidence were reused. Twenty-four tanh/L-BFGS spinup configurations gave 120 paired C/N fits. Training-only site/target fifth-percentile low-stock thresholds and locked pooled/log, bias, physical and site no-regression gates were independently checked. The 205 fixed-test members were excluded from fitting, selection, performance and uncertainty.
- No configuration qualified. Iter020 baseline ID 12 `(64,32)`, alpha 10, 800 iterations scored `0.591187` pooled log RMSE and `1.814428` low-stock log RMSE. IDs 14/15 achieved the best primary `0.553332` but worsened low-stock bias and physical C/N; ID 2 achieved the best low-stock `1.668760` but failed carbon bias and site gates. Convergence warnings were recorded without automatic rejection. All 24 candidate ranks/reasons, 120 split scores and member-level site predictions are retained.
- Frozen Iter020 A-D SR paths exactly replayed case A and substituted ELM C/N, gated ELM GPP, or both only in B/C/D. Pooled hourly SR RMSE A/B/C/D `0.907049/0.626083/0.873532/0.606218`; ABBY `0.841374/0.463378/0.807238/0.453355`; SOAP `0.640023/0.446998/0.621932/0.440204`. Independent validation passed 40 site/pooled hourly/daily rows and 600 fields. No ELM GPP truth was negative. The larger B improvement suggests a strong C/N-related descriptive pathway, with shifted diagnostic inputs and non-additive effects; it is neither causal decomposition nor deployment uncertainty.
- The user chose close after reviewing the no-winner checkpoint. Iter020 spinup ID 12 remains retained; conditional CPU benchmark, matched full-chain fit and evaluation were skipped. No full-chain comparison, 20-fold robustness, all-development refit, fixed-test performance, stable release or MCMC integration. The [compact summary](summaries/iter021/summary.md), [resource characterization](summaries/iter021/resource_characterization.md), and [report](iterations/iter021.md) retain exact evidence and the external root. Four job scopes `24910285`, `24910363_[0-23]`, `24910882`, `24911004` completed `0:0` with all steps terminal; no active job, retry or cancellation. Independent read-only reviews and four-record closeout validation passed. One scoped local no-push commit closes Iter021; no next runtime is proposed or authorized.

## iter022 - final four-site PPE2 spinup selection and hourly-thread benchmark

- Status/work type `completed` / `experiment`; result `pass`; decision `final_ppe2_spinup_configuration_selected`. Campaign plan SHA `4c1856e1ec9979b6ecb95f27e26f1717b0c8617c0f504410617f696d875b9ec0`, aligned, amendment none. Immutable PPE2 `r0001` inputs, first five synchronized 655/164 development splits and four sites ABBY/JERC/OSBS/SOAP were used; 205 fixed-test members excluded.
- Thirty exact configurations and 150 paired C/N split fits completed; four historical overlaps were rerun because Iter021 lacked installed-library execution identity. The new prospective locked rule selected sole eligible ID 27 `(64,32)`, alpha 5, relu, L-BFGS, 800 iterations, seed 42 over baseline ID 28. Five-split pooled C/N log RMSE `0.572325` versus `0.591187`, low-stock log RMSE `1.744361` versus `1.814428`, five primary wins and bounded physical/site trade-offs passed. Split-4 low-stock worsened, and all ten selected C/N fits had nonfatal max-iteration warnings. No retrospective Iter021 decision change.
- Mandatory 24-trial, 262000-row/two-epoch stage benchmark found no qualifying 2/4/8-thread acceleration; retain one thread each for frozen GPP and SR. All trial identities, losses, predictions, effective threads and resource gates passed independent read-only review. [Summary](summaries/iter022/summary.md), [resource characterization](summaries/iter022/resource_characterization.md) and external root `/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/three_stage_surrogate/iter022_ppe2_final_spinup_threading` retain complete evidence.
- Preflight `24913052`, screen array `24913126_[0-29]`, aggregate `24913339`, benchmark `24913455` all terminal parent/batch/extern `COMPLETED 0:0`, including 30/30 leaves; four planned submissions, zero retries/cancellations, no active job. First separately approved 20-repetition robustness leaf must confirm the selected full-chain configuration and resource use; four-site release needs a later separate kickoff. No full-resolution hourly fit, full-chain confirmation, robustness, refit, fixed-test performance, stable release, MCMC integration, plan amendment, push or merge occurred. One scoped local no-push commit closes after four-record validation.

## iter023 - four-site PPE2 full-chain robustness and MCMC-compatible uncertainty

- Status/work type `completed` / `experiment`; acceptance `pass`; decision `ppe2_four_site_full_chain_robustness_characterized`. Campaign plan SHA-256 `4c1856e1ec9979b6ecb95f27e26f1717b0c8617c0f504410617f696d875b9ec0`, alignment `aligned`, amendment `none`.
- Immutable PPE2 r0001 snapshot, global 819-development/205-fixed-test split, fresh four-round/20-fold synchronized 655/164 development manifest and ABBY/JERC/OSBS/SOAP `[720,61320)` windows were locked. Twenty independent frozen Iter022 spinup → GPP → SR chains fit with one numerical-library thread and passed target-free, exact physical `hard_zero_v1`, artifact reload and compact-evidence gates; fixed-test members were excluded from fit, selection, performance and uncertainty.
- Twenty-repetition mean pooled held-out hourly/daily GPP R² `0.921144/0.889239` and RMSE `3.751763/2.095370`; SR R² `0.812944/0.820145` and RMSE `0.913093/0.879512` gC/m²/day. Pooled physical C/N mean R² `0.817314/0.818980`, log mean R² `0.656304/0.667076`. Descriptive comparison with Iter020 has different spinup and validation assignments; no predictive threshold or post-result tuning. SOAP training-fifth-percentile low-stock members contributed mean C/N squared log-error shares `0.512/0.519`; all held-out members stayed in primary estimates.
- [Compact summary](summaries/iter023/summary.md), [report](iterations/iter023.md), and external root `/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/three_stage_surrogate/iter023_ppe2_four_site_full_chain_robustness` retain 20 reloadable artifact packages, paired C/N and depth evidence, exact per-repetition flux metrics/quantiles, sufficient statistics, diagnostics and PPE2 uncertainty handoff. The historical member-balanced C/N `ddof=0` estimator, ordered targets and MCMC-consumed CSV selectors passed independent recomputation; compact extraction required no hourly replay. Final validation report SHA-256 `aacc80c439cc93726e3093b23b2c15546f11d7420904843f5c1fa66343f4da5e` and published manifest SHA-256 `9beec32fd523262b4f80b4571542ac7bc81490e253a06b6f307d2eb59983d703` bind the products.
- Preflight `24914353` failed on a bounded fixture interface and was corrected/reviewed as retry `24914512`; both pilots `24914603/24914604`, all 18 array elements `24926058_[2-19]`, aggregate `24935172` and validation `24935476` have terminal `COMPLETED 0:0` accounting. Seven submissions, one shared retry, zero cancellations, no active job. All 40 C/N spinup fits had nonfatal frozen 800-iteration warnings; no GPP/SR warnings. Observed mapped scratch peak `29,214,064,640` bytes, array MaxRSS `68110712K`; retained root 101,606,772 bytes, below 5 GiB target and 10 GiB cap. Independent read-only reviews and four-record closeout validation passed.
- No all-development refit, fixed-test performance evaluation, stable release, MCMC run/integration, plan amendment, push or merge. The PPE2-specific MCMC loader/release/depth/observation bindings remain for a separately approved future task. One scoped local no-push commit closes Iter023. No next iteration or runtime is proposed or authorized.

## iter024 - final four-site PPE2 refit, fixed-test evaluation and stable release

- Status/work type `completed` / `release`; acceptance `pass`; decision `four_site_ppe2_final_surrogate_release_published`. Campaign plan SHA-256 `4c1856e1ec9979b6ecb95f27e26f1717b0c8617c0f504410617f696d875b9ec0`, alignment `aligned`, amendment `none`.
- Immutable PPE2 r0001 snapshot and global 819-development/205-fixed-test split supported one all-development spinup → GPP → SR fit at ABBY/JERC/OSBS/SOAP `[720,61320)`, with complete antecedent forcing, 198,525,600 hourly training rows per flux stage and zero campaign validation members. Target-free fixed-test inference covered 49,692,000 hourly rows per flux stage. All stages used one numerical-library thread and the frozen Iter022 configuration, 25/43/44 features and physical `hard_zero_v1` gate. Reload and numerical replay passed; spinup C/N had nonfatal 800-iteration warnings.
- Pooled fixed-test physical C/N R² `0.842420/0.801110`, log R² `0.806003/0.784584`; hourly/daily GPP R² `0.912167/0.870720`, SR `0.839952/0.847862`. Site/pooled training and fixed-test metrics, exact residual quantiles and gaps, paired 24-hour daily flux, low-stock/GPP-gate/negative-SR diagnostics, eight annotated heatmaps, parity and 200×200 joint contours are retained. Fixed test was descriptive without tuning or a performance threshold.
- Complete validated Iter023 development-only uncertainty was copied unchanged: 36 primary products, manifest `9beec32fd523262b4f80b4571542ac7bc81490e253a06b6f307d2eb59983d703`, handoff `d21b5b73a25d8af788d895960900fdabdf8577a851bdc473606bd57917c86178`, validation `aacc80c439cc93726e3093b23b2c15546f11d7420904843f5c1fa66343f4da5e`. The separate supplemental depth diagnostic reverses only surrogate–depth cross-source signs; independent compact algebraic replay passed. No final depth operator or MCMC execution/integration.
- The 76-payload stable release at `/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/NEON_ppe2_vertc/surrogate_products/three_stage_abby_jerc_osbs_soap/release_0001` has manifest SHA `be9950efeb8644e2226df23be3c3fecb656880e40bafc3a11deac63628acc3ff`; candidate, validated and stable trees are byte-identical, catalog SHA `fb46b29747343fc96044edb384a0361656ea8ac2d1cb5000d9973d12211103d3` was written last, historical PPE1 unchanged. Independent bundle validation report `3023e36774d0a00d3e080644b402ffd1f2bfbf1368e203496292662db5a9263a` and publication report `810649a750f931ed2b3dab2c156023496a45f88616d90d2d60c0c73edfdcdc8d` passed.
- All nine submitted jobs have terminal accounting; three diagnosed interface failures were independently re-reviewed and corrected within the approved retry contract, with no repeat of the valid fit. Three of 12 shared retries, nine of 18 submissions, zero cancellations, no active job. Successful retained evidence plus stable release is 192,525,485 bytes; failed evaluation evidence remains separately retained. Four-record closeout validation and one scoped local no-push commit close Iter024. No next iteration or runtime is proposed or authorized.

## iter025 - complete four-site EFC PPE2 surrogate campaign and stable release

- Status/work type `completed` / `release`; acceptance `pass`; decision `four_site_efc_ppe2_surrogate_release_published`. Campaign plan SHA-256 `ef71ea0e8ecbc67a14a1ed6380da6a9860c0e5622474f7c67d2acc6a8eb5aab3`, alignment `aligned`; the separately approved EFC fixed-treatment amendment is local commit `16c752f78850335be79c4b89bf0a917da5c51f96`, with no further amendment recommended.
- New EFC immutable snapshot SHA-256 `c9e4285860638ca5e5e9e2a1750c6d8c16f775bcc0b6721a2a09c8d9b7c0296b` preserves original PPE2 parameter/member identities, the 819/205 assignment and legacy one-hour label offset. It binds 0251 terminal C/N restarts after 50 years of fixed EFC adjustment, not an equilibrium claim. Twenty 655/164 full-chain development robustness fits, including two pilots, passed independent review and newly estimated 36 EFC uncertainty products; the 205 fixed-test members were isolated. One frozen Iter022 spinup → GPP → SR chain fit all 819 development members with one-thread numerical libraries, exact `hard_zero_v1`, target-free inference and reload/replay.
- Training/fixed-test evaluation retains site/pooled physical and log C/N, hourly/daily GPP/SR metrics and exact quantiles, paired C/N and member-level flux evidence, low-stock/GPP-gate/negative-SR/signed depth diagnostics, eight heatmaps, parity and joint contours. Pooled fixed-test physical C/N R² `0.822393/0.845440`, hourly GPP/SR `0.926117/0.808449`, daily GPP/SR `0.898790/0.815583`; descriptive only. Frozen C/N convergence warnings were retained without tuning or an invented native-performance gate.
- The 76-payload EFC stable release is `/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/NEON_ppe2_vertc_efc_l3s3/surrogate_products/three_stage_abby_jerc_osbs_soap/release_0001`, manifest SHA-256 `71cda7829e19680ecb3e28db9715ce181541e2d9072408bafd3c177844a9df6f`, catalog SHA-256 `e8717fc9d79a7262a1ffeca20ce436d1aebf6105ae7855f75a7623deb103a4c0` written last. Candidate/validated/stable byte identity, independent numerical replay and bounded generalized PPE2 MCMC adapter loading, target-free four-site predictions and EFC uncertainty extraction passed. MCMC HEAD provenance was re-pinned after a clean neighbor commit advanced; selected source bytes did not change. Historical PPE1/native PPE2 releases remain unchanged.
- Run evidence root `/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/three_stage_surrogate/iter025_ppe2_efc_l3s3_full_release`. All 14 submissions are terminal, one of 24 retries used for a diagnosed snapshot-validator defect, zero cancellations and no active/unknown job. Successful reproducible residual scratch was independently replayed then removed; retained run plus stable release is 1,958,609,232 bytes (<5 GiB target; input snapshot excluded), and failed evidence is separately preserved. Four-record validation and one scoped local no-push commit close Iter025. No MCMC sampling or combined binding occurred. No next iteration or runtime is proposed or authorized.
