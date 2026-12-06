"""Bounded, site-window-aware validation of one configured development chain."""
from __future__ import annotations

import csv
import json
import resource
import time
from pathlib import Path
from typing import Any, Mapping

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from netCDF4 import Dataset

from model_ELM.three_stage_data import require, sha256_file
from model_ELM.three_stage_general import (
    CampaignSnapshot, GeneralCoupledInference, OUTPUT_UNITS, _validate_fit_binding,
    validate_run_config,
)

QUANTILES = (0.01, 0.025, 0.05, 0.25, 0.5, 0.75, 0.95, 0.975, 0.99)
FLUX_NAMES = ("GPP", "SR")
CN_NAMES = ("TOTSOMC", "TOTSOMN")
EVIDENCE_NAMES = (
    "TOTSOMC_truth", "TOTSOMN_truth", "TOTSOMC_predicted", "TOTSOMN_predicted",
    "GPP_truth", "SR_truth", "GPP_raw", "GPP_gated", "SR_predicted",
    "GPP_residual", "SR_residual",
)


def _write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    require(bool(rows), f"empty table: {path.name}")
    fields = list(rows[0])
    with path.open("x", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fields)
        writer.writeheader()
        writer.writerows(rows)


def _metrics(truth: np.ndarray, prediction: np.ndarray) -> dict[str, float | int | None]:
    observed = np.asarray(truth, dtype=np.float64).reshape(-1)
    estimated = np.asarray(prediction, dtype=np.float64).reshape(-1)
    require(observed.shape == estimated.shape and np.all(np.isfinite(observed)) and
            np.all(np.isfinite(estimated)), "metric input mismatch/nonfinite")
    if observed.size < 2:
        return {"n": int(observed.size), "r2": None, "rmse": None, "mae": None,
                "bias": None, "residual_std": None,
                **{f"q{str(q).replace('.', '_')}": None for q in QUANTILES}}
    residual = estimated - observed
    denominator = float(np.sum((observed - observed.mean()) ** 2))
    require(denominator > 0.0, "R2 denominator zero")
    result: dict[str, float | int | None] = {
        "n": int(observed.size),
        "r2": float(1.0 - np.sum(residual * residual) / denominator),
        "rmse": float(np.sqrt(np.mean(residual * residual))),
        "mae": float(np.mean(np.abs(residual))),
        "bias": float(np.mean(residual)),
        "residual_std": float(np.std(residual, ddof=0)),
    }
    for q, value in zip(QUANTILES, np.quantile(residual, QUANTILES, method="linear")):
        result[f"q{str(q).replace('.', '_')}"] = float(value)
    return result


def _read(root: Path, site: str, name: str) -> np.ndarray:
    with Dataset(str(root / f"{site}_validation_evidence.nc"), "r") as ds:
        return np.asarray(ds.variables[name][:])


def _scope(root: Path, sites: tuple[str, ...], scope: str, name: str) -> np.ndarray:
    if scope != "pooled":
        return _read(root, scope, name)
    return np.concatenate([_read(root, site, name).reshape(-1) for site in sites])


