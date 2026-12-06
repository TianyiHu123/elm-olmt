"""Bounded synthetic and actual-schema preflight; no scientific prediction."""
from __future__ import annotations

import json
import tempfile
import hashlib
from pathlib import Path

import netCDF4 as nc
import numpy as np

from model_ELM.mcmc_calibration_derived import diagnostic_assessment, outcome_summary
from model_ELM.mcmc_calibration_figures import contiguous_slices, plot_cross_site
from model_ELM.mcmc_calibration_initialization import _correlation
from model_ELM.mcmc_parameter_export import parameter_mapping, sha256, target_index
from synthesize_calibration import _transfer_sources, supported_pairs


ROOT = Path("/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter013_ppe1_finalization_ppe2_readiness")
PARAMETERS = Path("/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/NEON_ppe_vertc/params/NEON_ppe_vertc_parmfile")
CONTROLS = Path("/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/NEON_ppe2_vertc/params")
EVAL = Path("/xdisk/chopinsong/chopinsong/CTSM_inputdata/lnd/clm2/neon_ncar/NEON/eval_files/v4")
SOIL = Path("/home/u32/tianyihu/CTSM5.3.021/neon_surffiles")
PPE2_PREPROCESS = Path("/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/NEON_ppe2_vertc/spinup_preprocessing")
RAW_HASHES = {
    "ABBY": ("abf1d62a02791c36258330206da4c142527ba1ea5a8b1922122ac3e2cb155503", "ccb5b85478319a1d9e390d5926ed02237a95b9ce730031e680a26f9b1f436606", "e5f7b6795616e3dbb2f24ef351d84f79da29847e82729db09d8756b3d9a1fdb2", "cf74b4002fe3902612571837e660c4e73bfe2ce8ff9fb4171b3f55862849a69b", "292ed5b4d4d0a9b82f38290b188b98c312b1b23c1a5caffbaaad12bb12312b33"),
    "JERC": ("ac4df46f8b0bb6bc0dd4eba66c8dc1e19a5775e4424cd82965635471ee70ace2", "4417b47267a309ed97abedd4723a66cc69b3fef964c74d83b814f5157a723461", "a5507878801b83c14a1583a4b9f69a039bee748d8a2da2c50073e5fb94ab2c1f", "065246b5756cf1c5f7dd4afaaffdab1fd349a2b027d49371bd27bfbe1a7368e5", "e8757feba7671fb32aafb3ae26f5b007651710fb9abb440ec0b8c77047c04a8f"),
    "OSBS": ("3460cd4b059dcf83145d8b3a5d1c42a038a5fc05e0318e23ad1afa0fb5f4d90a", "e62bedf91bb8d4b85173de0c779f39961a6a828a92a70951bc527ee60c1e7cc2", "a3480cd7e0cf7f1bd364e6819841dbd7dfddb9869b0cacdac70ef4ebf557d84d", "4e906da45cb7aa158b9b29d67862cfa5b2fdf4bb0487f60cd6cee4281a6fd6c1", "f02c7e69671f8ab83924282d7b5d6f54b69005f64ba43dc0ec323259bf4d73fd"),
    "SOAP": ("dc51d10b00c88b5e8a52d4384ce7e7bc7eac3b5cae2a72ddc419b728308cb2a8", "d4e0351f6da2e3f8250ca32df64f590dfd54eb0352539c1dda0d373c57bd4a7c", "a1bce69b9bbddada24118051a70035af373cfbd27ad0569b9f7fcb593e8492ed", "9928bb0da616e3a69d5e567c9c404ebe98df8f60140d59484e7b19ab71b08e0a", "8f03d9d09b3c92823f6a72c36355328c2d063562c0cf1dccc496d274fb580eef"),
}


def _variable_schema(variable: object) -> dict:
    return {"dimensions": list(variable.dimensions), "shape": list(variable.shape),
            "dtype": str(variable.dtype), "units": getattr(variable, "units", None),
            "calendar": getattr(variable, "calendar", None)}


