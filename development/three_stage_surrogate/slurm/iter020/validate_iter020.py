"""Independent recomputation of Iter020 validation evidence and all reported metrics."""
from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

import numpy as np
from netCDF4 import Dataset

from model_ELM.three_stage_data import require, sha256_file
from model_ELM.three_stage_general import CampaignSnapshot, GeneralCoupledInference

QUANTILES = (.01, .025, .05, .25, .5, .75, .95, .975, .99)


def _rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _values(root: Path, sites: tuple[str, ...], scope: str, name: str) -> np.ndarray:
    chosen = sites if scope == "pooled" else (scope,)
    values = []
    for site in chosen:
        with Dataset(str(root / f"{site}_validation_evidence.nc"), "r") as ds:
            values.append(np.asarray(ds.variables[name][:]).reshape(-1))
    return np.concatenate(values)


def _check(actual: str, expected: float | int | None, label: str) -> None:
    if expected is None:
        require(actual == "", f"{label} expected empty")
    elif isinstance(expected, int):
        require(int(actual) == expected, f"{label} integer mismatch")
    else:
        require(np.isclose(float(actual), expected, rtol=1e-6, atol=1e-6),
                f"{label} numerical mismatch: {actual} versus {expected}")


def _recompute(row: dict[str, str], observed: np.ndarray, predicted: np.ndarray) -> int:
    x = np.asarray(observed, dtype=np.float64).reshape(-1)
    y = np.asarray(predicted, dtype=np.float64).reshape(-1)
    require(x.shape == y.shape and np.all(np.isfinite(x)) and np.all(np.isfinite(y)), "replay arrays invalid")
    _check(row["n"], int(x.size), "sample count")
    if x.size < 2:
        for field in ("r2", "rmse", "mae", "bias", "residual_std",
                      *(f"q{str(q).replace('.', '_')}" for q in QUANTILES)):
            _check(row[field], None, field)
        return 15
    difference = y - x
    denominator = np.dot(x - np.mean(x), x - np.mean(x))
    require(denominator > 0, "replay R2 denominator invalid")
    expected: dict[str, float] = {
        "r2": float(1 - np.dot(difference, difference) / denominator),
        "rmse": float(np.sqrt(np.dot(difference, difference) / x.size)),
        "mae": float(np.mean(np.abs(difference))),
        "bias": float(np.mean(difference)),
        "residual_std": float(np.std(difference, ddof=0)),
    }
    for quantile, value in zip(QUANTILES, np.quantile(difference, QUANTILES, method="linear")):
        expected[f"q{str(quantile).replace('.', '_')}"] = float(value)
    for field, value in expected.items():
        _check(row[field], value, field)
    return 15


