"""Frozen Iter020 four-path SR attribution; truth substitutions are diagnostic only."""
from __future__ import annotations

import argparse
import csv
import json
import math
import resource
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
from netCDF4 import Dataset
from scipy.stats import rankdata

REPO = Path("/xdisk/chopinsong/tianyihu/elm-olmt")
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from model_ELM.three_stage_data import require, sha256_file
from model_ELM.three_stage_general import (
    CampaignSnapshot, _validate_fit_binding, forcing_features, load_general_release,
    validate_run_config,
)
from model_ELM.three_stage_spinup import predict_compact_models
from model_ELM.three_stage_gpp import predict_artifact as predict_gpp_artifact
from model_ELM.three_stage_sr import predict_artifact as predict_sr_artifact
from development.three_stage_surrogate.slurm.iter020.evaluate_iter020 import _metrics
from development.three_stage_surrogate.slurm.iter021.screen_iter021 import (
    ITER020, SITES, checked_inputs, write_json,
)

CASES = ("A", "B", "C", "D")
BASELINE_ROOT = ITER020 / "runs/evaluation/attempt_1/results"


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    require(bool(rows), f"empty {path.name}")
    with path.open("x", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def baseline_engine(config: dict[str, Any], snapshot: CampaignSnapshot):
    package = Path(config["iter020_artifact_manifest"]).parent
    engine = load_general_release(
        snapshot.root, package, expected_snapshot_sha256=snapshot.snapshot_sha256,
        expected_split_sha256=sha256_file(snapshot.split_path),
        expected_manifest_sha256=config["iter020_artifact_manifest_sha256"],
    )
    resolved = validate_run_config(config["baseline_run_config"], snapshot)
    _validate_fit_binding(engine, resolved, snapshot)
    require(engine.manifest["training_member_count"] == 655 and
            tuple(engine.manifest["validation_member_ids"]) ==
            tuple(config["baseline_run_config"]["validation_member_ids"]) and
            engine.manifest["gpp_output_policy"] == "hard_zero_v1",
            "frozen Iter020 chain binding invalid")
    return engine, resolved


def _pearson(left: np.ndarray, right: np.ndarray) -> float | None:
    x, y = np.asarray(left, dtype=np.float64), np.asarray(right, dtype=np.float64)
    if x.size < 3 or np.std(x) == 0 or np.std(y) == 0:
        return None
    return float(np.corrcoef(x, y)[0, 1])


def _correlations(member_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for scope in (*SITES, "pooled"):
        subset = [row for row in member_rows if scope == "pooled" or row["site"] == scope]
        for upstream in ("C_abs_log_error", "N_abs_log_error", "GPP_rmse"):
            for downstream in ("SR_A_rmse", "SR_A_bias", "SR_A_minus_B_rmse",
                               "SR_A_minus_C_rmse", "SR_A_minus_D_rmse"):
                x = np.asarray([row[upstream] for row in subset], dtype=np.float64)
                y = np.asarray([row[downstream] for row in subset], dtype=np.float64)
                out.append({
                    "scope": scope, "n_members": len(subset), "upstream": upstream,
                    "downstream": downstream, "pearson": _pearson(x, y),
                    "spearman": _pearson(rankdata(x), rankdata(y)),
                })
    return out


def _site_prediction(config: dict[str, Any], snapshot: CampaignSnapshot, engine: Any,
                     resolved: dict[str, Any], site: str, output: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    members = tuple(resolved["validation_member_ids"])
    parameters = snapshot.parameters(members)
    start, end = resolved["site_windows"][site]
    hours = end - start
    raw, time_axis = snapshot.forcing(site, end)
    info = snapshot.time_metadata[site]
    engineered = forcing_features(raw, time_axis, origin_day=int(info["origin_day"]),
                                  origin_hour=int(info["origin_hour"]))[start:end].astype(np.float32)
    context, cn_truth, surface = snapshot.site_context(site, include_targets=True, members=members)
    require(cn_truth is not None and cn_truth.shape == (164, 2) and
            engineered.shape == (hours, 20), "attribution site design invalid")
    cn_input = np.column_stack((parameters, np.tile(context, (164, 1))))
    cn_predicted = predict_compact_models(engine.artifacts["spinup"], cn_input)
    path = output / f"{site}_sr_attribution.nc"
    member_rows: list[dict[str, Any]] = []
    negative_count, negative_min, negative_total_magnitude = 0, 0.0, 0.0
    with Dataset(str(path), "w", format="NETCDF4") as ds, Dataset(
            str(BASELINE_ROOT / f"{site}_validation_evidence.nc"), "r") as baseline:
        ds.setncattr("schema", "three-stage-iter021-sr-attribution-v1")
        ds.setncattr("site", site)
        ds.setncattr("partition", "Iter020_development_validation")
        ds.setncattr("snapshot_sha256", snapshot.snapshot_sha256)
        ds.setncattr("global_split_sha256", sha256_file(snapshot.split_path))
        ds.setncattr("frozen_artifact_manifest_sha256", engine.artifact_manifest_sha256)
        ds.setncattr("gpp_output_policy_at_sr_input", "hard_zero_v1")
        ds.setncattr("contains_elm_truth_in_cases_B_C_D", 1)
        ds.setncattr("deployment_chain_case", "A_only")
        ds.setncattr("training_or_fitting", 0)
        ds.setncattr("model_window_start", start)
        ds.setncattr("model_window_end", end)
        ds.setncattr("residual_convention", "prediction_minus_ELM")
        ds.createDimension("member", 164)
        ds.createDimension("time", hours)
        ds.createVariable("member_id", str, ("member",))[:] = np.asarray(members, dtype=object)
        ds.createVariable("time", "i4", ("time",))[:] = time_axis[start:end]
        for index, target in enumerate(("TOTSOMC", "TOTSOMN")):
            for kind, values in (("truth", cn_truth[:, index]), ("predicted", cn_predicted[:, index])):
                ds.createVariable(f"{target}_{kind}", "f8", ("member",))[:] = values
        options = {"zlib": True, "complevel": 1, "chunksizes": (1, min(hours, 4096))}
        sr_vars = {case: ds.createVariable(f"SR_case_{case}", "f4", ("member", "time"), **options)
                   for case in CASES}
        interaction_var = ds.createVariable("SR_interaction_A_minus_B_minus_C_plus_D", "f4",
                                            ("member", "time"), **options)
        require([str(value) for value in baseline.variables["member_id"][:]] == list(members) and
                int(baseline.getncattr("model_window_start")) == start and
                int(baseline.getncattr("model_window_end")) == end,
                "Iter020 baseline member/time ordering changed")
        for first in range(0, 164, 2):
            last = min(first + 2, 164)
            count = last - first
            block_members = members[first:last]
            gpp_truth = snapshot.flux_targets(site, block_members, "GPP", start, end).astype(np.float32)
            sr_truth = snapshot.flux_targets(site, block_members, "SR", start, end).astype(np.float32)
            require(np.allclose(gpp_truth, baseline.variables["GPP_truth"][first:last],
                                rtol=1e-6, atol=1e-6) and
                    np.allclose(sr_truth, baseline.variables["SR_truth"][first:last],
                                rtol=1e-6, atol=1e-6), "Iter020 ELM truth mismatch")
            negative = gpp_truth < 0
            negative_count += int(np.count_nonzero(negative))
            negative_min = min(negative_min, float(np.min(gpp_truth)))
            negative_total_magnitude += float(-np.sum(gpp_truth[negative], dtype=np.float64))
            gated_truth = np.maximum(gpp_truth, np.float32(0))
            static_pred = np.column_stack((
                parameters[first:last], np.tile(surface, (count, 1)), cn_predicted[first:last],
            ))
            static_truth = np.column_stack((
                parameters[first:last], np.tile(surface, (count, 1)), cn_truth[first:last],
            ))
            x_pred = np.empty((count, hours, 43), dtype=np.float32)
            x_pred[:, :, :20] = engineered[None, :, :]
            x_pred[:, :, 20:] = static_pred[:, None, :].astype(np.float32)
            x_truth = x_pred.copy()
            x_truth[:, :, 20:] = static_truth[:, None, :].astype(np.float32)
            gpp_a_raw = predict_gpp_artifact(engine.artifacts["gpp"], x_pred.reshape(-1, 43)).reshape(count, hours)
            gpp_b_raw = predict_gpp_artifact(engine.artifacts["gpp"], x_truth.reshape(-1, 43)).reshape(count, hours)
            gpp_a = np.maximum(gpp_a_raw, 0.0).astype(np.float32)
            gpp_b = np.maximum(gpp_b_raw, 0.0).astype(np.float32)
            require(np.allclose(gpp_a_raw, baseline.variables["GPP_raw"][first:last],
                                rtol=1e-6, atol=1e-6) and
                    np.array_equal(gpp_a, baseline.variables["GPP_gated"][first:last]),
                    "Iter020 case A GPP mismatch")
            sr: dict[str, np.ndarray] = {}
            for case, x, gpp in (("A", x_pred, gpp_a), ("B", x_truth, gpp_b),
                                 ("C", x_pred, gated_truth), ("D", x_truth, gated_truth)):
                sr_input = np.empty((count, hours, 44), dtype=np.float32)
                sr_input[:, :, :43] = x
                sr_input[:, :, 43] = gpp
                sr[case] = predict_sr_artifact(
                    engine.artifacts["sr"], sr_input.reshape(-1, 44)).reshape(count, hours).astype(np.float32)
                sr_vars[case][first:last] = sr[case]
            require(np.allclose(sr["A"], baseline.variables["SR_predicted"][first:last],
                                rtol=1e-6, atol=1e-6), "Iter020 case A SR mismatch")
            interaction_var[first:last] = sr["A"] - sr["B"] - sr["C"] + sr["D"]
            for offset in range(count):
                index = first + offset
                member_rows.append({
                    "site": site, "member_id": members[index],
                    "C_abs_log_error": float(abs(np.log(cn_predicted[index, 0]) - np.log(cn_truth[index, 0]))),
                    "N_abs_log_error": float(abs(np.log(cn_predicted[index, 1]) - np.log(cn_truth[index, 1]))),
                    "GPP_rmse": float(np.sqrt(np.mean((gpp_a[offset] - gpp_truth[offset]) ** 2, dtype=np.float64))),
                    **{f"SR_{case}_rmse": float(np.sqrt(np.mean((values[offset] - sr_truth[offset]) ** 2,
                                                               dtype=np.float64))) for case, values in sr.items()},
                    **{f"SR_{case}_bias": float(np.mean(values[offset] - sr_truth[offset],
                                                       dtype=np.float64)) for case, values in sr.items()},
                })
        for row in member_rows:
            row["SR_A_minus_B_rmse"] = row["SR_A_rmse"] - row["SR_B_rmse"]
            row["SR_A_minus_C_rmse"] = row["SR_A_rmse"] - row["SR_C_rmse"]
            row["SR_A_minus_D_rmse"] = row["SR_A_rmse"] - row["SR_D_rmse"]
    return member_rows, {
        "site": site, "path": str(path), "sha256": sha256_file(path),
        "negative_elm_gpp_count": negative_count,
        "negative_elm_gpp_min": negative_min,
        "negative_elm_gpp_total_removed_magnitude": negative_total_magnitude,
    }


def _read_site(root: Path, site: str, variable: str) -> np.ndarray:
    with Dataset(str(root / f"{site}_sr_attribution.nc"), "r") as ds:
        return np.asarray(ds.variables[variable][:], dtype=np.float32)


def _read_truth(site: str) -> np.ndarray:
    with Dataset(str(BASELINE_ROOT / f"{site}_validation_evidence.nc"), "r") as ds:
        return np.asarray(ds.variables["SR_truth"][:], dtype=np.float32)


def evaluate(output: Path, members: list[dict[str, Any]], site_evidence: list[dict[str, Any]]) -> None:
    metrics_rows, interaction_rows = [], []
    for scope in (*SITES, "pooled"):
        sites = SITES if scope == "pooled" else (scope,)
        truth = np.concatenate([_read_truth(site).reshape(-1) for site in sites])
        shape = (164 * len(sites), 60600)
        truth_matrix = truth.reshape(shape)
        interaction = np.concatenate([
            _read_site(output, site, "SR_interaction_A_minus_B_minus_C_plus_D").reshape(-1)
            for site in sites])
        interaction_rows.append({
            "scope": scope, "n_hourly": int(interaction.size),
            "interaction_mean": float(np.mean(interaction, dtype=np.float64)),
            "interaction_mean_abs": float(np.mean(np.abs(interaction), dtype=np.float64)),
            "interaction_rmse": float(np.sqrt(np.mean(interaction ** 2, dtype=np.float64))),
        })
        case_rows = {}
        for case in CASES:
            pred = np.concatenate([_read_site(output, site, f"SR_case_{case}").reshape(-1)
                                   for site in sites]).reshape(shape)
            for resolution, y, p in (
                ("hourly", truth_matrix, pred),
                ("daily", truth_matrix.reshape(shape[0], -1, 24).mean(axis=2),
                 pred.reshape(shape[0], -1, 24).mean(axis=2)),
            ):
                row = {"scope": scope, "case": case, "resolution": resolution,
                       "partition": "Iter020_development_validation",
                       "units": "gC/m^2/day", "provenance":
                       "deployment_chain" if case == "A" else "truth_substitution_diagnostic",
                       **_metrics(y, p)}
                metrics_rows.append(row)
                case_rows[(case, resolution)] = row
        for row in metrics_rows:
            if row["scope"] == scope:
                row["rmse_delta_from_A"] = row["rmse"] - case_rows[("A", row["resolution"])]["rmse"]
    write_csv(output / "sr_case_metrics.csv", metrics_rows)
    write_csv(output / "member_error_relationships.csv", members)
    write_csv(output / "member_correlations.csv", _correlations(members))
    write_csv(output / "nonadditive_interaction.csv", interaction_rows)
    write_csv(output / "negative_elm_gpp.csv", site_evidence)
    write_json(output / "attribution_report.json", {
        "schema": "three-stage-iter021-attribution-v1", "result": "pass",
        "partition": "Iter020_development_validation",
        "case_A_exact_baseline_replay": True,
        "truth_substitutions_are_production_inference": False,
        "truth_substitutions_supply_deployment_uncertainty": False,
        "input_distribution_shift_and_nonadditive_interactions": True,
        "negative_elm_gpp_policy": "hard_zero_v1_at_SR_input_preserve_raw_truth",
        "site_evidence": site_evidence,
        "metric_rows": len(metrics_rows), "member_rows": len(members),
        "peak_process_rss_kib": int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss),
    })


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--candidates", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    config, snapshot, _, _ = checked_inputs(args.config, args.candidates)
    require(not args.output.exists(), "attribution output exists")
    engine, resolved = baseline_engine(config, snapshot)
    args.output.mkdir(parents=True)
    started = time.perf_counter()
    member_rows, site_evidence = [], []
    for site in SITES:
        rows, evidence = _site_prediction(config, snapshot, engine, resolved, site, args.output)
        member_rows.extend(rows)
        site_evidence.append(evidence)
    evaluate(args.output, member_rows, site_evidence)
    report_path = args.output / "attribution_report.json"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    report["elapsed_seconds"] = time.perf_counter() - started
    write_json(report_path, report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