def _axis(dataset: object) -> dict:
    if "time" not in dataset.variables:
        raise ValueError("raw observation time variable absent")
    variable = dataset.variables["time"]
    values = np.asarray(variable[:]).reshape(-1)
    if not values.size or not hasattr(variable, "units"):
        raise ValueError("raw observation time units or values absent")
    if not np.all(np.diff(values) > 0):
        raise ValueError("raw observation time is not strictly increasing")
    dates = nc.num2date([values[0], values[-1]], variable.units,
                        calendar=getattr(variable, "calendar", "standard"))
    return {"count": int(values.size), "first": dates[0].isoformat(),
            "last": dates[-1].isoformat(), "schema": _variable_schema(variable)}


def _valid(variable: object) -> np.ndarray:
    return np.asarray(np.ma.asarray(variable[:], dtype=np.float64).filled(np.nan))


def audit_four_site_sources() -> dict:
    """Read metadata and bounded QC counts; do not build an observation release."""
    result = {}
    for site, expected_hashes in RAW_HASHES.items():
        paths = [EVAL / "statistics" / f"{site}_neon_eval_hourly.nc",
                 EVAL / "statistics" / f"{site}_annual_stats.csv",
                 EVAL / site / f"{site}_cdo_merge.nc",
                 SOIL / f"{site}_surfaceData.csv",
                 PPE2_PREPROCESS / site / f"{site}_spinup_preprocessing.nc"]
        files = {}
        for label, path, expected in zip(("gpp", "annual", "sr", "soil", "ppe2_preprocess"), paths, expected_hashes):
            actual = sha256(path)
            if actual != expected:
                raise RuntimeError(f"four-site source fingerprint drift: {site}/{label}")
            files[label] = {"path": str(path), "sha256": actual}
        site_report = {"files": files, "raw_months": {}, "unresolved": []}
        with nc.Dataset(paths[0]) as dataset:
            site_report["gpp_aggregate"] = {"time": _axis(dataset),
                                            "variables": {name: _variable_schema(variable)
                                                          for name, variable in dataset.variables.items()}}
            for name in ("GPP_DT", "GPP_NT"):
                variable = dataset.variables.get(name)
                if variable is None or getattr(variable, "units", None) != "gC/m^2/s":
                    raise ValueError(f"{site} aggregate {name} missing or unexpected units")
                site_report["gpp_aggregate"][f"{name}_finite"] = int(np.isfinite(_valid(variable)).sum())
        with nc.Dataset(paths[2]) as dataset:
            site_report["sr_aggregate"] = {"time": _axis(dataset),
                                           "variables": {name: _variable_schema(variable)
                                                         for name, variable in dataset.variables.items()}}
            variable = dataset.variables.get("SR")
            if variable is None or getattr(variable, "units", None) != "gC/m^2/s":
                raise ValueError(f"{site} SR missing or unexpected units")
            site_report["sr_aggregate"]["finite_hours"] = int(np.isfinite(_valid(variable)).sum())
        native_count = 0
        native_accepted = 0
        native_valid_dt = 0
        native_valid_nt = 0
        first, last = None, None
        missing = []
        native_hashes = {}
        schema = None
        for year in range(2018, 2025):
            for month in range(1, 13):
                path = EVAL / site / f"{site}_eval_{year:04d}-{month:02d}.nc"
                if not path.is_file():
                    missing.append(str(path))
                    continue
                native_hashes[path.name] = sha256(path)
                with nc.Dataset(path) as dataset:
                    axis = _axis(dataset)
                    first = axis["first"] if first is None else first
                    last = axis["last"]
                    required = ("GPP_DT", "GPP", "qfNEE", "NEE_fqc", "GPP_fqc")
                    if any(name not in dataset.variables for name in required):
                        raise ValueError(f"{site} native monthly QC variable absent: {path}")
                    variables = {name: _variable_schema(dataset.variables[name]) for name in required}
                    if not variables["GPP_DT"]["units"] or not variables["GPP"]["units"]:
                        site_report["unresolved"].append(f"native monthly GPP units absent: {path}")
                    if schema is None:
                        schema = variables
                    elif schema != variables:
                        # Shapes vary with month length; compare scientific dimensions and units.
                        for name in required:
                            if (schema[name]["dimensions"], schema[name]["units"]) != (variables[name]["dimensions"], variables[name]["units"]):
                                raise ValueError(f"{site} native monthly variable schema changed: {path}/{name}")
                    fields = {name: _valid(dataset.variables[name]).reshape(-1) for name in required}
                    accepted = ((fields["qfNEE"] == 0) & np.isin(fields["NEE_fqc"], (0, 2))
                                & np.isin(fields["GPP_fqc"], (0, 2)))
                    native_count += int(accepted.size)
                    native_accepted += int(accepted.sum())
                    native_valid_dt += int((accepted & np.isfinite(fields["GPP_DT"])).sum())
                    native_valid_nt += int((accepted & np.isfinite(fields["GPP"])).sum())
        site_report["raw_months"] = {"expected": 84, "found": 84 - len(missing),
                                     "missing": missing, "first": first, "last": last,
                                     "file_sha256": native_hashes,
                                     "inventory_sha256": hashlib.sha256("".join(
                                         f"{name} {native_hashes[name]}\n" for name in sorted(native_hashes)
                                     ).encode("ascii")).hexdigest(),
                                     "half_hours": native_count, "qc_accepted_half_hours": native_accepted,
                                     "qc_accepted_finite_dt": native_valid_dt,
                                     "qc_accepted_finite_nt": native_valid_nt,
                                     "variable_schema_first_month": schema}
        if missing:
            site_report["unresolved"].append("missing native monthly files")
        site_report["unresolved"].append("Iter014 must reconstruct hourly/daily eligibility, gap filling and observation release validation")
        result[site] = site_report
    return result


