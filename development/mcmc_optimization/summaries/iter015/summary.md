# Iter015 — Four-site PPE2 production calibration candidates

- Status `completed`; phase `closed`; closed `2026-12-07T20:33:45-07:00`.
- Work type `implementation | initialization | production sampling | scientific assessment | parameter export`.
- Acceptance `pass_with_scientific_limits`; decision `ppe2_four_site_production_calibration_candidates_released`. The closed state takes effect after the approved local no-push closeout commit.
- Campaign plan SHA-256 `c3fdf7b8cd9ee4e158b4221056a6d673d0d3a4d1e5e43ee329d18be38d12aea8`; workflow SHA-256 `5d55cbfd76aeee00d36f5e98629a2f41815c84ed324f8de41ecb3bc8b7547b10`; aligned, no deviation. Frozen production configuration SHA-256 `8352205e9ce983c7c2738af8199e8da7dc249a22f2e9d44c3f4028826cc8176e` retains the validated PPE2 prior, releases, uncertainty, four-thread/chunk-16 numerical policy, observations and likelihood.

Generalized production entry points passed independent source review, four-site numerical preflight, PPE1 regression, fresh initialization geometry and eight exact actual-target restart fixtures. Exactly 4,096 new Sobol states/site were evaluated once. All four sites routed to L1/W8 and formed six independent 64-walker populations. The uncapped 48-leaf M3 array completed 2,048 steps and four scheduled checkpoints/chain with **6,291,456** exact proposals, no repeat leaf and movement in all walkers.

Post-processing retained 6,336 origins/site and re-evaluated 24,969 unique candidate vectors, plus 128 bounded development-member diagnostics. Four site products, 60 F01–F11 PNG/SVG figure pairs, 36 directed cross-site evaluations, eight explicit scientific-hypothesis assessments and four parameter exports passed independent review.

| Site | Balanced winner | Standardized GPP / SR / C / N errors | Qualified descriptive families |
| --- | --- | --- | ---: |
| ABBY | `abby_c05437` | 0.583 / 1.901 / 0.881 / 1.108 | 0 |
| JERC | `jerc_c05028` | 0.528 / 0.551 / 0.032 / 0.134 | 0 |
| OSBS | `osbs_c05000` | 0.431 / 0.363 / 0.158 / 0.391 | 0 |
| SOAP | `soap_c00432` | 0.434 / 4.796 / 0.114 / 0.379 | 2 |

Against archived PPE1 balanced winners, PPE2 improves 0/4 ABBY and 3/4 JERC standardized errors; different priors and surrogate releases prevent a causal feasible-space conclusion. ABBY selected SR bias is −2.626 versus archived −2.005, so the underestimate is not reduced. SOAP's selected GPP/SR biases are both negative (−0.097/−6.282), but SR fit remains poor. OSBS's apparently favorable surrogate fit is qualified by 100% of observed SR below the PPE2 development P05 and a bounded 32-member existing-ELM comparison; calibrated-tail ELM accuracy remains unresolved. C/N ratio discrepancies improve at ABBY/JERC while stock and covariance limitations persist. No directed transfer vector beats the receiving site's local balanced winner in all four errors (0/36). The production ledgers contain 4,824 unit-saturation and 2,763 physical-mapping rejection events; counts alone do not establish their causal effect on exploration.

Each eligible site has an ELM-compatible `clm_params_opt.nc` and a three-row OLMT parameter table. Row 1 is its actual balanced winner; rows 2–3 are distinct actual Pareto/top-balance candidates chosen by the predeclared diversity rule. Export validations report physical-vector round trip, exact site-template hashes and unchanged unrelated NetCDF content. No ELM simulation was run, and export does not demonstrate improved full-ELM performance.

The final compute-node validator passed `ITER015_FINAL_INTEGRITY_PASS sites=4 production_proposals=6291456`, report SHA-256 `454fc747ecc8d9980681e629a2d9534af12e7146ecc7c0f51386417d7998698c`. Accepted-work nonproposal evaluations are 46,933; all attempts charge **48,189/60,000**, including failed preflight work. Fixture proposals are **8,192/16,384** and production proposals **6,291,456/7,340,032**. All **13/13** submissions and **6/6** shared retries are terminal; the 13 accounting files contain 255 rows (223 completed, 32 preserved failed), manifest SHA-256 `4d0e8d15abea2d8d54d2b9f8361027bc5820c766ee174e49ccb2980d8d48596f`. Root apparent size after final monitoring is about 34.74 GB, below 64 GiB. The final validator's batch MaxRSS was 20,969,320 KiB, only 2,200 KiB below its 20 GiB Slurm allocation; this narrow margin is a future resource-planning caveat.

Independent synthesis, export and terminal final-result review records have SHA-256 `327856589afd6dbd047dc0f59651a1355c14e5c0a66beeb9d0052c0dc5021693`, `cf3aa15cd2df78b0b052b216b852ec10273384397bf6e24937efcf91ff8f8ba9` and `0d21cab418540a62c530f0b8fe3c4ab812a7f42e9331e9581b44a8bca875bf6b`. The immutable validator report records budget-ledger SHA-256 `1cde34cec280c2a50a7d2363e5d3d3598c70170de1a6f182b3bbe22300fca5d7` before its own terminal fields; post-terminal ledger SHA-256 is `8bba8372927bdd15c747e0150c91914b61ecda157f10f1f91adb0160d00af000`. Both identities are preserved.

The static four-record validator passed `ITER015_FOUR_RECORD_VALIDATE_PASS jobs=13 rows=255 figures=60 exports=4`; source SHA-256 `9937522ca1841ede821c66d41e2d0aae143fbac0a330599ea1be1c8c46be7947`, preserved command/output/result record SHA-256 `c68fcd87a21ed3c3318c88eb67e96681cc82fbb37943fdfa94f50da9b05a853a`.
Independent read-only closeout review passed, record SHA-256 `31671967f537ec7b09f53ef02a5ea8ff0b84a4e29a3538d7e512c0d3f75e3461`.

These are explored **calibration candidates**, not converged posterior draws, credible intervals or global MAP estimates. Cross-population disagreement, boundary occupancy, poor ABBY/SOAP SR fit, unresolved OSBS tail behavior, SOAP's heuristic DT-only GPP error and protected-member depth-operator caveat remain scientific limits. No ELM verification, chain extension, new scientific release or next iteration is initiated.

Detailed evidence is in the [iteration report](../../iterations/iter015.md) and the approved external root `/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter015_ppe2_four_site_production_calibration`.
