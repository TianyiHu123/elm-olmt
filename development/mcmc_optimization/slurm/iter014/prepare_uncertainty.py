#!/usr/bin/env python3
"""Build PPE2-only surrogate uncertainty and four-site C/N depth operators."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr
from netCDF4 import Dataset

from development.mcmc_optimization.slurm.iter002 import run_iter002 as base


RELEASE = Path("/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/NEON_ppe2_vertc/surrogate_products/three_stage_abby_jerc_osbs_soap/release_0001")
EXPECTED_RELEASE_MANIFEST_SHA256 = "be9950efeb8644e2226df23be3c3fecb656880e40bafc3a11deac63628acc3ff"
EXPECTED_RELEASE_CATALOG_SHA256 = "fb46b29747343fc96044edb384a0361656ea8ac2d1cb5000d9973d12211103d3"
SNAPSHOT_ROOT = Path("/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/NEON_ppe2_vertc/surrogate_input_data")
EXPECTED_SNAPSHOT_SHA256 = "469bd37871f1ba88bf74b7fd670291c8645548b1cbec550017d63f339cbcd334"
EXPECTED_SPLIT_SHA256 = "27ac2e43bc531b73359233a56c5cc57a139531626db17f2b3247c50381216936"
EXPECTED_UNCERTAINTY_HANDOFF_SHA256 = "d21b5b73a25d8af788d895960900fdabdf8577a851bdc473606bd57917c86178"
EXPECTED_UNCERTAINTY_MANIFEST_SHA256 = "9beec32fd523262b4f80b4571542ac7bc81490e253a06b6f307d2eb59983d703"
SITES = ("ABBY", "JERC", "OSBS", "SOAP")
TARGETS = ("TOTSOMC", "TOTSOMN")
RESOLUTIONS = ("hourly", "daily")
CVS = (0.20, 0.30, 0.50)
PRINTED_FRACTIONS = {
    "ABBY": (0.85874987356, 0.85790234096),
    "JERC": (0.89142399984, 0.89135462899),
    "OSBS": (0.89261726970, 0.89289539566),
    "SOAP": (0.85284235828, 0.85174598504),
}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def read_json(path: Path) -> dict:
    value = json.loads(path.read_text(encoding="utf-8"))
    require(isinstance(value, dict), f"expected JSON object: {path}")
    return value


def verify_released_uncertainty() -> tuple[dict, Path, dict]:
    release_manifest_path = RELEASE / "release_manifest.json"
    require(base.sha256(release_manifest_path) == EXPECTED_RELEASE_MANIFEST_SHA256,
            "selected PPE2 release manifest identity")
    require(base.sha256(RELEASE.parent / "catalog.json") == EXPECTED_RELEASE_CATALOG_SHA256,
            "selected PPE2 release catalog identity")
    require(base.sha256(SNAPSHOT_ROOT / "manifests/dataset_snapshot_r0001.json") == EXPECTED_SNAPSHOT_SHA256
            and base.sha256(SNAPSHOT_ROOT / "splits/member_split.json") == EXPECTED_SPLIT_SHA256,
            "selected PPE2 snapshot/split identity")
    release_manifest = read_json(release_manifest_path)
    records = {row["path"]: row for row in release_manifest["files"]}
    handoff_path = RELEASE / "uncertainty/handoff/uncertainty_handoff.json"
    products_manifest_path = RELEASE / "uncertainty/handoff/products_manifest.json"
    require(base.sha256(handoff_path) == EXPECTED_UNCERTAINTY_HANDOFF_SHA256
            and base.sha256(products_manifest_path) == EXPECTED_UNCERTAINTY_MANIFEST_SHA256,
            "selected Iter023 uncertainty identity")
    for relative in (
        "uncertainty/handoff/uncertainty_handoff.json",
        "uncertainty/handoff/products_manifest.json",
        "uncertainty/handoff/final_validation_report.json",
        "uncertainty/products/metric_summary.csv",
        "uncertainty/products/cn_member_balanced_summary.csv",
        "uncertainty/products/cn_member_balanced_covariance.csv",
        "uncertainty/products/depth_member_balanced_covariance.csv",
    ):
        record = records[relative]
        path = RELEASE / relative
        require(path.is_file() and path.stat().st_size == record["size_bytes"]
                and base.sha256(path) == record["sha256"], f"released PPE2 uncertainty {relative}")
    handoff = read_json(handoff_path)
    final_validation = read_json(RELEASE / "uncertainty/handoff/final_validation_report.json")
    require(final_validation.get("result") == "pass", "released Iter023 final validation decision")
    require(handoff["population"] == "PPE2_819_development_only"
            and handoff["residual_convention"] == "prediction minus ELM"
            and handoff["fixed_test_access"] is False
            and "equal-weight 819 members per site; covariance ddof=0" in handoff["member_balancing"],
            "PPE2 development-only uncertainty estimator")
    products_manifest = read_json(products_manifest_path)
    for name in ("metric_summary.csv", "cn_member_balanced_summary.csv",
                 "cn_member_balanced_covariance.csv"):
        record = products_manifest["files"][name]
        path = RELEASE / "uncertainty/products" / name
        require(path.stat().st_size == record["size_bytes"]
                and base.sha256(path) == record["sha256"], f"Iter023 product {name}")
    return handoff, RELEASE / "uncertainty/products", records


def expected_depth_members() -> np.ndarray:
    snapshot = read_json(SNAPSHOT_ROOT / "manifests/dataset_snapshot_r0001.json")
    record = snapshot["artifacts"]["common/parameters_v1.nc"]
    path = SNAPSHOT_ROOT / "common/parameters_v1.nc"
    require(path.stat().st_size == record["size_bytes"]
            and base.sha256(path) == record["sha256"],
            "PPE2 prepared parameter-member inventory identity")
    with Dataset(str(path), "r") as dataset:
        members = np.asarray(dataset.variables["member"][:], dtype=np.int64)
    require(members.shape == (1024,) and np.unique(members).size == 1024,
            "PPE2 prepared parameter-member inventory")
    return members


def _metric(frame: pd.DataFrame, site: str, stage: str, resolution: str, metric: str) -> float:
    row = frame[(frame.site == site) & (frame.stage == stage)
                & (frame.partition == "validation") & (frame.scale == "physical")
                & (frame.resolution == resolution) & (frame.metric == metric)]
    require(len(row) == 1, f"{site} released {stage}/{resolution}/{metric} uniqueness")
    value = float(row.iloc[0]["mean"])
    require(np.isfinite(value) and (metric != "rmse" or value > 0.0),
            f"{site} released {stage}/{resolution}/{metric} finite")
    return value


def _surrogate_cn(site: str, summary: pd.DataFrame,
                  covariance: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    bias = np.empty(2, dtype=np.float64)
    cov = np.empty((2, 2), dtype=np.float64)
    for i, target in enumerate(TARGETS):
        row = summary[(summary.site == site) & (summary.target == target)
                      & (summary.member_balanced_metric == "mean_log_error")]
        require(len(row) == 1 and int(row.iloc[0]["equal_weight_member_rows"]) == 819,
                f"{site} member-balanced C/N bias uniqueness/population")
        bias[i] = float(row.iloc[0]["mean"])
        for j, other in enumerate(TARGETS):
            pair = covariance[(covariance.site == site)
                              & (covariance.row_target == target)
                              & (covariance.column_target == other)]
            require(len(pair) == 1 and int(pair.iloc[0]["equal_weight_members"]) == 819,
                    f"{site} member-balanced C/N covariance uniqueness/population")
            cov[i, j] = float(pair.iloc[0]["member_balanced_log_error_covariance"])
    require(np.all(np.isfinite(bias)) and np.all(np.isfinite(cov))
            and np.array_equal(cov, cov.T), f"{site} surrogate C/N covariance symmetry")
    return bias, cov


def _depth(site: str, path: Path, expected_members: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray, dict]:
    with xr.open_dataset(path) as opened:
        ds = opened.load()
    require(ds.sizes.get("member") == 1024, f"{site} depth operator population")
    member = np.asarray(ds.member.values)
    require(np.array_equal(member, expected_members),
            f"{site} depth operator member/order mismatch")
    full = np.column_stack([ds.TOTSOMC.values, ds.TOTSOMN.values]).astype(np.float64)
    shallow = np.column_stack([ds.TOTSOMC_NEONDEPTH.values,
                               ds.TOTSOMN_NEONDEPTH.values]).astype(np.float64)
    member_fractions = np.column_stack([
        np.asarray(ds.SOC_DEPTH_FRACTION.values, dtype=np.float64),
        np.asarray(ds.SON_DEPTH_FRACTION.values, dtype=np.float64),
    ])
    require(member_fractions.shape == (1024, 2)
            and np.all(np.isfinite(member_fractions))
            and np.all((member_fractions > 0) & (member_fractions < 1)),
            f"{site} individual member depth-fraction validity")
    fractions = np.mean(member_fractions, axis=0)
    require(full.shape == shallow.shape == (1024, 2)
            and np.all(np.isfinite(full)) and np.all(full > 0)
            and np.all(np.isfinite(shallow)) and np.all(shallow > 0)
            and np.all(np.isfinite(fractions)) and np.all((fractions > 0) & (fractions < 1)),
            f"{site} depth stock/fraction validity")
    require(np.allclose(fractions, PRINTED_FRACTIONS[site], atol=5e-11, rtol=0),
            f"{site} diagnostic depth fraction parity")
    residual = np.log(fractions[None, :] * full / shallow)
    mean = np.mean(residual, axis=0)
    covariance = np.cov(residual, rowvar=False, ddof=1)
    require(np.all(np.isfinite(mean)) and np.all(np.isfinite(covariance))
            and np.array_equal(covariance, covariance.T), f"{site} paired depth covariance")
    return fractions, mean, covariance, {
        "member_count": 1024, "member_first": str(member[0]),
        "member_last": str(member[-1]), "source_sha256": base.sha256(path),
        "member_inventory_sha256": base.sha256(SNAPSHOT_ROOT / "common/parameters_v1.nc"),
        "residual_sign": "log(mean_fraction*full_profile/shallow_profile)",
        "covariance_estimator": "paired sample covariance, ddof=1",
    }


def prepare_site(site: str, stage: Path, source_audit: dict, expected_members: np.ndarray,
                 products: Path, metric: pd.DataFrame, summary: pd.DataFrame,
                 surrogate_covariance: pd.DataFrame) -> dict:
    source = source_audit["four_site_raw_source_audit"][site]["files"]["ppe2_preprocess"]
    depth_path = Path(source["path"])
    require(depth_path.is_file() and base.sha256(depth_path) == source["sha256"],
            f"{site} PPE2 depth source identity")
    fractions, depth_bias, depth_cov, depth_info = _depth(site, depth_path, expected_members)
    surrogate_bias, surrogate_cov = _surrogate_cn(site, summary, surrogate_covariance)
    total_bias = surrogate_bias + depth_bias
    observation_cov = np.zeros((3, 2, 2), dtype=np.float64)
    total_cov = np.empty_like(observation_cov)
    for index, cv in enumerate(CVS):
        observation_cov[index] = np.eye(2) * np.log1p(cv * cv)
        total_cov[index] = observation_cov[index] + surrogate_cov + depth_cov
        require(np.array_equal(total_cov[index], total_cov[index].T)
                and np.all(np.isfinite(total_cov[index])),
                f"{site} total C/N covariance symmetry/finiteness")
        np.linalg.cholesky(total_cov[index])
    flux = {
        stage_name: {
            metric_name: np.asarray([_metric(metric, site, stage_name, resolution, metric_name)
                                     for resolution in RESOLUTIONS], dtype=np.float64)
            for metric_name in ("rmse", "bias")
        }
        for stage_name in ("gpp", "sr")
    }
    dataset = xr.Dataset(
        data_vars={
            "GPP_surrogate_rmse": ("resolution", flux["gpp"]["rmse"]),
            "GPP_surrogate_bias": ("resolution", flux["gpp"]["bias"]),
            "SR_surrogate_rmse": ("resolution", flux["sr"]["rmse"]),
            "SR_surrogate_bias": ("resolution", flux["sr"]["bias"]),
            "depth_fraction": ("cn_target", fractions),
            "surrogate_log_bias": ("cn_target", surrogate_bias),
            "depth_log_bias": ("cn_target", depth_bias),
            "total_log_bias_correction": ("cn_target", total_bias),
            "surrogate_log_covariance": (("cn_target", "cn_target_2"), surrogate_cov),
            "depth_log_covariance": (("cn_target", "cn_target_2"), depth_cov),
            "observation_log_covariance": (("cv", "cn_target", "cn_target_2"), observation_cov),
            "total_log_covariance": (("cv", "cn_target", "cn_target_2"), total_cov),
        },
        coords={"resolution": list(RESOLUTIONS), "cn_target": list(TARGETS),
                "cn_target_2": list(TARGETS), "cv": list(CVS)},
        attrs={
            "schema": "mcmc-fixed-uncertainty-v1", "site": site, "baseline_cv": 0.30,
            "surrogate_population": "819 PPE2 development members, Iter023 equal-member balanced held-out errors",
            "surrogate_covariance_estimator": "member-balanced covariance, ddof=0",
            "depth_population": "complete 1024-member PPE2 preprocessing ensemble, depth operator only",
            "depth_covariance_estimator": "paired sample covariance, ddof=1",
            "flux_daily_approximation": "Iter023 released full-day RMSE for reconstructed 24-hour GPP and SR means",
            "flux_bias_policy": "report only; no correction",
            "cn_bias_policy": "surrogate plus depth fixed mean log error",
            "cross_source_covariance_policy": "zero by existing independence assumption",
            "fixed_test_depth_independence_caveat": "205 protected members contribute to depth operator and are not independent combined surrogate-depth validation data",
        },
    )
    for name in ("GPP_surrogate_rmse", "GPP_surrogate_bias",
                 "SR_surrogate_rmse", "SR_surrogate_bias"):
        dataset[name].attrs["units"] = "gC/m^2/day"
    output = stage / "sites" / site / "uncertainty.nc"
    require(not output.exists(), f"{site} PPE2 uncertainty already exists")
    base.write_netcdf(output, dataset)
    return {
        "depth": depth_info, "fractions": fractions.tolist(),
        "depth_bias": depth_bias.tolist(), "depth_covariance": depth_cov.tolist(),
        "surrogate_bias": surrogate_bias.tolist(),
        "surrogate_covariance": surrogate_cov.tolist(),
        "total_bias": total_bias.tolist(),
        "total_covariance_by_cv": {str(cv): total_cov[i].tolist() for i, cv in enumerate(CVS)},
        "gpp_rmse": dict(zip(RESOLUTIONS, flux["gpp"]["rmse"].tolist())),
        "sr_rmse": dict(zip(RESOLUTIONS, flux["sr"]["rmse"].tolist())),
        "uncertainty_sha256": base.sha256(output),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, required=True)
    args = parser.parse_args()
    cfg = read_json(args.config)
    require(cfg["schema"] == "mcmc-iter014-observation-preparation-config-v1"
            and tuple(cfg["sites"]) == SITES, "Iter014 uncertainty site/config identity")
    stage = Path(cfg["staging_root"])
    observation_report_path = stage / "diagnostics/observation_preparation.json"
    require(observation_report_path.is_file(),
            "four-site observation preparation must pass first")
    observation_report = read_json(observation_report_path)
    require(observation_report.get("result") == "pass"
            and set(observation_report.get("copied_payload_sha256", {})) == {"ABBY", "JERC"}
            and set(observation_report.get("rebuilt", {})) == {"OSBS", "SOAP"}
            and base.tree_size(stage) <= 256 * 1024 * 1024,
            "four-site observation preparation gate incomplete")
    require(not Path(cfg["published_root"]).exists(), "published release_0003 already exists")
    source_audit_path = Path(cfg["source_audit_path"])
    require(base.sha256(source_audit_path) == cfg["source_audit_sha256"],
            "Iter013 four-site source audit identity")
    source_audit = read_json(source_audit_path)
    handoff, products, _ = verify_released_uncertainty()
    expected_members = expected_depth_members()
    metric = pd.read_csv(products / "metric_summary.csv")
    summary = pd.read_csv(products / "cn_member_balanced_summary.csv")
    surrogate_covariance = pd.read_csv(products / "cn_member_balanced_covariance.csv")
    sites = {site: prepare_site(site, stage, source_audit, expected_members, products, metric,
                                summary, surrogate_covariance) for site in SITES}
    cross_source_path = products / "depth_member_balanced_covariance.csv"
    cross_source = pd.read_csv(cross_source_path)
    cross_source_rows = cross_source[
        cross_source["row"].str.startswith("surrogate_")
        & cross_source["column"].str.startswith("depth_")
    ]
    require(set(cross_source_rows.site) == set(SITES),
            "released surrogate-depth cross-source diagnostic sites")
    report = {
        "schema": "mcmc-iter014-ppe2-uncertainty-depth-v1", "result": "pass",
        "surrogate_release_manifest_sha256": EXPECTED_RELEASE_MANIFEST_SHA256,
        "uncertainty_handoff_sha256": EXPECTED_UNCERTAINTY_HANDOFF_SHA256,
        "uncertainty_products_manifest_sha256": EXPECTED_UNCERTAINTY_MANIFEST_SHA256,
        "surrogate_depth_diagnostic_sha256": base.sha256(cross_source_path),
        "surrogate_depth_cross_source_diagnostic": cross_source_rows.to_dict(orient="records"),
        "cross_source_term_in_likelihood": False,
        "surrogate_estimator": handoff["member_balancing"],
        "depth_population": "complete PPE2 preprocessing ensemble, 1024 per site",
        "sites": sites,
    }
    require(base.tree_size(stage) <= 256 * 1024 * 1024,
            "staged release exceeds 256 MiB cap")
    base.dump_json(stage / "diagnostics/uncertainty_depth.json", report)
    print(json.dumps({"result": "pass", "sites": list(sites),
                      "stage_bytes": base.tree_size(stage)}, sort_keys=True))


if __name__ == "__main__":
    main()
