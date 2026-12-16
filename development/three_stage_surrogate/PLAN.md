# Three-Stage ELM Surrogate Development Plan

**Repository:** [TianyiHu123/elm-olmt](https://github.com/TianyiHu123/elm-olmt)
**Base branch:** `pmcpu`
**Development branch:** `feature/three-stage-surrogate`
**Development record:** `development/three_stage_surrogate/`
**Computing:** ELM PPE simulations on **NERSC Perlmutter**; subsequent surrogate development on **UA Puma**
**Status:** User-approved campaign-level plan; implementation details and iteration-specific rules are decided through the development workflow.

## Project context and workflow

Develop a **single pooled surrogate system for nine NEON forest sites**—in canonical order, **ABBY, JERC, OSBS, SOAP, RMNP, TALL, TEAK, WREF, and YELL**—using the same 1,024-member, 18-parameter Owen-scrambled Sobol PPE at each site. Begin implementation, tuning, robustness testing, and integration with **ABBY and JERC**. Develop the stages sequentially—first spinup C/N, then GPP, then SR—so each stage has an independently validated data, training, artifact, and inference contract before it becomes an upstream dependency. Introduce the other seven sites only after the complete three-stage structure and reusable inference path are ready.

Develop the implementation on `feature/three-stage-surrogate` in the repository's established code locations (principally `model_ELM/` and root-level training scripts). Integrate tested code with `pmcpu` only after review. The branch provides isolation; `development/three_stage_surrogate/` is **not** a separate Python package.

The development folder should follow the conventions of [spinup_surrogate](https://github.com/TianyiHu123/elm-olmt/tree/pmcpu/development/spinup_surrogate), [spinup_forcing_coupling](https://github.com/TianyiHu123/elm-olmt/tree/pmcpu/development/spinup_forcing_coupling) and [ELM_diagnose](https://github.com/TianyiHu123/elm-olmt/tree/feature/ELM_diagnostics/development/ELM_diagnose): a concise `README.md`, project plan, development workflow/handoff, iteration records, cumulative summaries, and iteration-specific Slurm scripts and diagnostic tools as needed. Codex and the user will decide detailed iteration procedures separately; do not duplicate the older workflows' extensive operational rules in this plan.

**Data sequence and ownership:** The user owns completion of the ELM PPE simulations on Perlmutter and transfer of the required data to Puma. Authoritative PPE1 inputs are declared under `/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/NEON_ppe_vertc`; the successive PPE2 campaign is under `/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/NEON_ppe2_vertc`. Begin PPE2 expansion with ABBY, JERC, OSBS, and SOAP, then incorporate the remaining sites as their validated preprocessing becomes available. Each dataset needs its own declared inputs, parameter support, member population, global split, repetition design, and fixed-test policy. Configurable software must not silently carry PPE1 population or split assumptions into PPE2. The surrogate campaign consumes declared inputs and does not infer replacements from nearby directories. Before any snapshot publication, training, or evaluation, validate data identities, site/member/time correspondence, schemas, units, support, masks, and completeness. Surrogate work takes place on Puma under `development/hpc/puma.md`.

**Fixed-treatment EFC PPE2 extension:** The four-site `NEON_ppe2_vertc_efc_l3s3` dataset under `/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/NEON_ppe2_vertc_efc_l3s3` is a separate surrogate input and release family for ABBY, JERC, OSBS, and SOAP. It preserves the original 1,024 PPE2 member identities and ordered 18-parameter vectors while the accepted LITR3+SOIL3 EFC experiment changes decomposition. Its C/N targets derive from new terminal restarts after 50 years of fixed EFC adjustment, and its historical targets cover 2018–2024; the 50-year duration is not an equilibrium claim. Preserve the accepted `time_mode=legacy-ppe2-shifted` and `taxis_label_offset_hours=1` convention and validate each `[720,61320)` model window with complete antecedent forcing. Only after exact parameter and member identity checks may the native PPE2 819-development/205-fixed-test assignment and 20 development robustness member assignments be reused, bound to new EFC manifests. Retrain all three stages and estimate EFC-specific development-only uncertainty using the existing surrogate predictors and fixed feature definitions; introduce no EFC predictor or independent EFC input coordinate. Keep the 205 fixed-test members outside fitting, selection, and uncertainty. Publish new immutable EFC snapshot and release identities without changing historical PPE1 or native PPE2 products.

**Scope:** Deterministic surrogate construction, evaluation, empirical held-out surrogate-error characterization, and reusable inference only. Optimization, MCMC implementation, prior and likelihood construction, observational-uncertainty estimation, posterior sampling, and comparison against NEON observations are outside this plan. The downstream [`MCMC_OPTIMIZATION_PLAN.md`](../mcmc_optimization/MCMC_OPTIMIZATION_PLAN.md) owns those activities. This surrogate campaign owns the model training, validation, robustness experiments, end-to-end surrogate-error estimates, and versioned inference/evaluation artifacts that the MCMC campaign consumes. Released inference must preserve and validate the 18-parameter order, bounds, transforms, and conditional C:N support recorded by the PPE design.

---

## 1. Overall surrogate structure

The system has **three sequential stages**, each trained on pooled site data:

1. **Spinup surrogate:** Predict `TOTSOMC` and `TOTSOMN` from the 18 PPE parameters and site-level surface/climatological features.
2. **GPP surrogate:** Predict hourly `GPP` from PPE parameters, site descriptors, engineered forcing/calendar features, and **predicted** spinup `TOTSOMC`/`TOTSOMN`.
3. **SR surrogate:** Predict hourly `SR` from PPE parameters, site descriptors, engineered forcing/calendar features, **predicted** spinup C/N, and **gated predicted** hourly GPP.

With member *m*, site *s*, and time *t*:

\[
(\widehat C_{s,m},\widehat N_{s,m})=f_{\mathrm{spinup}}(\theta_m,z_s)
\]

\[
\widehat G^{\mathrm{raw}}_{s,m,t}=f_{\mathrm{GPP}}(\theta_m,z_s,F_{s,t},\widehat C_{s,m},\widehat N_{s,m})
\]

\[
\widehat G_{s,m,t}=\max(0,\widehat G^{\mathrm{raw}}_{s,m,t})
\]

\[
\widehat R_{s,m,t}=f_{\mathrm{SR}}(\theta_m,z_s,F_{s,t},\widehat C_{s,m},\widehat N_{s,m},\widehat G_{s,m,t})
\]

Here, \(\theta\) denotes the common 18-parameter PPE input, \(z\) denotes site properties/climatology, and \(F\) denotes hourly forcing and time features. ELM outputs are **supervised targets**; true ELM C/N or GPP values must not replace predicted upstream inputs in the normal downstream training or end-to-end prediction path.

The GPP gate is applied **after inverse transformation to physical units**. It is a postprediction
physical constraint, not a change to the GPP neural-network architecture or training loss. The
full-chain configuration must identify it as `gpp_output_policy="hard_zero_v1"` in model
configuration and artifact provenance. Sequential SR training, validation, and deployment
inference must apply exactly this gate before constructing SR inputs. Raw GPP predictions may be
retained for diagnostics, but must not be supplied to SR in this gated configuration.

The initial SR stage uses **same-hour gated predicted GPP**. Alternative lagged or rolling
predicted-GPP features may be evaluated later using development members only. Previously
published artifacts retain their historical behavior and provenance; this policy applies
prospectively to full-chain training and must not retroactively modify or reinterpret them.

### Features and data alignment

- Reuse the surface, climatological, hourly forcing, antecedent/rolling, and `sin_hour`/`cos_hour` features and inference-history behavior established by the existing spinup and coupled-surrogate procedures. Pin their exact source, ordering, units, and construction during data initialization rather than reinterpreting them independently for this campaign.
- Add **`sin_doy` and `cos_doy`** to both hourly stages, calculated from actual aligned forcing timestamps with the ELM **no-leap calendar**. Avoid assuming the record always begins on January 1 or at midnight.
- Preserve site identity as an explicit coordinate and provenance field for grouping, diagnostics,
  and reporting, but do not use a categorical site-identity input by default. Represent site
  context through the approved surface and forcing-climatology descriptors. This assumes those
  descriptors capture the relevant modeled differences among sites. Any later categorical site
  feature requires a development-only comparison and a user-approved plan revision.
- Keep a canonical parameter-name/order schema and explicit site/member/time identifiers. The same member ID must resolve to the **same parameter vector at every site**; account for the existing distinction between 0-based array positions and 1-based ensemble directories.
- Permit different forcing and target windows among sites when their available forcing data differ. Within one site, all eligible members must use the same validated timestamp axis for a given hourly stage. Record each site's model window, expected and valid row counts, and any explicit gaps; never silently truncate all sites to a common window.
- Retain the established rolling-feature calculations and the complete ordered forcing history needed to construct them. Apply configured model-window restrictions consistently to fitting, inference, evaluation, and diagnostics; a restricted model window must not discard its antecedent forcing history. Preserve historical PPE1 feature behavior.
- Reuse one feature-engineering implementation for training and inference, with consistent feature ordering, units, timestamps, and the configured GPP output policy.
- Support an end-to-end predictor that returns C/N, hourly GPP, and hourly SR from parameters plus site/forcing inputs, without needing ELM target outputs at inference. The hourly interface follows the existing forcing-surrogate procedure and accepts the ordered forcing history required to construct its antecedent/rolling features.
- Preserve the batched MCMC-facing `engine.predict(...)` contract, including output fields, ordering, units, physical GPP gate, and target-free provenance. A bounded array-writing interface for large ensembles must use the same prediction logic.

### Scientific data and artifact integrity

- Validate scientific inputs in bounded chunks before publishing a snapshot. Check parameter support; required variables, dimensions, and units; the full-profile C/N target definition; site/member/time alignment; masks, fill values, finiteness, and positive C/N stocks. An invalid row or incomplete scan blocks publication.
- Bind each fitted stage and release to the actual training members, excluded validation members, configured site model windows, source snapshot and split, fit scope, and fixture or production status. Evaluation must verify these identities and reject a different repetition or fit scope. Publication must verify all-development training and prohibit fixture artifacts or mislabeled releases.
- Preserve hash-inventoried snapshots, stage artifacts, release manifests, and target-free compatibility evidence. A new implementation profile for downstream MCMC must be separately validated while historical release and implementation identities remain intact.

**Generalization target:** New PPE parameter vectors at the **nine modeled sites**, not unseen sites.

### Final spinup C/N targets and preprocessing evidence

The spinup surrogate retains exactly two ordered outputs and predicts **full-profile ELM soil-organic-matter stocks**:

- `TOTSOMC`: full-profile soil organic carbon stock, gC/m².
- `TOTSOMN`: full-profile soil organic nitrogen stock, gN/m².

Reconstruct both targets from each member's final ELM spinup restart by integrating only the four vertically resolved soil organic pools, `soil1`–`soil4`, over the validated active decomposition column:

\[
C_{\mathrm{full}}=\sum_{j=1}^{n_{\mathrm{decomp}}}
\left(\sum_{p=1}^{4}C_{p,j}\right)\Delta z_j
\]

\[
N_{\mathrm{full}}=\sum_{j=1}^{n_{\mathrm{decomp}}}
\left(\sum_{p=1}^{4}N_{p,j}\right)\Delta z_j.
\]

The restart pool values are concentrations in gC/m³ and gN/m³; multiplication by the corresponding ELM layer thickness \(\Delta z_j\) produces integrated targets in gC/m² and gN/m². The current configuration uses **10 active decomposition layers**. Use the validated active-soil-column mask and ELM layer thicknesses; do not sum raw vertical concentrations. Exclude all litter and coarse woody debris pools. This settled target definition replaces the legacy nitrogen construction that included litter/CWD and any raw vertical summation behavior.

The surrogate does **not** apply the site-specific NEON observation-depth correction. That correction and its uncertainty belong to the downstream MCMC observation operator. Keep the two-output spinup interface and the three-stage sequential architecture unchanged; no four-output or layer-resolved spinup architecture is introduced.

Initial preprocessing is complete for all **1,024 ABBY members** and all **1,024 JERC members**. The transferred Puma sources intended to be authoritative for spinup-surrogate targets, subject to normal transfer, schema, member-identity, units, and completeness validation, are:

- `/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/NEON_ppe_vertc/spinup_preprocessing/ABBY/ABBY_spinup_preprocessing.nc`
- `/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/NEON_ppe_vertc/spinup_preprocessing/JERC/JERC_spinup_preprocessing.nc`

For both sites, reconstructed full-profile carbon agreed with native restart `totsomc` for all 1,024 members, with maximum relative differences of approximately \(10^{-8}\). Preserve the preprocessing provenance and validation evidence in the data contract. Incorporate equivalently validated datasets for OSBS, SOAP, RMNP, TALL, TEAK, WREF, and YELL as their PPE preprocessing becomes available.

---

## 2. Training strategy

Develop and validate one stage at a time. A stage-level baseline establishes implementation,
resource, artifact, inference, and held-out development-performance evidence; it is not a release
fit. By default, use a separate bounded iteration when baseline evidence motivates configuration
changes. When completed earlier stages provide directly applicable implementation, resource, and
configuration-search evidence, a later stage may instead combine its implementation baseline and
development-only configuration selection in one explicitly approved bounded iteration. Such a
combined iteration must make the structure/smoke work a technical prerequisite for the search;
lock the candidate inventory, split design, metrics, ranking, and decision rule before production
runs; and stop the search if the implementation or interface gate fails. It must not combine
configuration selection with all-development release fitting, robustness uncertainty, or fixed-test
evaluation. Only after a stage configuration is frozen may a later release iteration refit that
stage on all 819 development members and publish the predicted upstream inputs needed by the next
stage. Never treat a mixed collection of in-sample and held-out upstream predictions as the normal
downstream training handoff.

### 2.1 Shared global split

Create and save **one member-wise split manifest** for all sites and all three stages:

| Partition | Members | Use |
| --- | ---: | --- |
| Development | 819 (80%) | Training, feature/model selection, and robustness validation |
| Fixed test | 205 (20%) | Simple held-out evaluation after development choices are finalized |

These counts assume all 1,024 members are eligible. Create the split during the data-initialization iteration from the canonical PPE member identities using a recorded deterministic method and seed. If files are missing or members fail validation, first seek repair or replacement of the declared inputs. Resolve and document any change to the eligible-member population before finalizing the split; never silently create site-specific splits.

Within the development pool, all splitting, cross-validation, preprocessing, implementation, feature selection, tuning, and robustness work must respect **global PPE member identity** across sites and time rows. The 205 fixed-test members remain outside every fit and model-selection operation.

After the ABBY/JERC pipeline is frozen, use the 205 members once for a simple two-site end-to-end test. Do not select another model or configuration from those results. Reuse the same fixed member identities when the nine-site system is later evaluated; report this accurately as a **reused fixed test set**, not an entirely unseen first-look test for ABBY and JERC. The seven newly introduced sites' test targets remain previously unseen. If two-site test performance motivates later model changes, explicitly reclassify the 205-member set as an evaluation benchmark rather than a pristine final holdout, while continuing to exclude it from fitting and tuning.

Existing `by_member` behavior in the spinup and forcing trainers needs attention: the current spinup trainer partitions per case, and the forcing trainer selects the first member IDs per case. Replace or supplement those paths with a shared, explicit global member-manifest interface for the new pipeline.

### 2.2 Initial method: direct sequential training (`in_sample`)

Start with the simpler strategy discussed previously:

1. Fit spinup on the current training members using ELM C/N targets.
2. Predict C/N **on those same training members** with the fitted spinup surrogate.
3. Fit GPP using the predicted C/N features and true ELM GPP targets.
4. Predict GPP **on those same training members** through the fitted spinup → GPP chain, convert
   predictions back to physical units, and apply `gpp_output_policy="hard_zero_v1"`.
5. Fit SR using predicted C/N, gated predicted GPP, and true ELM SR targets.

For unseen validation/test members, run the fully fitted chain without fitting any stage on those members.

This direct method is the **initial baseline**, not a guarantee of optimal generalization. Upstream models may predict their training members better than unseen members, which can create a downstream train/inference feature mismatch. Assess that effect through the end-to-end validation results.

### 2.3 Future alternative: cross-fitting (`out_of_fold` placeholder)

Leave a clear extension point for out-of-fold upstream prediction generation:

- **For GPP:** Train spinup on grouped folds and predict C/N for held-out members to construct GPP training features.
- **For SR:** Construct out-of-fold predictions of the **entire upstream spinup → GPP chain**, apply the same physical-unit GPP gate before constructing SR inputs, and ensure that the upstream models used for a member's training features did not train on that member. This may require nested cross-fitting.
- After generating downstream training features, fit full-training upstream models for validation and deployment.

Do **not** implement cross-fitting in the first version. Instead, separate **upstream feature generation** from the GPP/SR model-fitting interfaces, so a future `out_of_fold` generator can replace the initial `in_sample` generator without redesigning the stages. Expose the selected mode in configuration/artifact metadata; an unsupported mode should fail explicitly rather than silently revert to in-sample predictions.

### 2.4 Model fitting

Initially build on the existing MLP training and scaler infrastructure, with stage-specific model configurations. Use member-grouped validation for tuning, and ensure scalers or data-dependent feature selection do not learn from validation members. The existing row-based `GridSearchCV` splits and MLP internal early stopping warrant particular attention. Avoid repeated large hyperparameter searches inside every robustness repetition; establish candidate configurations using the development pool, then compare reproducibly.

The hourly multi-site training matrix may be very large. Use bounded feature construction and prediction, incremental scaler fitting, and memory-mapped matrices where needed. Derive row counts and offsets from the declared member populations and site windows. Account for internal fitting allocations and measured peak memory; mapping feature arrays alone does not bound the MLP fit. Do not use legacy feature matrices populated with **true** ELM spinup inputs.

---

## 3. Robustness testing and evaluation

### Development-only robustness

Within the 819 development members, perform repeated **80/20 member-wise train/validation splits** (approximately **655 training / 164 validation members** per repetition), synchronized across sites and stages.

Require **20 repetitions** for the selected configuration, with any expansion to **50** treated as a separately planned resource decision. In each repetition, train the **complete three-stage chain** from its training members and evaluate end-to-end on its unseen validation members. Save the member lists/seeds, configurations, per-repetition metrics, held-out predictions or reproducible residual summaries, and enough provenance to compare repetitions and quantify repetition-to-repetition variability. The 205-member fixed test pool must not enter these experiments or any selection of uncertainty summaries or error scales. Do not repeat large hyperparameter searches inside the robustness repetitions.

### Metrics, residuals, and downstream uncertainty support

Evaluate the selected spinup C/N targets at member/site level and evaluate GPP/SR separately at both **hourly** and **daily-aggregated** resolution. Report results **per site** and **pooled**, explicitly recording each site's time coverage because sites may have different forcing windows. Any later site-weighting rule, cross-site decision metric, or worst-site gate must be defined in the applicable iteration plan before results are examined.

For GPP and SR, each robustness repetition must provide conventional predictive **R²** using `r2_score`, RMSE, MAE, signed bias, and residual standard deviation at both resolutions, plus reproducible residual-distribution summaries with declared quantiles. Correlation or squared correlation may be retained as an additional diagnostic, but must not be mislabeled as predictive R². Preserve the distributions of every metric across all 20 repetitions rather than reporting only a pooled or median score.

Construct daily errors by first aligning the held-out ELM targets and full-chain hourly predictions under the same timestamps and valid-data mask, aggregating both to declared daily values with an explicit coverage rule, and only then calculating daily residuals and metrics. Do **not** approximate a daily surrogate error by dividing hourly RMSE or residual spread by \(\sqrt{24}\). For every site, resolution, target, and repetition, preserve site identity, global PPE member identity, timestamps or reproducible day groups, expected and valid coverage, masks, units, aggregation rules, and residual sign convention.

For the full-profile spinup C/N targets, report site-specific held-out RMSE, MAE, signed bias, residual standard deviation, relevant residual quantiles, and their distributions across the 20 repetitions. For these positive stock targets, also evaluate `log(predicted) - log(ELM target)` with log-space bias, residual standard deviation, RMSE/MAE, quantiles, and non-Gaussian/outlier diagnostics. Preserve paired held-out C and N predictions and target values with site, member, and repetition identity so the downstream MCMC project can estimate the site-specific 2×2 log-error covariance, including C–N covariance. Every result must identify the settled `soil1`–`soil4` full-profile target definition, gC/m² or gN/m² units, active-layer mask, layer thickness source, and integration depth.

Where the validated preprocessing provides member-level NEON-depth stocks, use the same held-out development members to calculate the small requested diagnostic between paired surrogate log errors and paired depth-correction log errors, including within-element and available cross-element correlations or covariances. This is part of normal robustness evaluation, not a new training experiment or release gate. Preserve the paired values needed to reproduce it and report whether ignored cross-source covariance appears small relative to the retained surrogate and depth covariance components.

All deployment-chain GPP/SR error estimates must come from the full three-stage prediction path using **predicted** upstream C/N and gated predicted same-hour GPP as applicable. Apply `gpp_output_policy="hard_zero_v1"` after conversion to physical units and before constructing every validation or deployment SR input. Comparisons that supply raw predicted GPP or true ELM C/N or GPP to a downstream stage may be retained only as explicitly labeled error-propagation diagnostics; they are not deployment-chain uncertainty estimates and must not supply MCMC surrogate-error scales.

Inspect training–validation gaps and end-to-end error propagation (spinup → GPP → SR) without prescribing additional training experiments beyond the existing 20-repetition design.

### Surrogate-error handoff for downstream MCMC

Integrate the uncertainty handoff with the normal robustness and artifact outputs rather than creating a separate uncertainty experiment. The surrogate campaign must provide:

- site-specific hourly and daily held-out error information for GPP and SR;
- site-specific paired full-profile C/N predictions, targets, log errors, biases, and 2×2 log-error covariance information;
- sufficient residual summaries to assess systematic bias, distribution shape, tails, and variability among repetitions;
- per-repetition metrics and the cross-repetition distributions used to derive any candidate fixed surrogate-error scale;
- the same-member surrogate/depth-error dependence diagnostic where member-level depth-adjusted preprocessing is available, without using fixed-test members to estimate coefficients or covariance inputs;
- reproducible provenance linking results to the surrogate configuration and version, global train/validation member lists, upstream-prediction mode, source-data identities, coverage/masks, units, and temporal aggregation rules; and
- a documented, reproducible interface by which downstream MCMC development can select a fixed site/target/resolution surrogate-error component without recomputing or reverse-engineering the robustness analysis.

The surrogate project supplies the empirical surrogate-error component only. It does not estimate observational uncertainty, combine errors in quadrature, choose the final likelihood, or perform posterior inference; those responsibilities remain in the downstream MCMC campaign. Any fixed-scale summary must be reported alongside signed bias and distribution diagnostics so widening an error scale is not presented as correction of systematic bias.

Document that hourly errors may be serially correlated and GPP/SR errors may be cross-correlated; repeated validation sets overlap across the 20 member-wise splits; site windows and valid coverage differ; and robustness models train on approximately 655 members whereas the final surrogate trains on all 819 development members. These limitations constrain interpretation of uncertainty-scale precision and transfer to the final artifact. The fixed 205-member test set may evaluate a frozen surrogate, but it must not select an uncertainty model, tune an error scale, or motivate architecture changes while retaining a pristine-test claim.

### Fixed-test evaluation

After feature choices, hyperparameters, and the upstream-prediction strategy are selected using development data, train the frozen ABBY/JERC chain on all **819 development members**, then perform the simple two-site evaluation on the **205 fixed test members**. Save the models, feature schema, split manifest, sitewise/pooled scores, predictions, and provenance. Do not reuse older released models unless their training-member provenance proves that all fixed-test members were excluded.

When the other seven sites are introduced, continue to use only the 819 development identities for further fitting, tuning, and robustness work. The later nine-site fixed-test evaluation reuses the same 205 member identities under the disclosure above.

Cross-fitting, if explored later, should be compared to the direct method on matched **development validation splits**, not chosen using final-test performance.

---

## 4. Code and development structure

### 4.1 Main repository implementation

Maintain the shared member manifest, data validation, stage fitting, upstream-feature
generation, coupled inference, evaluation, and versioned artifact contracts in the normal
repository source tree on the development branch. Reuse the existing spinup and forcing
implementations where their scientific and interface contracts agree. Keep preparation,
fitting, inference, and evaluation on the same feature recipes and site windows. Preserve
historical readers and releases while adding validated profiles for new implementations.
Use focused tests for member isolation, scientific input rejection, upstream-feature
provenance, bounded prediction, and deterministic release replay. These are responsibility
boundaries, not mandatory file or class names.

### 4.2 Development records

`development/three_stage_surrogate/` holds the campaign plan, workflow, handoff, iteration
records, compact evidence, HPC scripts, diagnostics, and development-specific tools. Core
surrogate code belongs in the normal source tree. The workflow governs iteration initialization,
execution authority, evidence, and closeout; this plan supplies scientific direction only.

### 4.3 Suggested development progression

1. **Data contracts:** Validate declared inputs, exact PPE design and parameter/member mapping,
   settled soil-only full-profile restart targets, site-specific forcing/GPP/SR time axes,
   feature inputs, units, schemas, coverage, and eligible members. Establish each dataset's
   deterministic global split and reusable data-contract validation before training.
2. **Two-site spinup baseline:** Implement the pooled ABBY/JERC spinup C/N loader, fixed feature
   schema, training, flexible member prediction, versioned development artifact, physical/log
   evaluation, and package validation. Use development members only: a small integration smoke
   fit followed by one synchronized 655-member fit / 164-member validation baseline. Judge this
   step on technical/package gates, not a performance threshold. Keep release fitting and the
   downstream C/N handoff separate from baseline selection.
3. **Spinup configuration finalization and handoff:** Use only held-out development evidence to
   decide whether a separate spinup-configuration experiment is needed. Once frozen, refit the
   selected spinup configuration on all 819 development members, publish its validated artifact,
   and generate one consistently in-sample predicted C/N handoff for GPP development.
4. **Two-site GPP development:** Build, validate, and if necessary tune the pooled hourly GPP
   stage using the frozen spinup artifact and predicted C/N handoff. Preserve timestamp-aware
   feature construction and a flexible deterministic inference interface before publishing the
   full-development gated predicted GPP handoff needed by SR, with the physical-unit gate and
   `gpp_output_policy="hard_zero_v1"` recorded in configuration and artifact provenance.
5. **Two-site SR development, configuration selection, and three-stage integration:** Build the
   pooled hourly SR stage from predicted C/N and same-hour gated predicted GPP, validate deterministic
   spinup -> GPP -> SR inference without ELM upstream outputs, and freeze an SR configuration using
   development-only member-grouped evidence. Based on the completed spinup and GPP implementation
   and search evidence, this step may combine structure/smoke validation and configuration
   selection when the technical prerequisite and pre-locked search requirements above are
   satisfied. Keep release fitting, robustness uncertainty, and fixed-test evaluation separate.
6. **Two-site tuning and robustness:** Settle remaining full-chain choices within the development
   pool; complete the required 20 synchronized robustness repetitions; evaluate full-chain
   hourly/daily flux residuals and the declared spinup targets; and publish the reusable
   surrogate-error handoff with its limitations.
7. **Two-site fixed test:** Freeze and refit the selected chain on all 819 development members,
   then perform the simple 205-member ABBY/JERC test without tuning from its results.
8. **Successive PPE and multi-site expansion:** Validate each new dataset's support, member
   population, split, and site/time contracts independently. Extend from ABBY/JERC to
   OSBS/SOAP and then the remaining sites as declared inputs become available. Preserve
   earlier dataset and artifact identities while scaling preparation, fitting, and
   development-only robustness to all nine sites.
9. **Nine-site fixed-test evaluation and release:** For the PPE1 design, refit the frozen nine-site chain on the 819
    development members, evaluate the reused 205-member fixed test with the required disclosure,
    and produce reusable deterministic model artifacts plus site-specific flux and paired
    full-profile C/N uncertainty diagnostics.
10. **Integration:** Review implementation and tests, then merge validated code from the
    development branch back to `pmcpu`.

A later **cross-fitting experiment** can be added when development validation suggests meaningful train/inference mismatch. Generalized preparation, fitting, evaluation, release, and inference require technical validation against historical PPE1 prediction behavior and configured multi-site fixtures.

The independent MCMC campaign owns branch integration, adapter changes, prior/release
compatibility decisions, observation-time mapping, and MCMC execution. Any consumer must
continue checking the applicable release, snapshot, split, uncertainty, and implementation
identities until a new compatibility profile is separately validated there.

---

## Expected outcome

A reproducible, pooled nine-site **spinup → GPP → SR** surrogate that accepts new PPE parameter vectors and site forcing inputs, supplies predicted upstream features throughout, and has documented robustness, held-out performance, and reproducible site/resolution-specific surrogate-error diagnostics for downstream MCMC. Site labels remain explicit metadata, while approved physical and climatological descriptors provide model inputs. Its two spinup outputs are the settled soil-only, full-profile `TOTSOMC` and `TOTSOMN` stocks; NEON depth correction remains outside the surrogate. The first implementation uses **direct in-sample sequential training**, while keeping the architecture open to **out-of-fold cross-fitting**. Flux uncertainty outputs are derived from the full deployed chain, and paired C/N outputs support downstream covariance estimation. Code lives in the normal repository source tree; the dedicated development folder preserves the experiment history.
