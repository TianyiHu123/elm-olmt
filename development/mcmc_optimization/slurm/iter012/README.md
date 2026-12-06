# Iter012 reusable calibration pipeline

The reusable scientific entry points are repository-root `preflight_calibration.py`,
`initialize_calibration.py`, `sample_calibration.py`, `validate_calibration_restart.py`,
`postprocess_calibration.py`, and `synthesize_calibration.py`. Their reusable logic lives in
`model_ELM/mcmc_calibration_*.py`. The current iteration's locked configuration is
[`config.json`](config.json). Only the approved submitted copy under the Iter012 external root
is used by jobs; its SHA-256 and all scientific source files are checked before repository Python.

## Three independent stages

1. **Initialization:** `initialize_calibration.py --config <config.json> --site <site>` creates
   an identity-bound Sobol prediction cache, AR(1) diagnostics, immutable target files, target
   scores, a diverse pool and six starting populations. It does not start chains. It fails if
   the approved inventory cannot provide valid walker geometry.
2. **Sampling:** `sample_calibration.py --config <config.json> --site <site> --task <0..11>
   --threads <selected> --attempt 1` consumes only published population/target products. The
   task is `6*target_slot+population_id`; slot 0 is L1 or a recorded L0 fallback, slot 1 is W8.
   Each fresh M3 chain has 64 walkers and 2,048 steps with four immutable checkpoints and a
   complete proposal ledger. `validate_calibration_restart.py` independently checks exact
   current-target restart before production.
3. **Scientific post-processing:** `postprocess_calibration.py --config <config.json> --site
   <site>` reads completed chains without sampling. It publishes run-balanced candidates,
   complete origin identities, common predictions/errors, family/Pareto/selection products and
   site figure groups. `synthesize_calibration.py --config <config.json>` produces at most six
   cross-site predictions, cache-only Sobol comparisons, descriptive small-linkage-group
   inventories and F04 supplements, F01/F06/F07/F11, and the two-site `summary.md`.

All stages use strict PPE1/release_0001/release_0002 compatibility checks. Scientific code does
not embed ABBY/JERC branching; configured site names are checked against the validated release.
No stage generates actual ELM input files. The illustrative single-site configuration in
[`examples/abby_standalone.json`](examples/abby_standalone.json) shows the same schema for a
separately approved run. It must use a fresh output root and is **not** the Iter012 runtime config.

## Puma execution order

The approved Slurm wrappers are `preflight_site.slurm`, `initialize_site.slurm`,
`restart_site.slurm`, `production_abby.slurm`, `production_jerc.slurm`,
`postprocess_site.slurm`, and `synthesize.slurm`. Every script requests
`standard/chopinsong/qual_qos_chopinsong`, four CPUs and CPU-derived 20 GB. Before any
submission, materialize exact submitted copies and immutable `submitted/config.json`,
`source.sha256`, and `package.sha256`; obtain independent read-only package review. Submit each
copy from the approved external root with `sbatch --parsable` and immediately verify the returned
job identity.

The order is site preflight → site initialization → actual-target restart validation → site
12-leaf array → site post-processing → two-site synthesis. The two sites may run concurrently
where prerequisites and live allocations allow. Preflight tests numerical-library threads 1/2/4
in separate Python processes, records actual pools, benchmarks the fixed 32-member batch and
paired M3 fixtures, and freezes a per-site setting before initialization. Historical Iter011
populations are permitted only for those timing fixtures; fresh Sobol populations start production.

Site jobs use `ITER012_SITE=ABBY` or `JERC` in the `sbatch --export` scope; arrays fix their site
in the submitted script. The frozen `run_stage.sh` validates plan, source/package, branch, commit,
profile, storage and predecessor gates before running the selected stage. For every submission,
record canonical/submitted paths and hashes, command, returned job ID, logs and immediate
`scontrol` identity. Monitor exact job/array scopes outside the agent sandbox every 300 seconds
for nonproduction or 3,600 seconds for production; obtain parent, leaf, batch and extern terminal
`sacct` rows before treating a stage as complete. See the approved
[`iterations/iter012.md`](../../iterations/iter012.md) for shared retry, cancellation, evaluation
and closeout limits.

### User-approved four-thread numerical revision

