"""Independent persisted-evidence checks for Iter021 screening and attribution."""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np
from netCDF4 import Dataset

REPO = Path("/xdisk/chopinsong/tianyihu/elm-olmt")
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from model_ELM.three_stage_data import require, sha256_file

SITES = ("ABBY", "JERC", "OSBS", "SOAP")
TARGETS = ("TOTSOMC", "TOTSOMN")
CASES = ("A", "B", "C", "D")
BASE = Path("/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/three_stage_surrogate/iter020_ppe2_four_site_baseline/runs/evaluation/attempt_1/results")


def _read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _rmse(y: np.ndarray, p: np.ndarray) -> float:
    return float(np.sqrt(np.mean((p.astype(np.float64) - y.astype(np.float64)) ** 2)))


def validate_screen(root: Path, result_manifest_path: Path) -> dict:
    ranking = _read(root / "ranking.json")
    manifest = _read(result_manifest_path)
    require(len(manifest["results"]) == len(ranking["candidates"]) == 24, "ranking inventory invalid")
    data = []
    for candidate_id, item in enumerate(manifest["results"]):
        require(item["candidate_id"] == candidate_id and sha256_file(Path(item["path"])) == item["sha256"],
                "screen result hash mismatch")
        result = _read(Path(item["path"]))
        split_scores, low_scores = [], []
        bias_by_target = {target: [] for target in TARGETS}
        physical_by_target = {target: [] for target in TARGETS}
        site_scores = {site: {target: {"physical": [], "log": []} for target in TARGETS} for site in SITES}
        for split_id, split in enumerate(result["splits"]):
            require(split["split_id"] == split_id, "split order invalid")
            log_rmse, low_log_rmse = [], []
            for target_index, target in enumerate(TARGETS):
                truths, predictions, low_truths, low_predictions = [], [], [], []
                for site in SITES:
                    payload = split["site_predictions"][site]
                    truth = np.asarray(payload["truth"], dtype=np.float64)[:, target_index]
                    pred = np.asarray(payload["prediction"], dtype=np.float64)[:, target_index]
                    require(truth.shape == pred.shape == (164,) and
                            np.all(np.isfinite(truth)) and np.all(np.isfinite(pred)) and
                            np.all(truth > 0) and np.all(pred > 0), "C/N evidence invalid")
                    mask = truth <= payload["thresholds"][target]
                    truths.append(truth)
                    predictions.append(pred)
                    low_truths.append(truth[mask])
                    low_predictions.append(pred[mask])
                    site_scores[site][target]["physical"].append(_rmse(truth, pred))
                    site_scores[site][target]["log"].append(_rmse(np.log(truth), np.log(pred)))
                y, p = np.concatenate(truths), np.concatenate(predictions)
                yl, pl = np.concatenate(low_truths), np.concatenate(low_predictions)
                require(yl.size > 0, "empty pooled low-stock")
                log_rmse.append(_rmse(np.log(y), np.log(p)))
                low_log_rmse.append(_rmse(np.log(yl), np.log(pl)))
                physical_by_target[target].append(_rmse(y, p))
                bias_by_target[target].append(abs(float(np.mean(np.log(pl) - np.log(yl)))))
            split_scores.append(float(np.mean(log_rmse)))
            low_scores.append(float(np.mean(low_log_rmse)))
        row = ranking["candidates"][candidate_id]
        calculated = {
            "primary": float(np.mean(split_scores)), "low_stock": float(np.mean(low_scores)),
            "primary_sd": float(np.std(split_scores)),
        }
        for key, value in calculated.items():
            require(np.isclose(row[key], value, rtol=1e-8, atol=1e-8), f"ranking {candidate_id}/{key} differs")
        for target in TARGETS:
            require(np.isclose(row["low_stock_abs_bias"][target], np.mean(bias_by_target[target]),
                               rtol=1e-8, atol=1e-8) and
                    np.isclose(row["pooled_physical"][target], np.mean(physical_by_target[target]),
                               rtol=1e-8, atol=1e-8), "ranking target summary differs")
        for site in SITES:
            for target in TARGETS:
                for scale in ("physical", "log"):
                    require(np.isclose(row["site_mean"][site][target][scale],
                                       np.mean(site_scores[site][target][scale]),
                                       rtol=1e-8, atol=1e-8), "ranking site summary differs")
        data.append({
            "primary": calculated["primary"], "low_stock": calculated["low_stock"],
            "sd": calculated["primary_sd"], "splits": split_scores,
            "bias": {target: float(np.mean(bias_by_target[target])) for target in TARGETS},
            "physical": {target: float(np.mean(physical_by_target[target])) for target in TARGETS},
            "sites": site_scores,
        })
    baseline = data[12]
    eligible = []
    for candidate_id, item in enumerate(data):
        wins = sum(a < b for a, b in zip(item["splits"], baseline["splits"]))
        passes = (
            item["primary"] <= .99 * baseline["primary"]
            and wins >= 4
            and all(a <= 1.02 * b for a, b in zip(item["splits"], baseline["splits"]))
            and item["low_stock"] <= .98 * baseline["low_stock"]
            and all(
                item["bias"][target] <= baseline["bias"][target] - .02
                and item["physical"][target] <= baseline["physical"][target]
                for target in TARGETS
            )
        )
        for site in SITES:
            for target in TARGETS:
                for scale in ("physical", "log"):
                    values = item["sites"][site][target][scale]
                    references = baseline["sites"][site][target][scale]
                    passes &= float(np.mean(values)) <= 1.02 * float(np.mean(references))
                    passes &= all(a <= 1.10 * b for a, b in zip(values, references))
        require(bool(ranking["candidates"][candidate_id]["eligible"]) == bool(passes),
                f"eligibility {candidate_id} differs")
        if passes:
            eligible.append(candidate_id)
    selected = None
    if eligible:
        best = min(data[index]["primary"] for index in eligible)
        near = [index for index in eligible if data[index]["primary"] <= best + .005]
        selected = min(near, key=lambda index: (
            data[index]["low_stock"],
            float(np.mean(list(data[index]["bias"].values()))),
            data[index]["sd"], index,
        ))
    require(ranking["selected_candidate_id"] == selected, "selected candidate differs")
    return {"screen_candidates_checked": 24, "screen_splits_checked": 120,
            "screen_selected_candidate_id": selected}


