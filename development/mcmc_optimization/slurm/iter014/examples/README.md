# Calibration configuration examples

`ppe2_four_site_validation.json` is the Iter014 four-site integration fixture.
`ppe2_abby_single_site_validation.json` shows the same validated PPE2 release
with one active site. Both use `member_chunk=16`, four-thread sampling, the
registered `general-coupled-canonical-member-batch-v1` adapter, the PPE2
conditional prior, and `ppe2_prior_unit_logit_boundary_v1`. The selected
surrogate and observation releases both happen to use familiar release numbers;
the configuration binds each to its own root and SHA-256 fingerprints.

The historical PPE1 example is
[`../../iter012/config.json`](../../iter012/config.json). Its frozen v1 schema
remains supported by the historical adapter, including the PPE1 coupled
surrogate, observation `release_0002`, depth operator, and
`ppe1_prior_unit_logit_boundary_v2`. Its archived runtime root is a read-only
historical product, not a destination for a new run. A single-site PPE1
configuration keeps the same frozen scientific identity and selects one of
its supported sites in `sites` and the matching entry in `site_indices`;
it requires a separately approved writable runtime root and execution contract.

The v2 configuration separates the physical prior (`prior`), surrogate release
and registered inference (`surrogate`), observation release (`observation`),
sampling coordinates (`coordinate`), active sites and windows, likelihood
settings, and bounded runtime settings. Unknown fields or incompatible hashes
fail validation. A future PPE2-compatible surrogate release should enter through
a new reviewed scientific configuration and its released interface identities.

All Iter014 outputs from these v2 examples are integration-validation fixtures.
They cannot be published as production calibration candidates or parameter
products. The examples do not grant scheduler or production MCMC authority.
