# PPE2 four-site calibration framework integration validation

## Decision and scope

Iter014 integrated the selected four-site PPE2 surrogate source and validated a
configuration-driven calibration framework for ABBY, JERC, OSBS and SOAP. The
bounded work is **integration validation**, with no PPE2 production MCMC,
ELM simulation or surrogate retraining. The final integrity gate and
independent result review passed; the decision is
`ppe2_four_site_calibration_framework_integrated_and_validated`.
Acceptance is `pass_with_scientific_limits`: SOAP's GPP observation
error is a fixed heuristic, and eight-step M3 chains provide no convergence
or calibrated-posterior evidence.

The governing plan SHA-256 is
`c3fdf7b8cd9ee4e158b4221056a6d673d0d3a4d1e5e43ee329d18be38d12aea8`.
The MCMC branch is `feature/mcmc-optimization`; the controlled selected-source
merge commit is `7659b5f77d062a2f73e6f9c0d284547ba101d57d`. The selected
surrogate source is `feature/three-stage-surrogate` at
`502c362de12b110fb51e297d208e5cea483d3437`. No newer source was
substituted. The file-level merge resolution is in
`development/mcmc_optimization/slurm/iter014/merge_resolution_ledger.md`.

## Scientific configuration and compatibility

The registered inference adapters bind algorithm identity separately from
scientific release identity. PPE1 remains available through its historical
legacy implementation and `ppe1_prior_unit_logit_boundary_v2`; PPE2 uses the
selected generalized release with
`general-coupled-canonical-member-batch-v1` and
`ppe2_prior_unit_logit_boundary_v1`. Both surrogate products happen to be
called `release_0001`; their names alone choose no scientific behavior.
The example
`development/mcmc_optimization/slurm/iter014/examples/ppe2_four_site_validation.json`
binds prior-design hashes, surrogate release/catalog/inner artifacts, snapshot,
split, source implementation and feature schemas, observation release,
coordinate policy, four site indices and windows, no-leap calendar, 720-hour
forcing history, daily GPP/SR, fixed C/N CV 0.30, four threads and member
chunk 16. A single-site example and conversion guidance are in the neighboring
`examples/` directory. Unsupported cross-prior, cross-coordinate, site,
snapshot, release and restart combinations fail closed.

The physical prior retains 18 parameters in the authoritative PPE2 list
order. In PPE2, `k_s4` has normalized conditional log-uniform support
`[8e-5,min(1e-3,k_s3)]`; the conditional C:N bounds remain normalized.
Generator parity, forward/inverse prior-unit maps, analytic/numerical
Jacobians, ULP boundary behavior, exact support and independent walker
geometry passed the reviewed numerical gates. The selected adapter preserves
target-free sequential physical prediction: physical parameters to spinup
TOTSOMC/TOTSOMN, then hourly GPP and SR, then observation-space likelihood.
No upstream ELM target enters normal inference.

The post-merge PPE1 regression used 32 frozen historical Iter012 Sobol vectors
per site under four threads. ABBY and JERC loaded historical artifacts and
observation release_0002. Every compared physical prediction, prior,
sampling-coordinate mapping, C/N depth/covariance, L0/L1/W8 component and
physical/sampling target array had **zero failed elements and zero maximum
absolute difference** from the pre-merge reference. Rank inversions outside
the locked tie were zero. Historical checkpoint identities were accepted and
incompatible identities rejected before proposals. The accepted report is
`regression/ppe1_postmerge/attempt_001/regression_report.json` under the
external Iter014 root.

## Released four-site observations and uncertainty

The immutable observation `release_0003` has release-manifest SHA-256
`599b3151e07e8904d3dcdeed698be559186011d97d005772b2f7e5f979474f60`,
catalog SHA-256
`749d3df4dafab255e4ff9f14225f6e3d479969ea3fa6786fd1722973a4aa6a2f`
and validation-report SHA-256
`b46ca5d6d4e68538b1658baca52fe511502a9f5d7988cdfc4d80947589681f1b`.
ABBY and JERC `flux_hourly.nc`, `flux_daily.nc`, `soil_cn.json` and
`qc_report.json` are byte-identical to release_0002. Their PPE1-specific
uncertainty was not copied; all four sites have new PPE2-compatible
uncertainty products. OSBS GPP, SR and soil products follow the established
release_0002 numerical and QC procedures. All sites retain their own eligible
GPP and SR dates.

