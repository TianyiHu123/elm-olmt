# Iter018 additive MCMC compatibility handoff

This records a corrected surrogate implementation candidate for future MCMC-side integration review. It does not approve a merge, alter the independent MCMC branch, or run MCMC. The Iter017 handoff and its `validated-coupled-generalized-iter017-v1` candidate remain historical evidence. The existing published PPE1 `validated-coupled-release-v1` identity and release artifacts remain unchanged.

## Public prediction contract

`engine.predict(parameter_matrix, site=..., forcing=..., time=..., start=..., end=..., member_chunk=16)` still accepts physically ordered 18-parameter rows and returns `totsomc`, `totsomn`, `gpp_raw`, `gpp`, and `sr` in input member/site/hour order with site, time, parameter, snapshot/split/artifact and target-free provenance. C/N are `gC/m^2` and `gN/m^2`; fluxes are `gC/m^2/day`. `gpp` applies the exact physical-unit `hard_zero_v1` gate before SR input. For large ensembles, `predict_to_arrays(...)` uses the same prediction path and writes fluxes to caller-owned arrays or memmaps, returning paired C/N. In-memory and array outputs matched exactly on all 20 four-site output comparisons and five PPE1 output comparisons at `member_chunk=16`.

The corrected v2 fit artifacts bind actual training IDs, excluded validation IDs, configured site windows and model configurations, release identity, `train_validation` versus `all_development` scope, and fixture/production status. Evaluation, diagnostics and release staging reject mismatches. Release staging requires the evaluation configuration; production publication additionally requires an all-development fit and non-fixture provenance. Complete chunked scientific scanning rejects unsupported parameters, invalid metadata/units/targets, masks/fill/nonfinite values and nonpositive C/N before snapshot publication. Rolling-feature calculations and forcing history remain unchanged; inference and evaluation honor configured v2 model windows. The legacy PPE1 `params` directory dependency remains.

## Corrected candidate implementation profile

Candidate ID for **future MCMC-side validation**: `validated-coupled-generalized-iter018-hardening-v1`. The reviewed source inventory is `development/three_stage_surrogate/slurm/iter018/iter018_execution_manifest.sha256`, SHA-256 `66074f4034dbcb691afb5fc6639ec10382611509bcd0e1aec622a5fa100573bf`. After any normal merge, require the exact source hashes below and rerun MCMC-side integration validation:

| Source | SHA-256 |
| --- | --- |
| `model_ELM/three_stage_general.py` | `ef98e50e9f251ba365b764ff9cad133429e64cf91202978f83276ad0fcb8652d` |
| `model_ELM/three_stage_general_cli.py` | `d9786b5bf5d7665fd9b9dcc56cb8bcff2896426ebd90e05576c63abbee93659e` |
| `model_ELM/three_stage_prediction.py` | `7bbaf1fbae80af29a98fcad90156f6ab46a169b45b04dd45b13073622adce294` |
| `model_ELM/three_stage_inference.py` | `07807e195b9166227ba7f294b7a5062eff51c53050cdb20e0ab4a70f6c41a53d` |
| `model_ELM/three_stage_data.py` | `9a48353ea33cdd7dceb020e792e8f5745178a81ef2e6e517374873574b7941c5` |
| `model_ELM/three_stage_coupled_release.py` | `9483e27eefe23f553c68ee9b174cbb2b5975efd1c631c1d5e453594987b45fc2` |
| `model_ELM/three_stage_spinup.py` | `841b162ebc08e4cb4df26f2c183d7fa3f9eb9ec4c008187c0698d9a4f7616c56` |
| `model_ELM/three_stage_spinup_release.py` | `7a1009b189f3be3cadd8a7977a64794f1466374c874248e2744536b586b3a303` |
| `model_ELM/three_stage_gpp.py` | `e2c22e556a2b23901dc6ca38feadcac9b8c7a7d96032c8de07f37d486bc3a818` |
| `model_ELM/three_stage_sr.py` | `b1db611c3fa3592623f7fdddf515b67331a42fb210001461a11bee511fb38710` |

The PPE1 snapshot `39b05495a57bfc9f323df67b47c0110dadfbf508b3159cde7ce1a6c59dfd187a`, split `99467dea4d34834c4ea4aaea9e416620cd9bc16310f567f7b7fc1735abe74fce`, outer release manifest `4bdc91e2eed6ad8b8228bbc814767fe739a649599c197fade4bf9256ceab543a`, catalog `89a636b98b3866d6721e663c5b7ee3a9a7698248c8355dde0d9d4fe1fd4285da`, artifact manifest `eaed33d620711fd491042e78e6988146b16585c29b9c4904170afa1855ce1c48`, and Iter015 uncertainty handoff `c9282bbad9abc2d6519329018ca9be026171f071e6e689a44fb2af102784f436` remain frozen. Iter017 parity report `5263689073f7a41aee9c7f36ab7bf2acceae82d6b84c6e0045c0fdaf0954aae8` was reproduced byte-identically in Iter018: 45 comparisons, zero failures and zero maximum difference at fixed `rtol=atol=1e-6`. The new parity extension SHA-256 is `687ddab20f7d89c7dd684e7306f8eb0c388d273d66b73c12ccb048059146aa7a`. The four-site fixture extension SHA-256 is `39b46d0e578c0bbd3dd14b655f51ac570d915d6bd01ae7a4cc368e01609f9c2b`: 22 prior plus 12 new negative cases passed, with 4,037,548 scientific values scanned and 20 zero-difference array comparisons. Independent read-only reviews passed both runtime gates.

The independent MCMC worktree was inspected read-only on `feature/mcmc-optimization` HEAD `94bf1273ffc73e772932236809fee37a9600f22d`. Its posterior calls `engine.predict(...)` with its configured `member_chunk`, checks `contains_elm_truth=false`, and currently uses the PPE1-only `validated-coupled-release-v1` loader. A future integration should add a separate dispatch for this Iter018 candidate while retaining the existing PPE1 implementation/source/artifact/uncertainty checks. Validate the merged source hashes, ordered outputs/units/gate/provenance, 16-member calling convention, and negative identity/input cases before enabling it.

PPE2 remains a separate MCMC decision: the current loader/prior require PPE1 `release_0001` and ABBY/JERC; the coupled adapter pins the PPE1 two-site release; observation mapping fixes ABBY/JERC, 61,320 no-leap hours and 720-hour history. The generalized surrogate does not relax these likelihood, prior or time restrictions. PPE2 conditional `k_s4` support requires its own approved prior/release compatibility work. No MCMC branch merge, implementation change, or execution occurred in Iter018.
