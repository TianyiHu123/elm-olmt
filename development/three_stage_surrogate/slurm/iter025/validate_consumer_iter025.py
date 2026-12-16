#!/usr/bin/env python3
"""Bounded registered PPE2 MCMC consumer check for a validated EFC release."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

MCMC_REPO = Path("/xdisk/chopinsong/tianyihu/elm-olmt-mcmc")
MCMC_HEAD = "b12308822574510f58a534e90975b0abc892c6b4"
ADAPTER_SHA256 = "3126a68244af6e0f53256d7baccd67104ca90317b9ebb1a38a3a331d7c841588"
CONSUMER_SOURCE_HASHES = {
    "mcmc_general_coupled_adapter.py": ADAPTER_SHA256,
    "mcmc_prior.py": "88716dc387995ca675e1d05250ad60b3705571e8879b2fa46e0a527a0cf0ab56",
    "mcmc_geometry.py": "6438cad6beaba6af840c828cf7d642658561dbab0a3011a5ecf58603f9f4deef",
    "mcmc_three_stage_artifacts.py": "2f29208d5bdffc19921cb892d95b7d38bcbc14e674ed427b2c50b5c522a10f16",
    "__init__.py": "4458348cdc95dbc7b81a5f1370223c3afdd2078187a1f5beb08c40b643d476b7",
}
DATASET_ID = "NEON_ppe2_vertc_efc_l3s3"
SITES = ("ABBY", "JERC", "OSBS", "SOAP")
sys.path.insert(0, str(MCMC_REPO))

import numpy as np  # noqa: E402
from model_ELM.mcmc_general_coupled_adapter import (  # noqa: E402
    GeneralCoupledReleaseConfig, INTERFACE_FILES, SELECTED_IMPLEMENTATION_HASHES,
    STABLE_IMPLEMENTATION_ID, load_general_coupled_release,
)
from model_ELM.mcmc_prior import Prior18  # noqa: E402
from model_ELM.three_stage_general import CampaignSnapshot  # noqa: E402


def require(value: bool, message: str) -> None:
    if not value:
        raise RuntimeError(message)


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def csv_rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def build_config(release: Path, snapshot: Path) -> dict:
    manifest = read(release / "release_manifest.json")
    contract = read(release / "interface/inference_contract.json")
    require(manifest["dataset_id"] == contract["dataset_id"] == DATASET_ID and
            manifest["time_mode"] == contract["time_mode"] == "legacy-ppe2-shifted" and
            manifest["taxis_label_offset_hours"] == contract["taxis_label_offset_hours"] == 1 and
            tuple(manifest["sites"]) == SITES,
            "EFC release scientific identity changed")
    handoff = release / "uncertainty/handoff"
    return {
        "schema": "mcmc-general-coupled-adapter-config-v1",
        "implementation_id": STABLE_IMPLEMENTATION_ID,
        "prior_id": "ppe2", "release_id": "release_0001",
        "release_root": str(release), "snapshot_root": str(snapshot),
        "uncertainty_root": str(handoff),
        "release_manifest_sha256": sha(release / "release_manifest.json"),
        "catalog_sha256": sha(release.parent / "catalog.json"),
        "snapshot_sha256": manifest["snapshot_sha256"],
        "split_sha256": manifest["global_split_sha256"],
        "artifact_manifest_sha256": sha(release / "artifact/coupled_artifacts/artifact_manifest.json"),
        "interface_hashes": {name: sha(release / name) for name in INTERFACE_FILES},
        "implementation_hashes": dict(SELECTED_IMPLEMENTATION_HASHES),
        "uncertainty_handoff_sha256": sha(handoff / "uncertainty_handoff.json"),
        "uncertainty_manifest_sha256": sha(handoff / "products_manifest.json"),
        "uncertainty_validation_sha256": sha(handoff / "final_validation_report.json"),
        "sites": list(SITES), "site_windows": contract["site_windows"],
    }


def extract_uncertainty(release: Path) -> dict:
    root = release / "uncertainty/products"
    handoff = read(release / "uncertainty/handoff/uncertainty_handoff.json")
    require(handoff["fixed_test_access"] is False and
            handoff["cn_member_balanced_summary"] == "cn_member_balanced_summary.csv" and
            handoff["cn_member_balanced_covariance"] == "cn_member_balanced_covariance.csv" and
            handoff["flux_metric_summary"] == "metric_summary.csv",
            "MCMC uncertainty selector contract changed")
    bias_rows = csv_rows(root / handoff["cn_member_balanced_summary"])
    covariance_rows = csv_rows(root / handoff["cn_member_balanced_covariance"])
    flux_rows = csv_rows(root / handoff["flux_metric_summary"])
    result = {}
    for site in SITES:
        bias = []
        matrix = np.empty((2, 2), dtype=np.float64)
        for i, target in enumerate(("TOTSOMC", "TOTSOMN")):
            chosen = [r for r in bias_rows if r["site"] == site and
                      r["target"] == target and r["member_balanced_metric"] == "mean_log_error"]
            require(len(chosen) == 1, f"{site} C/N bias selector invalid")
            bias.append(float(chosen[0]["mean"]))
            for j, column in enumerate(("TOTSOMC", "TOTSOMN")):
                chosen_cov = [r for r in covariance_rows if r["site"] == site and
                              r["row_target"] == target and r["column_target"] == column]
                require(len(chosen_cov) == 1, f"{site} C/N covariance selector invalid")
                matrix[i, j] = float(chosen_cov[0]["member_balanced_log_error_covariance"])
        require(np.all(np.isfinite(bias)) and np.all(np.isfinite(matrix)) and
                np.max(np.abs(matrix - matrix.T)) <= 1e-12 and
                np.min(np.linalg.eigvalsh(matrix)) >= -1e-12,
                f"{site} C/N covariance invalid")
        flux = {}
        for stage in ("gpp", "sr"):
            for resolution in ("hourly", "daily"):
                for metric in ("rmse", "bias"):
                    chosen = [r for r in flux_rows if r["site"] == site and r["stage"] == stage and
                              r["partition"] == "validation" and r["scale"] == "physical" and
                              r["resolution"] == resolution and r["metric"] == metric]
                    require(len(chosen) == 1, f"{site} flux selector invalid")
                    value = float(chosen[0]["mean"])
                    require(np.isfinite(value) and (metric != "rmse" or value > 0),
                            f"{site} flux uncertainty invalid")
                    flux[f"{stage}_{resolution}_{metric}"] = value
        result[site] = {"ordered_cn_bias": bias, "ordered_cn_covariance": matrix.tolist(),
                        "flux": flux}
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--release", type=Path)
    parser.add_argument("--snapshot", type=Path)
    parser.add_argument("--prior", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--source-only", action="store_true")
    args = parser.parse_args()
    require(all(os.environ.get(name) == "4" for name in
                ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS")),
            "four-thread consumer numerical setting changed")
    require(subprocess.check_output(["git", "-C", str(MCMC_REPO), "rev-parse", "HEAD"],
                                    text=True).strip() == MCMC_HEAD and
            all(sha(MCMC_REPO / "model_ELM" / name) == expected
                for name, expected in CONSUMER_SOURCE_HASHES.items()) and
            all(sha(MCMC_REPO / "model_ELM" / name) == expected
                for name, expected in SELECTED_IMPLEMENTATION_HASHES.items()),
            "registered MCMC source identity changed; compatibility revalidation required")
    if args.source_only:
        print("ITER025_EFC_CONSUMER_SOURCE_PASS", flush=True)
        return
    require(all(value is not None for value in
                (args.release, args.snapshot, args.prior, args.output)),
            "consumer release/snapshot/prior/output required")
    release = args.release.resolve()
    snapshot = args.snapshot.resolve()
    config = build_config(release, snapshot)
    prior = Prior18.from_directory("ppe2", args.prior)
    typed = GeneralCoupledReleaseConfig(**{**config,
        "release_root": release, "snapshot_root": snapshot,
        "uncertainty_root": release / "uncertainty/handoff",
        "sites": SITES,
        "site_windows": {site: tuple(config["site_windows"][site]) for site in SITES}})
    loaded = load_general_coupled_release(prior=prior, config=typed)
    campaign = CampaignSnapshot(snapshot, verify_components=True)
    members = campaign.development_ranked[:16]
    values = campaign.parameters(members)
    predictions = {}
    for site in SITES:
        start, _ = typed.site_windows[site]
        end = start + 48
        forcing, time = campaign.forcing(site, end)
        result = loaded.engine.predict(values, site=site, forcing=forcing, time=time,
                                       start=start, end=end, member_chunk=16)
        require(result.totsomc.shape == (16,) and result.totsomn.shape == (16,) and
                result.gpp.shape == (16, 48) and result.sr.shape == (16, 48) and
                np.all(np.isfinite(result.gpp_raw)) and np.all(np.isfinite(result.sr)) and
                np.array_equal(result.gpp, np.maximum(result.gpp_raw, 0.0)) and
                result.provenance["contains_elm_truth"] is False and
                result.provenance["training_or_fitting"] is False,
                f"{site} target-free registered adapter prediction invalid")
        predictions[site] = {"members": len(members), "hours": 48,
                             "gpp_gate_exact": True, "finite": True}
    uncertainty = extract_uncertainty(release)
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "efc_consumer_config.json").write_text(
        json.dumps({"surrogate": config, "prior": {"prior_id": "ppe2",
                    "design_root": str(args.prior.resolve())},
                    "numerical": {"library_threads": 4, "member_chunk": 16},
                    "adapter_source_sha256": ADAPTER_SHA256,
                    "executed_source_hashes": CONSUMER_SOURCE_HASHES,
                    "mcmc_source_head": MCMC_HEAD}, indent=2, sort_keys=True) + "\n")
    report = {"schema": "three-stage-iter025-consumer-validation-v1", "result": "pass",
              "dataset_id": DATASET_ID, "release_manifest_sha256": config["release_manifest_sha256"],
              "catalog_sha256": config["catalog_sha256"],
              "consumer_config_sha256": sha(args.output / "efc_consumer_config.json"),
              "adapter_source_sha256": ADAPTER_SHA256, "mcmc_source_head": MCMC_HEAD,
              "executed_source_hashes": CONSUMER_SOURCE_HASHES,
              "library_threads": 4, "member_chunk": 16,
              "target_free_predictions": predictions,
              "uncertainty_selection": uncertainty,
              "mcmc_sampling_performed": False}
    (args.output / "consumer_validation_report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n")
    print("ITER025_EFC_CONSUMER_PASS", flush=True)


if __name__ == "__main__":
    main()
