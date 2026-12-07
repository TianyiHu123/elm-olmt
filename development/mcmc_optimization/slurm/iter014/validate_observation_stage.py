#!/usr/bin/env python3
"""Independent staged four-site observation and PPE2 uncertainty validation."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

from development.mcmc_optimization.slurm.iter002 import run_iter002 as base
from development.mcmc_optimization.slurm.iter014.validate_observation_sources import (
    validate_native_gpp, validate_processed_soil, validate_sr,
    validate_uncertainty_depth,
)
from model_ELM.mcmc_three_stage_observations import _verify_general_gpp_policy


REPO = Path("/xdisk/chopinsong/tianyihu/elm-olmt-mcmc")
SITES = ("ABBY", "JERC", "OSBS", "SOAP")
REQUIRED_SITE_FILES = ("flux_hourly.nc", "flux_daily.nc", "soil_cn.json",
                       "qc_report.json", "uncertainty.nc")
POLICIES = {
    "ABBY": "paired_dt_nt_halfdiff_v1",
    "JERC": "paired_dt_nt_halfdiff_v1",
    "OSBS": "paired_dt_nt_halfdiff_v1",
    "SOAP": "dt_only_relative_10_percent_floor_0p05_v1",
}
PPE2_SURROGATE_RELEASE = Path("/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/NEON_ppe2_vertc/surrogate_products/three_stage_abby_jerc_osbs_soap/release_0001")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def read_json(path: Path) -> dict:
    value = json.loads(path.read_text(encoding="utf-8"))
    require(isinstance(value, dict), f"JSON object required: {path}")
    return value


def _site(stage: Path, reference: Path, site: str, *, audit: dict | None = None,
          soil_source: dict | None = None) -> dict:
    root = stage / "sites" / site
    require(all((root / name).is_file() for name in REQUIRED_SITE_FILES),
            f"{site} incomplete observation/uncertainty products")
    if site in ("ABBY", "JERC"):
        for name in REQUIRED_SITE_FILES[:-1]:
            require(base.sha256(root / name) == base.sha256(reference / "sites" / site / name),
                    f"{site} inherited {name} byte mismatch")
    with xr.open_dataset(root / "flux_hourly.nc") as opened:
        hourly = opened.load()
    with xr.open_dataset(root / "flux_daily.nc") as opened:
        daily = opened.load()
    with xr.open_dataset(root / "uncertainty.nc") as opened:
        uncertainty = opened.load()
    require(hourly.attrs.get("site") == daily.attrs.get("site") == uncertainty.attrs.get("site") == site,
            f"{site} product site identities")
    require(hourly.attrs.get("calendar") == daily.attrs.get("calendar") == "noleap"
            and int(hourly.attrs.get("history_hours", -1)) == 720
            and int(daily.attrs.get("gpp_min_hours", -1)) == 24
            and int(daily.attrs.get("sr_min_hours", -1)) == 24,
            f"{site} calendar/history/daily coverage policy")
    _verify_general_gpp_policy(hourly, daily, POLICIES[site],
                               require_policy_attrs=site in ("OSBS", "SOAP"))
    for variable in ("GPP", "SR"):
        base.validate_daily_reconstruction(site, hourly, daily, variable, 24)
    gpp_days = int(np.count_nonzero(daily.GPP_eligible.values))
    sr_days = int(np.count_nonzero(daily.SR_eligible.values))
    require(gpp_days > 0 and sr_days > 0, f"{site} empty observation likelihood")
    if site == "ABBY":
        require((gpp_days, sr_days) == (333, 1083), "ABBY copied observation daily counts")
    if site == "JERC":
        require((gpp_days, sr_days) == (463, 2046), "JERC copied observation daily counts")
    if site == "SOAP":
        require(gpp_days == 252, "SOAP DT-only daily eligibility count")
        dates = pd.DatetimeIndex(np.asarray(hourly.GPP_normalized_time_unix_ns.values[::24],
                                            dtype=np.int64).astype("datetime64[ns]"))
        annual = pd.Series(np.asarray(daily.GPP_eligible.values, dtype=np.int64),
                           index=dates).groupby(dates.year).sum().astype(int).tolist()
        require(annual == [69, 4, 36, 36, 27, 18, 62], "SOAP annual DT-only daily eligibility")
        require(not np.any(np.asarray(hourly.GPP_NT_interpolated.values, dtype=bool)),
                "SOAP missing NT was interpolated")
        require(int(np.count_nonzero(np.asarray(hourly.GPP_DT_interpolated.values, dtype=bool)
                                        & (np.asarray(hourly.gpp_time.values) >= 720))) == 729,
                "SOAP post-history DT interpolation count")
    soil = read_json(root / "soil_cn.json")
    c = float(soil["TOTSOMC_gC_m2"])
    n = float(soil["TOTSOMN_gN_m2"])
    depth = float(soil["effective_depth_m"])
    require(soil.get("site") == site and c > 0 and n > 0
            and np.isclose(c / n, float(soil["CN_ratio"]), rtol=1e-10, atol=0)
            and depth == (2.13 if site == "SOAP" else 2.0),
            f"{site} soil stock/C:N/depth validity")
    require(uncertainty.attrs.get("schema") == "mcmc-fixed-uncertainty-v1"
            and tuple(str(value) for value in uncertainty.resolution.values) == ("hourly", "daily")
            and tuple(float(value) for value in uncertainty.cv.values) == (0.2, 0.3, 0.5)
            and float(uncertainty.attrs.get("baseline_cv", -1)) == 0.30,
            f"{site} PPE2 uncertainty schema/resolution/CV")
    fraction = np.asarray(uncertainty.depth_fraction.values, dtype=np.float64)
    surrogate = np.asarray(uncertainty.surrogate_log_covariance.values, dtype=np.float64)
    depth_cov = np.asarray(uncertainty.depth_log_covariance.values, dtype=np.float64)
    observation = np.asarray(uncertainty.observation_log_covariance.values, dtype=np.float64)
    total = np.asarray(uncertainty.total_log_covariance.values, dtype=np.float64)
    require(fraction.shape == (2,) and np.all((fraction > 0) & (fraction < 1))
            and surrogate.shape == depth_cov.shape == (2, 2)
            and observation.shape == total.shape == (3, 2, 2)
            and np.array_equal(surrogate, surrogate.T)
            and np.array_equal(depth_cov, depth_cov.T)
            and np.array_equal(total, np.transpose(total, (0, 2, 1)))
            and np.all(np.isfinite(total)), f"{site} C/N covariance shape/symmetry")
    for index, cv in enumerate((0.2, 0.3, 0.5)):
        expected_observation = np.eye(2) * np.log1p(cv * cv)
        np.testing.assert_array_equal(observation[index], expected_observation)
        np.testing.assert_array_equal(total[index], observation[index] + surrogate + depth_cov)
        np.linalg.cholesky(total[index])
    np.testing.assert_array_equal(
        uncertainty.total_log_bias_correction.values,
        uncertainty.surrogate_log_bias.values + uncertainty.depth_log_bias.values,
    )
    for name in ("GPP_surrogate_rmse", "SR_surrogate_rmse"):
        require(np.all(np.isfinite(uncertainty[name].values))
                and np.all(uncertainty[name].values > 0),
                f"{site} surrogate flux RMSE")
    independent = None
    if audit is not None:
        independent = {
            "uncertainty_depth": validate_uncertainty_depth(
                site, uncertainty, audit, PPE2_SURROGATE_RELEASE,
            ),
        }
        if site in ("OSBS", "SOAP"):
            independent["native_gpp"] = validate_native_gpp(
                site, hourly, daily, audit, dt_only=site == "SOAP",
            )
            if site == "SOAP":
                require(independent["native_gpp"]["native_qc_finite_dt_half_hours"] == 34221
                        and independent["native_gpp"]["native_qc_finite_nt_half_hours"] == 0
                        and independent["native_gpp"]["dt_interpolated_hours_after_history"] == 729,
                        "SOAP independently reproduced native QC/interpolation benchmarks")
            independent["sr"] = validate_sr(site, hourly, daily, audit)
            require(soil_source is not None, "processed soil source not configured")
            validate_processed_soil(
                site, soil, Path(soil_source["path"]), soil_source["sha256"],
            )
    return {
        "gpp_daily_eligible": gpp_days, "sr_daily_eligible": sr_days,
        "gpp_first_eligible_day": int(daily.gpp_day.values[np.asarray(daily.GPP_eligible.values, dtype=bool)][0]),
        "gpp_last_eligible_day": int(daily.gpp_day.values[np.asarray(daily.GPP_eligible.values, dtype=bool)][-1]),
        "depth_fraction": fraction.tolist(),
        "total_covariance_baseline": total[1].tolist(),
        "uncertainty_sha256": base.sha256(root / "uncertainty.nc"),
        "independent_source_validation": independent,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, required=True)
    args = parser.parse_args()
    cfg = read_json(args.config)
    require(cfg["schema"] == "mcmc-iter014-observation-preparation-config-v1"
            and tuple(cfg["sites"]) == SITES and Path.cwd().resolve() == REPO.resolve(),
            "staged validator configuration/worktree")
    stage = Path(cfg["staging_root"])
    require(stage.is_dir() and not (stage / "release_manifest.json").exists()
            and not (stage / "catalog.json").exists()
            and not Path(cfg["published_root"]).exists(),
            "staged validator root/publication state")
    preparation = read_json(stage / "diagnostics/observation_preparation.json")
    uncertainty = read_json(stage / "diagnostics/uncertainty_depth.json")
    require(preparation.get("result") == uncertainty.get("result") == "pass"
            and set(preparation.get("copied_payload_sha256", {})) == {"ABBY", "JERC"}
            and set(preparation.get("rebuilt", {})) == {"OSBS", "SOAP"}
            and set(uncertainty.get("sites", {})) == set(SITES),
            "predecessor scientific preparation gates")
    require(base.sha256(Path(cfg["source_audit_path"])) == cfg["source_audit_sha256"],
            "four-site source audit identity")
    audit = read_json(Path(cfg["source_audit_path"]))
    base_cfg_path = REPO / cfg["base_config"]
    require(base.sha256(base_cfg_path) == cfg["base_config_sha256"],
            "processed soil source configuration identity")
    base_cfg = read_json(base_cfg_path)
    source_ids = {
        "ppe2_surrogate_catalog": "fb46b29747343fc96044edb384a0361656ea8ac2d1cb5000d9973d12211103d3",
        "ppe2_surrogate_release_manifest": "be9950efeb8644e2226df23be3c3fecb656880e40bafc3a11deac63628acc3ff",
        "ppe2_snapshot": "469bd37871f1ba88bf74b7fd670291c8645548b1cbec550017d63f339cbcd334",
        "ppe2_split": "27ac2e43bc531b73359233a56c5cc57a139531626db17f2b3247c50381216936",
        "ppe2_uncertainty_handoff": uncertainty["uncertainty_handoff_sha256"],
        "ppe2_uncertainty_products_manifest": uncertainty["uncertainty_products_manifest_sha256"],
        "iter013_source_audit": cfg["source_audit_sha256"],
        "inherited_observation_release_0002_manifest": cfg["reference_manifest_sha256"],
    }
    for site in SITES:
        entry = audit["four_site_raw_source_audit"][site]
        source_ids[f"{site}_depth"] = entry["files"]["ppe2_preprocess"]["sha256"]
        source_ids[f"{site}_native_monthly_inventory"] = entry["raw_months"]["inventory_sha256"]
        for name in ("gpp", "sr", "annual", "soil"):
            source_ids[f"{site}_{name}"] = entry["files"][name]["sha256"]
    sites = {site: _site(stage, Path(cfg["reference_release_root"]), site,
                         audit=audit, soil_source=base_cfg["sources"]["soil_csv"])
             for site in SITES}
    require(base.tree_size(stage) <= 256 * 1024 * 1024,
            "staged observation release exceeds approved cap")
    validation = {
        "schema": "mcmc-observation-release-0003-validation-v1",
        "result": "pass", "sites": sites,
        "copy_integrity": preparation["copied_payload_sha256"],
        "soap_policy": POLICIES["SOAP"],
        "surrogate_depth_independence_caveat":
            "Protected fixed-test members contribute to depth operator and are not independent combined surrogate-depth validation data",
        "source_identities": source_ids,
    }
    cap = 256 * 1024 * 1024
    validation_bytes = len((json.dumps(validation, indent=2, sort_keys=True) + "\n").encode("utf-8"))
    require(base.tree_size(stage) + validation_bytes <= cap,
            "staged release would exceed cap with validation report")
    base.dump_json(stage / "validation_report.json", validation)
    policies = {site: {"gpp": POLICIES[site],
                       "sr": "provided_or_relative_10_percent_floor_0p05_v1"}
                for site in SITES}
    manifest = {
        "schema": "mcmc-observation-release-manifest-v2",
        "release": "release_0003", "result": "validated",
        "sites": list(SITES), "prior_id": "ppe2",
        "snapshot_sha256": source_ids["ppe2_snapshot"],
        "surrogate_release_manifest_sha256": source_ids["ppe2_surrogate_release_manifest"],
        "protected_fixed_test_surrogate_uncertainty_access": False,
        "depth_operator_population": 1024,
        "inherited_observation_sites": ["ABBY", "JERC"],
        "observation_policies": policies,
        "source_identities": source_ids,
        "config_sha256": base.sha256(args.config),
        "catalog_last": True,
        "files": base.file_manifest(stage, {"release_manifest.json", "catalog.json"}),
    }
    manifest_bytes = len((json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode("utf-8"))
    require(base.tree_size(stage) + manifest_bytes <= cap,
            "staged release would exceed cap with release manifest")
    base.dump_json(stage / "release_manifest.json", manifest)
    print(json.dumps({"result": "pass", "site_counts": sites,
                      "manifest_sha256": base.sha256(stage / "release_manifest.json"),
                      "stage_bytes": base.tree_size(stage)}, sort_keys=True))


if __name__ == "__main__":
    main()