The first completed 1/2/4-thread probes showed four-thread sampler speedups but failed the
original GPP/SR element-wise prediction threshold. The user explicitly approved four threads
on 2026-12-05. The revised threshold for the fixed 32-member GPP/SR batch is
`abs(new-reference) <= 1e-5 + 1e-10*abs(reference)`; soil-stock prediction retains the original
`1e-8 + 1e-10*abs(reference)` threshold. Source-score, component-sum, ranking, same-setting replay,
thread-pool, paired-timing and 30% resource gates are unchanged. The original package, passing
one-thread preflight gates and ABBY one-thread Sobol initialization are retained as historical
evidence. Current site selection files live in `validation/thread_selection_v2/<site>/`.

The JERC initialization job and ABBY restart-validation job each reselect four threads from their
already completed paired probes on the compute node. This does not run new prediction batches or
sampler fixtures. The scripts validate the exact historical gate/job/package identities before
rebinding them to the revised source package. ABBY's cached one-thread initialization remains
valid under the revised flux tolerance; its actual L1/W8 restart fixtures and production target
evaluations use four threads. Both sites must pass the four-thread target/restart fixtures before
production. All later run identities record four numerical-library threads.

JERC's first initialization attempt stopped after publishing its 2,048-state cache because an
anchor filter checked only the top-128 seed set instead of the complete maximin-filled pool. Its
predictions, route and target scores are retained under `failed_attempts/`. The reviewed correction
checks the full pool membership and resumes from exact file hashes in
[`jerc_recovery_cache.json`](jerc_recovery_cache.json), without repeating surrogate evaluations.
The retry must set `ITER012_RECOVERY=JERC_POOL_CACHE_V1` in its `sbatch --export` scope. ABBY's
completed four-thread restart gate retains its original package identity; the iteration stage
script accepts that gate only by its recorded job ID and file hashes.

Both site post-processing jobs finished under the archived pre-synthesis package at
`manifests/submitted_before_synthesis_correction/`. The synthesis wrapper accepts each completed
site post-processing and Sobol initialization gate only with its recorded job ID,
source/package/config hashes and verified output
manifest. Synthesis adds derived outputs only; it does not rewrite either site product.
Its stage gate hashes all `cross_site/` products, every figure including the F04 supplement,
`summary.md`, and `products/selected_parameter_vectors.json`. F06 plots a point for the
singleton site selections and the best-20%-balance candidate IQR as a descriptive range.

The completed first synthesis output is archived intact under
`failed_attempts/synthesis_f11_original_completed_output/`. Independent result review found
that its F11 panel shared an absolute y-axis for different L1/W8 target scores. The bounded
`correct_f11.slurm` retry uses `correct_calibration_figure.py` to publish only F11 scores
centered within each target, revise the plotting/report/summary hash chain, and write a new
full-output `figure_correction` gate. It requires the exact completed synthesis gate before
editing and performs zero surrogate predictions or sampler proposals. The original source
version of the figure code is preserved with the original figure package.

## Scientific products and interpretation

`initialization/<site>/sobol_predictions.npz` holds prior-unit/physical coordinates, full
eligible-day GPP/SR predictions and full-profile soil stocks. `routing.json` documents each
flux's estimation/assessment split, representative states, qualification and warnings.
`target_scores.npz` retains prior, unweighted joint C/N, target-specific flux terms, weighted
C/N and total physical-target scores. Population NPZ files contain exact physical and sampling
coordinates and source candidate indices.

`products/<site>/candidate_inventory.json` holds exact vectors and all target/run/seed/walker/
step origins. `candidate_predictions.npz`, `candidate_metrics.npz`, `families.json`,
`selection.json`, `parameter_ranges.json`, `compensation.json`, `stoichiometry.json`,
`equivalence_pairs.json`, `chain_health.json` and `target_winners.json` provide the scientific
data. The 819-member development PPE envelope is in `ppe_development_envelope.npz` with source
provenance. `figures/plotting_manifest.json` names every F01–F11 PNG/SVG and data location;
the plotting source is `model_ELM/mcmc_calibration_figures.py`.

GPP/SR common errors are date-wise standardized RMS residuals. C/N common errors are absolute
depth-adjusted log-stock ratios divided by the published marginal log-space standard deviation;
relative stock errors and joint covariance-aware C/N penalty are reported separately. The
combined ensemble is a set of explored calibration candidates, **not** a pooled posterior sample.
Cluster labels, target frequencies, candidate-range restrictions and selected-pair equivalence
are descriptive. They do not establish posterior family probabilities, global MAP certification,
calibrated intervals or full-chain convergence.