| Site | Eligible daily GPP | Eligible daily SR | C/N depth fraction C / N | Effective depth |
| --- | ---: | ---: | ---: | ---: |
| ABBY | 333 | 1,083 | 0.8587498735596713 / 0.8579023409554419 | 2.00 m |
| JERC | 463 | 2,046 | 0.8914239998351077 / 0.8913546289850686 | 2.00 m |
| OSBS | 414 | 952 | 0.8926172696972681 / 0.8928953956574444 | 2.00 m |
| SOAP | 252 | 1,068 | 0.8528423582792604 / 0.8517459850437057 | 2.13 m |

SOAP has zero finite native NT GPP values. Its GPP product uses accepted DT
values only, with `GPP_raw=GPP_DT`, nonnegative observation gating, and hourly
observational sigma `max(0.10*abs(GPP_raw),0.05)` in the release's
gC/m²/day units. Daily sigma is the established RMS of hourly sigmas. NT and
DT/NT half-difference remain missing. Independent reconstruction found
122,736 native half-hours, 34,221 QC-accepted finite DT half-hours, 252
eligible daily GPP observations after history exclusion and 729 interpolated
eligible hours. The 10% relative term is a **fixed heuristic fallback**, not
an empirically calibrated partitioning error; it does not fill missing GPP or
alter surrogate prediction uncertainty.

The PPE2 surrogate uncertainty is the released Iter023 development-only
819-member/site, 20-repetition member-balanced estimate, with the released
flux RMSE/bias and paired C/N log-residual mean/covariance (`ddof=0`). The
PPE2 depth operator uses all 1,024 eligible spinup-preprocessing members/site
for mean depth fractions and paired depth residual covariance (`ddof=1`) only.
Total C/N covariance is the fixed observation, surrogate and depth component
sum, including the off-diagonal term; every site/CV configuration passed
symmetry, finiteness and positive-definiteness checks. The 205 protected
members never estimate surrogate uncertainty. Because they contribute to the
approved depth operator, they are not independent combined surrogate-plus-depth
validation data. Cross-source independence remains the published modeling
assumption.

## Four-site numerical and bounded sampling validation

The accepted PPE2 preflight used all four sites, the full `[720,61320)`
window, four threads and member chunk 16. It passed direct selected-source
chunk-1 comparison, adapter chunk 1/2/4/16 parity, four-observable prediction,
physical-prior and transformed-target accounting, fixed Gaussian flux and
gap-aware AR(1), joint C/N, component-sum and same-setting replay gates at the
unchanged tolerances. The accepted aggregate is at
`preflight/<SITE>/attempt_003/aggregate.json` in the external run root.
One- and two-thread runs are benchmark diagnostics only under the separately
approved `four_thread_scientific_acceptance_v1` policy. The selected released
inference itself has thread-sensitive GPP output; the earlier failed
cross-thread evidence is preserved, and no four-thread tolerance was weakened.

Initialization drew exactly 1,024 fresh scrambled Sobol vectors per site,
evaluated each once and formed two disjoint 64-walker populations/site. Pool
sizes were ABBY 500, JERC 291, OSBS 296 and SOAP 380. Both fluxes qualified
for L1 at each site under the frozen estimation-only harmonic procedure, so
actual targets were L1 and W8. SOAP's sparse later-period adjacent coverage
remains a warning, as specified by the approved methodology. Seed, support,
span, singular-ratio, minimum-separation and emcee independence gates passed.

Sixteen actual site/target/population M3 fixture pairs each compared an
uninterrupted eight-step chain with an independently executed four-plus-four
restart from the same start/seed. All backend, score/blob, RNG, proposal-ledger
and numerical-event records replayed exactly; all eight incompatible restart
identity cases were rejected before new proposals. The 16 pairs accounted
for 16,384 proposals and 2,048 nonproposal startup vectors. Each chain moved
at least 54/64 walkers; 163–226 of 512 proposals were accepted per path.
These eight-step chains test mechanics and restart integrity only.

