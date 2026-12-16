"""Independent compact metric, quantile, density and MCMC-selector checks."""
from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np

from model_ELM.three_stage_data import require, sha256_file

SITES = ("ABBY", "JERC", "OSBS", "SOAP")
SCOPES = (*SITES, "pooled")
CN = ("TOTSOMC", "TOTSOMN")
QUANTILES = (.01, .025, .05, .25, .5, .75, .95, .975, .99)


def rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def close(actual: float, expected: float, *, atol: float = 1e-6) -> bool:
    return bool(np.isclose(actual, expected, rtol=1e-6, atol=atol))


def check_fields(row: dict, expected: dict, label: str) -> None:
    for name, value in expected.items():
        require(name in row and close(float(row[name]), float(value)),
                f"independent {label}/{name} mismatch: {row.get(name)} versus {value}")


def cn_metrics(truth: np.ndarray, predicted: np.ndarray) -> dict:
    error = predicted - truth
    n = len(error)
    denominator = np.sum((truth - np.mean(truth)) ** 2)
    require(n >= 2 and denominator > 0, "independent C/N metric support invalid")
    result = {"n": n, "r2": 1 - np.sum(error * error) / denominator,
              "rmse": np.sqrt(np.mean(error * error)), "mae": np.mean(np.abs(error)),
              "bias": np.mean(error), "residual_std": np.std(error, ddof=0)}
    result.update({f"q{str(q).replace('.', '_')}": value
                   for q, value in zip(QUANTILES, np.quantile(error, QUANTILES, method="linear"))})
    return result


def flux_metrics(stats: list[dict]) -> dict:
    n = sum(int(row["count"]) for row in stats)
    sy = sum(float(row["sum_truth"]) for row in stats)
    sy2 = sum(float(row["sum_truth_squared"]) for row in stats)
    se = sum(float(row["sum_error"]) for row in stats)
    se2 = sum(float(row["sum_error_squared"]) for row in stats)
    sae = sum(float(row["sum_abs_error"]) for row in stats)
    denominator = sy2 - sy * sy / n
    require(n > 1 and denominator > 0, "independent flux sufficient stats invalid")
    return {"n": n, "r2": 1 - se2 / denominator, "rmse": np.sqrt(se2 / n),
            "mae": sae / n, "bias": se / n,
            "residual_std": np.sqrt(max(0.0, se2 / n - (se / n) ** 2))}


def verify_evaluation(evaluation: Path, scratch: Path) -> dict:
    report = json.loads((evaluation / "evaluation_report.json").read_text())
    require(report["schema"] == "three-stage-iter024-evaluation-v1" and
            report["result"] == "pass" and report["partitions"] == {"training": 819, "fixed_test": 205} and
            report["metric_rows"] == 80 and report["cn_pairs"] == 4096 and
            report["member_flux_rows"] == 16384 and report["target_free_inference"] and
            not report["configuration_selection"] and not report["performance_threshold_applied"],
            "evaluation report identity/partition invalid")
    for item in report["files"]:
        path = evaluation / item["path"]
        require(path.is_file() and path.stat().st_size == item["size_bytes"] and
                sha256_file(path) == item["sha256"], "evaluation product hash mismatch")
    metric_rows = rows(evaluation / "metrics.csv")
    low_rows = rows(evaluation / "low_stock_metrics.csv")
    paired = rows(evaluation / "cn_pairs.csv")
    sufficient = rows(evaluation / "member_flux_stats.csv")
    thresholds = json.loads((evaluation / "training_low_stock_thresholds.json").read_text())
    require(len(metric_rows) == 80 and len(low_rows) == 40 and
            len(paired) == 4096 and len(sufficient) == 16384, "compact metric inventory invalid")
    for row in metric_rows + low_rows:
        if row["target"] not in CN:
            continue
        chosen = [item for item in paired if item["partition"] == row["partition"] and
                  (row["scope"] == "pooled" or item["site"] == row["scope"])]
        if row in low_rows:
            chosen = [item for item in chosen if float(item[f"{row['target']}_elm"]) <=
                      thresholds[item["site"]][row["target"]]]
        truth = np.asarray([float(item[f"{row['target']}_elm"]) for item in chosen])
        predicted = np.asarray([float(item[f"{row['target']}_predicted"]) for item in chosen])
        if truth.size < 2:
            require(row in low_rows and int(row["n"]) == truth.size and
                    all(row[key] == "" for key in ("r2", "rmse", "mae", "bias", "residual_std")),
                    "small low-stock subset representation invalid")
            continue
        if row["scale"] == "natural_log":
            truth, predicted = np.log(truth), np.log(predicted)
        check_fields(row, cn_metrics(truth, predicted), "C/N compact replay")
    scratch_records = {item["name"]: item for item in report["quantile_verification_scratch"]}
    require(len(scratch_records) == 8, "quantile scratch inventory invalid")
    verified_scratch: set[str] = set()
    for row in metric_rows:
        if row["target"] in CN:
            continue
        stage = row["target"].lower()
        selected = [item for item in sufficient if item["partition"] == row["partition"] and
                    item["stage"] == stage and item["resolution"] == row["resolution"] and
                    (row["scope"] == "pooled" or item["site"] == row["scope"])]
        require(len(selected) == (4 if row["scope"] == "pooled" else 1) *
                report["partitions"][row["partition"]], "flux member sufficient stats incomplete")
        check_fields(row, flux_metrics(selected), "flux sufficient-stat replay")
        name = f"residual_{row['partition']}_{row['target']}_{row['resolution']}.npy"
        record = scratch_records[name]
        path = scratch / name
        if name not in verified_scratch:
            require(path.is_file() and path.stat().st_size == record["size_bytes"] and
                    sha256_file(path) == record["sha256"], "quantile scratch hash mismatch")
            verified_scratch.add(name)
        residual = np.load(path, mmap_mode="r", allow_pickle=False)
        nsite = report["partitions"][row["partition"]] * (60600 if row["resolution"] == "hourly" else 2525)
        require(residual.size == 4 * nsite, "quantile scratch row count invalid")
        if row["scope"] != "pooled":
            index = SITES.index(row["scope"])
            residual = residual[index * nsite:(index + 1) * nsite]
        check_fields(row, {f"q{str(q).replace('.', '_')}": value for q, value in
                           zip(QUANTILES, np.quantile(residual, QUANTILES, method="linear"))},
                     "flux exact quantile replay")
    density = np.load(evaluation / "gpp_sr_joint_density_counts.npz", allow_pickle=False)
    joint = report["joint_density"]
    require(joint["grid_shape"] == [200, 200] and joint["global_shared_axes"] is True and
            len(joint["panels"]) == 10, "joint figure evidence invalid")
    require(density["gpp_edges"].shape == density["sr_edges"].shape == (201,),
            "joint density shared grid invalid")
    for panel in joint["panels"]:
        counts = density[f"{panel['scope']}_{panel['source']}_counts"]
        require(counts.shape == (200, 200) and int(counts.sum()) == panel["in_range_count"] and
                0 < panel["in_range_count"] <= panel["total_count"], "joint counts invalid")
        probability = counts / counts.sum()
        require(abs(float(probability.sum()) - 1.0) <= 1e-12, "joint mass invalid")
        ranked = np.sort(probability.reshape(-1))[::-1]
        cumulative = np.cumsum(ranked)
        for mass in (.5, .75, .9, .99):
            threshold = float(ranked[min(np.searchsorted(cumulative, mass), ranked.size - 1)])
            require(close(threshold, panel[f"threshold_{int(mass * 100)}"], atol=1e-12),
                    "joint enclosed-mass threshold invalid")
    return {"result": "pass", "cn_rows": 40, "flux_rows": 40,
            "exact_quantile_rows": 40, "joint_panels": 10}