def validate_attribution(root: Path) -> dict:
    report = _read(root / "attribution_report.json")
    require(report["result"] == "pass" and report["case_A_exact_baseline_replay"] is True and
            report["truth_substitutions_supply_deployment_uncertainty"] is False,
            "attribution provenance invalid")
    with (root / "sr_case_metrics.csv").open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    require(len(rows) == 40, "attribution metric row count invalid")
    compared = 0
    site_predictions: dict[str, dict[str, np.ndarray]] = {}
    site_truth: dict[str, np.ndarray] = {}
    for site in SITES:
        path = root / f"{site}_sr_attribution.nc"
        entry = next(item for item in report["site_evidence"] if item["site"] == site)
        require(sha256_file(path) == entry["sha256"], "attribution site hash differs")
        with Dataset(str(path), "r") as ds, Dataset(str(BASE / f"{site}_validation_evidence.nc"), "r") as prior:
            require(ds.getncattr("deployment_chain_case") == "A_only" and
                    int(ds.getncattr("contains_elm_truth_in_cases_B_C_D")) == 1 and
                    ds.getncattr("gpp_output_policy_at_sr_input") == "hard_zero_v1",
                    "attribution case provenance invalid")
            truth = np.asarray(prior.variables["SR_truth"][:], dtype=np.float64)
            require(np.allclose(ds.variables["SR_case_A"][:], prior.variables["SR_predicted"][:],
                                rtol=1e-6, atol=1e-6), "attribution case A mismatch")
            negative_count = int(np.count_nonzero(np.asarray(prior.variables["GPP_truth"][:]) < 0))
            require(negative_count == entry["negative_elm_gpp_count"], "negative ELM GPP count differs")
            case_values = {case: np.asarray(ds.variables[f"SR_case_{case}"][:], dtype=np.float64)
                           for case in CASES}
            site_truth[site] = np.asarray(prior.variables["SR_truth"][:], dtype=np.float32)
            site_predictions[site] = {
                case: np.asarray(ds.variables[f"SR_case_{case}"][:], dtype=np.float32)
                for case in CASES
            }
            interaction = case_values["A"] - case_values["B"] - case_values["C"] + case_values["D"]
            require(np.allclose(ds.variables["SR_interaction_A_minus_B_minus_C_plus_D"][:],
                                interaction, rtol=1e-6, atol=1e-6), "interaction differs")
    quantiles = (.01, .025, .05, .25, .5, .75, .95, .975, .99)
    for scope in (*SITES, "pooled"):
        sites = SITES if scope == "pooled" else (scope,)
        truth = np.concatenate([site_truth[site].reshape(-1) for site in sites]).reshape(-1, 60600)
        for case in CASES:
            prediction = np.concatenate([
                site_predictions[site][case].reshape(-1) for site in sites
            ]).reshape(-1, 60600)
            for resolution, y_raw, p_raw in (
                ("hourly", truth, prediction),
                ("daily", truth.reshape(truth.shape[0], -1, 24).mean(axis=2),
                 prediction.reshape(prediction.shape[0], -1, 24).mean(axis=2)),
            ):
                row = next(value for value in rows if value["scope"] == scope and
                           value["case"] == case and value["resolution"] == resolution)
                y = np.asarray(y_raw, dtype=np.float64).reshape(-1)
                p = np.asarray(p_raw, dtype=np.float64).reshape(-1)
                residual = p - y
                denom = np.sum((y - np.mean(y)) ** 2)
                expected = {
                    "n": y.size,
                    "r2": 1.0 - np.sum(residual ** 2) / denom,
                    "rmse": np.sqrt(np.mean(residual ** 2)),
                    "mae": np.mean(np.abs(residual)),
                    "bias": np.mean(residual),
                    "residual_std": np.std(residual),
                }
                for q, value in zip(quantiles, np.quantile(residual, quantiles, method="linear")):
                    expected[f"q{str(q).replace('.', '_')}"] = value
                for field, value in expected.items():
                    require(np.isclose(float(row[field]), float(value), rtol=1e-6, atol=1e-6),
                            f"attribution {scope}/{case}/{resolution}/{field} differs")
                    compared += 1
    return {"attribution_metric_fields_checked": compared,
            "attribution_site_case_resolution_rows_checked": 40}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("screen", "attribution"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--results-manifest", type=Path)
    args = parser.parse_args()
    if args.mode == "screen":
        require(args.results_manifest is not None, "screen result manifest required")
        result = validate_screen(args.output, args.results_manifest)
    else:
        result = validate_attribution(args.output)
    result.update({"schema": "three-stage-iter021-independent-validation-v1", "result": "pass"})
    path = args.output / "independent_validation.json"
    path.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
