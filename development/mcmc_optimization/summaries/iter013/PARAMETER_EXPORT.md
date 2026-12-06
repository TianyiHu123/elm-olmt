# Iter013 parameter export

The independent entry point is `export_calibration_parameters.py --config PATH`. Run repository Python only on an authorized Puma compute node. The implementation is `model_ELM/mcmc_parameter_export.py`; it does not invoke MCMC sampling, post-processing, ELM, or surrogate inference.

The JSON configuration uses schema `mcmc-parameter-export-v1`. Required top-level keys are `parameter_file`, `parameter_file_sha256`, `output_root`, and `sites`. Each site entry requires `candidate_inventory`, `candidate_inventory_sha256`, three ordered `candidate_ids`, `control_file`, `control_file_sha256`, and `selection_rationale`. The approved concrete ABBY/JERC example is `development/mcmc_optimization/slurm/iter013/parameter_export_config.json`. For a future site, supply its validated candidate inventory and site-specific control template with fresh hashes and a separately authorized candidate selection. Do not copy ABBY or JERC values to another site.

The canonical 18 columns follow the validated OLMT `NEON_ppe_vertc_parmfile` row order: `k_l1`, `k_l2`, `k_l3`, `k_s1`, `k_s2`, `k_s3`, `k_s4`, `k_frag`, `rf_l1s1`, `rf_l2s2`, `rf_l3s3`, `rf_s1s2`, `rf_s2s3`, `rf_s3s4`, `act25`, `leaf_long`, `leafcn`, `frootcn`. The first 14 rows use PFT index 0, and the last four use index 1. `model_ELM/ensemble.py:read_parm_list` reads the parameter names and PFT indices in that order; `model_ELM/main.py:setup_ensemble` reads a whitespace numeric matrix and transposes it to parameter by member. The export writes exactly three rows, 18 whitespace-delimited numeric columns, no header, `%.18e` precision, and no candidate IDs, transformed coordinates, nuisance terms or scores. This matches OLMT's own `np.savetxt(self.samples.T)` ensemble convention. Candidate IDs and row meanings are in `export_manifest.json`.

For each site the exporter copies the complete control NetCDF to `clm_params_opt.nc`, changes only the 18 mapped values using the historical PFT index convention, independently reopens both files, checks exact representable-value round trip, compares every unrelated value and all metadata, and confirms the template hash did not change. No PPE2-prior clipping or transformation is applied to these PPE1 candidates. `validation.json` records the result; the site and root manifests provide source and product hashes. A successful file export establishes input-file integrity, not ELM performance.

Example future invocation after a separately approved configuration has been prepared:

```bash
python export_calibration_parameters.py --config /approved/path/parameter_export_config.json
```

The exporter is write-once for a given output site directory. Use a new versioned output root for any later release.