def verify_uncertainty_selectors(product_root: Path) -> dict:
    balanced = rows(product_root / "cn_member_balanced.csv")
    summary = rows(product_root / "cn_member_balanced_summary.csv")
    covariance = rows(product_root / "cn_member_balanced_covariance.csv")
    metrics = rows(product_root / "metric_distribution.csv")
    metric_summary = rows(product_root / "metric_summary.csv")
    require(len(balanced) == 3276 and len(covariance) == 16 and len(metrics) == 1600,
            "MCMC selector compact inventory invalid")
    checks = 0
    for site in SITES:
        chosen = [row for row in balanced if row["site"] == site]
        require(len(chosen) == 819 and set(int(row["validation_appearances"]) for row in chosen) == {4, 5},
                "MCMC site balancing invalid")
        matrix = np.asarray([[float(row[f"{target}_mean_log_error"]) for target in CN]
                             for row in chosen])
        expected_cov = np.cov(matrix, rowvar=False, ddof=0)
        for i, target in enumerate(CN):
            selected = [row for row in summary if row["site"] == site and row["target"] == target and
                        row["member_balanced_metric"] == "mean_log_error"]
            require(len(selected) == 1 and close(float(selected[0]["mean"]), np.mean(matrix[:, i])),
                    "MCMC C/N bias selector mismatch")
            checks += 1
            for j, other in enumerate(CN):
                selected = [row for row in covariance if row["site"] == site and
                            row["row_target"] == target and row["column_target"] == other]
                require(len(selected) == 1 and close(float(selected[0]["member_balanced_log_error_covariance"]),
                                                     expected_cov[i, j]),
                        "MCMC C/N covariance selector mismatch")
                checks += 1
        for stage in ("gpp", "sr"):
            for resolution in ("hourly", "daily"):
                for metric in ("rmse", "bias"):
                    selected = [row for row in metric_summary if row["stage"] == stage and
                                row["partition"] == "validation" and row["site"] == site and
                                row["scale"] == "physical" and row["resolution"] == resolution and
                                row["metric"] == metric]
                    original = [float(row[metric]) for row in metrics if row["stage"] == stage and
                                row["partition"] == "validation" and row["site"] == site and
                                row["scale"] == "physical" and row["resolution"] == resolution]
                    require(len(selected) == 1 and len(original) == 20 and
                            close(float(selected[0]["mean"]), np.mean(original)),
                            "MCMC flux selector mismatch")
                    checks += 1
    return {"result": "pass", "selector_checks": checks,
            "primary_uncertainty_changed": False}
