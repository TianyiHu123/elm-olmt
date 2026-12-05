"""Compact, paired four-site evidence from one complete Iter023 chain."""
from __future__ import annotations

import csv
import json
import shutil
from pathlib import Path
from typing import Any

import numpy as np
from netCDF4 import Dataset

from development.three_stage_surrogate.slurm.iter020.evaluate_iter020 import evaluate_to_files
from model_ELM.three_stage_data import require, sha256_file
from model_ELM.three_stage_general import CampaignSnapshot, GeneralCoupledInference

SITES = ("ABBY", "JERC", "OSBS", "SOAP")
TARGETS = ("TOTSOMC", "TOTSOMN")
QUANTILES = (.01, .025, .05, .25, .5, .75, .95, .975, .99)


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    require(bool(rows), f"empty table: {path}")
    with path.open("x", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def metric(truth: np.ndarray, estimate: np.ndarray) -> dict[str, float | int]:
    observed = np.asarray(truth, dtype=np.float64).reshape(-1)
    predicted = np.asarray(estimate, dtype=np.float64).reshape(-1)
    require(observed.size > 1 and observed.shape == predicted.shape and
            np.all(np.isfinite(observed)) and np.all(np.isfinite(predicted)), "metric input invalid")
    residual = predicted - observed
    denominator = np.sum((observed - np.mean(observed)) ** 2)
    require(denominator > 0, "R2 denominator zero")
    return {"expected_count": int(observed.size), "valid_count": int(observed.size),
            "r2": float(1 - np.sum(residual * residual) / denominator),
            "rmse": float(np.sqrt(np.mean(residual * residual))),
            "mae": float(np.mean(np.abs(residual))),
            "bias": float(np.mean(residual)), "residual_std": float(np.std(residual, ddof=0)),
            "coverage_fraction": 1.0,
            **{f"q{str(q).replace('.', '_')}": float(v) for q, v in
               zip(QUANTILES, np.quantile(residual, QUANTILES, method="linear"))}}


def _depth(snapshot: CampaignSnapshot, site: str, members: list[str], truth: np.ndarray) -> tuple[np.ndarray, str]:
    path = snapshot.auxiliary_preprocessing(site)
    positions = np.asarray([snapshot.member_position[item] for item in members], dtype=np.int64)
    with Dataset(str(path), "r") as ds:
        coordinate = np.asarray(ds.variables["member"][positions], dtype=np.int64)
        require(np.array_equal(coordinate, np.asarray([int(item[1:]) for item in members])),
                "depth member identity mismatch")
        matrix = np.empty((len(members), 2), dtype=np.float64)
        for index, target in enumerate(TARGETS):
            full = np.asarray(ds.variables[target][positions], dtype=np.float64)
            shallow = np.asarray(ds.variables[f"{target}_NEONDEPTH"][positions], dtype=np.float64)
            require(np.all(full > 0) and np.all(shallow > 0) and
                    np.allclose(full, truth[:, index], rtol=1e-12, atol=1e-10),
                    "PPE2 depth/full-profile mismatch")
            matrix[:, index] = np.log(shallow) - np.log(full)
    return matrix, sha256_file(path)


def _sufficient(truth: np.ndarray, predicted: np.ndarray, *, split: int, site: str,
                members: list[str], stage: str, resolution: str) -> list[dict[str, Any]]:
    if resolution == "daily":
        require(truth.shape[1] % 24 == 0, "daily axis incomplete")
        truth = truth.reshape(len(members), -1, 24).mean(axis=2)
        predicted = predicted.reshape(len(members), -1, 24).mean(axis=2)
    error = predicted.astype(np.float64) - truth.astype(np.float64)
    rows = []
    for index, member in enumerate(members):
        a, b, e = (np.asarray(item[index], dtype=np.float64) for item in (truth, predicted, error))
        rows.append({"split_id": split, "site": site, "member_id": member, "stage": stage,
                     "resolution": resolution, "count": len(a),
                     "sum_truth": float(a.sum()), "sum_truth_squared": float(np.sum(a * a)),
                     "sum_prediction": float(b.sum()), "sum_prediction_squared": float(np.sum(b * b)),
                     "sum_error": float(e.sum()), "sum_error_squared": float(np.sum(e * e)),
                     "sum_abs_error": float(np.sum(np.abs(e)))})
    return rows


def collect(snapshot: CampaignSnapshot, engine: GeneralCoupledInference, run: dict,
            output: Path, split_id: int) -> dict:
    """Fit-side evaluation, exact summaries, then verified temporary cleanup."""
    require(not output.exists(), "compact output exists")
    output.mkdir(parents=True)
    transient = output / "transient"
    historical = evaluate_to_files(snapshot, engine, run, transient)
    require(historical["result"] == "pass" and historical["target_free_inference"] and
            historical["gpp_gate_exact"] and not historical["fixed_test_access"], "held-out evaluation invalid")
    metrics: list[dict[str, Any]] = []
    member_rows: list[dict[str, Any]] = []
    depth_member: list[dict[str, Any]] = []
    depth_rows: list[dict[str, Any]] = []
    propagation: list[dict[str, Any]] = []
    member_flux: list[dict[str, Any]] = []
    gate_rows: list[dict[str, Any]] = []
    negative_sr: list[dict[str, Any]] = []
    stock_rows: list[dict[str, Any]] = []
    ratio_rows: list[dict[str, Any]] = []
    hist_rows: list[dict[str, Any]] = []
    threshold_rows: list[dict[str, Any]] = []
    train = list(run["train_member_ids"])
    validation = list(run["validation_member_ids"])
    training_stocks = snapshot.load_rows(train, include_targets=True)
    require(training_stocks.y is not None, "training stock truth unavailable")
    for site in SITES:
        site_truth = training_stocks.y[training_stocks.site == site]
        require(site_truth.shape == (len(train), 2), "training C/N site rows invalid")
        for index, target in enumerate(TARGETS):
            for quantile in (0, .01, .05, .10, .25, .50, .75, .90, 1):
                threshold_rows.append({"split_id": split_id, "site": site, "target": target,
                                       "training_quantile": quantile,
                                       "physical_threshold": float(np.quantile(site_truth[:, index], quantile, method="linear")),
                                       "training_count": len(train)})
    write_csv(output / "stock_thresholds.csv", threshold_rows)
    thresholds = {(row["site"], row["target"], row["training_quantile"]): row["physical_threshold"]
                  for row in threshold_rows}

    for partition, members in (("training", train), ("validation", validation)):
        per_site: dict[str, dict[str, np.ndarray]] = {}
        for site in SITES:
            start, end = run["site_windows"][site]
            hours = end - start
            if partition == "validation":
                with Dataset(str(transient / f"{site}_validation_evidence.nc"), "r") as ds:
                    values = {name: np.asarray(ds.variables[name][:]) for name in
                              ("TOTSOMC_truth", "TOTSOMN_truth", "TOTSOMC_predicted", "TOTSOMN_predicted",
                               "GPP_truth", "SR_truth", "GPP_raw", "GPP_gated", "SR_predicted")}
                require(np.array_equal(values["GPP_gated"], np.maximum(values["GPP_raw"], 0)), "gate mismatch")
            else:
                parameters = snapshot.parameters(members)
                forcing, axis = snapshot.forcing(site, end)
                raw = np.empty((len(members), hours), dtype=np.float32)
                gated = np.empty_like(raw)
                sr = np.empty_like(raw)
                cn = engine.predict_to_arrays(parameters, site=site, forcing=forcing, time=axis,
                                              start=start, end=end, gpp_raw_output=raw,
                                              gpp_output=gated, sr_output=sr, member_chunk=2)
                _, truth_cn, _ = snapshot.site_context(site, include_targets=True, members=members)
                require(truth_cn is not None and np.all(cn > 0), "training C/N invalid")
                values = {"TOTSOMC_truth": truth_cn[:, 0], "TOTSOMN_truth": truth_cn[:, 1],
                          "TOTSOMC_predicted": cn[:, 0], "TOTSOMN_predicted": cn[:, 1],
                          "GPP_truth": snapshot.flux_targets(site, members, "GPP", start, end),
                          "SR_truth": snapshot.flux_targets(site, members, "SR", start, end),
                          "GPP_raw": raw, "GPP_gated": gated, "SR_predicted": sr}
            for key, array in values.items():
                require(np.all(np.isfinite(array)), f"{site} {partition} nonfinite {key}")
            per_site[site] = values
            for target in TARGETS:
                truth = values[f"{target}_truth"]
                predicted = values[f"{target}_predicted"]
                require(np.all(truth > 0) and np.all(predicted > 0), "C/N log support invalid")
                for scale, a, b in (("physical", truth, predicted), ("log", np.log(truth), np.log(predicted))):
                    metrics.append({"split_id": split_id, "stage": "spinup", "partition": partition,
                                    "site": site, "target": target, "scale": scale, "resolution": "member",
                                    **metric(a, b)})
            for stage, predicted_name in (("gpp", "GPP_gated"), ("sr", "SR_predicted")):
                truth = values[f"{stage.upper()}_truth"]
                predicted = values[predicted_name]
                require(truth.shape == predicted.shape == (len(members), hours), "flux shape invalid")
                for resolution in ("hourly", "daily"):
                    a, b = truth, predicted
                    if resolution == "daily":
                        a = truth.reshape(len(members), -1, 24).mean(axis=2)
                        b = predicted.reshape(len(members), -1, 24).mean(axis=2)
                    metrics.append({"split_id": split_id, "stage": stage, "partition": partition,
                                    "site": site, "target": stage.upper(), "scale": "physical",
                                    "resolution": resolution, **metric(a, b)})
                    if partition == "validation":
                        member_flux.extend(_sufficient(truth, predicted, split=split_id, site=site,
                                                        members=members, stage=stage, resolution=resolution))
                if partition == "validation":
                    error = (predicted.astype(np.float64) - truth.astype(np.float64)).reshape(-1)
                    counts, edges = np.histogram(error, bins=200, range=(float(error.min()), float(error.max())))
                    hist_rows.extend({"split_id": split_id, "site": site, "stage": stage,
                                      "resolution": "hourly", "bin": i, "left": float(edges[i]),
                                      "right": float(edges[i+1]), "count": int(count)}
                                     for i, count in enumerate(counts))
            if partition == "validation":
                cn_truth = np.column_stack([values[f"{target}_truth"] for target in TARGETS])
                cn_pred = np.column_stack([values[f"{target}_predicted"] for target in TARGETS])
                log_error = np.log(cn_pred) - np.log(cn_truth)
                if run["fixture_only"]:
                    # Iter018's bounded fixture has no NEONDEPTH variables. Its
                    # synthetic values exercise compact pairing/schema only;
                    # preflight separately checks the real PPE2 depth reader.
                    offset = np.arange(len(members), dtype=np.float64) + 1.0
                    depth = np.column_stack((.01 * offset, .02 * offset))
                    depth_hash = "fixture_synthetic_no_NEONDEPTH"
                else:
                    depth, depth_hash = _depth(snapshot, site, members, cn_truth)
                combined = np.column_stack((log_error, depth))
                cov = np.cov(combined, rowvar=False, ddof=0)
                corr = np.corrcoef(combined, rowvar=False)
                labels = ("surrogate_C", "surrogate_N", "depth_C", "depth_N")
                for i, label in enumerate(labels):
                    for j, other in enumerate(labels):
                        depth_rows.append({"split_id": split_id, "site": site, "row": label, "column": other,
                                           "covariance": float(cov[i, j]), "correlation": float(corr[i, j]),
                                           "count": len(validation), "preprocessing_sha256": depth_hash})
                for i, member in enumerate(members):
                    row: dict[str, Any] = {"split_id": split_id, "site": site, "member_id": member}
                    for j, target in enumerate(TARGETS):
                        row[f"{target}_elm"] = float(cn_truth[i, j])
                        row[f"{target}_predicted"] = float(cn_pred[i, j])
                        row[f"{target}_physical_error"] = float(cn_pred[i, j] - cn_truth[i, j])
                        row[f"{target}_log_error"] = float(log_error[i, j])
                    member_rows.append(row)
                    depth_member.append({"split_id": split_id, "site": site, "member_id": member,
                                         "surrogate_C_log_error": float(log_error[i, 0]),
                                         "surrogate_N_log_error": float(log_error[i, 1]),
                                         "depth_C_log_error": float(depth[i, 0]),
                                         "depth_N_log_error": float(depth[i, 1]),
                                         "preprocessing_sha256": depth_hash})
                    ratio_rows.append({"split_id": split_id, "site": site, "member_id": member,
                                       "cn_ratio_log_error": float(log_error[i, 0] - log_error[i, 1])})
                    gpp_error = values["GPP_gated"][i].astype(np.float64) - values["GPP_truth"][i].astype(np.float64)
                    sr_error = values["SR_predicted"][i].astype(np.float64) - values["SR_truth"][i].astype(np.float64)
                    propagation.append({"split_id": split_id, "site": site, "member_id": member,
                                        "cn_rms_log_error": float(np.sqrt(np.mean(log_error[i] ** 2))),
                                        "gpp_hourly_rmse": float(np.sqrt(np.mean(gpp_error ** 2))),
                                        "sr_hourly_rmse": float(np.sqrt(np.mean(sr_error ** 2)))})
                for j, target in enumerate(TARGETS):
                    truth = cn_truth[:, j]
                    err = log_error[:, j]
                    total = float(np.sum(err * err))
                    require(total > 0, "stock squared log error zero")
                    for q in (.01, .05, .10):
                        mask = truth <= thresholds[(site, target, q)]
                        selected = err[mask]
                        stock_rows.append({"split_id": split_id, "site": site, "target": target,
                                           "training_quantile": q, "validation_count": int(mask.sum()),
                                           "squared_log_error_share": float(np.sum(selected ** 2) / total),
                                           "mean_log_error": float(np.mean(selected)) if selected.size else "",
                                           "log_rmse": float(np.sqrt(np.mean(selected ** 2))) if selected.size else "",
                                           "log_q05": float(np.quantile(selected, .05)) if selected.size else "",
                                           "log_q50": float(np.quantile(selected, .50)) if selected.size else "",
                                           "log_q95": float(np.quantile(selected, .95)) if selected.size else ""})
                    edges = [thresholds[(site, target, q)] for q in (0, .01, .05, .10, .25, .50, .75, .90, 1)]
                    for bin_id in range(8):
                        mask = ((np.ones_like(truth, dtype=bool)) if bin_id == 0 else (truth > edges[bin_id])) & ((np.ones_like(truth, dtype=bool)) if bin_id == 7 else (truth <= edges[bin_id + 1]))
                        selected = err[mask]
                        stock_rows.append({"split_id": split_id, "site": site, "target": target,
                                           "training_quantile": f"bin_{bin_id}", "validation_count": int(mask.sum()),
                                           "squared_log_error_share": float(np.sum(selected ** 2) / total),
                                           "mean_log_error": float(np.mean(selected)) if selected.size else "",
                                           "log_rmse": float(np.sqrt(np.mean(selected ** 2))) if selected.size else "",
                                           "log_q05": float(np.quantile(selected, .05)) if selected.size else "",
                                           "log_q50": float(np.quantile(selected, .50)) if selected.size else "",
                                           "log_q95": float(np.quantile(selected, .95)) if selected.size else ""})
                for resolution in ("hourly", "daily"):
                    raw = values["GPP_raw"]
                    gated = values["GPP_gated"]
                    truth = values["GPP_truth"]
                    sr = values["SR_predicted"]
                    if resolution == "daily":
                        raw, gated, truth, sr = (a.reshape(len(members), -1, 24).mean(axis=2)
                                                 for a in (raw, gated, truth, sr))
                    raw_metrics = metric(truth, raw)
                    gated_metrics = metric(truth, gated)
                    gate_rows.append({"split_id": split_id, "site": site, "resolution": resolution,
                                      "raw_r2": raw_metrics["r2"], "gated_r2": gated_metrics["r2"],
                                      "gated_minus_raw_r2": gated_metrics["r2"] - raw_metrics["r2"],
                                      "raw_rmse": raw_metrics["rmse"], "gated_rmse": gated_metrics["rmse"],
                                      "raw_minus_gated_rmse": raw_metrics["rmse"] - gated_metrics["rmse"],
                                      "negative_raw_count": int(np.count_nonzero(raw < 0)),
                                      "same_target_count": int(truth.size)})
                    negative_sr.append({"split_id": split_id, "site": site, "resolution": resolution,
                                        "negative_count": int(np.count_nonzero(sr < 0)), "count": int(sr.size),
                                        "minimum": float(sr.min())})
        for target in TARGETS:
            truth = np.concatenate([per_site[site][f"{target}_truth"] for site in SITES])
            predicted = np.concatenate([per_site[site][f"{target}_predicted"] for site in SITES])
            for scale, a, b in (("physical", truth, predicted), ("log", np.log(truth), np.log(predicted))):
                metrics.append({"split_id": split_id, "stage": "spinup", "partition": partition,
                                "site": "pooled", "target": target, "scale": scale, "resolution": "member",
                                **metric(a, b)})
        for stage, name in (("gpp", "GPP_gated"), ("sr", "SR_predicted")):
            truth = np.concatenate([per_site[site][f"{stage.upper()}_truth"].reshape(-1) for site in SITES])
            predicted = np.concatenate([per_site[site][name].reshape(-1) for site in SITES])
            for resolution in ("hourly", "daily"):
                a, b = truth, predicted
                if resolution == "daily":
                    a = truth.reshape(-1, 24).mean(axis=1)
                    b = predicted.reshape(-1, 24).mean(axis=1)
                metrics.append({"split_id": split_id, "stage": stage, "partition": partition,
                                "site": "pooled", "target": stage.upper(), "scale": "physical",
                                "resolution": resolution, **metric(a, b)})
        if partition == "validation":
            raw = np.concatenate([per_site[site]["GPP_raw"].reshape(-1) for site in SITES])
            gated = np.concatenate([per_site[site]["GPP_gated"].reshape(-1) for site in SITES])
            truth = np.concatenate([per_site[site]["GPP_truth"].reshape(-1) for site in SITES])
            sr = np.concatenate([per_site[site]["SR_predicted"].reshape(-1) for site in SITES])
            for resolution in ("hourly", "daily"):
                a, b, c, d = truth, raw, gated, sr
                if resolution == "daily":
                    a, b, c, d = (item.reshape(-1, 24).mean(axis=1) for item in (truth, raw, gated, sr))
                raw_metrics, gated_metrics = metric(a, b), metric(a, c)
                gate_rows.append({"split_id": split_id, "site": "pooled", "resolution": resolution,
                                  "raw_r2": raw_metrics["r2"], "gated_r2": gated_metrics["r2"],
                                  "gated_minus_raw_r2": gated_metrics["r2"] - raw_metrics["r2"],
                                  "raw_rmse": raw_metrics["rmse"], "gated_rmse": gated_metrics["rmse"],
                                  "raw_minus_gated_rmse": raw_metrics["rmse"] - gated_metrics["rmse"],
                                  "negative_raw_count": int(np.count_nonzero(b < 0)),
                                  "same_target_count": int(a.size)})
                negative_sr.append({"split_id": split_id, "site": "pooled", "resolution": resolution,
                                    "negative_count": int(np.count_nonzero(d < 0)), "count": int(d.size),
                                    "minimum": float(d.min())})
        del per_site
    require(len(metrics) == 80 and len(member_rows) == 4 * len(validation) and len(depth_rows) == 64 and
            len(member_flux) == 16 * len(validation) and len(gate_rows) == 10, "compact inventory mismatch")
    for name, rows in (("metrics.csv", metrics), ("cn_member_errors.csv", member_rows),
                       ("cn_depth_member_errors.csv", depth_member), ("depth_error_dependence.csv", depth_rows),
                       ("error_propagation.csv", propagation), ("member_flux_stats.csv", member_flux),
                       ("gpp_gate_comparison.csv", gate_rows), ("negative_sr.csv", negative_sr),
                       ("stock_error_contributions.csv", stock_rows), ("cn_ratio_log_errors.csv", ratio_rows),
                       ("hourly_residual_histograms.csv", hist_rows)):
        write_csv(output / name, rows)
    for name in ("gpp_sr_joint_counts.npz", "gpp_sr_joint.png"):
        shutil.copy2(transient / name, output / name)
    with (transient / "gpp_sr_correlations.csv").open(newline="", encoding="utf-8") as handle:
        joint_correlations = [{"split_id": split_id, "site": row["scope"], "source": row["source"],
                               "pearson_gpp_sr": row["pearson_gpp_sr"], "hourly_pairs": row["n"]}
                              for row in csv.DictReader(handle) if row["resolution"] == "hourly"]
    write_csv(output / "gpp_sr_correlations.csv", joint_correlations)
    # Reload persisted compact evidence and independently replay representative held-out
    # scientific values while the full temporary array is still available.
    with (output / "metrics.csv").open(newline="", encoding="utf-8") as handle:
        persisted_metrics = list(csv.DictReader(handle))
    with (output / "cn_member_errors.csv").open(newline="", encoding="utf-8") as handle:
        persisted_cn = list(csv.DictReader(handle))
    with (output / "member_flux_stats.csv").open(newline="", encoding="utf-8") as handle:
        persisted_flux = list(csv.DictReader(handle))
    require(len(persisted_metrics) == len(metrics) and len(persisted_cn) == len(member_rows) and
            len(persisted_flux) == len(member_flux), "compact persisted table inventory invalid")
    with Dataset(str(transient / "ABBY_validation_evidence.nc"), "r") as ds:
        gpp_truth = np.asarray(ds.variables["GPP_truth"][:], dtype=np.float64)
        gpp_pred = np.asarray(ds.variables["GPP_gated"][:], dtype=np.float64)
        cn_truth = np.asarray(ds.variables["TOTSOMC_truth"][:], dtype=np.float64)
        cn_pred = np.asarray(ds.variables["TOTSOMC_predicted"][:], dtype=np.float64)
    check = metric(gpp_truth, gpp_pred)
    persisted = next(row for row in persisted_metrics if row["partition"] == "validation" and
                     row["site"] == "ABBY" and row["stage"] == "gpp" and row["resolution"] == "hourly")
    for name in ("r2", "rmse", "mae", "bias", "residual_std", "q0_01", "q0_5", "q0_99"):
        require(np.isclose(float(persisted[name]), float(check[name]), rtol=1e-6, atol=1e-6),
                f"compact metric replay failed: {name}")
    first_cn = next(row for row in persisted_cn if row["site"] == "ABBY" and row["member_id"] == validation[0])
    require(np.isclose(float(first_cn["TOTSOMC_log_error"]),
                       np.log(cn_pred[0]) - np.log(cn_truth[0]), rtol=1e-12, atol=1e-12),
            "compact C/N replay failed")
    first_flux = next(row for row in persisted_flux if row["site"] == "ABBY" and
                      row["member_id"] == validation[0] and row["stage"] == "gpp" and row["resolution"] == "daily")
    paired_daily = gpp_pred[0].reshape(-1, 24).mean(axis=1) - gpp_truth[0].reshape(-1, 24).mean(axis=1)
    require(np.isclose(float(first_flux["sum_error_squared"]), float(np.sum(paired_daily ** 2)),
                       rtol=1e-6, atol=1e-6), "compact daily sufficient-stat replay failed")
    files = {path.name: {"sha256": sha256_file(path), "size_bytes": path.stat().st_size}
             for path in output.iterdir() if path.is_file()}
    report = {"schema": "three-stage-iter023-compact-leaf-v1", "result": "pass", "split_id": split_id,
              "sites": list(SITES), "validation_member_count": len(validation), "train_member_count": len(train),
              "metric_rows": len(metrics), "cn_member_rows": len(member_rows),
              "member_flux_rows": len(member_flux), "depth_covariance_rows": len(depth_rows),
              "target_free_inference": True, "gpp_gate_exact": True, "fixed_test_access": False,
              "depth_source": "synthetic_fixture" if run["fixture_only"] else "PPE2_snapshot_auxiliary",
              "historical_evaluator_result": historical["result"], "files": files,
              "temporary_hourly_archives_removed": True}
    shutil.rmtree(transient)
    write_json(output / "compact_report.json", report)
    return report
