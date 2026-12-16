"""Recompute paired Iter022 screening metrics from retained member-level evidence."""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import sys
from pathlib import Path
from statistics import mean, pstdev
from typing import Any

import numpy as np
from netCDF4 import Dataset

REPO = Path("/xdisk/chopinsong/tianyihu/elm-olmt")
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from model_ELM.three_stage_data import require, sha256_file
from development.three_stage_surrogate.slurm.iter022.screen_iter022 import (
    ITER020, SITES, TARGETS, canonical_hash, checked_inputs, metrics, write_json,
)


def rows_to_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    require(bool(rows), f"empty output table {path.name}")
    with path.open("x", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def load_results(manifest_path: Path, config: dict[str, Any]) -> list[dict[str, Any]]:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    require(manifest.get("schema") == "three-stage-iter022-screen-results-v1" and
            len(manifest.get("results", [])) == 30, "result manifest invalid")
    results = []
    for candidate_id, item in enumerate(manifest["results"]):
        path = Path(item["path"])
        require(item["candidate_id"] == candidate_id and
                path.is_file() and sha256_file(path) == item["sha256"] and
                path.parent.name == f"candidate_{candidate_id:02d}" and
                path.parent.parent.name == "results" and
                path.parent.parent.parent.name.startswith("attempt_") and
                path.parent.parent.parent.parent.name == "screen" and
                path.parent.parent.parent.parent.parent == Path(config["output_root"]) / "runs",
                "candidate result path/hash/scope invalid")
        result = json.loads(path.read_text(encoding="utf-8"))
        require(result["schema"] == "three-stage-iter022-candidate-result-v1" and
                result["status"] == "complete" and result["candidate_id"] == candidate_id and
                len(result["splits"]) == 5 and len(result["metrics"]) == 200 and
                len(result["convergence"]) == 10 and
                result["snapshot_sha256"] == config["snapshot_sha256"] and
                result["global_split_sha256"] == config["global_split_sha256"] and
                result["split_source_sha256"] == config["iter015_split_manifest_sha256"],
                "candidate result identity/inventory invalid")
        results.append(result)
    return results


def _rmse(truth: np.ndarray, prediction: np.ndarray, scale: str) -> float:
    require(np.all(np.isfinite(truth)) and np.all(np.isfinite(prediction)) and
            np.all(truth > 0) and np.all(prediction > 0), "C/N evidence invalid")
    if scale == "log":
        truth, prediction = np.log(truth), np.log(prediction)
    return float(np.sqrt(np.mean((prediction - truth) ** 2)))


def recompute(result: dict[str, Any], split_source: list[dict[str, Any]]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    per_split = []
    derived_metrics: dict[tuple[int, str, str, str, str, bool], dict[str, Any]] = {}
    for split_id, split in enumerate(result["splits"]):
        require(split["split_id"] == split_id and
                split["validation_member_ids"] == split_source[split_id]["validation_member_ids"],
                "candidate split/order mismatch")
        site_data: dict[str, tuple[np.ndarray, np.ndarray]] = {}
        low_truth: dict[str, list[np.ndarray]] = {target: [] for target in TARGETS}
        low_prediction: dict[str, list[np.ndarray]] = {target: [] for target in TARGETS}
        site_scores: dict[str, dict[str, dict[str, float]]] = {}
        for site in SITES:
            payload = split["site_predictions"][site]
            truth = np.asarray(payload["truth"], dtype=np.float64)
            prediction = np.asarray(payload["prediction"], dtype=np.float64)
            require(truth.shape == prediction.shape == (164, 2), "site prediction shape invalid")
            site_data[site] = (truth, prediction)
            site_scores[site] = {}
            for index, target in enumerate(TARGETS):
                threshold = float(payload["thresholds"][target])
                require(math.isfinite(threshold) and threshold > 0, "low-stock threshold invalid")
                mask = truth[:, index] <= threshold
                low_truth[target].append(truth[mask, index])
                low_prediction[target].append(prediction[mask, index])
                site_scores[site][target] = {
                    "physical": _rmse(truth[:, index], prediction[:, index], "physical"),
                    "log": _rmse(truth[:, index], prediction[:, index], "log"),
                }
                for scale in ("physical", "natural_log"):
                    y, p = truth[:, index], prediction[:, index]
                    if scale == "natural_log":
                        y, p = np.log(y), np.log(p)
                    derived_metrics[(split_id, "validation", site, target, scale, False)] = metrics(y, p)
                    if np.any(mask):
                        derived_metrics[(split_id, "validation", site, target, scale, True)] = metrics(y[mask], p[mask])
        pooled_truth = np.concatenate([site_data[site][0] for site in SITES])
        pooled_prediction = np.concatenate([site_data[site][1] for site in SITES])
        pooled_scores: dict[str, dict[str, float]] = {}
        low_scores: dict[str, dict[str, float | int]] = {}
        for index, target in enumerate(TARGETS):
            pooled_scores[target] = {
                "physical": _rmse(pooled_truth[:, index], pooled_prediction[:, index], "physical"),
                "log": _rmse(pooled_truth[:, index], pooled_prediction[:, index], "log"),
            }
            y_low = np.concatenate(low_truth[target])
            p_low = np.concatenate(low_prediction[target])
            require(y_low.size > 0, "pooled low-stock subset empty")
            low_residual = np.log(p_low) - np.log(y_low)
            low_scores[target] = {
                "n": int(y_low.size),
                "log_rmse": float(np.sqrt(np.mean(low_residual ** 2))),
                "log_bias": float(np.mean(low_residual)),
            }
            for scale in ("physical", "natural_log"):
                y, p = pooled_truth[:, index], pooled_prediction[:, index]
                yl, pl = y_low, p_low
                if scale == "natural_log":
                    y, p, yl, pl = np.log(y), np.log(p), np.log(yl), np.log(pl)
                derived_metrics[(split_id, "validation", "pooled", target, scale, False)] = metrics(y, p)
                derived_metrics[(split_id, "validation", "pooled", target, scale, True)] = metrics(yl, pl)
        per_split.append({
            "split_id": split_id,
            "primary": mean(pooled_scores[target]["log"] for target in TARGETS),
            "low_stock": mean(float(low_scores[target]["log_rmse"]) for target in TARGETS),
            "pooled": pooled_scores, "low_stock_by_target": low_scores, "site": site_scores,
        })
    for row in result["metrics"]:
        if row["partition"] != "validation":
            continue
        key = (row["split_id"], "validation", row["scope"], row["target"], row["scale"], False)
        reference = derived_metrics[key]
        for field in ("n", "r2", "rmse", "mae", "bias", "residual_std"):
            if reference[field] is None:
                require(row[field] is None, f"metric {key}/{field} differs")
            else:
                require(np.isclose(float(row[field]), float(reference[field]), rtol=1e-8, atol=1e-8),
                        f"metric {key}/{field} differs")
    for row in result["low_stock_metrics"]:
        key = (row["split_id"], "validation", row["scope"], row["target"], row["scale"], True)
        reference = derived_metrics[key]
        for field in ("n", "r2", "rmse", "mae", "bias", "residual_std"):
            if reference[field] is None:
                require(row[field] is None, f"low-stock metric {key}/{field} differs")
            else:
                require(np.isclose(float(row[field]), float(reference[field]), rtol=1e-8, atol=1e-8),
                        f"low-stock metric {key}/{field} differs")
    summary = {
        "candidate_id": result["candidate_id"],
        "model_config": result["model_config"],
        "primary": mean(row["primary"] for row in per_split),
        "low_stock": mean(row["low_stock"] for row in per_split),
        "low_stock_by_target": {target: mean(float(row["low_stock_by_target"][target]["log_rmse"])
                                        for row in per_split) for target in TARGETS},
        "primary_sd": pstdev(row["primary"] for row in per_split),
        "low_stock_abs_bias": {target: mean(abs(float(row["low_stock_by_target"][target]["log_bias"]))
                                               for row in per_split) for target in TARGETS},
        "pooled_physical": {target: mean(row["pooled"][target]["physical"] for row in per_split)
                            for target in TARGETS},
        "site_mean": {site: {target: {scale: mean(row["site"][site][target][scale] for row in per_split)
                                      for scale in ("physical", "log")} for target in TARGETS}
                      for site in SITES},
        "convergence_warning_count": sum(bool(row["has_convergence_warning"])
                                         for row in result["convergence"]),
    }
    return summary, per_split


def verify_iter020_baseline(result: dict[str, Any], config: dict[str, Any]) -> None:
    require(result["candidate_id"] == 28 and result["model_config"] ==
            config["baseline_run_config"]["spinup_model_config"], "baseline configuration changed")
    source = result["splits"][0]
    prior = ITER020 / "runs/evaluation/attempt_1/results"
    for site in SITES:
        payload = source["site_predictions"][site]
        with Dataset(str(prior / f"{site}_validation_evidence.nc"), "r") as ds:
            require([str(value) for value in ds.variables["member_id"][:]] ==
                    source["validation_member_ids"], "Iter020 member order changed")
            for index, target in enumerate(TARGETS):
                truth = np.asarray(ds.variables[f"{target}_truth"][:], dtype=np.float64)
                predicted = np.asarray(ds.variables[f"{target}_predicted"][:], dtype=np.float64)
                require(np.allclose(np.asarray(payload["truth"])[:, index], truth, rtol=1e-6, atol=1e-6) and
                        np.allclose(np.asarray(payload["prediction"])[:, index], predicted, rtol=1e-6, atol=1e-6),
                        f"Iter020 split-0 baseline C/N mismatch: {site}/{target}")


def apply_rule(summaries: list[dict[str, Any]], splits: list[list[dict[str, Any]]]) -> None:
    base, baseline_splits = summaries[28], splits[28]
    for summary, candidate_splits in zip(summaries, splits):
        reasons = []
        if summary["primary"] > .98 * base["primary"]:
            reasons.append("primary_improvement_lt_2pct")
        wins = sum(row["primary"] < ref["primary"] for row, ref in zip(candidate_splits, baseline_splits))
        if wins < 4:
            reasons.append("fewer_than_4_split_wins")
        if any(row["primary"] > 1.02 * ref["primary"] for row, ref in zip(candidate_splits, baseline_splits)):
            reasons.append("split_primary_regression")
        if summary["low_stock"] > .99 * base["low_stock"]:
            reasons.append("low_stock_improvement_lt_1pct")
        for target in TARGETS:
            if summary["low_stock_by_target"][target] >= base["low_stock_by_target"][target]:
                reasons.append(f"{target}_low_stock_log_rmse_not_improved")
            if summary["pooled_physical"][target] > 1.05 * base["pooled_physical"][target]:
                reasons.append(f"{target}_pooled_physical_regression")
        for site in SITES:
            for target in TARGETS:
                for scale in ("physical", "log"):
                    if summary["site_mean"][site][target][scale] > 1.08 * base["site_mean"][site][target][scale]:
                        reasons.append(f"{site}_{target}_{scale}_mean_regression")
                    if any(row["site"][site][target][scale] > 1.15 * ref["site"][site][target][scale]
                           for row, ref in zip(candidate_splits, baseline_splits)):
                        reasons.append(f"{site}_{target}_{scale}_split_regression")
        summary["split_wins"] = wins
        summary["eligible"] = not reasons
        summary["ineligibility_reasons"] = reasons


def aggregate(config: dict[str, Any], candidates: list[dict[str, Any]], splits: list[dict[str, Any]],
              manifest: Path, output: Path) -> None:
    require(not output.exists(), "aggregate output exists")
    results = load_results(manifest, config)
    summaries, per_split = [], []
    for candidate, result in zip(candidates, results):
        require(result["model_config"] == candidate["model_config"] and
                result["config_sha256"] == canonical_hash(candidate["model_config"]),
                "candidate result config mismatch")
        summary, split_rows = recompute(result, splits)
        summaries.append(summary)
        per_split.append(split_rows)
    verify_iter020_baseline(results[28], config)
    apply_rule(summaries, per_split)
    eligible = [row for row in summaries if row["eligible"]]
    selected_id = None
    if eligible:
        best = min(float(row["primary"]) for row in eligible)
        near = [row for row in eligible if float(row["primary"]) <= best + .005]
        near.sort(key=lambda row: (
            row["low_stock"],
            row["primary_sd"], row["candidate_id"],
        ))
        selected_id = int(near[0]["candidate_id"])
    output.mkdir(parents=True)
    write_json(output / "ranking.json", {
        "schema": "three-stage-iter022-ranking-v1", "result": "pass",
        "selected_candidate_id": selected_id, "baseline_candidate_id": 28,
        "selection_status": "screen_winner" if selected_id is not None else "no_screen_winner",
        "result_manifest_sha256": sha256_file(manifest), "candidates": summaries,
    })
    rows_to_csv(output / "ranking.csv", [{
        "candidate_id": row["candidate_id"], "primary": row["primary"],
        "primary_delta": row["primary"] - summaries[28]["primary"],
        "low_stock": row["low_stock"],
        "low_stock_delta": row["low_stock"] - summaries[28]["low_stock"],
        "primary_sd": row["primary_sd"], "split_wins": row["split_wins"],
        "warning_count": row["convergence_warning_count"], "eligible": row["eligible"],
        "ineligibility_reasons": ";".join(row["ineligibility_reasons"]),
    } for row in summaries])
    rows_to_csv(output / "per_split_scores.csv", [{
        "candidate_id": candidate_id, "split_id": row["split_id"], "primary": row["primary"],
        "low_stock": row["low_stock"],
        **{f"{target}_pooled_physical_rmse": row["pooled"][target]["physical"] for target in TARGETS},
        **{f"{target}_low_stock_log_bias": row["low_stock_by_target"][target]["log_bias"] for target in TARGETS},
    } for candidate_id, rows in enumerate(per_split) for row in rows])


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--candidates", type=Path, required=True)
    parser.add_argument("--results-manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    config, _, candidates, splits = checked_inputs(args.config, args.candidates)
    aggregate(config, candidates, splits, args.results_manifest, args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