def _write_site_evidence(snapshot: CampaignSnapshot, engine: GeneralCoupledInference,
                         resolved: Mapping[str, Any], output: Path, site: str,
                         low_stock_thresholds_sha256: str) -> dict[str, Any]:
    members = tuple(resolved["validation_member_ids"])
    start, end = resolved["site_windows"][site]
    hours = end - start
    count = len(members)
    require((snapshot.time_metadata[site]["origin_hour"] + start) % 24 == 0 and
            hours % 24 == 0, "daily axis incomplete")
    parameters = snapshot.parameters(members)
    forcing, axis = snapshot.forcing(site, end)
    paths = {name: output / f".{site}_{name}.dat" for name in ("raw", "gated", "sr")}
    mapped = {name: np.memmap(path, mode="w+", dtype=np.float32, shape=(count, hours))
              for name, path in paths.items()}
    started = time.perf_counter()
    cn = engine.predict_to_arrays(parameters, site=site, forcing=forcing, time=axis,
                                  start=start, end=end, gpp_raw_output=mapped["raw"],
                                  gpp_output=mapped["gated"], sr_output=mapped["sr"], member_chunk=2)
    inference_seconds = time.perf_counter() - started
    require(np.array_equal(mapped["gated"], np.maximum(mapped["raw"], np.float32(0))),
            "physical GPP gate mismatch")
    _, cn_truth, _ = snapshot.site_context(site, include_targets=True, members=members)
    require(cn_truth is not None and cn_truth.shape == (count, 2) and
            cn.shape == (count, 2) and np.all(cn > 0), "C/N evidence invalid")
    path = output / f"{site}_validation_evidence.nc"
    with Dataset(str(path), "w", format="NETCDF4") as ds:
        ds.setncattr("schema", "three-stage-iter020-validation-evidence-v1")
        ds.setncattr("partition", "validation")
        ds.setncattr("site", site)
        ds.setncattr("snapshot_sha256", snapshot.snapshot_sha256)
        ds.setncattr("global_split_sha256", sha256_file(snapshot.split_path))
        ds.setncattr("artifact_manifest_sha256", engine.artifact_manifest_sha256)
        ds.setncattr("resolved_config_sha256", engine.manifest["provenance"]["resolved_config_sha256"])
        ds.setncattr("low_stock_thresholds_sha256", low_stock_thresholds_sha256)
        ds.setncattr("gpp_output_policy", "hard_zero_v1")
        ds.setncattr("upstream_prediction_mode", "direct_in_sample")
        ds.setncattr("contains_elm_truth_during_inference", 0)
        ds.setncattr("residual_convention", "prediction_minus_ELM")
        ds.setncattr("model_window_start", start)
        ds.setncattr("model_window_end", end)
        ds.createDimension("member", count)
        ds.createDimension("time", hours)
        ds.createVariable("member_id", str, ("member",))[:] = np.asarray(members, dtype=object)
        ds.createVariable("time", "i4", ("time",))[:] = axis[start:end]
        for index, target in enumerate(CN_NAMES):
            for suffix, values in (("truth", cn_truth[:, index]), ("predicted", cn[:, index])):
                variable = ds.createVariable(f"{target}_{suffix}", "f8", ("member",))
                variable[:] = values
                variable.units = OUTPUT_UNITS[target]
        options = {"zlib": True, "complevel": 1, "chunksizes": (1, min(hours, 4096))}
        variables = {name: ds.createVariable(name, "f4", ("member", "time"), **options)
                     for name in EVIDENCE_NAMES if name not in
                     {"TOTSOMC_truth", "TOTSOMN_truth", "TOTSOMC_predicted", "TOTSOMN_predicted"}}
        for name in variables:
            variables[name].units = OUTPUT_UNITS["GPP" if name.startswith("GPP") else "SR"]
        for first in range(0, count, 2):
            last = min(first + 2, count)
            block_members = members[first:last]
            gpp_truth = snapshot.flux_targets(site, block_members, "GPP", start, end).astype(np.float32)
            sr_truth = snapshot.flux_targets(site, block_members, "SR", start, end).astype(np.float32)
            variables["GPP_truth"][first:last] = gpp_truth
            variables["SR_truth"][first:last] = sr_truth
            variables["GPP_raw"][first:last] = mapped["raw"][first:last]
            variables["GPP_gated"][first:last] = mapped["gated"][first:last]
            variables["SR_predicted"][first:last] = mapped["sr"][first:last]
            variables["GPP_residual"][first:last] = mapped["gated"][first:last] - gpp_truth
            variables["SR_residual"][first:last] = mapped["sr"][first:last] - sr_truth
    del mapped
    for temporary in paths.values():
        temporary.unlink()
    return {"site": site, "window": [start, end], "members": count,
            "hourly_rows": count * hours, "inference_seconds": inference_seconds,
            "path": path.name, "size_bytes": path.stat().st_size, "sha256": sha256_file(path)}


def _limits(root: Path, sites: tuple[str, ...]) -> tuple[np.ndarray, np.ndarray]:
    extremes = []
    for target, predicted in (("GPP", "GPP_gated"), ("SR", "SR_predicted")):
        lo, hi = np.inf, -np.inf
        for site in sites:
            for name in (f"{target}_truth", predicted):
                values = _read(root, site, name)
                lo = min(lo, float(np.min(values)))
                hi = max(hi, float(np.max(values)))
        require(np.isfinite(lo) and np.isfinite(hi) and hi > lo, "joint bounds invalid")
        extremes.append(np.linspace(lo, hi, 201))
    return extremes[0], extremes[1]


