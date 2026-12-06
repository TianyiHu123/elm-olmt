# ELM Three-Stage Surrogate MCMC Optimization Development Plan

**Repository:** [TianyiHu123/elm-olmt](https://github.com/TianyiHu123/elm-olmt)  
**Future integration target:** `pmcpu`, subject to a separate review after development  
**Development branch:** `feature/mcmc-optimization` (created; plan changes are committed independently of implementation iterations)  
**Development record:** `development/mcmc_optimization/`  
**Related plan:** [`development/three_stage_surrogate/PLAN.md`](https://github.com/TianyiHu123/elm-olmt/blob/feature/three-stage-surrogate/development/three_stage_surrogate/PLAN.md)  
**Computing:** UA Puma for surrogate-based initialization, MCMC, and diagnostics; NERSC Perlmutter for source ELM PPE and any later full-ELM verification  
**Status:** Campaign-level scientific and engineering contract; the validated ABBY/JERC PPE1 release and inputs are the active baseline. PPE2 integration and iteration approvals are separate.

## Project context, goal, and scope

Finalize a reusable three-stage calibration pipeline using the **frozen, pooled, three-stage ELM surrogate** (spinup C/N → hourly GPP → hourly soil respiration, SR) and validated site-specific scientific inputs. **The current operational scope is ABBY and JERC**, with independent **18-dimensional** ELM parameter targets for each site under the original PPE1 (`NEON_ppe_vertc`) prior and coupled surrogate `release_0001`. The pooled surrogate is shared; parameter targets and calibration ensembles remain site-specific. Preserve the operational calibration-candidate product and its explicit convergence limitations. The nine eventual target sites are **ABBY, JERC, OSBS, SOAP, RMNP, TALL, TEAK, WREF, YELL**; expansion requires validated site-specific inputs. Defer four-site PPE2 integration to a separately approved integration phase. Optional PPE2-prior implementation support does not activate PPE2 scientific calibration.

Reuse the current scrambled-Sobol candidate search, optional multistart local refinement, diverse candidate pool, `emcee` ensemble sampling, checkpointing, and diagnostic infrastructure wherever compatible. Implement reusable science and inference code under `model_ELM/` and appropriate repository-root entry points. Keep iteration records, HPC scripts, and development-specific tools under `development/mcmc_optimization/`; this directory is **not** a standalone Python package. Do not alter existing released workflows unintentionally.

**In scope:** observation/forcing alignment; explicit scientific priors; deterministic full-chain inference; resolution-specific likelihoods and fixed uncertainty inputs; reusable site-specific initialization and configuration-driven M3 ensemble production; operational candidate, prediction, trade-off, temporal-residual, chain, and reproducibility diagnostics.

**Out of scope for the current PPE1 release:** retraining or redesigning the three-stage surrogate; four-site PPE2 integration; fitted observation-error, covariance, bias, or depth-fraction parameters; fitted or parameter-dependent temporal covariance and cross-variable covariance beyond the fixed joint C/N formulation below; simultaneous/hierarchical multisite calibration; full ELM simulations inside the MCMC likelihood. These are optional future extensions, not hidden dependencies. L1 is the site/observable-specific, fixed calendar-gap-aware AR(1) Gaussian working likelihood. Its marginal uncertainty remains the published fixed uncertainty; its correlation coefficients are estimated once from diagnostic residuals, frozen before sampling, and never added to the eighteen inferred parameters.

**Key dependency:** MCMC requires versioned surrogate artifacts with trustworthy end-to-end inference and held-out uncertainty diagnostics. Do not silently substitute true ELM spinup C/N or GPP for predicted upstream inputs. The separate surrogate plan owns the training/validation process. **Prior identity, sampling domain, trained parameter support, surrogate release, and uncertainty provenance must be compatible.** Changing only the prior switch cannot turn a PPE1 surrogate into a PPE2 surrogate.

---

## 1. Inputs, scientific contract, and preflight

### 1.1 Authoritative inputs

- **Parameters:** use the original 18-parameter PPE1 `NEON_ppe_vertc_parmfile`, `generate_scramble_sobol.py`, and associated metadata as the **active default**. Preserve the separately supplied PPE2 `generate_scramble_sobol.py`, `SAMPLING_ppe2.md`, and `sobol18_1024.txt` identities for a **selectable but scientifically inactive** `ppe2` prior. Record each design's parameter names/order, bounds, PFT indices, transforms and conditional rules, seed, and software versions. The selected design's authoritative files define its support; do not infer bounds from model weights.
- **Surrogate:** currently the published **PPE1 coupled** spinup/GPP/SR `release_0001` via `model_ELM.three_stage_coupled_release.CoupledThreeStageInference`, with its scalers, feature schemas, time/calendar and forcing-history requirements, training-member provenance, and checksums. The full chain predicts all upstream quantities from a proposed parameter vector. A future PPE2-trained release must have an independently validated artifact identity and a separately approved integration phase.
- **Uncertainty:** for PPE1, reuse and validate the **Iter015 development-only 20-repetition handoff**: GPP/SR errors at *hourly and daily* resolutions and paired full-profile spinup C/N errors. Record biases, error distributions, per-repetition RMSE/MAE, site-specific C–N covariance, and derivation of fixed error inputs. **Do not rerun the PPE1 robustness study merely to start MCMC.** A future PPE2-trained surrogate requires its **own** held-out uncertainty estimates and depth coefficients; PPE1 values cannot be silently transferred. The protected fixed-test members must not enter surrogate training, surrogate uncertainty estimation, or surrogate retuning. The separately defined full-ensemble depth observation operator in Section 1.2 is an explicit exception for depth-operator estimation only.
- **Flux observations:** user-preprocessed GPP and SR NetCDF observations with timestamps, units, quality masks, optional uncertainty variables, and provenance. GPP may provide `GPP_mean`, `GPP_halfdiff`, and/or a configured `GPP_err`; SR may provide `SR_err`. Validate actual variable names against each declared file rather than assuming they exist.
- **Soil observations:** user-provided `NEON_soilC_N_CN.csv` with one positive C stock and one positive N stock per site, units of gC/m² and gN/m², and `effectiveDepth_m`. Verify provenance/processing, effective depth, and anomalous site-level ratios (including TALL) before production use.

At preflight, enforce exact site identity, 18-parameter schema, configured surrogate input/output definitions, unit conversions, complete source identities, forcing/observation timestamp overlap, **ELM no-leap calendar** handling, valid masks, and positive finite uncertainty values. Reject mismatches rather than guessing a replacement dataset. Keep site-specific observational windows; do not truncate all sites to a common period.

### 1.2 Settled spinup interface and fixed observation-depth operator

The frozen spinup surrogate supplies exactly two soil-only, full-profile stocks:

\[
(\widehat C_{s,\mathrm{full}},\widehat N_{s,\mathrm{full}})
=f_{\mathrm{spinup}}(\theta,z_s),
\]

with units gC/m² and gN/m². It does not perform NEON depth correction. The MCMC project exclusively owns the site-specific observation operator

\[
\widehat C_{s,D}(\theta)=\bar f_{C,s}\widehat C_{s,\mathrm{full}}(\theta),
\qquad
\widehat N_{s,D}(\theta)=\bar f_{N,s}\widehat N_{s,\mathrm{full}}(\theta),
\]

where \(D\) is the site's validated NEON effective observation depth. The fractions are fixed site/element inputs, not inferred parameters. Initial **PPE1** preprocessing gives the following descriptive estimates from all 1,024 PPE1 members at each site:

| Site | NEON effective depth | Mean C fraction | Mean N fraction |
| --- | ---: | ---: | ---: |
| ABBY | 2.0 m | 0.709296 | 0.707732 |
| JERC | 2.0 m | 0.757688 | 0.756602 |

For the fixed **PPE1 MCMC observation-depth operator**, adopt the already characterized site-specific means of member-level C and N depth fractions from **all 1,024 PPE1 members** in the previously validated ABBY/JERC spinup-preprocessing NetCDFs. The depth operator is a fixed empirical transformation of full-profile ELM soil stocks, not a refit of the frozen surrogate. Reuse the existing PPE1 preprocessing reports, source hashes, and diagnostic results; read the member-level files only as needed to obtain full-precision operator and paired depth-error covariance values and to verify consistency with the published summaries. Do not rerun ELM restart integration or generate redundant depth-preprocessing figures. Record source identities, the 1,024-member population, estimator, effective observation depth, stock definitions, units, and adopted numerical coefficients. Because the 205 historically protected fixed-test members contribute to this final depth operator, those members are **not independent tests of the combined surrogate-plus-depth operator**; this does not retroactively change the completed independent evaluation of the frozen full-profile surrogate. For additional sites, require an equally documented eligible full PPE-specific depth-preprocessing ensemble. **PPE2 depth fractions/covariance must come from its own PPE2 preprocessing and compatible surrogate/uncertainty release before PPE2 scientific inference is activated; never transfer PPE1 values.** The two-output surrogate architecture and MCMC ownership of depth correction remain unchanged.

### 1.3 Inference execution and performance contract

The published `CoupledThreeStageInference` delegates to `FoldThreeStageInference.predict_to_arrays`, which **batches hourly GPP and SR feature rows** (bounded by `member_chunk`); it is not inherently an hour-by-hour model invocation. The older `FrozenThreeStageInference` uses a deterministic one-row prediction kernel, so the MCMC adapter must select and record the **coupled release path** rather than accidentally reverting to the older path. Batching does **not** guarantee affordable posterior evaluation, especially for long windows and many MCMC proposals. Forcing-window feature generation, site-context loading, scaler work, stage predictions, and memory allocation may still dominate.

**Early engineering gate:** before setting large candidate budgets or production chain lengths, measure reproducible cold/warm **coupled-surrogate evaluation** time and peak memory, then measure full posterior-call time once the likelihood adapter is available on the target Puma environment for representative ABBY/JERC forcing windows, both single-proposal and plausible batch sizes. Separate artifact loading/preprocessing from per-proposal cost; record thread settings, hardware, exact release, window length, output resolution, and projected Sobol and MCMC walltime from measured throughput. Check deterministic replay and scientifically equivalent stage/likelihood outputs under any batching or caching proposal. Define acceptable resource budgets from evidence at the iteration kickoff, not from an unmeasured claim of speed.

If measured throughput is inadequate, propose a **separately reviewed infrastructure optimization** (for example, safe caching of site-static/forcing features, bounded batching, or avoiding repeated loading); require numerical equivalence and provenance checks before adopting it. This gate belongs to the campaign plan because it affects feasibility, but the optimization design, code changes, and benchmarks belong to approved iteration records. **No inference-engine rewrite or performance experiment is authorized by the plan revision itself.**

---

## 2. Parameter prior and sampling domain

Require a versioned `prior_id` with two variants: **`ppe1` (default; active scientific baseline)** and **`ppe2` (optional implementation, inactive for science until separately approved integration binds compatible surrogate, uncertainty, depth and observation inputs)**. Load the selected design's exact order, bounds, conditional draws, and provenance. This **prior density** is evaluated at every MCMC proposal; the Sobol candidate pool only provides **initial walker positions**, not a discrete prior. Switching priors changes the target posterior and the identity of all candidate pools and checkpoints: never reinterpret or resume an old run under the other prior.

For PPE1 production, all eighteen physical parameters use the validated
`ppe1_prior_unit_logit_boundary_v2` sampling map: the PPE1 inverse-prior map converts each
prior-unit coordinate to physical space, and a logit converts each prior-unit coordinate to
the sampler coordinate. Preserve the validated boundary numerical policy and Jacobian; this
description does not authorize a change to their mathematics. PPE2 sampling remains inactive.

| PPE parameter family | Names / rule | Physical prior | PPE1 production coordinate |
| --- | --- | --- | --- |
| Other decomposition rates (7) | `k_l1`, `k_l2`, `k_l3`, `k_s1`, `k_s2`, `k_s3`, `k_frag` | Independent bounded **log-uniform** in both designs | Prior-unit logit |
| `k_s4` (1) | `k_s4` | **PPE1:** independent log-uniform on `[2e-5, 2e-4]`. **PPE2:** conditional log-uniform on `[8e-5, min(1e-3, k_s3)]`, with normalized conditional density | Prior-unit logit |
| Respiration fractions (6) | `rf_l1s1`, `rf_l2s2`, `rf_l3s3`, `rf_s1s2`, `rf_s2s3`, `rf_s3s4` | Independent bounded **uniform** | Prior-unit logit |
| Other scalar traits (2) | `act25`, `leaf_long` | Independent bounded **uniform** | Prior-unit logit |
| Leaf and root C:N (2) | `leafcn`, `frootcn` | **Uniform leafcn**, **conditional-uniform frootcn** | Prior-unit logit, with joint support check |

The generator's default C:N construction (subject to exact persisted PPE metadata) is

\[
L=\mathrm{leafcn}\sim U(L_{\min},L_{\max}),\quad a(L)=\max(R_{\min},L+g),\quad b=\min(R_{\max},W-g),
\]
\[
R=\mathrm{frootcn}\mid L\sim U(a(L),b),\qquad g=0.5,\;W=\mathrm{livewoodcn}=50.
\]

For the documented PPE list, `leafcn` is bounded 15–40, `frootcn` is listed as 40–60, and the effective upper bound is 49.5. `livewoodcn` is **fixed**, not an additional inferred parameter. Preserve the **sequential conditional distribution**, not merely the inequalities or a joint-uniform density over the feasible polygon. Require \(a(L)<b\).

Let \(K\) be all eight decomposition rates, with the same conditional C:N limits \(a(L), b\) in both variants. **PPE1** draws `k_s4` independently. **PPE2** draws \(k_{s4}\mid k_{s3}\sim\mathrm{LogUniform}(\ell_4,u_4(k_{s3}))\), where \(\ell_4=8\times10^{-5}\), \(u_4(k_{s3})=\min(10^{-3},k_{s3})\), and the upper limit must exceed the lower limit. Within each design's complete support, the physical-space log densities, up to parameter-independent constants, are

\[
\log p_{\mathrm{PPE1}}(\theta)=-\sum_{k\in K}\log k-\log[b(L)-a(L)]+\mathrm{const},
\]
\[
\log p_{\mathrm{PPE2}}(\theta)=-\sum_{k\in K}\log k-\log\!\left[\log\!\left(\frac{u_4(k_{s3})}{\ell_4}\right)\right]-\log[b(L)-a(L)]+\mathrm{const}.
\]

Each density is \(-\infty\) outside **its own** support. The extra PPE2 log-width factor is a **conditional-prior normalization**, not an added uncertainty term in the likelihood. Implement the PPE2 conditional inverse Sobol map and density together: a simple `k_s4 <= k_s3` inequality with the independent PPE1 prior density is wrong.

Retain the physical-space prior as authoritative. For the validated PPE1 prior-unit/logit sampler, add its existing analytical transformation Jacobian to the **sampling-coordinate posterior**; a transformation by itself is not a normal/lognormal prior. For deterministic local optimization of the *physical* posterior in transformed coordinates, do **not** add a sampling Jacobian to its objective. Numerical tests must confirm **both variants'** density, conditional normalization and relative ratios, support, inverse Sobol maps, and physical/transformed posterior equivalence. Validate selected-prior/support versus selected-release compatibility before inference; never clip, extrapolate, or silently truncate an incompatible prior to the released surrogate's support.

---

## 3. Site-specific likelihoods

For site \(s\), let \(\theta_s\) be its independent 18-parameter vector. The initial four-variable posterior is

\[
\log p(\theta_s\mid y_s)=\log p(\theta_s)+\ell_{s,\mathrm{GPP}}+\ell_{s,\mathrm{SR}}+\ell_{s,CN}+\mathrm{const}.
\]

Report the GPP, SR, and joint C/N likelihood contributions and their valid-observation counts separately. GPP and SR retain their initial conditionally independent pointwise Gaussian formulation. C and N use the fixed joint covariance below rather than independent likelihood terms. No arbitrary balancing weights are applied between fluxes and stocks in a site's baseline posterior.

### 3.1 GPP and SR: independent Gaussian residuals

For \(v\in\{\mathrm{GPP},\mathrm{SR}\}\) at a chosen hourly or daily resolution, use

\[
\ell_{s,v}(\theta_s)=-\frac12\sum_{i\in\mathcal V_{s,v}}\left[\frac{(y^{obs}_{s,v,i}-\widehat y_{s,v,i}(\theta_s))^2}{\sigma^2_{s,v,i}}+\log(2\pi\sigma^2_{s,v,i})\right],
\]
\[
\sigma^2_{s,v,i}=\sigma^2_{\mathrm{obs},s,v,i}+\sigma^2_{\mathrm{sur},s,v,\mathrm{resolution}}.
\]

Use independently configurable `GPP.resolution` and `SR.resolution`; **daily/daily is the first baseline**. Hourly surrogate inference remains intact even when a flux's likelihood is daily: always aggregate predictions and observations to identical validated day groups and consistent flux units. Daily rates are daily means; a daily-integrated quantity must be handled consistently on both sides. Define a minimum daily-coverage rule explicitly and record excluded days; full valid 24-hour days are the conservative initial default.

**Observation uncertainties:**

- **GPP:** the user supplies `GPP_mean=(GPP_DT+GPP_NT)/2` and signed `GPP_halfdiff=(GPP_DT-GPP_NT)/2`. The initial heuristic observational standard deviation is `max(abs(GPP_halfdiff), 0.10*abs(GPP_mean), positive_absolute_floor)` in the **same resolution and units as the likelihood**, unless a validated configured `GPP_err` provides the authoritative uncertainty. Partitioning-method disagreement is a **proxy**, not a calibrated full measurement error; never double count it if `GPP_err` already incorporates it. Preserve the signed half-difference for diagnostics.
- **SR:** use valid provided `SR_err`; otherwise `max(0.10*abs(SR_obs), positive_absolute_floor)` at the likelihood resolution. Apply a fixed, documented fallback; do not estimate `sigma_SR` in MCMC.
- **Daily observations:** estimate/derive observation uncertainty at the *daily* scale from source data and their dependence assumptions; **do not automatically divide hourly errors or hourly surrogate RMSE by \(\sqrt{24}\)**. Derive daily surrogate errors from actual daily-aggregated held-out predictions versus targets.

The absolute floors, error-source precedence, coverage rules, and observation preprocessing versions must be configured and frozen per run, not selected after seeing posterior results. Treat physically valid zero/nighttime fluxes and occasional negative GPP measurements according to explicit QC rules, rather than removing all nonpositive fluxes by default.

### 3.2 Soil C and N: joint bivariate lognormal likelihood

Apply the fixed depth operator in Section 1.2 to obtain positive depth-compatible predictions. Define

\[
\mathbf d_s(\theta)=
\begin{bmatrix}
\log C_s^{obs}-\log\widehat C_{s,D}(\theta)\\
\log N_s^{obs}-\log\widehat N_{s,D}(\theta)
\end{bmatrix}.
\]

With an optional fixed, independently estimated prediction-bias correction \(\boldsymbol{\mu}_{s,\mathrm{pred}}\), define \(\mathbf e_s(\theta)=\mathbf d_s(\theta)+\boldsymbol{\mu}_{s,\mathrm{pred}}\) and

\[
\ell_{s,CN}(\theta)=-\frac12\left[
\mathbf e_s^T\boldsymbol{\Sigma}_{s,\mathrm{total}}^{-1}\mathbf e_s
+\log|\boldsymbol{\Sigma}_{s,\mathrm{total}}|
\right]+\mathrm{const}.
\]

Freeze the 2×2 covariance for each site and observational-CV configuration before MCMC. Do not add uncertainty, covariance, depth-fraction, or bias parameters to the 18-dimensional parameter vector. Under the initial assumption that observation, surrogate, and depth-correction errors are mutually uncorrelated,

\[
\boxed{
\boldsymbol{\Sigma}_{s,\mathrm{total}}=
\boldsymbol{\Sigma}_{s,\mathrm{obs}}+
\boldsymbol{\Sigma}_{s,\mathrm{sur}}+
\boldsymbol{\Sigma}_{s,\mathrm{depth}}
}.
\]

#### Observation covariance

Use a **30% observational coefficient of variation** as the baseline and fixed **20%** and **50%** sensitivity cases. Convert each assumed CV to log-space variance with

\[
\tau_{\mathrm{obs}}^2=\log(1+CV^2),
\qquad
\boldsymbol{\Sigma}_{s,\mathrm{obs}}=
\begin{bmatrix}
\tau_{\mathrm{obs},C,s}^2&0\\
0&\tau_{\mathrm{obs},N,s}^2
\end{bmatrix}.
\]

For the 30% baseline, each diagonal entry is approximately 0.08618. Initial C and N observation errors are independent. The CV values are sensitivity assumptions, not empirically established NEON measurement-error estimates.

#### Surrogate covariance

For PPE1 held-out development member \(m\) in robustness repetition \(r\), retain the paired full-profile log errors

\[
\boldsymbol{\delta}_{s,m,r}^{sur}=
\begin{bmatrix}
\log\widehat C^{full}_{s,m,r}-\log C^{full}_{s,m}\\
\log\widehat N^{full}_{s,m,r}-\log N^{full}_{s,m}
\end{bmatrix},
\qquad
\boldsymbol{\Sigma}_{s,\mathrm{sur}}=
\operatorname{Cov}(\boldsymbol{\delta}^{sur}_s).
\]

For the **PPE1 baseline**, estimate a site-specific 2×2 covariance, including the C–N term, using development-only held-out predictions from the existing 20 repetitions. When a PPE2 surrogate is trained, repeat the **uncertainty estimation** on its own development held-out predictions instead of transferring the PPE1 covariance. Preserve paired values and per-repetition estimates, summarize variation among repetitions, and document the estimator used to produce the one fixed covariance selected for MCMC. Because validation members overlap among repetitions, do not treat repeated occurrences as independent replicates when quantifying estimator precision. The protected fixed-test members must not select or estimate this covariance.

#### Depth-correction covariance

For element \(v\in\{C,N\}\) and eligible member \(m\) of the full PPE-specific depth-preprocessing ensemble, define

\[
\varepsilon_{v,s,m}^{depth}=\log\left(
\frac{\bar f_{v,s}S^{full}_{v,s,m}}{S^{NEONdepth}_{v,s,m}}
\right),
\qquad
\boldsymbol{\Sigma}_{s,\mathrm{depth}}=
\operatorname{Cov}
\begin{pmatrix}
\varepsilon^{depth}_{C,s}\\
\varepsilon^{depth}_{N,s}
\end{pmatrix}.
\]

Completed **PPE1** ABBY/JERC preprocessing gives these 1,024-member full-ensemble summaries (rounded here; do not use report-rounding as numerical likelihood inputs):

| Statistic | ABBY | JERC |
| --- | ---: | ---: |
| C log-error SD | 0.152458 | 0.139499 |
| N log-error SD | 0.155987 | 0.141593 |
| C–N log-error correlation | 0.998835 | 0.999092 |
| C log-error mean | 0.011174 | 0.009329 |
| N log-error mean | 0.011633 | 0.009577 |

The corresponding full-ensemble covariance matrices, rounded for presentation, are approximately

\[
\boldsymbol{\Sigma}_{ABBY,\mathrm{depth}}=
\begin{bmatrix}
0.02324&0.02375\\
0.02375&0.02433
\end{bmatrix},
\qquad
\boldsymbol{\Sigma}_{JERC,\mathrm{depth}}=
\begin{bmatrix}
0.01946&0.01973\\
0.01973&0.02005
\end{bmatrix}.
\]

For the PPE1 production depth operator, use the existing 1,024-member fraction and depth log-residual estimates; verify or recover the **full-precision paired 2×2 covariance** from the existing member-level ABBY/JERC preprocessing NetCDFs if it was not already stored at full precision. Record the covariance estimator and require agreement with the earlier reports within their printed precision. This is a bounded numerical extraction/verification, **not** new ELM spinup preprocessing, restart processing, surrogate fitting, or a mandatory 819/205 rerun. Keep the 819/205 split strictly for the frozen surrogate training and held-out uncertainty provenance. The near-one C–N depth-error correlations are not the total likelihood-error correlations; the total correlation follows from the sum of all three covariance components.

#### Cross-source independence diagnostic, bias, and numerical handling

Retain zero cross-source covariance in the initial total-covariance formula. During normal surrogate robustness evaluation, calculate the empirical within-element and available cross-element correlation or covariance between \(\boldsymbol{\delta}^{sur}_{s,m,r}\) and \(\boldsymbol{\varepsilon}^{depth}_{s,m}\) on the same held-out members. Report whether these omitted terms are small relative to the retained surrogate and depth components. This is a diagnostic only—not a new experiment, additional training campaign, or release gate. If dependence is substantial, document its potential effect and consider a directly estimated combined surrogate-plus-depth covariance only as a later refinement; do not automatically alter the baseline likelihood.

Record surrogate and depth prediction biases separately. Under the initial additive-error approximation, the optional fixed correction may combine the **Iter015 development-only surrogate-error mean** with the separately characterized **full-ensemble PPE1 depth-error mean**, \(\boldsymbol{\mu}_{s,\mathrm{pred}}=\boldsymbol{\mu}_{s,\mathrm{sur}}+\boldsymbol{\mu}_{s,\mathrm{depth}}\), with the sign convention in \(\mathbf e_s\) above. Do not conflate bias with variance, inflate covariance to hide systematic error, or fit a bias in MCMC.

Require positive finite observed, full-profile, and depth-adjusted stocks. A nonpositive surrogate stock returns `-inf` and triggers artifact/domain diagnostics rather than clipping. Require every total covariance to be finite, symmetric, and positive definite; use stable covariance estimation and Cholesky/linear-solve and log-determinant calculations rather than an explicit matrix inverse in implementation. Do not replicate either stock observation across hours or days.

The preprocessing provides additional scientific context: modeled NEON-depth log C/N stock correlation is near 0.9998 at ABBY and JERC; member-level modeled C:N ratios are approximately 10.10 ± 0.25; and observed NEON C:N ratios are approximately 13.94 at ABBY and 12.19 at JERC. Treat these as possible structural stoichiometric limitations. Distinguish correlation of modeled stocks from surrogate prediction-error covariance, depth-error covariance, and observational-error covariance. No additional identifiability study is a prerequisite for the initial likelihood.

### 3.3 Error estimation and limitations

For each site and available flux-likelihood resolution, use **out-of-sample full-chain errors** from the **selected surrogate's own** development validation (the existing Iter015 handoff for PPE1; a separately validated handoff for any future PPE2 release); preserve site-wise biases, RMSE, MAE, residual distributions, repetition-to-repetition variability, and the selected fixed uncertainty scale. Calculate daily errors by aggregating each held-out member's hourly ELM and surrogate predictions *before* taking daily residuals. For an initial constant Gaussian flux-error scale, a root-mean-squared held-out residual is defensible if reported alongside bias and residual standard deviation; a systematic bias is **not** automatically solved by widening uncertainty.

The flux quadrature formula assumes observation and surrogate errors are independent, while the initial C/N covariance formula assumes mutual independence among observation, surrogate, and depth errors subject to the diagnostic above. Neither formulation represents all ELM structural discrepancy. Hourly errors may be serially correlated, GPP/SR errors may be cross-correlated, and robustness validation sets overlap. Document these limitations and inspect the existing standardized-residual diagnostics before interpreting narrow posterior intervals as well calibrated.

### 3.4 Controlled likelihood targets and operational calibration candidates

The published independent-Gaussian daily GPP/SR plus joint C/N likelihood at weight 1 is the **L0 scientific baseline** and historical comparison. Select **L1 and W8** for subsequent ABBY/JERC operational ensemble exploration; W4 remains a documented offline sensitivity. L1 replaces the independent Gaussian term only for a qualified GPP or SR group with a normalized fixed AR(1) Gaussian likelihood using actual no-leap calendar-day gaps. If neither flux group qualifies at a site, explicitly substitute L0 for L1 at that site and record the fallback reason; do not label the independent target as correlated L1. W8 retains the independent flux terms and multiplies the existing joint C/N log-likelihood by 8. W4 and W8 are **generalized calibration objectives**, not ordinary Bayesian posteriors under the L0 observation model. The fixed joint C/N covariance, depth operator, prior, eighteen-dimensional parameterization, observation masks, and published marginal flux uncertainties remain unchanged. All configurations carry distinct immutable target identities. A checkpoint may resume only under its exact target; a cross-target resume must fail.

For each site and eligible flux group, sort eligible observations chronologically and use the **first two-thirds for correlation estimation** and the remaining third for temporal assessment; freeze the exact split, eligibility rule and calendar identities. Select representative initialization states using **estimation-period data only**. Estimate lag-one correlation from those states after *diagnostic-only* removal of residual mean and annual-harmonic structure; retain those terms in actual calibration residuals. Require adequate estimation-period adjacent-pair evidence of persistent dependence and a valid finite correlation within the positive-definite AR(1) domain to qualify the group for L1. Record the predeclared sufficiency rule, correlation sign/strength rule and estimator in the approved iteration contract. A later-period correlation difference above 0.20 or inadequate later-period assessment is a **warning**, not an automatic L1 rejection; report the warning and retain qualified fixed coefficients. If estimation evidence is inadequate or correlation invalid, use the independent flux term for that group and record the reason. Preserve actual calendar gaps, fixed marginal uncertainties and immutable observation/target identities. Do not refit correlation as parameters move. The later-period assessment remains diagnostic and cannot independently validate an ensemble fitted with the full-record likelihood.

For an explicitly labeled operational **calibration-candidate** product, require technical target/restart validity, actual GPP/SR and individual C/N prediction and error reporting, reproducible candidate provenance, material parameter-family and equifinality assessment, and transparent local/global convergence limitations. Full posterior convergence is desirable but is not a mandatory candidate-release gate. Do not label candidates as converged posterior draws, certified global MAP estimates, calibrated credible intervals, or assign family/seed frequencies posterior-probability meaning. A posterior or credible-interval claim still requires its own convergence and calibration evidence. Candidate comparisons across different targets use observables, errors and trade-offs; absolute posterior scores are not directly ranked across targets. Combine explored candidates **within each site** across L1/W8 (or L0/W8 under the recorded no-qualified-AR fallback) for descriptive operational selection while retaining every originating target, run, population, seed, chain position, score and source identity.

---

## 4. Candidate search and walker initialization

Establish a reusable **scrambled Sobol candidates → cached coupled-surrogate predictions → estimation-period AR(1) screening → immutable target rescoring → high-score/diverse pool → independent walker populations** workflow for the 18-parameter site-specific targets. Cache only identity-bound predictions and reuse them across compatible target scores; preserve score components and target-specific provenance.

1. Draw a new 18-D Owen-scrambled Sobol sequence with an **initialization seed distinct from the PPE design seed**. Use power-of-two blocks and configurable staged budgets. Map each unit coordinate through the selected provenance-checked generator: log-uniform for seven shared independent rates, independent PPE1 or conditional PPE2 `k_s4` log-uniform, linear uniform for `rf_*`, `act25`, `leaf_long`, and `leafcn`, and conditional-uniform for `frootcn`. Validate selected prior, release and support before prediction.
2. Evaluate the coupled surrogate once per distinct candidate and cache full-chain predictions with parameter, site, forcing, release, time, mask and source identities. Derive representative states and fixed AR(1) coefficients from estimation-period observations only. Rescore cached predictions under each immutable target using its own fixed coefficients and prior; record each component, eligible count, target identity and numerical replay checks. Never transfer a score across targets.
3. Select promising but diverse anchors using target-specific scores and a recorded cross-target selection rule. Retain optional multistart local refinement only when justified by bounded evidence; optimization seeks the **physical posterior mode**, not the transformed-density mode. Build a high-score/diverse site pool using **prior-unit** distances, including separated descriptive regions where present, and validate walker geometry in the actual sampling coordinates. Enforce conditional support and check numerical rank, nondegenerate span, uniqueness and finiteness. Counts and geometry thresholds belong to an approved iteration contract.
4. Construct multiple independent valid walker populations from the site pool, with distinct recorded source selections and seeds. Reuse each population's **exact physical starting positions** across L1/W8 (or L0/W8 under the recorded fallback) for matched comparisons; re-evaluate every walker under each current target before its fresh chain. Save unit-space and physical states, pool/selection rules, target-specific component scores, source candidates, population identities and reproducibility evidence. Maintain site-specific pools; do not transfer old 14-parameter/`fit_error=True` scores or silently reuse scores under a different likelihood, prior or release.

The initialization design only helps **start** the ensemble. The prior remains a continuous density evaluated for every proposed vector. High initial scores and independent populations do not by themselves establish posterior convergence.

---

## 5. MCMC inference and scientific diagnostics

Use configuration-driven **M3 `emcee` ensemble production** with matched independent starting-population identities across L1/W8 (or L0/W8 under the recorded fallback) within each site, fresh target-specific runs, and exactly 18 inferred physical parameters (no fitted error variances). Lock move mixture, walkers, steps, checkpoints, seeds, resources, matched-population mapping and stop rules in the approved iteration contract. Preserve the validated `ppe1_prior_unit_logit_boundary_v2` mapping, its boundary numerical policy, analytical sampling Jacobian and exact C:N support without changing their mathematics. Reject invalid geometry, mapping or restart states rather than clipping, reflecting or silently replacing them. A different coordinate or move design requires its own parity and geometry validation.

Before production, permit **bounded thread benchmarking** on the selected HPC compute environment only under an approved runtime contract. Compare elapsed time and peak memory with fixed inputs, threads and seeds; require numerical parity of predictions, likelihood components, proposal/restart behavior where applicable, and retained candidate ranking within predeclared tolerances before changing production threads. Save complete raw chains, log-prior and component log-likelihoods (or reproducible evaluations thereof), log posterior, transformed/physical coordinate metadata, walker acceptance fractions, checkpoints, restart provenance, and non-overwriting per-site and per-target outputs. A failed numerical evaluation must return a documented `-inf` posterior or explicit error, never a finite fabricated likelihood. Distinct seeds and populations support sensitivity and convergence assessment.

**Required reports:** trace and stationarity plots; per-parameter autocorrelation time and effective sample size when estimable; acceptance by walker; prior-bound occupancy; within-target comparison across matched independent populations; target-specific component scores; predicted and observed GPP/SR series with actual dates, residual/QC diagnostics, and depth-adjusted individual C/N stocks; fixed covariance and bias provenance; parameter marginals, joint views and correlations; and explicit local/cross-population/global convergence limitations. Avoid declaring convergence solely from one high-scoring point or aggregate statistic. Retain raw draws when plots or summaries use bounded samples.

### 5.1 Operational calibration ensemble and reusable scientific products

After technical validation, combine explored candidates **within each site** across likelihood configurations into one descriptive operational calibration ensemble. Preserve the complete originating target, prior/release/observation/uncertainty identities, run, population, seed, walker, step, raw target-specific component scores and parameter coordinates. Use a predeclared bounded **run-balanced** sampling rule so long or highly autocorrelated runs do not dominate by row count; deduplicate exact or tolerance-defined repeated physical states while retaining all source references. Verify deterministic regeneration, hash/identity binding, finite scores, prediction replay and stable selections. This ensemble is an explored-state candidate set, not a pooled posterior sample; its candidate counts, family sizes and target frequencies are descriptive only.

Define a common, cross-target four-error vector from actual predictions on fixed eligible dates **for each observable within a site**: for each of GPP and SR, the root mean square of date-wise standardized residuals, \((\widehat y_i-y_i^{obs})/\sigma_i\), using frozen marginal uncertainty at each eligible date; for C and N separately, the absolute depth-adjusted log-stock ratio divided by its published marginal log-space standard deviation, \(|\log(\widehat S_D/S^{obs})|/\sqrt{\Sigma_{vv}}\) for \(v\in\{C,N\}\). Report corresponding signed and absolute relative stock errors, physical-unit flux RMSE, predicted and observed stocks, observation counts, temporal coverage, joint C/N diagnostics and source identities. Predeclare missing-data rules; do not compare absolute posterior scores across targets. Identify descriptive parameter families with a reproducible distance/cluster rule and stability checks, then compute non-dominated **family and site Pareto fronts** over the same four errors. For each eligible site candidate, rank it on each error among candidates within that site and select the candidate minimizing its worst rank (**rank-minimax**), with predeclared deterministic tie-breaks. The approved iteration contract must state explicit candidate-range restrictions and numerical cutoffs before selection. Keep target-specific winners and family representatives alongside balanced selections; none is a certified global optimum.

The scientific package must show flux–stock trade-offs, parameter ranges and compensation within and across families, C/N stoichiometry and covariance context, cross-site transferability by evaluating selected site candidates against the other site's validated inputs without pooling targets, actual predicted versus observed flux series and depth-adjusted stocks, temporal residual behavior in estimation and later periods, and chain/population diagnostics. State when a transfer evaluation is unsupported by site-specific release or inputs. Provide reusable plots with labeled sites, targets, units, periods, masks and candidate provenance: parameter and family maps, Pareto fronts, four-error trade-off views, flux time series and residual distributions, C/N stock and ratio comparisons, cross-site transfer matrices, and chain traces/acceptance/convergence panels. Publish machine-readable candidate, prediction, metric, family, Pareto, selection, provenance and plotting-manifest products sufficient for reproducible review and later ELM parameter-file generation; actual ELM file generation remains separately authorized.

**Verification:** test selected posterior vectors against full ELM where computationally feasible, but do not turn such verification into an inner-loop MCMC dependency. Distinguish emulator agreement from full-model validation.

---

## 6. Development code responsibilities and tests

Prefer extending established modules over duplicating the MCMC machinery. Review these **responsibility boundaries**, not mandated new file/class names:

| Existing code | Expected adaptation |
| --- | --- |
| `model_ELM/coupling_pipeline.py`, `initialize_pipeline.py` | Reusable 18-D Sobol candidates, identity-bound prediction cache, estimation-only AR(1) screen, immutable target rescoring, high-score/diverse pools, independent walker populations and provenance |
| `model_ELM/MCMC_forcing.py`, `model_ELM/MCMC.py` | Maintain validated GPP, SR and joint C/N terms and implement configuration-driven matched-population M3 production; keep all uncertainty inputs fixed and **remove `fit_error`** for the new path |
| `model_ELM/mcmc_three_stage_sampler_geometry.py`, `model_ELM/mcmc_geometry.py` | Preserve and verify the validated PPE1 `ppe1_prior_unit_logit_boundary_v2` map, boundary policy, Jacobian and exact support; reject incompatible prior/release combinations. PPE2 remains inactive for science. |
| `model_ELM/three_stage_coupled_release.py`, `model_ELM/three_stage_inference.py` | Adapt the published PPE1 coupled inference interface with minimal changes; benchmark full-chain throughput before considering separately approved caching/batching changes; preserve existing release behavior |
| `model_ELM/load_obs_nc.py`, `model_ELM/coupling_pipeline.py` | Reusable GPP/SR observation loading and time alignment; fixed site-specific C/N depth operator; validated observation, surrogate, and depth covariance inputs; uncertainty precedence and masks |
| `model_ELM/mcmc_diagnostics.py`, `model_ELM/mcmc_artifacts.py` | Reusable site-scoped candidate ensemble, run-balanced deduplication, family/Pareto/rank-minimax selection, prediction/temporal/chain plots and machine-readable output bundles |
| `model_ELM/optimization_config.py`, root campaign CLIs | Versioned configuration; no hardcoded 14-parameter count, SR-only target, or `fit_error=True` |
| `tests/` | Focused numerical/statistical/integration tests for the new posterior and pipeline |

Required tests should cover: inverse Sobol mapping versus **each PPE generator**; parameter order/bounds; PPE1 independent and PPE2 normalized conditional `k_s4` support **and density**; conditional C:N support **and density**; log-uniform prior ratios; coordinate Jacobian invariance; synthetic GPP, SR, and bivariate C/N likelihood calculations; exact depth-fraction application; covariance assembly and C–N off-diagonal retention; no fitted error/covariance/bias/depth-fraction dimensions; all four observed-variable contributions; valid missing-data/zero-flux handling; daily aggregation and uncertainty at native scale; chronological first-two-thirds estimation split, estimation-only representative selection, harmonic-removal diagnostic, calendar-gap AR(1), warning versus rejection routing and frozen target identities; invalid C/N stocks and non-positive-definite covariance; prediction-cache identity and target rescoring parity; valid independent populations, M3 geometry and exact restart; bounded thread numerical parity; run-balanced deduplication, deterministic family/Pareto/rank-minimax selection and candidate replay; preservation of legacy interfaces; surrogate end-to-end inference without true upstream ELM target leakage; and rejection of PPE2/release support mismatch.

A run must fail closed on **mismatched `prior_id`, PPE design metadata, surrogate training support/release, or uncertainty/depth provenance**; incompatible artifact schema, trained-site identity, wrong parameter count/order, unsupported stock definition, missing or inconsistent full-ensemble PPE-specific depth-operator inputs, fixed-test-contaminated **surrogate uncertainty** estimates, missing uncertainty provenance, non-finite/non-positive-definite covariance, corrupted checkpoint/pool hashes, or absent required observation overlap.

---

## 7. Experiment progression, validation, and extension points

### 7.1 Baseline configurations and comparisons

The scientific baseline remains **`prior_id=ppe1` with published coupled `release_0001`** and the validated ABBY/JERC four-observable inputs, daily GPP/SR and fixed joint C/N formulation. Iter002--003 validated the four-observable likelihood and immutable observation/depth products; later iterations established technical sampling and the operational calibration-candidate interpretation. Retain GPP+SR-only, C/N observational CV assumptions **20%, 30%, 50%**, and alternative independently configurable hourly/daily flux resolutions as controlled sensitivities only under separately approved contracts. These comparisons must not opportunistically change frozen production inputs or turn short-chain technical validity into convergence evidence.

Iter011 assessed L0/L1/W4/W8 and prepared technically valid ABBY/JERC populations and short chains. Select **L1 and W8** for the next operational ensemble exploration under the prospective estimation-period policy in Section 3.4; use **L0 instead of L1** only for a site with no qualifying AR(1) flux group and record why. W4 remains offline, and L0 remains the implemented baseline and historical comparison. Preserve Iter011's historical split, screening, warnings, evidence and plan identity without retroactive reinterpretation. The next production and scientific synthesis require a separate consolidated kickoff contract, including fixed input identities, benchmark and numerical gates, run mapping, resources and candidate products. This amendment grants no runtime, publication, production-chain, new ELM, surrogate-retraining, prior-change or site-expansion authority.

### 7.2 Proposed development sequence

1. **Prospective plan lock outside iterations:** approve and commit this scientific amendment separately; reconcile only the handoff's prospective plan identity. Preserve completed iteration records and their historical hashes.
2. **Reusable PPE1 pipeline:** bind the validated ABBY/JERC prior, release, forcing, observations, uncertainty and depth products; implement cached-prediction Sobol initialization, estimation-only AR(1) screening, target-specific rescoring and independent populations. Verify source and numerical identities before reuse.
3. **Bounded production preflight:** validate configurations, matched populations, M3 geometry, exact target restart and deterministic replay. An approved contract may include a bounded thread benchmark with numerical parity before locking production resources.
4. **Matched ensemble exploration:** run separately authorized ABBY/JERC L1/W8 configurations (or L0/W8 under a recorded site fallback) with matched populations and complete target/run provenance. Account for every task and preserve failures and raw chains.
5. **Operational scientific synthesis:** apply bounded run-balanced sampling, deduplication, common four-error metrics, descriptive families, family/site Pareto fronts and rank-minimax balanced selections; produce the plotting and machine-readable products in Section 5.1 with explicit convergence limitations.
6. **Later integration and extension:** consider additional sites only after their own validated observation, forcing/history, compatible surrogate, uncertainty and depth inputs exist. Four-site PPE2 integration is a separate approved phase with its own prior/release/depth/uncertainty gate. Review backward compatibility and scientific limits before any approved merge or full-ELM verification.

These are **campaign progression phases**, not approved numbered implementation iterations. Agree each iteration's implementation scope, numerical settings, resource budget and gates separately. Completing or committing this plan does **not** authorize Iter012 initialization, a benchmark job or a sampler run.

### 7.3 Development records

Use the established `README.md`, `MCMC_OPTIMIZATION_PLAN.md`, `WORKFLOW.md`, `ITERATION_SUMMARY.md`, `registry.csv`, `handoff/CURRENT.md`, and `iterations/`, `summaries/`, `slurm/`, `tools/`, and `templates/` records. Keep reusable optimization science code in `model_ELM/`. A reproducible **site campaign configuration** records observation paths, variable/resolution choices, uncertainty assumptions, source hashes, `prior_id`, PPE design and coupled-release IDs, PPE-specific depth/uncertainty handoff IDs, estimation/assessment split, fixed coefficients, target identities, seeds, candidate/pool/population settings, M3 sampling and benchmark settings, output destinations and product schemas. Numerical settings and resource caps are locked by the relevant iteration contract.

### 7.4 Multisite future placeholder

Expose a per-site function returning separate **GPP, SR, and joint C/N log-likelihood contributions** so a later multisite objective can combine them without rewriting inference. **Do not implement** shared-parameter, hierarchical, or site-balanced calibration in the current ABBY/JERC PPE1 phase. The user favors **equal site importance** if multisite calibration is added; this must become an **explicit, statistically justified combination policy** at that time, because averaging/normalizing site likelihoods changes the standard Bayesian posterior relative to summing independent observations.

---

## Expected outcome

A tested, provenance-complete, reproducible **ABBY/JERC PPE1 three-stage calibration pipeline** with exactly 18 physical parameters, validated fixed GPP/SR and joint C/N inputs, estimation-only fixed AR(1) screening, cached-prediction Sobol initialization, immutable L1/W8 targets (or L0/W8 under a recorded site fallback) and matched-population M3 exploration. Its deliverable is a site-specific, machine-readable **operational calibration-candidate ensemble** with actual prediction/error vectors, descriptive families, family/site Pareto and balanced representative products, temporal/chain diagnostics, reusable labeled plots, and complete source and candidate provenance suitable for later ELM parameter-file generation. It reports convergence limitations explicitly and makes no unsupported posterior, global-optimum or calibrated-interval claim. The optional PPE2 prior remains inactive for science until a separately approved four-site integration phase binds compatible PPE2 surrogate, uncertainty, depth and observations. Production budgets and numerical settings belong to approved iteration contracts; bounded thread benchmarking requires numerical parity before adoption.

## 8. Prospective PPE2 scientific integration

This section applies prospectively after separate approval. Earlier statements that PPE2 is an inactive future option describe the PPE1 baseline and completed iterations; they do not reinterpret historical plan identities or scientific products. PPE1 remains a supported historical scientific configuration with its own prior, coupled surrogate, observation release, uncertainty, depth operator, coordinate policy, sites, and numerical gates. Each site retains an independent target over exactly 18 physical ELM parameters.

PPE2 becomes eligible for scientific inference only when one validated configuration binds compatible PPE2 parameter-design and prior sources, the selected four-site coupled surrogate and its inference implementation, forcing/calendar and feature schemas, the site-specific observation release, development-only surrogate uncertainty, full-precision PPE2 depth operator, and a validated sampling-coordinate implementation and boundary policy. Independently review the source and product identities, observation masks, covariance assembly, numerical parity, and fail-closed compatibility gates before any PPE2 posterior preflight. Release names alone do not identify scientific behavior: a validated configuration supplies distinct prior, surrogate, inference implementation, observation, uncertainty, depth, coordinate, site, time, and numerical-policy identities. Reusable calibration stages must dispatch from those identities and preserve deterministic PPE1 compatibility.

For SOAP GPP in the four-site PPE2 observation release, use quality-accepted daytime partitioning alone under the established release_0002 temporal reconstruction and eligibility rules. Define raw GPP as the daytime value and gate the observation at zero. At the hourly observation-product scale use fixed sigma `max(0.10*abs(GPP_raw), 0.05)` in gC/m2/day units, with the established daily root-mean-square aggregation of hourly sigmas. Keep nighttime GPP and the daytime/nighttime half-difference explicitly missing; do not synthesize them or substitute the daytime series for nighttime. This 10% relative term is a fixed heuristic fallback for unavailable partitioning disagreement, not an empirical partitioning-error estimate or a surrogate-uncertainty replacement. The other sites and SOAP SR/soil observations retain the established observation-construction policy unless separately amended.

For the PPE2 depth observation operator only, use the complete eligible 1,024-member PPE2 spinup-preprocessing ensemble to estimate site-specific mean member-level C and N depth fractions, paired depth log-residual means, and paired depth covariance with sample `ddof=1`. The 205 protected fixed-test members remain excluded from surrogate fitting, retuning, selection, and surrogate uncertainty estimation. Their depth-operator contribution means they cannot serve as independent validation data for the combined surrogate-plus-depth operator. Retain the existing residual sign and fixed bias-correction convention, the 0.20/0.30/0.50 observational C/N CV configurations, and `Sigma_total = Sigma_observation + Sigma_surrogate + Sigma_depth` with its C-N off-diagonal under the existing cross-source independence assumption. Report available cross-source diagnostics without introducing a new covariance term.

The fixed L0/L1/W8 likelihood mathematics, site-specific observation windows, scientific candidate-selection rules, and explicit convergence limitations extend to a PPE2 configuration only after its integration gates pass. Bounded integration fixtures establish technical validity, not production calibration, posterior convergence, global MAP certification, or calibrated intervals. Four-site PPE2 production calibration requires a later, separately approved iteration and runtime contract.
