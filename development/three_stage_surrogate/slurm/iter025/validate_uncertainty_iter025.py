"""Independent compact-product replay and PPE2 MCMC extraction fixture."""
from __future__ import annotations

import argparse
import csv
import json
import shutil
import sys
from collections import defaultdict
from pathlib import Path

REPO = Path("/xdisk/chopinsong/tianyihu/elm-olmt")
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

import numpy as np

from model_ELM.three_stage_data import require, sha256_file

ROOT = Path("/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/three_stage_surrogate/iter025_ppe2_efc_l3s3_full_release")
SITES = ("ABBY", "JERC", "OSBS", "SOAP")
TARGETS = ("TOTSOMC", "TOTSOMN")


def read(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def write_json(path: Path, value: dict) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def close(a: float, b: float) -> bool:
    return bool(np.isclose(a, b, rtol=1e-6, atol=1e-6))


def validate(source: Path, output: Path) -> dict:
    require(not output.exists(), "validation output exists")
    output.mkdir(parents=True)
    manifest = json.loads((source / "products_manifest.json").read_text())
    handoff = json.loads((source / "uncertainty_handoff.json").read_text())
    aggregate_report = json.loads((source / "aggregate_report.json").read_text())
    canonical = json.loads((REPO / "development/three_stage_surrogate/slurm/iter025/iter025_robustness_config.json").read_text())
    require(aggregate_report["schema"] == "three-stage-ppe2-iter025-aggregate-v1" and
            aggregate_report["result"] == "pass" and
            aggregate_report["products_manifest_sha256"] == sha256_file(source / "products_manifest.json") and
            aggregate_report["uncertainty_handoff_sha256"] == sha256_file(source / "uncertainty_handoff.json"),
            "accepted aggregate report/product identity mismatch")
    require(manifest["schema"] == "three-stage-ppe2-iter025-products-manifest-v1" and
            handoff["schema"] == "three-stage-ppe2-iter025-uncertainty-handoff-v1" and
            manifest["dataset_id"] == handoff["dataset_id"] == "NEON_ppe2_vertc_efc_l3s3" and
            manifest["snapshot_sha256"] == handoff["snapshot_sha256"] == canonical["snapshot_sha256"] and
            manifest["global_split_sha256"] == handoff["global_split_sha256"] == canonical["global_split_sha256"] and
            "heldout_prediction_files" not in handoff and
            manifest["fixed_test_access"] is False and handoff["fixed_test_access"] is False,
            "PPE2 handoff schema/provenance invalid")
    for name, identity in manifest["files"].items():
        path = source / name
        require(path.is_file() and path.stat().st_size == identity["size_bytes"] and
                sha256_file(path) == identity["sha256"], f"product file changed: {name}")
    required = ("metric_distribution.csv", "metric_summary.csv", "cn_member_errors.csv",
                "cn_log_covariance.csv", "cn_member_balanced.csv", "cn_member_balanced_summary.csv",
                "cn_member_balanced_covariance.csv", "member_flux_stats.csv", "cn_depth_member_errors.csv")
    require(all(name in manifest["files"] for name in required), "MCMC compatibility product missing")
    metrics = read(source / "metric_distribution.csv")
    summary = read(source / "metric_summary.csv")
    occurrence = read(source / "cn_member_errors.csv")
    balanced = read(source / "cn_member_balanced.csv")
    balanced_summary = read(source / "cn_member_balanced_summary.csv")
    covariance = read(source / "cn_member_balanced_covariance.csv")
    sufficient = read(source / "member_flux_stats.csv")
    depth = read(source / "cn_depth_member_errors.csv")
    require(len(metrics) == 1600 and len(occurrence) == len(depth) == 13120 and
            len(balanced) == 3276 and len(covariance) == 16 and len(sufficient) == 52480,
            "compact primary inventories invalid")
    grouped: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for row in occurrence:
        grouped[(row["site"], row["member_id"])].append(row)
        for target in TARGETS:
            truth, predicted = float(row[f"{target}_elm"]), float(row[f"{target}_predicted"])
            require(truth > 0 and predicted > 0 and
                    close(float(row[f"{target}_physical_error"]), predicted - truth) and
                    close(float(row[f"{target}_log_error"]), np.log(predicted) - np.log(truth)),
                    "C/N occurrence residual convention invalid")
    expected_members = set()
    for site in SITES:
        active = [row for row in balanced if row["site"] == site]
        require(len(active) == 819 and sorted(int(row["validation_appearances"]) for row in active) ==
                [4] * 815 + [5] * 4, "site member balance invalid")
        expected_members.add(tuple(sorted(row["member_id"] for row in active)))
        matrix = []
        for item in active:
            source_rows = grouped[(site, item["member_id"])]
            require(len(source_rows) == int(item["validation_appearances"]), "member appearance mismatch")
            means = []
            for target in TARGETS:
                value = float(np.mean([float(row[f"{target}_log_error"]) for row in source_rows]))
                require(close(value, float(item[f"{target}_mean_log_error"])),
                        "member mean log error changed")
                means.append(value)
            matrix.append(means)
        matrix_array = np.asarray(matrix)
        expected_cov = np.cov(matrix_array, rowvar=False, ddof=0)
        for i, row_target in enumerate(TARGETS):
            for j, col_target in enumerate(TARGETS):
                selected = [row for row in covariance if row["site"] == site and
                            row["row_target"] == row_target and row["column_target"] == col_target]
                require(len(selected) == 1 and close(float(selected[0]["member_balanced_log_error_covariance"]),
                                                     float(expected_cov[i, j])), "MCMC C/N covariance changed")
        require(np.max(np.abs(expected_cov - expected_cov.T)) <= 1e-14 and
                np.min(np.linalg.eigvalsh(expected_cov)) >= -1e-12, "surrogate covariance invalid")
        # Mirror historical MCMC Iter002 selection, without importing or executing MCMC.
        bias = []
        for target in TARGETS:
            selected = [row for row in balanced_summary if row["site"] == site and
                        row["target"] == target and row["member_balanced_metric"] == "mean_log_error"]
            require(len(selected) == 1, "MCMC bias selector missing")
            value = float(selected[0]["mean"])
            require(close(value, float(np.mean(matrix_array[:, TARGETS.index(target)]))),
                    "MCMC bias selector changed")
            bias.append(value)
        for stage in ("gpp", "sr"):
            for resolution in ("hourly", "daily"):
                for name in ("rmse", "bias"):
                    selected = [row for row in summary if row["stage"] == stage and
                                row["partition"] == "validation" and row["site"] == site and
                                row["scale"] == "physical" and row["resolution"] == resolution and
                                row["metric"] == name]
                    require(len(selected) == 1, "MCMC flux selector missing")
                    distribution = [float(row[name]) for row in metrics if row["stage"] == stage and
                                    row["partition"] == "validation" and row["site"] == site and
                                    row["scale"] == "physical" and row["resolution"] == resolution]
                    require(len(distribution) == 20 and close(float(selected[0]["mean"]),
                                                             float(np.mean(distribution))),
                            "MCMC flux selector changed")
                    if name == "rmse":
                        require(float(selected[0]["mean"]) > 0, "MCMC flux scale nonpositive")
    require(len(expected_members) == 1, "site development populations differ")

    # Recompute one full site/repetition daily and hourly metric from retained
    # member sufficient statistics, with no hourly model or target replay.
    for resolution in ("hourly", "daily"):
        selected = [row for row in sufficient if int(row["split_id"]) == 0 and row["site"] == "ABBY" and
                    row["stage"] == "gpp" and row["resolution"] == resolution]
        require(len(selected) == 164, "member sufficient-stat inventory invalid")
        n = sum(int(row["count"]) for row in selected)
        sum_y = sum(float(row["sum_truth"]) for row in selected)
        sum_y2 = sum(float(row["sum_truth_squared"]) for row in selected)
        sum_e = sum(float(row["sum_error"]) for row in selected)
        sum_e2 = sum(float(row["sum_error_squared"]) for row in selected)
        sum_ae = sum(float(row["sum_abs_error"]) for row in selected)
        expected = {"r2": 1.0 - sum_e2 / (sum_y2 - sum_y * sum_y / n),
                    "rmse": np.sqrt(sum_e2 / n), "mae": sum_ae / n,
                    "bias": sum_e / n, "residual_std": np.sqrt(sum_e2 / n - (sum_e / n) ** 2)}
        found = [row for row in metrics if int(row["split_id"]) == 0 and row["stage"] == "gpp" and
                 row["partition"] == "validation" and row["site"] == "ABBY" and row["resolution"] == resolution]
        require(len(found) == 1 and all(close(float(found[0][name]), float(value)) for name, value in expected.items()),
                "compact member-stat metric replay failed")
    report = {"schema": "three-stage-ppe2-iter025-final-validation-v1", "result": "pass",
              "products_manifest_sha256": sha256_file(source / "products_manifest.json"),
              "uncertainty_handoff_sha256": sha256_file(source / "uncertainty_handoff.json"),
              "sites": list(SITES), "repetitions": 20, "cn_occurrences": len(occurrence),
              "member_balanced_rows": len(balanced), "metric_rows": len(metrics),
              "MCMC_compact_extraction": "pass", "hourly_model_replay": False,
              "fixed_test_access": False}
    write_json(output / "final_validation_report.json", report)
    products = ROOT / "products"
    handoff_root = ROOT / "handoff"
    require(not any(products.iterdir()) and not any(handoff_root.iterdir()), "published product placeholder nonempty")
    for name in manifest["files"]:
        shutil.copy2(source / name, products / name)
        require(sha256_file(products / name) == manifest["files"][name]["sha256"],
                f"copied product mismatch: {name}")
    shutil.copy2(source / "products_manifest.json", products / "products_manifest.json")
    for name, from_path in (("uncertainty_handoff.json", source / "uncertainty_handoff.json"),
                            ("products_manifest.json", source / "products_manifest.json"),
                            ("final_validation_report.json", output / "final_validation_report.json")):
        shutil.copy2(from_path, handoff_root / name)
        require(sha256_file(from_path) == sha256_file(handoff_root / name), "handoff copy mismatch")
    require(sum(path.stat().st_size for path in products.iterdir()) <= 10 * 1024 ** 3,
            "successful product hard cap exceeded")
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    accepted_path = ROOT / "manifests/accepted_aggregate_attempt.json"
    require(accepted_path.is_file(), "accepted aggregate attempt map missing")
    accepted = json.loads(accepted_path.read_text())
    source = Path(accepted["path"])
    require(accepted["schema"] == "three-stage-iter025-accepted-aggregate-v1" and
            source.is_relative_to(ROOT / "runs/aggregate") and
            sha256_file(source / "aggregate_report.json") == accepted["aggregate_report_sha256"],
            "accepted aggregate path/hash invalid")
    validate(source, args.output)


if __name__ == "__main__":
    main()