def main() -> None:
    days = np.asarray([1, 2, 3, 10, 11, 20], dtype=np.int64)
    segments = contiguous_slices(days)
    assert [(part.start, part.stop) for part in segments] == [(0, 3), (3, 5), (5, 6)]
    assert sum(len(days[part]) for part in segments) == len(days)
    try:
        contiguous_slices(np.asarray([1, 1]))
    except ValueError:
        pass
    else:
        raise AssertionError("duplicate calendar date accepted")
    route_days = np.r_[np.arange(10), np.arange(20, 40)]
    phase = 2 * np.pi * np.mod(route_days.astype(float), 365) / 365
    harmonic = .5 + .1 * np.sin(phase) - .05 * np.cos(phase)
    residual = np.sin(route_days * .41) + .2 * np.cos(route_days * 1.13)
    standardized = residual + harmonic
    predictions = np.tile(-standardized, (8, 1))
    early_rho, early_pairs = _correlation(residual[:20], route_days[:20], 1)
    old = {"split_index": 20, "total_observations": 30,
           "median_estimation_rho": early_rho, "qualified": True, "warnings": [],
           "state_estimates": [{"candidate_id": i, "mean": .5,
                                "harmonic_sin": .1, "harmonic_cos": -.05,
                                "lag1": early_rho, "adjacent_pairs": early_pairs}
                               for i in range(8)],
           "assessment": [{"candidate_id": i, "lag1": None} for i in range(8)]}
    corrected = diagnostic_assessment(old, predictions=predictions,
                                      observed=np.zeros(30), observation_sigma=np.ones(30),
                                      surrogate_rmse=0., days=route_days)
    expected_later, pairs = _correlation(residual[20:], route_days[20:], 1)
    assert corrected["assessment"][0]["adjacent_pairs"] == pairs
    assert abs(corrected["assessment"][0]["lag1"] - expected_later) < 1e-12
    assert corrected["likelihood_frozen_rho"] == early_rho
    no_family = outcome_summary(site="A", families={"families": []},
                                selection={"site_balanced_winner": "a"},
                                route={"target_ids": ["L0", "W8"]}, transfer=None)
    assert no_family["l0_fallback"] and not no_family["selected_range_interpretable"]
    multiple = outcome_summary(site="B", families={"families": [{"family": 1}, {"family": 2}]},
                               selection={"site_balanced_winner": "b", "family_selection": [
                                   {"balanced": ["c"]}, {"balanced": ["d", "c"]}]},
                               route={"target_ids": ["L1", "W8"]},
                               transfer=[{"receiving_site": "B"}])
    assert multiple["eligible_family_count"] == 2
    assert multiple["selected_representative_ids"] == ["b", "c", "d"]
    assert multiple["cross_site_supported"]
    synthetic_candidates = [{"candidate_id": key, "unit": [float(index)]*18,
                             "balance_score": float(index)}
                            for index, key in enumerate(("b", "c", "d", "e"))]
    sources = _transfer_sources({"candidate_inventory": {"candidates": synthetic_candidates},
                                 "selection": {"site_balanced_winner": "b",
                                               "family_selection": [{"balanced": ["c"]},
                                                                    {"balanced": ["d"]}]}})
    assert [row["candidate_id"] for row in sources] == ["c", "d", "b"]
    pairs = supported_pairs(["A", "B", "C"], [["A", "B"], ["C", "A"]])
    assert pairs == {("A", "B"), ("C", "A")}
    assert supported_pairs(["A", "B", "C"], []) == set()
    try:
        supported_pairs(["A", "B"], [["A", "B"], ["A", "B"]])
    except ValueError:
        pass
    else:
        raise AssertionError("duplicate supported transfer pair accepted")
    names = [name for name, _ in parameter_mapping(PARAMETERS)]
    quantiles = {label: {"q25": [.2]*18, "q75": [.8]*18, "median": [.5]*18}
                 for label in ("sobol", "explored", "best_20_percent", "selected")}
    mock = {site: {"ranges": {"parameter_names": names,
                               "prior_unit": quantiles, "counts": {"selected": 1}},
                   "local_reference_errors": [1., 1., 1., 1.],
                   "runs": [{"target_id": "L0", "population_id": 0, "moved_walkers": 64}],
                   "cross_population_agreement": [{"target_id": "L0", "population_ids": [0],
                                                   "physical_target_median_by_population": [0.]}]}
            for site in ("A", "B", "C")}
    performance = {site: {"median_end_to_end_seconds": {"1": 1., "4": .8}}
                   for site in mock}
    with tempfile.TemporaryDirectory() as temporary:
        plot_cross_site(output=Path(temporary), sites=list(mock), site_products=mock,
                        transfer=[], performance=performance)
        assert (Path(temporary) / "F07_transferability.png").is_file()
    mapping = parameter_mapping(PARAMETERS)
    controls = {}
    for site in ("ABBY", "JERC"):
        template = CONTROLS / site / "clm_params_c211124.nc"
        with nc.Dataset(template, "r") as dataset:
            if dataset.groups:
                raise ValueError("grouped control template requires explicit mapping")
            site_mapping = {}
            for name, pft in mapping:
                if name not in dataset.variables:
                    raise ValueError(f"missing control variable {name} at {site}")
                variable = dataset.variables[name]
                index = target_index(variable, pft, name)
                if not np.issubdtype(variable.dtype, np.floating):
                    raise ValueError(f"non-floating control parameter {name} at {site}")
                site_mapping[name] = {"shape": variable.shape, "dimensions": variable.dimensions,
                                      "dtype": str(variable.dtype), "index": index}
        controls[site] = {"sha256": sha256(template), "mapping": site_mapping}
    source_audit = audit_four_site_sources()
    output = {"result": "pass", "synthetic_gap_fixture": "pass",
              "synthetic_ar1_consistency_fixture": "pass",
              "synthetic_outcome_fixture": "pass",
              "synthetic_three_site_missing_transfer_figure": "pass",
              "synthetic_supported_pair_fixture": "pass",
              "control_schema": controls, "four_site_raw_source_audit": source_audit,
              "scientific_surrogate_evaluations": 0}
    destination = ROOT / "preflight" / "preflight_report.json"
    destination.write_text(json.dumps(output, indent=2, sort_keys=True) + "\n")
    print("ITER013_PREFLIGHT_PASS", flush=True)


if __name__ == "__main__":
    main()
