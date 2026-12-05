"""Independent persisted-evidence checks for Iter022 screening and attribution."""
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
    require(len(manifest["results"]) == len(ranking["candidates"]) == 30, "ranking inventory invalid")
    data = []
    for candidate_id, item in enumerate(manifest["results"]):
        require(item["candidate_id"] == candidate_id and sha256_file(Path(item["path"])) == item["sha256"],
                "screen result hash mismatch")
        result = _read(Path(item["path"]))
        split_scores, low_scores = [], []
        bias_by_target = {target: [] for target in TARGETS}
        low_by_target = {target: [] for target in TARGETS}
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
                low_by_target[target].append(low_log_rmse[-1])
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
                    np.isclose(row["low_stock_by_target"][target], np.mean(low_by_target[target]),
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
            "low_by_target": {target: float(np.mean(low_by_target[target])) for target in TARGETS},
            "physical": {target: float(np.mean(physical_by_target[target])) for target in TARGETS},
            "sites": site_scores,
        })
    baseline = data[28]
    eligible = []
    for candidate_id, item in enumerate(data):
        wins = sum(a < b for a, b in zip(item["splits"], baseline["splits"]))
        passes = (
            item["primary"] <= .98 * baseline["primary"]
            and wins >= 4
            and all(a <= 1.02 * b for a, b in zip(item["splits"], baseline["splits"]))
            and item["low_stock"] <= .99 * baseline["low_stock"]
            and all(
                item["low_by_target"][target] < baseline["low_by_target"][target]
                and item["physical"][target] <= 1.05 * baseline["physical"][target]
                for target in TARGETS
            )
        )
        for site in SITES:
            for target in TARGETS:
                for scale in ("physical", "log"):
                    values = item["sites"][site][target][scale]
                    references = baseline["sites"][site][target][scale]
                    passes &= float(np.mean(values)) <= 1.08 * float(np.mean(references))
                    passes &= all(a <= 1.15 * b for a, b in zip(values, references))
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
            data[index]["sd"], index,
        ))
    require(ranking["selected_candidate_id"] == selected, "selected candidate differs")
    return {"screen_candidates_checked": 30, "screen_splits_checked": 150,
            "screen_selected_candidate_id": selected}



def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--results-manifest", type=Path, required=True)
    args = parser.parse_args()
    result = validate_screen(args.output, args.results_manifest)
    report = {"schema": "three-stage-iter022-independent-validation-v1",
              "result": "pass", **result}
    path = args.output / "independent_validation.json"
    path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