def _joint(root: Path, sites: tuple[str, ...], scopes: tuple[str, ...], output: Path) -> list[dict[str, Any]]:
    edges_gpp, edges_sr = _limits(root, sites)
    archive: dict[str, np.ndarray] = {"gpp_edges": edges_gpp, "sr_edges": edges_sr}
    rows = []
    for scope in scopes:
        chosen = sites if scope == "pooled" else (scope,)
        for source, gpp_name, sr_name in (("ELM", "GPP_truth", "SR_truth"),
                                          ("surrogate", "GPP_gated", "SR_predicted")):
            counts = np.zeros((200, 200), dtype=np.int64)
            n = 0
            sum_gpp = sum_sr = sum_cross = sum_gpp2 = sum_sr2 = 0.0
            for site in chosen:
                with Dataset(str(root / f"{site}_validation_evidence.nc"), "r") as ds:
                    members = len(ds.dimensions["member"])
                    for first in range(0, members, 2):
                        x = np.asarray(ds.variables[gpp_name][first:first + 2], dtype=np.float64).reshape(-1)
                        y = np.asarray(ds.variables[sr_name][first:first + 2], dtype=np.float64).reshape(-1)
                        counts += np.histogram2d(x, y, bins=(edges_gpp, edges_sr))[0].astype(np.int64)
                        n += x.size
                        sum_gpp += float(np.sum(x)); sum_sr += float(np.sum(y))
                        sum_cross += float(np.sum(x * y)); sum_gpp2 += float(np.sum(x * x))
                        sum_sr2 += float(np.sum(y * y))
            require(int(counts.sum()) == n and n > 0, "joint count mismatch")
            numerator = n * sum_cross - sum_gpp * sum_sr
            denominator = np.sqrt((n * sum_gpp2 - sum_gpp ** 2) * (n * sum_sr2 - sum_sr ** 2))
            require(denominator > 0, "joint correlation denominator invalid")
            archive[f"{scope}_{source}_counts"] = counts
            rows.append({"scope": scope, "source": source, "resolution": "hourly", "n": n,
                         "pearson_gpp_sr": float(numerator / denominator),
                         "density_mass": float(counts.sum() / n)})
    np.savez_compressed(output / "gpp_sr_joint_counts.npz", **archive)
    fig, axes = plt.subplots(2, 3, figsize=(14, 8), constrained_layout=True)
    for axis, scope in zip(axes.flat, scopes):
        for source, color in (("ELM", "Greys"), ("surrogate", "Oranges")):
            counts = archive[f"{scope}_{source}_counts"]
            axis.contour((edges_gpp[:-1] + edges_gpp[1:]) / 2,
                         (edges_sr[:-1] + edges_sr[1:]) / 2,
                         np.log1p(counts.T), levels=5, cmap=color)
        axis.set(title=scope, xlabel="GPP (gC/m²/day)", ylabel="SR (gC/m²/day)")
    axes.flat[-1].axis("off")
    fig.savefig(output / "gpp_sr_joint.png", dpi=160)
    plt.close(fig)
    return rows


def _parity(root: Path, sites: tuple[str, ...], scopes: tuple[str, ...], output: Path) -> None:
    for scope in scopes:
        fig, axes = plt.subplots(2, 2, figsize=(10, 9), constrained_layout=True)
        for axis, (target, predicted) in zip(axes.flat,
                (("TOTSOMC", "TOTSOMC_predicted"), ("TOTSOMN", "TOTSOMN_predicted"),
                 ("GPP", "GPP_gated"), ("SR", "SR_predicted"))):
            observed = _scope(root, sites, scope, f"{target}_truth").reshape(-1)
            estimate = _scope(root, sites, scope, predicted).reshape(-1)
            if target in FLUX_NAMES:
                indices = np.linspace(0, observed.size - 1, min(observed.size, 60000 if scope == "pooled" else 15000), dtype=np.int64)
                x, y = observed[indices], estimate[indices]
                axis.hexbin(x, y, gridsize=65, mincnt=1, bins="log")
            else:
                x, y = observed, estimate
                axis.scatter(x, y, s=7, alpha=.5)
            lo = min(float(np.min(x)), float(np.min(y)))
            hi = max(float(np.max(x)), float(np.max(y)))
            axis.plot([lo, hi], [lo, hi], color="black", lw=1)
            axis.set(title=f"{scope} {target}", xlabel=f"ELM ({OUTPUT_UNITS[target]})",
                     ylabel=f"surrogate ({OUTPUT_UNITS[target]})")
        fig.savefig(output / f"parity_{scope}.png", dpi=160)
        plt.close(fig)


