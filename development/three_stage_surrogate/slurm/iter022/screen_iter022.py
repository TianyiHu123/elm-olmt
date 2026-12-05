"""Four-site PPE2 spinup screening and independent evidence generation for Iter022."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
from netCDF4 import Dataset

REPO = Path("/xdisk/chopinsong/tianyihu/elm-olmt")
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from model_ELM.three_stage_data import require, sha256_file
from model_ELM.three_stage_general import CampaignSnapshot
from model_ELM.three_stage_spinup import fit_compact_models, normalize_mlp_config, predict_compact_models

CANONICAL = REPO / "development/three_stage_surrogate/slurm/iter022"
ITER020 = Path("/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/three_stage_surrogate/iter020_ppe2_four_site_baseline")
SITES = ("ABBY", "JERC", "OSBS", "SOAP")
TARGETS = ("TOTSOMC", "TOTSOMN")
LAYERS = ((16, 8), (32, 16), (64, 32))
ALPHAS = (0.5, 1.0, 2.0, 5.0, 10.0)
ACTIVATIONS = ("tanh", "relu")
QUANTILES = (0.01, 0.05, 0.5, 0.95, 0.99)


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def canonical_hash(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def expected_candidates() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for layers in LAYERS:
        for alpha in ALPHAS:
            for activation in ACTIVATIONS:
                config = normalize_mlp_config({
                    "hidden_layer_sizes": list(layers), "alpha": alpha, "max_iter": 800,
                    "activation": activation, "solver": "lbfgs", "random_state": 42,
                })
                rows.append({"candidate_id": len(rows), "model_config": config,
                             "is_iter020_baseline": len(rows) == 28})
    require(len(rows) == 30 and rows[28]["model_config"] == {
        "hidden_layer_sizes": [64, 32], "activation": "tanh", "solver": "lbfgs",
        "alpha": 10.0, "max_iter": 800, "random_state": 42}, "candidate inventory invalid")
    return rows


def checked_inputs(config_path: Path, candidate_path: Path) -> tuple[dict[str, Any], CampaignSnapshot, list[dict[str, Any]], list[dict[str, Any]]]:
    config = read_json(config_path)
    require(config.get("schema") == "three-stage-iter022-config-v1", "Iter022 config schema invalid")
    require(sha256_file(config_path) == sha256_file(CANONICAL / "iter022_config.json"), "submitted config differs")
    require(sha256_file(REPO / "development/three_stage_surrogate/PLAN.md") == config["plan_sha256"], "plan changed")
    require(sha256_file(CANONICAL / "kickoff_contract.md") == config["approval_record_sha256"], "contract changed")
    require(sha256_file(Path(config["iter015_split_manifest"])) == config["iter015_split_manifest_sha256"], "split source changed")
    require(sha256_file(Path(config["iter020_fit_report"])) == config["iter020_fit_report_sha256"], "Iter020 fit changed")
    require(sha256_file(Path(config["iter020_artifact_manifest"])) == config["iter020_artifact_manifest_sha256"], "Iter020 artifact changed")
    require(sha256_file(Path(config["iter020_evaluation_report"])) == config["iter020_evaluation_report_sha256"], "Iter020 evaluation changed")
    snapshot = CampaignSnapshot(config["snapshot_root"], verify_components=False)
    require(snapshot.snapshot_sha256 == config["snapshot_sha256"] and
            sha256_file(snapshot.split_path) == config["global_split_sha256"], "PPE2 snapshot/split changed")
    require(snapshot.sites == SITES and len(snapshot.development_ranked) == 819 and
            len(snapshot.fixed_test_ranked) == 205, "PPE2 population changed")
    require(config["site_windows"] == {site: [720, 61320] for site in SITES}, "site windows changed")
    candidates = read_json(candidate_path)
    require(sha256_file(candidate_path) == config["candidate_manifest_sha256"] and
            sha256_file(candidate_path) == sha256_file(CANONICAL / "candidate_manifest.json") and
            candidates["schema"] == "three-stage-iter022-candidates-v1" and
            candidates["candidates"] == expected_candidates(), "candidate inventory changed")
    split_source = read_json(Path(config["iter015_split_manifest"]))
    splits = split_source["splits"][:5]
    require([row["split_id"] for row in splits] == list(range(5)) and
            [row["round"] for row in splits] == [0] * 5 and
            [row["fold"] for row in splits] == list(range(5)), "first balanced round changed")
    appearance = {member: 0 for member in snapshot.development_ranked}
    for row in splits:
        train, val = row["train_member_ids"], row["validation_member_ids"]
        require(len(train) == 655 and len(val) == 164 and len(set(train + val)) == 819 and
                set(train + val) == snapshot.development_set and
                not set(train + val).intersection(snapshot.fixed_test_set), "split membership invalid")
        for member in val:
            appearance[member] += 1
    require(sum(count == 1 for count in appearance.values()) == 818 and
            appearance["g00021"] == 2 and max(appearance.values()) == 2, "round balance changed")
    baseline_run = config["baseline_run_config"]
    require(baseline_run["train_member_ids"] == splits[0]["train_member_ids"] and
            baseline_run["validation_member_ids"] == splits[0]["validation_member_ids"] and
            baseline_run["spinup_model_config"] == candidates["candidates"][28]["model_config"],
            "Iter020 baseline/split-0 identity invalid")
    return config, snapshot, candidates["candidates"], splits


def metrics(truth: np.ndarray, predicted: np.ndarray) -> dict[str, Any]:
    y = np.asarray(truth, dtype=np.float64).reshape(-1)
    p = np.asarray(predicted, dtype=np.float64).reshape(-1)
    require(y.shape == p.shape and y.size > 0 and
            np.all(np.isfinite(y)) and np.all(np.isfinite(p)), "metric inputs invalid")
    residual = p - y
    denominator = float(np.sum((y - y.mean()) ** 2))
    row: dict[str, Any] = {
        "n": int(y.size), "r2": float(1.0 - np.sum(residual * residual) / denominator) if
        y.size >= 2 and denominator > 0 else None,
        "rmse": float(np.sqrt(np.mean(residual * residual))),
        "mae": float(np.mean(np.abs(residual))),
        "bias": float(np.mean(residual)),
        "residual_std": float(np.std(residual)),
    }
    for q, value in zip(QUANTILES, np.quantile(residual, QUANTILES, method="linear")):
        row[f"q{str(q).replace('.', '_')}"] = float(value)
    return row


def score_rows(truth: np.ndarray, prediction: np.ndarray, *, candidate_id: int, split_id: int,
               partition: str, scope: str, low_stock: bool = False) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for index, target in enumerate(TARGETS):
        for scale in ("physical", "natural_log"):
            observed = truth[:, index]
            estimated = prediction[:, index]
            if scale == "natural_log":
                require(np.all(observed > 0) and np.all(estimated > 0), "nonpositive C/N")
                observed, estimated = np.log(observed), np.log(estimated)
            rows.append({
                "candidate_id": candidate_id, "split_id": split_id, "partition": partition,
                "scope": scope, "target": target, "scale": scale, "low_stock": low_stock,
                **metrics(observed, estimated),
            })
    return rows


def screen(config: dict[str, Any], snapshot: CampaignSnapshot, candidates: list[dict[str, Any]],
           splits: list[dict[str, Any]], candidate_id: int, output: Path) -> None:
    require(0 <= candidate_id < 30 and not output.exists(), "screen candidate/output invalid")
    candidate = candidates[candidate_id]
    result: dict[str, Any] = {
        "schema": "three-stage-iter022-candidate-result-v1", "status": "complete",
        "candidate_id": candidate_id, "model_config": candidate["model_config"],
        "config_sha256": canonical_hash(candidate["model_config"]),
        "is_iter020_baseline": candidate["is_iter020_baseline"],
        "snapshot_sha256": snapshot.snapshot_sha256,
        "global_split_sha256": config["global_split_sha256"],
        "split_source_sha256": config["iter015_split_manifest_sha256"],
        "site_order": list(SITES), "site_windows": config["site_windows"],
        "splits": [], "metrics": [], "low_stock_metrics": [], "convergence": [],
    }
    for split in splits:
        split_id = int(split["split_id"])
        started = time.perf_counter()
        train_ids, validation_ids = split["train_member_ids"], split["validation_member_ids"]
        train = snapshot.load_rows(train_ids, include_targets=True)
        validation = snapshot.load_rows(validation_ids, include_targets=True)
        require(train.y is not None and validation.y is not None and
                train.X.shape == (4 * 655, 25) and validation.X.shape == (4 * 164, 25),
                "screen C/N matrix shape invalid")
        thresholds: dict[str, dict[str, float]] = {}
        for site_index, site in enumerate(SITES):
            segment = train.y[site_index * 655:(site_index + 1) * 655]
            thresholds[site] = {target: float(np.quantile(segment[:, target_index], .05, method="linear"))
                                for target_index, target in enumerate(TARGETS)}
        fitted = fit_compact_models(train, candidate["model_config"])
        train_prediction = predict_compact_models(fitted, train.X)
        validation_prediction = predict_compact_models(fitted, validation.X)
        site_payloads: dict[str, Any] = {}
        for site_index, site in enumerate(SITES):
            train_slice = slice(site_index * 655, (site_index + 1) * 655)
            val_slice = slice(site_index * 164, (site_index + 1) * 164)
            y_train, p_train = train.y[train_slice], train_prediction[train_slice]
            y_val, p_val = validation.y[val_slice], validation_prediction[val_slice]
            result["metrics"].extend(score_rows(y_train, p_train, candidate_id=candidate_id,
                                                split_id=split_id, partition="training", scope=site))
            result["metrics"].extend(score_rows(y_val, p_val, candidate_id=candidate_id,
                                                split_id=split_id, partition="validation", scope=site))
            for target_index, target in enumerate(TARGETS):
                mask = y_val[:, target_index] <= thresholds[site][target]
                if np.any(mask):
                    for scale in ("physical", "natural_log"):
                        observed = y_val[mask, target_index]
                        predicted = p_val[mask, target_index]
                        if scale == "natural_log":
                            observed, predicted = np.log(observed), np.log(predicted)
                        result["low_stock_metrics"].append({
                            "candidate_id": candidate_id, "split_id": split_id, "scope": site,
                            "target": target, "scale": scale, "threshold": thresholds[site][target],
                            **metrics(observed, predicted),
                        })
            site_payloads[site] = {"truth": y_val.tolist(), "prediction": p_val.tolist(),
                                   "thresholds": thresholds[site]}
        for partition, truth, prediction in (("training", train.y, train_prediction),
                                             ("validation", validation.y, validation_prediction)):
            result["metrics"].extend(score_rows(truth, prediction, candidate_id=candidate_id,
                                                split_id=split_id, partition=partition, scope="pooled"))
        for target_index, target in enumerate(TARGETS):
            observed_blocks, predicted_blocks = [], []
            for site in SITES:
                y = np.asarray(site_payloads[site]["truth"])[:, target_index]
                p = np.asarray(site_payloads[site]["prediction"])[:, target_index]
                mask = y <= thresholds[site][target]
                observed_blocks.append(y[mask])
                predicted_blocks.append(p[mask])
            observed = np.concatenate(observed_blocks)
            predicted = np.concatenate(predicted_blocks)
            require(observed.size > 0, "empty pooled low-stock subset")
            for scale in ("physical", "natural_log"):
                y_use, p_use = observed, predicted
                if scale == "natural_log":
                    y_use, p_use = np.log(observed), np.log(predicted)
                result["low_stock_metrics"].append({
                    "candidate_id": candidate_id, "split_id": split_id, "scope": "pooled",
                    "target": target, "scale": scale, "threshold": None,
                    **metrics(y_use, p_use),
                })
        for target in TARGETS:
            result["convergence"].append({
                "candidate_id": candidate_id, "split_id": split_id, "target": target,
                **fitted["convergence"][target],
            })
        result["splits"].append({
            "split_id": split_id, "train_count": 655, "validation_count": 164,
            "validation_member_ids": validation_ids, "site_predictions": site_payloads,
            "elapsed_seconds": time.perf_counter() - started,
        })
    require(len(result["splits"]) == 5 and len(result["metrics"]) == 200 and
            len(result["convergence"]) == 10, "candidate result inventory invalid")
    output.mkdir(parents=True)
    write_json(output / "result.json", result)


def preflight(config: dict[str, Any], snapshot: CampaignSnapshot, candidates: list[dict[str, Any]],
              splits: list[dict[str, Any]], output: Path) -> None:
    require(not output.exists(), "preflight output exists")
    import importlib
    for name in (
        "development.three_stage_surrogate.slurm.iter022.aggregate_iter022",
        "development.three_stage_surrogate.slurm.iter022.benchmark_iter022",
        "development.three_stage_surrogate.slurm.iter022.validate_iter022",
    ):
        importlib.import_module(name)
    verified = CampaignSnapshot(snapshot.root, verify_components=True)
    require(verified.snapshot_sha256 == snapshot.snapshot_sha256, "snapshot component validation mismatch")
    require(len(candidates) == 30 and len(splits) == 5, "preflight inventory mismatch")
    require(normalize_mlp_config(candidates[1]["model_config"])["activation"] == "relu",
            "relu configuration rejected")
    # The historical default remains 800 and PPE1-default validation still checks that identity.
    from model_ELM.three_stage_general import SPINUP_DEFAULT
    require(SPINUP_DEFAULT["max_iter"] == 800, "historical default changed")
    require(len(snapshot.feature_names) == 25, "spinup feature count changed")
    require(config["fixed_test_performance_allowed"] is False, "fixed-test performance enabled")
    # Iter021 retained source hashes and a Python path, but no immutable installed-package
    # fingerprint. Exact numerical execution identity is therefore unprovable. The four
    # overlapping candidates remain historical comparisons, not reusable selection rows.
    overlap = {12: 2, 18: 4, 22: 10, 28: 12}
    reuse_checks = []
    for current_id, prior_id in overlap.items():
        prior_path = Path(config["iter021_result_root"]) / f"candidate_{prior_id:02d}" / "result.json"
        if not prior_path.is_file():
            reuse_checks.append({"iter022_id": current_id, "iter021_id": prior_id,
                                 "reusable": False, "reason": "historical result unavailable"})
            continue
        prior = read_json(prior_path)
        identity_matches = (
            prior.get("model_config") == candidates[current_id]["model_config"] and
            prior.get("snapshot_sha256") == config["snapshot_sha256"] and
            prior.get("global_split_sha256") == config["global_split_sha256"] and
            prior.get("split_source_sha256") == config["iter015_split_manifest_sha256"]
        )
        reuse_checks.append({"iter022_id": current_id, "iter021_id": prior_id,
                             "result_sha256": sha256_file(prior_path),
                             "reusable": False,
                             "reason": "Iter021 installed numerical-library fingerprint absent"
                             if identity_matches else "historical result identity mismatch"})
    output.mkdir(parents=True)
    write_json(output / "preflight_report.json", {
        "schema": "three-stage-iter022-preflight-v1", "result": "pass",
        "snapshot_sha256": snapshot.snapshot_sha256,
        "global_split_sha256": config["global_split_sha256"],
        "candidate_count": 30, "split_ids": list(range(5)),
        "reuse_checks": reuse_checks, "reused_candidate_ids": [],
        "screen_array_ids": list(range(30)),
        "production_training_performed": False, "fixed_test_performance_access": False,
    })


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("preflight", "screen"))
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--candidates", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--candidate-id", type=int)
    args = parser.parse_args()
    config, snapshot, candidates, splits = checked_inputs(args.config, args.candidates)
    if args.mode == "preflight":
        preflight(config, snapshot, candidates, splits, args.output)
    else:
        require(args.candidate_id is not None, "screen candidate ID missing")
        screen(config, snapshot, candidates, splits, args.candidate_id, args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
