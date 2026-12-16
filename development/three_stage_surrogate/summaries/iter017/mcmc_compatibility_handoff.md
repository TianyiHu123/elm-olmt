# Iter017 MCMC implementation compatibility handoff

This is a surrogate-side implementation handoff, not an MCMC release approval or merge.
The observed independent MCMC head was `62e2ffa69c4d35b90208080b5a880079223e6b37`
on `feature/mcmc-optimization`; that worktree had in-progress edits and was read only.

## Public engine contract

`engine.predict(parameter_matrix, site=..., forcing=..., time=..., start=..., end=...,
member_chunk=...)` accepts physical ordered 18-parameter rows and returns `totsomc`,
`totsomn`, `gpp_raw`, `gpp`, and `sr`, with site/time/parameter fields and target-free
provenance. `gpp` is `hard_zero_v1` in physical units before SR input. C/N outputs are
`gC/m^2` and `gN/m^2`; GPP/SR are `gC/m^2/day`. The engine and release expose ordered
parameter names and bounds, C:N constraints and, where declared, conditional `k_s4` support
(PPE2); PPE1 `k_s4` remains independent. They also expose supported site order,
per-site no-leap origin/hour count, training-member count, snapshot/split/artifact identity,
release name, output units and gate policy. `load_general_release` accepts historical PPE1
v1 artifacts and new v2 packages; the production prediction CLI loads the released coupled
path and verifies outer manifest, catalog and nested artifact identity.

## Validated surrogate implementation profile candidate

Proposed profile ID for a **future MCMC-side validation**:
`validated-coupled-generalized-iter017-v1`. The source inventory is locked by
`development/three_stage_surrogate/slurm/iter017/iter017_execution_manifest.sha256`,
SHA-256 `926b06a5619ad876c005180e835c80d3d366ab53f23e7e3b920c733e206a9121`.
Required source hashes after the normal merge are:

| Source | SHA-256 |
| --- | --- |
| `model_ELM/three_stage_general.py` | `3974f49f2bd3dc465ddab34e1ed4d1df98eb08e3caf53fa7f45d738d1208d4c7` |
| `model_ELM/three_stage_general_cli.py` | `d8493db2a964aabf55df75341b107d3c86161d675a2b85df12f05d5c1d279577` |
| `model_ELM/three_stage_prediction.py` | `7bbaf1fbae80af29a98fcad90156f6ab46a169b45b04dd45b13073622adce294` |
| `model_ELM/three_stage_inference.py` | `07807e195b9166227ba7f294b7a5062eff51c53050cdb20e0ab4a70f6c41a53d` |
| `model_ELM/three_stage_data.py` | `9a48353ea33cdd7dceb020e792e8f5745178a81ef2e6e517374873574b7941c5` |
| `model_ELM/three_stage_coupled_release.py` | `9483e27eefe23f553c68ee9b174cbb2b5975efd1c631c1d5e453594987b45fc2` |
| `model_ELM/three_stage_spinup.py` | `841b162ebc08e4cb4df26f2c183d7fa3f9eb9ec4c008187c0698d9a4f7616c56` |
| `model_ELM/three_stage_spinup_release.py` | `7a1009b189f3be3cadd8a7977a64794f1466374c874248e2744536b586b3a303` |
| `model_ELM/three_stage_gpp.py` | `e2c22e556a2b23901dc6ca38feadcac9b8c7a7d96032c8de07f37d486bc3a818` |
| `model_ELM/three_stage_sr.py` | `b1db611c3fa3592623f7fdddf515b67331a42fb210001461a11bee511fb38710` |

The PPE1 snapshot `39b05495a57bfc9f323df67b47c0110dadfbf508b3159cde7ce1a6c59dfd187a`,
split `99467dea4d34834c4ea4aaea9e416620cd9bc16310f567f7b7fc1735abe74fce`,
outer release manifest `4bdc91e2eed6ad8b8228bbc814767fe739a649599c197fade4bf9256ceab543a`,
catalog `89a636b98b3866d6721e663c5b7ee3a9a7698248c8355dde0d9d4fe1fd4285da`,
and artifact manifest `eaed33d620711fd491042e78e6988146b16585c29b9c4904170afa1855ce1c48`
remain unchanged. The Iter015 uncertainty handoff, products manifest and final validation
hashes were reverified as `c9282bbad9abc2d6519329018ca9be026171f071e6e689a44fb2af102784f436`,
`293277a89bfa55bed100bf2e00476d26c39614e22dfb1a81eb3953c823df77e9`, and
`fed360f89b181dfb70166cdf05b18b91deb167737d022a9f6369cc0641dee2b6`.

PPE1 prediction parity used the existing fixed-test oracle
`9e7463b736cfa896acacf91dd354ff0a30ae71479e98a3db793f711a539c25d6`.
The bounded parity report SHA-256 is
`5263689073f7a41aee9c7f36ab7bf2acceae82d6b84c6e0045c0fdaf0954aae8`:
45 comparisons across ABBY/JERC, two fixed-test members, early/later windows and five outputs
had zero failures and zero maximum absolute difference at fixed `rtol=atol=1e-6`; direct
and chunked calls plus the production CLI were included. The four-site fixture report SHA-256
is `4b35f3c886247bdbbde8255d853bab39790f0199879470300f395a5e051b171e`;
it exercised v2 preparation, two bounded fits/evaluations, release reload, serialisation,
five generalized CLI commands plus the production prediction CLI, no-leap/site-specific
windows, target-free inference and 22
negative-input cases. These reports validate the surrogate implementation only.

## Later integration steps and remaining restrictions

1. Start a temporary integration branch from the **then-current** MCMC head and perform a
   normal merge of the tested Iter017 commit. Preserve any independent MCMC work and resolve
   conflicts explicitly.
2. In the existing `model_ELM/mcmc_three_stage_release.py` loader, add a focused dispatch for
   the candidate implementation profile. Keep `validated-coupled-release-v1` and the existing
   PPE1 source/artifact/uncertainty hash checks intact; never overwrite or remove them. For the
   new profile, require the post-merge source hashes above, unchanged PPE1 identities, exact
   public interface/output/unit/gate/target-free checks, the bounded parity report hash, and
   negative identity/input checks. Validate the merged source again before enabling it.
3. Separately scope any PPE2 support: `mcmc_prior.Prior18.require_release_compatibility` and
   `mcmc_three_stage_release.ThreeStageReleaseConfig.validate` still require PPE1 and
   `release_0001`; `mcmc_coupled_adapter.load_ppe1_coupled_release` still pins the PPE1
   two-site release, 819-member training partition and source files. PPE2 conditional `k_s4`
   prior behavior differs and requires its own approved prior/release compatibility decision.
4. Observation-time mapping remains PPE1-only: `mcmc_three_stage_observations` fixes
   ABBY/JERC, origin `2018-01-01 00:00:00`, 61,320 no-leap forcing hours and canonical
   observation hours from that origin; `mcmc_three_stage_posterior` enforces a 720-hour
   history and a contiguous hour-zero forcing prefix. Generalized surrogate site periods do
   not by themselves relax those observation and likelihood restrictions.

No MCMC branch merge, implementation change, or MCMC run was performed in Iter017.
