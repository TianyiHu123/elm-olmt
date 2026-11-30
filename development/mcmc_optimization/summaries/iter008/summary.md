# Iter008 — replicated initialization and move comparison

- Status `completed`; acceptance `pass`; decision `fixed_screen_complete_ranking_inconclusive`.
- Plan SHA-256 `5ee74c5208f489c540f21a8c13ce0fbe0ed84ea1d6c9043d6eece2293a0860c0`; alignment `aligned`, deviation `none`. Reviewed starting HEAD `62e2ffa69c4d35b90208080b5a880079223e6b37` on `feature/mcmc-optimization`.
- Frozen PPE1 18-parameter independent ABBY/JERC daily GPP+SR+joint C/N posterior; CV 0.30; no-leap `[720,61320)`; coupled surrogate `release_0001`; fixed Iter015 uncertainty and PPE1 depth products; explicit public-loader observation `release_0002`; prior-unit/logit boundary-v2 geometry and corrected snooker. The released GPP/SR day counts are ABBY 333/1083 and JERC 463/2046, all with 24 eligible hours.
- External evidence root: `/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter008_initialization_move_matrix`. Source/package SHA-256 `b97a1a15b37a3f528efdef952c210b7bc0c3d9783731a6f8c7cb6c7d0b671c5b`/`f98dd00b64b412801f547d69ebc79aff931086c7ea14aac1260ac354ffbd8ab1`; independently reviewed population gate `7fe2215ce96d04c7ec31f4563c8e13308aa6e25e21b4aee3ab49bac0e549b4bc`.

## Execution and integrity

Preflight attempt 001 failed the original JERC resource projection; the user approved an 8-hour preparation/JERC limit and measured resource retries. Preflight attempt 002 passed full target, numerical, move, restart, resource and storage gates. Preparation attempts 001/002 failed the original I2 simultaneous minimum/median/range relative gate; their candidate evidence and independent gate-rejection review are preserved. The user approved a strict minimum-separation-only I2 gate and further same-issue corrections without another approval. Preparation attempt 003 produced twenty independently reviewed populations. All ten I2 populations improved minimum pairwise separation over their own shadow I1, while median distance was lower in all ten and mean dimension range lower in nine; I2 is exploratory and no overall-coverage superiority is claimed.

The two uncapped site arrays ran all 60 fresh chains: 64 walkers × exactly 512 steps, checkpoints 128/256/512, 1,966,080 generated/examined/completed proposals and 170,888 accepted transitions. Each site/initialization/realization used one exact saved 64-walker population across M0/M1/M2, with distinct sampler seeds and paths. All 30 leaf, 30 batch and 30 extern rows per site were `COMPLETED 0:0`; no sampler repeat was needed. Eight submissions in total; 207 combined terminal accounting rows, including preserved historical preflight/preparation failures. The diagnostics job passed, rechecking full backend/proposal-ledger identities and producing the fixed comparison. Run size was 10.05 GB under the 24 GiB cap.

| Evidence | SHA-256 |
| --- | --- |
| Complete sampling-accounting gate | `efd6195b25e361c251466349b78c6c631ad745967456d5fb6782b6b04c35ae9f` |
| All eight submissions, 207 terminal rows | `4a129259fc9def5b1dcf5604f40c8c26c3c6b19be410ed9d3876be37b66a51ae` |
| Full comparison `diagnostics/comparison.json` | `f239c543a6faf90208d8e207db795eba8fa12e7b2025534c9df74d46a99da280` |
| Compact comparison | `0ef810fc437978e1c6d0d665c718172b6570b18c707a61382bf33ab51cdde203` |
| Independent result review, `pass_with_concerns` | `29b3b249a34f236642d0c30e7d9a50077862474e1d39f2075737764d8e667f22` |

Static four-record validator `development/mcmc_optimization/slurm/iter008/validate_closeout_iter008.sh` source SHA-256 `8d1e328df49170fb438a451f6e8500bdc30674e9a6071da1ec6c1c2ac7dc6447` passed (`ITER008_FOUR_RECORD_VALIDATE_PASS`); preserved output SHA-256 `29cc785cd1ac8dbbc148edde1e3d0cdbc3dd4dd0ab8f91da4993958f34ba322f`.
Independent read-only closeout review `pass`, `reviews/closeout_review.json` SHA-256 `f4a54031d55a4b95d4fa60239b15bb51e315b663787b2d816dcb14b4cf3cc622`.

## Fixed-window result

| Site | Move | Sustained I1/I2 | Median late acceptance | Median late squared jump, zeros included |
| --- | --- | --- | ---: | ---: |
| ABBY | M0 | 5/5, 5/5 | 0.0339 | 0.00425 |
| ABBY | M1 | 5/5, 5/5 | 0.0941 | 0.00335 |
| ABBY | M2 | 5/5, 5/5 | 0.0959 | 0.00345 |
| JERC | M0 | 1/5, 3/5 | 0.0151 | 0.00528 |
| JERC | M1 | 5/5, 4/5 | 0.0265 | 0.00391 |
| JERC | M2 | 5/5, 5/5 | 0.0431 | 0.00201 |

JERC M0 fails the predeclared four-of-five sustained-movement gate. The late-second-block median squared jump is 2.1–7.0% of startup across the six site/move groups. All twenty paired M1/M2-versus-M0 move contrasts, all five realizations per initialization, per-block/move/walker acceptance, per-parameter jumps, late immobility/dwell times, physical/unit/logit trace medians, numerical-event counts, boundary occupancy, likelihood/prior/Jacobian components and 240 bounded scientific predictions are retained in the full comparison and trace CSV. Late near-boundary walker fraction spans 0.786–1.0; proposal ledgers record 13,792 natural physical-endpoint and 20,519 unit-saturation events.

Large late within-policy parameter-median ranges and cross-initialization differences remain. Every one of twelve policy-level autocorrelation/ESS assessments is inadequate: zero parameters pass the declared 50-autocorrelation-time and half-window agreement criteria. ESS, MCSE, ESS per evaluation/hour and R-hat are withheld. The 512-step screen does not establish posterior convergence, calibrated intervals, or credible sampling-efficiency superiority. The independent read-only result review passed with these scientific concerns and found no artifact defect.

**Decision:** the fixed screen is valid and complete, but the move/initialization efficiency ranking is inconclusive. For a resource-bounded longer confirmation, prioritize ABBY M1 and JERC M1/M2 with both I1 and exploratory I2 and independent starts; ABBY M0/M2 are not scientifically ruled out. The planning-only Iter009 proposal in `iterations/iter008.md` suggests 30 fresh 4096-step chains, 7,864,320 proposals, subject to a new reviewed runtime contract, preflight, resource/storage budget and explicit user approval. No chain extension, tuning, new iteration, plan amendment or push occurred in Iter008.