def validate(snapshot: CampaignSnapshot, engine: GeneralCoupledInference,
             config: dict[str, Any], root: Path) -> dict[str, Any]:
    report = json.loads((root / "evaluation_report.json").read_text(encoding="utf-8"))
    require(report["result"] == "pass" and report["partition"] == "validation" and
            report["snapshot_sha256"] == snapshot.snapshot_sha256 and
            report["global_split_sha256"] == sha256_file(snapshot.split_path) and
            report["artifact_manifest_sha256"] == engine.artifact_manifest_sha256 and
            report["validation_member_ids"] == config["validation_member_ids"] and
            report["training_member_ids"] == config["train_member_ids"],
            "evaluation report provenance mismatch")
    for item in report["files"]:
        path = root / item["path"]
        require(path.is_file() and path.stat().st_size == item["size_bytes"] and
                sha256_file(path) == item["sha256"], "evaluation file identity mismatch")
    thresholds_path = root / "low_stock_thresholds.json"
    require(sha256_file(thresholds_path) == report["low_stock_thresholds_sha256"],
            "low-stock threshold identity mismatch")
    thresholds = json.loads(thresholds_path.read_text(encoding="utf-8"))
    train_rows = snapshot.load_rows(config["train_member_ids"], include_targets=True)
    require(train_rows.y is not None, "training targets unavailable")
    sites = snapshot.sites
    scopes = (*sites, "pooled")
    compared = 0
    for site in sites:
        selected = train_rows.site == site
        for index, target in enumerate(("TOTSOMC", "TOTSOMN")):
            expected = float(np.quantile(train_rows.y[selected, index], .05, method="linear"))
            _check(str(thresholds[site][target]), expected, "training low-stock threshold")
        path = root / f"{site}_validation_evidence.nc"
        with Dataset(str(path), "r") as ds:
            require(ds.getncattr("schema") == "three-stage-iter020-validation-evidence-v1" and
                    ds.getncattr("partition") == "validation" and ds.getncattr("site") == site and
                    ds.getncattr("snapshot_sha256") == snapshot.snapshot_sha256 and
                    ds.getncattr("global_split_sha256") == sha256_file(snapshot.split_path) and
                    ds.getncattr("artifact_manifest_sha256") == engine.artifact_manifest_sha256 and
                    ds.getncattr("low_stock_thresholds_sha256") == report["low_stock_thresholds_sha256"] and
                    int(ds.getncattr("contains_elm_truth_during_inference")) == 0,
                    "site evidence provenance mismatch")
            members = tuple(str(value) for value in ds.variables["member_id"][:])
            require(members == tuple(config["validation_member_ids"]), "site member order mismatch")
            start, end = config["site_windows"][site]
            require(int(ds.getncattr("model_window_start")) == start and
                    int(ds.getncattr("model_window_end")) == end and
                    np.array_equal(ds.variables["time"][:], np.arange(start, end)),
                    "site time window mismatch")
            for first in range(0, len(members), 2):
                last = min(first + 2, len(members))
                raw = np.asarray(ds.variables["GPP_raw"][first:last])
                gated = np.asarray(ds.variables["GPP_gated"][first:last])
                require(np.array_equal(gated, np.maximum(raw, 0)), "retained GPP gate mismatch")
                for target, predicted in (("GPP", gated),
                                          ("SR", np.asarray(ds.variables["SR_predicted"][first:last]))):
                    truth = np.asarray(ds.variables[f"{target}_truth"][first:last])
                    residual = np.asarray(ds.variables[f"{target}_residual"][first:last])
                    require(np.array_equal(residual, predicted - truth), "retained residual mismatch")
            compared += 1
    for table, low_stock in (("cn_metrics.csv", False), ("cn_low_stock_metrics.csv", True)):
        for row in _rows(root / table):
            scope, target = row["scope"], row["target"]
            observed = _values(root, sites, scope, f"{target}_truth")
            predicted = _values(root, sites, scope, f"{target}_predicted")
            if low_stock:
                if scope == "pooled":
                    mask = np.concatenate([_values(root, sites, site, f"{target}_truth") <= thresholds[site][target]
                                           for site in sites])
                else:
                    mask = observed <= thresholds[scope][target]
                    _check(row["training_fifth_percentile_threshold"], thresholds[scope][target], "low-stock threshold row")
                observed, predicted = observed[mask], predicted[mask]
            if row["scale"] == "natural_log":
                observed, predicted = np.log(observed), np.log(predicted)
            compared += _recompute(row, observed, predicted)
    for row in _rows(root / "flux_metrics.csv"):
        observed = _values(root, sites, row["scope"], f"{row['target']}_truth")
        predicted_name = "GPP_gated" if row["target"] == "GPP" else "SR_predicted"
        predicted = _values(root, sites, row["scope"], predicted_name)
        if row["resolution"] == "daily":
            observed = observed.reshape(-1, 24).mean(axis=1)
            predicted = predicted.reshape(-1, 24).mean(axis=1)
        compared += _recompute(row, observed, predicted)
    for row in _rows(root / "gpp_gate_diagnostics.csv"):
        scope = row["scope"]
        truth = _values(root, sites, scope, "GPP_truth")
        raw = _values(root, sites, scope, "GPP_raw")
        gated = _values(root, sites, scope, "GPP_gated")
        if row["resolution"] == "daily":
            truth, raw, gated = (x.reshape(-1, 24).mean(axis=1) for x in (truth, raw, gated))
        _check(row["n"], int(truth.size), "gate count")
        _check(row["negative_raw_count"], int(np.count_nonzero(raw < 0)), "negative raw count")
        _check(row["gated_zero_count"], int(np.count_nonzero(gated == 0)), "gated zero count")
        for label, values in (("raw", raw), ("gated", gated)):
            residual = values.astype(np.float64) - truth.astype(np.float64)
            r2 = 1 - float(np.sum(residual ** 2) / np.sum((truth - truth.mean()) ** 2))
            rmse = float(np.sqrt(np.mean(residual ** 2)))
            _check(row[f"{label}_r2"], r2, f"{label} R2")
            _check(row[f"{label}_rmse"], rmse, f"{label} RMSE")
        _check(row["raw_minus_gated_rmse"], float(row["raw_rmse"]) - float(row["gated_rmse"]), "gate delta")
        compared += 8
    for row in _rows(root / "negative_sr_diagnostics.csv"):
        values = _values(root, sites, row["scope"], "SR_predicted")
        if row["resolution"] == "daily":
            values = values.reshape(-1, 24).mean(axis=1)
        negative = values[values < 0]
        _check(row["n"], int(values.size), "SR sample count")
        _check(row["negative_count"], int(negative.size), "negative SR count")
        _check(row["negative_fraction"], float(negative.size / values.size), "negative SR fraction")
        _check(row["minimum"], float(values.min()), "SR minimum")
        _check(row["negative_mean"], float(negative.mean()) if negative.size else None, "negative SR mean")
        _check(row["negative_q01"], float(np.quantile(negative, .01)) if negative.size else None, "negative SR quantile")
        compared += 6
    with np.load(root / "gpp_sr_joint_counts.npz", allow_pickle=False) as archive:
        x_edges, y_edges = archive["gpp_edges"], archive["sr_edges"]
        require(x_edges.size == y_edges.size == 201, "joint edge count invalid")
        for row in _rows(root / "gpp_sr_correlations.csv"):
            gpp_name, sr_name = (("GPP_truth", "SR_truth") if row["source"] == "ELM"
                                 else ("GPP_gated", "SR_predicted"))
            x = _values(root, sites, row["scope"], gpp_name).astype(np.float64)
            y = _values(root, sites, row["scope"], sr_name).astype(np.float64)
            counts = np.histogram2d(x, y, bins=(x_edges, y_edges))[0].astype(np.int64)
            require(np.array_equal(counts, archive[f"{row['scope']}_{row['source']}_counts"]),
                    "joint histogram mismatch")
            _check(row["n"], int(x.size), "joint sample count")
            _check(row["density_mass"], float(counts.sum() / x.size), "joint mass")
            _check(row["pearson_gpp_sr"], float(np.corrcoef(x, y)[0, 1]), "joint correlation")
            compared += 4
    result = {"schema": "three-stage-iter020-independent-metric-validation-v1",
              "result": "pass", "partition": "validation", "compared_fields": compared,
              "rtol": 1e-6, "atol": 1e-6,
              "evaluation_report_sha256": sha256_file(root / "evaluation_report.json"),
              "fixed_test_access": False}
    (root / "metric_validation.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return result