Post-processing retained 4,352 raw candidate origins and deduplicated them
to 2,344 reevaluated unique physical vectors (ABBY 611, JERC 552, OSBS 608,
SOAP 573). Four common scientific errors, Pareto/rank-minimax, parameter
ranges, origin provenance and site figures passed. The frozen production family
method requires six independent populations; all four two-population fixture
family assessments are correctly `not_assessable`. A separate deterministic
synthetic fixture exercised zero and two qualified six-population families,
representative selection, descriptive small linkage groups, invalid harmonic
fits, L0 fallback, missing transfers, alternate release-ID parsing and
512/2,048-candidate pool shapes. Synthesis performed exactly 36 directed
cross-site fixture transfers and published 60 hashed F01–F11 PNG/SVG figure
pairs. Four site-specific fixture parameter exports passed exact three-row,
18-column text round trip, mapped NetCDF representable-value round trip and
unchanged unrelated template variables/elements; SOAP used
`clm_params_c211124_0.nc`. None are optimized scientific parameters.

## Measured performance and resource interpretation

The accepted four-thread, 16-member, full-window warm prediction averaged
2.50 s ABBY, 2.28 s JERC, 2.36 s OSBS and 2.39 s SOAP across its two timed
repetitions after warm-up. The 16 uninterrupted M3 fixtures measured
4.22–5.44 proposals/s per chain, mean 5.09 proposals/s, including checkpoint
I/O in the timed path. M3 batch peak MaxRSS was at most 1,930,848 KiB for a
four-CPU allocation with CPU-derived 20 GB. These measurements characterize
this frozen integration setting; one-/two-thread comparisons are diagnostic
and do not select a new production policy. At the synthesis checkpoint the
combined Iter014 root and release apparent size was approximately 0.82 GiB,
well under the approved 16 GiB cap. The final validator records 865,504,227
iteration-file bytes and 9,405,798 release-file bytes at its checkpoint.
The complete accounting manifest covers all 19 terminal submissions; the
final job added zero scientific evaluations. Overall work was 13,524/30,000
nonproposal physical vectors and 16,384/32,768 fixture proposals, with
19/21 submissions and 8/10 shared retries.

An illustrative four-site, two-target, six-population, 64-walker,
2,048-step design would contain 6,291,456 proposals. Scaling the measured
eight-step mean alone gives about 344 chain-hours, or roughly 86 elapsed
hours at four simultaneous leaves, before queue time, startup, I/O and
long-run effects. This is a sizing illustration, not an approved production
configuration or walltime commitment. Production resources must be set in a
separate kickoff using measured PPE2 behavior and the available allocation.

## Final integrity and accounting

The final compute-node validator reported
`ITER014_FINAL_INTEGRITY_PASS sites=4 figures=60 transfers=36`. Its output
`validation/final_integrity.json` under the external run root has SHA-256
`95643bb783b1a6c8732ea262be07cc0de0289c41c99925a18d367af407f3c274`.
Independent read-only result review passed, record SHA-256
`376609b40d0a9b0b8aaa418474d48198206974ff773af2fecdbb8dfde87696c4`.
The validator checked 23 published observation files, eight inherited PPE1
observation payloads, two-site PPE1 regression, four-site PPE2 preflight and
initialization, the M3/post-processing/synthesis/export products, 18
predecessor terminal submissions and resource/storage caps. The final job
`24980935` and every predecessor are terminal; the complete 19-file
accounting manifest SHA-256 is
`5cbf5d8338887835e750fe98b51ed772840df0538c1bb1289d25a0fe0913029d`.
Failed attempts remain preserved and classified in the iteration report.

## Remaining limits and next authorization

The SOAP GPP uncertainty is heuristic; four-thread inference is the accepted
numerical setting because the selected release has measured thread
sensitivity; the approved depth estimator uses protected members and therefore
limits independence of combined validation; and short fixture chains provide
no convergence, posterior distribution, global MAP, credible interval or
production family claim. An alternate release identifier passed structural
configuration parsing only, not scientific activation without matching
artifacts. Future scientific releases require their own compatible validated
source, observation, uncertainty, depth, prior and coordinate identities.

The next milestone is a **separately approved PPE2 four-site production
calibration iteration**. Its planning-only proposal should retain independent
site calibration of the same 18 physical parameters, the validated PPE2
scientific configuration and four-thread/chunk-16 numerical setting unless a
newly approved correction changes them, six independent populations/site if
production family qualification is intended, explicit finite Sobol/sampling
and storage budgets, actual L1-or-L0/W8 routing, exact restart and convergence
assessment, and independent reviews. No production iteration is initialized
by this report.