def evaluate_to_files(snapshot: CampaignSnapshot, engine: GeneralCoupledInference,
                      config: Mapping[str, Any], output: Path) -> dict[str, Any]:
    """Evaluate one held-out development fold with bounded site/member inference and evidence."""
    started = time.perf_counter()
    resolved = validate_run_config(config, snapshot)
    _validate_fit_binding(engine, resolved, snapshot)
    require(resolved.get("fit_scope", "train_validation") == "train_validation", "Iter020 evaluation fit scope invalid")
    require(set(resolved["validation_member_ids"]).isdisjoint(snapshot.fixed_test_set),
            "fixed-test evaluation prohibited")
    require(not output.exists(), "evaluation output exists")
    output.mkdir(parents=True)
    sites = snapshot.sites
    scopes = (*sites, "pooled")
    # Freeze training-population low-stock thresholds before predicting any validation member.
    train_rows = snapshot.load_rows(resolved["train_member_ids"], include_targets=True)
    require(train_rows.y is not None, "training stock thresholds unavailable")
    thresholds: dict[str, dict[str, float]] = {}
    for site in sites:
        mask = train_rows.site == site
        thresholds[site] = {target: float(np.quantile(train_rows.y[mask, index], .05, method="linear"))
                            for index, target in enumerate(CN_NAMES)}
    threshold_path = output / "low_stock_thresholds.json"
    _write_json(threshold_path, thresholds)
    threshold_sha256 = sha256_file(threshold_path)
    site_evidence = [_write_site_evidence(snapshot, engine, resolved, output, site, threshold_sha256)
                     for site in sites]
    cn_rows: list[dict[str, Any]] = []
    low_rows: list[dict[str, Any]] = []
    flux_rows: list[dict[str, Any]] = []
    gate_rows: list[dict[str, Any]] = []
    negative_sr_rows: list[dict[str, Any]] = []
    for scope in scopes:
        for target in CN_NAMES:
            observed = _scope(output, sites, scope, f"{target}_truth").reshape(-1)
            estimate = _scope(output, sites, scope, f"{target}_predicted").reshape(-1)
            require(np.all(observed > 0) and np.all(estimate > 0), "C/N log support invalid")
            for scale, a, b in (("physical", observed, estimate),
                                ("natural_log", np.log(observed), np.log(estimate))):
                cn_rows.append({"partition": "validation", "scope": scope, "target": target,
                                "scale": scale, "units": OUTPUT_UNITS[target] if scale == "physical" else "natural_log_of_physical_value",
                                "residual_convention": "prediction_minus_ELM", **_metrics(a, b)})
            if scope == "pooled":
                low_mask = np.concatenate([_read(output, site, f"{target}_truth").reshape(-1) <= thresholds[site][target]
                                           for site in sites])
                threshold = None
            else:
                low_mask = observed <= thresholds[scope][target]
                threshold = thresholds[scope][target]
            for scale, a, b in (("physical", observed, estimate),
                                ("natural_log", np.log(observed), np.log(estimate))):
                low_rows.append({"partition": "validation", "scope": scope, "target": target,
                                 "scale": scale, "training_fifth_percentile_threshold": threshold,
                                 "pooled_rule": "site_specific_training_threshold" if scope == "pooled" else "site_training_threshold",
                                 "units": OUTPUT_UNITS[target] if scale == "physical" else "natural_log_of_physical_value",
                                 "residual_convention": "prediction_minus_ELM", **_metrics(a[low_mask], b[low_mask])})
        for target, predicted in (("GPP", "GPP_gated"), ("SR", "SR_predicted")):
            observed = _scope(output, sites, scope, f"{target}_truth").reshape(-1)
            estimate = _scope(output, sites, scope, predicted).reshape(-1)
            for resolution in ("hourly", "daily"):
                if resolution == "daily":
                    require(all((resolved["site_windows"][site][1] - resolved["site_windows"][site][0]) % 24 == 0
                                for site in sites), "daily coverage invalid")
                    a = observed.reshape(-1, 24).mean(axis=1)
                    b = estimate.reshape(-1, 24).mean(axis=1)
                else:
                    a, b = observed, estimate
                flux_rows.append({"partition": "validation", "scope": scope, "target": target,
                                  "resolution": resolution, "units": OUTPUT_UNITS[target],
                                  "aggregation": "identity_hourly" if resolution == "hourly" else "paired_complete_24_hour_arithmetic_mean",
                                  "residual_convention": "prediction_minus_ELM", **_metrics(a, b)})
        truth = _scope(output, sites, scope, "GPP_truth").reshape(-1)
        raw = _scope(output, sites, scope, "GPP_raw").reshape(-1)
        gated = _scope(output, sites, scope, "GPP_gated").reshape(-1)
        require(np.array_equal(gated, np.maximum(raw, 0)), "GPP gate evidence invalid")
        sr = _scope(output, sites, scope, "SR_predicted").reshape(-1)
        for resolution in ("hourly", "daily"):
            if resolution == "daily":
                a, b_raw, b_gated = (value.reshape(-1, 24).mean(axis=1) for value in (truth, raw, gated))
                sr_use = sr.reshape(-1, 24).mean(axis=1)
            else:
                a, b_raw, b_gated, sr_use = truth, raw, gated, sr
            raw_metric = _metrics(a, b_raw)
            gated_metric = _metrics(a, b_gated)
            gate_rows.append({"partition": "validation", "scope": scope, "resolution": resolution,
                              "n": a.size, "negative_raw_count": int(np.count_nonzero(b_raw < 0)),
                              "gated_zero_count": int(np.count_nonzero(b_gated == 0)),
                              "raw_r2": raw_metric["r2"], "gated_r2": gated_metric["r2"],
                              "raw_rmse": raw_metric["rmse"], "gated_rmse": gated_metric["rmse"],
                              "raw_minus_gated_rmse": float(raw_metric["rmse"] - gated_metric["rmse"])})
            negatives = sr_use[sr_use < 0]
            negative_sr_rows.append({"partition": "validation", "scope": scope, "resolution": resolution,
                                     "n": sr_use.size, "negative_count": negatives.size,
                                     "negative_fraction": float(negatives.size / sr_use.size),
                                     "minimum": float(sr_use.min()),
                                     "negative_mean": float(negatives.mean()) if negatives.size else None,
                                     "negative_q01": float(np.quantile(negatives, .01)) if negatives.size else None})
    _write_csv(output / "cn_metrics.csv", cn_rows)
    _write_csv(output / "cn_low_stock_metrics.csv", low_rows)
    _write_csv(output / "flux_metrics.csv", flux_rows)
    _write_csv(output / "gpp_gate_diagnostics.csv", gate_rows)
    _write_csv(output / "negative_sr_diagnostics.csv", negative_sr_rows)
    joint_rows = _joint(output, sites, scopes, output)
    _write_csv(output / "gpp_sr_correlations.csv", joint_rows)
    _parity(output, sites, scopes, output)
    files = [{"path": path.name, "size_bytes": path.stat().st_size, "sha256": sha256_file(path)}
             for path in sorted(output.iterdir()) if path.is_file()]
    report = {"schema": "three-stage-iter020-evaluation-v1", "result": "pass",
              "partition": "validation", "fixture_only": bool(resolved["fixture_only"]),
              "sites": list(sites), "site_evidence": site_evidence,
              "training_member_ids": list(resolved["train_member_ids"]),
              "validation_member_ids": list(resolved["validation_member_ids"]),
              "snapshot_sha256": snapshot.snapshot_sha256,
              "global_split_sha256": sha256_file(snapshot.split_path),
              "artifact_manifest_sha256": engine.artifact_manifest_sha256,
              "low_stock_thresholds_sha256": threshold_sha256,
              "resolved_config_sha256": engine.manifest["provenance"]["resolved_config_sha256"],
              "site_windows": resolved["site_windows"], "target_free_inference": True,
              "gpp_gate_exact": True, "fixed_test_access": False,
              "hourly_rows": sum(item["hourly_rows"] for item in site_evidence),
              "metric_rows": {"cn": len(cn_rows), "cn_low_stock": len(low_rows),
                              "flux": len(flux_rows), "gpp_gate": len(gate_rows),
                              "negative_sr": len(negative_sr_rows), "joint": len(joint_rows)},
              "elapsed_seconds": time.perf_counter() - started,
              "process_maxrss_kib": int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss),
              "files": files}
    _write_json(output / "evaluation_report.json", report)
    return report
