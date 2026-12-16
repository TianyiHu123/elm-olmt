"""Compact, partition-explicit evaluation of the frozen all-development PPE2 chain."""
from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import TwoSlopeNorm
from matplotlib.lines import Line2D
import numpy as np

from model_ELM.three_stage_data import require, sha256_file
from model_ELM.three_stage_general import CampaignSnapshot, GeneralCoupledInference, OUTPUT_UNITS, validate_run_config, _validate_fit_binding
from development.three_stage_surrogate.slurm.iter020.evaluate_iter020 import _metrics
from development.three_stage_surrogate.slurm.iter023.compact_iter023 import _sufficient

SITES = ("ABBY", "JERC", "OSBS", "SOAP")
SCOPES = (*SITES, "pooled")
CN = ("TOTSOMC", "TOTSOMN")
FLUX = ("GPP", "SR")
METRICS = ("r2", "rmse", "mae", "bias")


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    require(bool(rows), f"empty table: {path.name}")
    with path.open("x", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(dict.fromkeys(key for row in rows for key in row)))
        writer.writeheader()
        writer.writerows(rows)


def write_json(path: Path, value: dict[str, Any]) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _members(snapshot: CampaignSnapshot, partition: str, *, fixture: bool = False) -> tuple[str, ...]:
    require(partition in {"training", "fixed_test"}, "invalid evaluation partition")
    members = tuple(snapshot.development_ranked if partition == "training" else snapshot.fixed_test_ranked)
    if not fixture:
        require(len(members) == (819 if partition == "training" else 205), "partition count mismatch")
    require(len(set(members)) == len(members), "duplicate evaluation member")
    return members


def _infer(snapshot: CampaignSnapshot, engine: GeneralCoupledInference, members: tuple[str, ...],
           site: str, start: int, end: int, *, partition: str) -> dict[str, np.ndarray]:
    """Call inference before joining any ELM target arrays."""
    require(partition in {"training", "fixed_test"} and
            set(members).issubset(snapshot.development_set if partition == "training" else snapshot.fixed_test_set),
            "target-free inference partition mismatch")
    parameters = snapshot.parameters(members, allow_fixed_test=partition == "fixed_test")
    forcing, axis = snapshot.forcing(site, end)
    shape = (len(members), end - start)
    raw, gated, sr = (np.empty(shape, dtype=np.float32) for _ in range(3))
    cn = engine.predict_to_arrays(parameters, site=site, forcing=forcing, time=axis,
                                  start=start, end=end, gpp_raw_output=raw,
                                  gpp_output=gated, sr_output=sr, member_chunk=2)
    require(np.array_equal(gated, np.maximum(raw, 0.0)) and np.all(cn > 0),
            "target-free prediction gate/support mismatch")
    return {"TOTSOMC_predicted": cn[:, 0], "TOTSOMN_predicted": cn[:, 1],
            "GPP_raw": raw, "GPP_gated": gated, "SR_predicted": sr}


def _join_targets(snapshot: CampaignSnapshot, members: tuple[str, ...], site: str,
                  start: int, end: int, prediction: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
    _, cn_truth, _ = snapshot.site_context(site, include_targets=True, members=members)
    require(cn_truth is not None and cn_truth.shape == (len(members), 2), "C/N target join invalid")
    result = dict(prediction)
    result.update({"TOTSOMC_truth": cn_truth[:, 0], "TOTSOMN_truth": cn_truth[:, 1],
                   "GPP_truth": snapshot.flux_targets(site, members, "GPP", start, end),
                   "SR_truth": snapshot.flux_targets(site, members, "SR", start, end)})
    for name, values in result.items():
        require(np.all(np.isfinite(values)), f"nonfinite evaluation array: {site}/{name}")
    return result


def _scope(site_values: dict[str, dict[str, np.ndarray]], scope: str, name: str) -> np.ndarray:
    if scope != "pooled":
        return site_values[scope][name].reshape(-1)
    return np.concatenate([site_values[site][name].reshape(-1) for site in SITES])


def _daily(values: np.ndarray) -> np.ndarray:
    require(values.size % 24 == 0, "daily evidence lacks complete days")
    return values.reshape(-1, 24).mean(axis=1)


def _metric_rows(partition: str, site_values: dict[str, dict[str, np.ndarray]],
                 thresholds: dict[str, dict[str, float]]) -> tuple[list[dict], list[dict], list[dict], list[dict]]:
    metrics, low_stock, gate, negative_sr = [], [], [], []
    for scope in SCOPES:
        for target in CN:
            truth = _scope(site_values, scope, f"{target}_truth")
            predicted = _scope(site_values, scope, f"{target}_predicted")
            require(np.all(truth > 0) and np.all(predicted > 0), "C/N log support invalid")
            if scope == "pooled":
                mask = np.concatenate([site_values[site][f"{target}_truth"].reshape(-1) <= thresholds[site][target]
                                       for site in SITES])
            else:
                mask = truth <= thresholds[scope][target]
            for scale, observed, estimate, units in (
                ("physical", truth, predicted, OUTPUT_UNITS[target]),
                ("natural_log", np.log(truth), np.log(predicted), f"natural log of value in {OUTPUT_UNITS[target]}"),
            ):
                basis = {"partition": partition, "scope": scope, "target": target,
                         "scale": scale, "resolution": "member", "units": units,
                         "residual_convention": "prediction_minus_ELM"}
                metrics.append({**basis, **_metrics(observed, estimate)})
                low_stock.append({**basis, "training_fifth_percentile": thresholds.get(scope, {}).get(target),
                                  "pooled_rule": "site_specific_training_threshold",
                                  **_metrics(observed[mask], estimate[mask])})
        for target, prediction_name in (("GPP", "GPP_gated"), ("SR", "SR_predicted")):
            truth = _scope(site_values, scope, f"{target}_truth")
            predicted = _scope(site_values, scope, prediction_name)
            for resolution in ("hourly", "daily"):
                a, b = (truth, predicted) if resolution == "hourly" else (_daily(truth), _daily(predicted))
                metrics.append({"partition": partition, "scope": scope, "target": target,
                                "scale": "physical", "resolution": resolution, "units": OUTPUT_UNITS[target],
                                "residual_convention": "prediction_minus_ELM",
                                "aggregation": "identity_hourly" if resolution == "hourly" else "paired_complete_24_hour_mean",
                                **_metrics(a, b)})
        raw = _scope(site_values, scope, "GPP_raw")
        gated = _scope(site_values, scope, "GPP_gated")
        truth = _scope(site_values, scope, "GPP_truth")
        sr = _scope(site_values, scope, "SR_predicted")
        require(np.array_equal(gated, np.maximum(raw, 0.0)), "pooled GPP gate invalid")
        for resolution in ("hourly", "daily"):
            a, b, c, d = (truth, raw, gated, sr) if resolution == "hourly" else tuple(map(_daily, (truth, raw, gated, sr)))
            raw_m, gated_m = _metrics(a, b), _metrics(a, c)
            gate.append({"partition": partition, "scope": scope, "resolution": resolution,
                         "count": a.size, "negative_raw_count": int(np.count_nonzero(b < 0)),
                         "gated_zero_count": int(np.count_nonzero(c == 0)),
                         "raw_r2": raw_m["r2"], "gated_r2": gated_m["r2"],
                         "raw_rmse": raw_m["rmse"], "gated_rmse": gated_m["rmse"],
                         "raw_minus_gated_rmse": raw_m["rmse"] - gated_m["rmse"]})
            negatives = d[d < 0]
            negative_sr.append({"partition": partition, "scope": scope, "resolution": resolution,
                                "count": d.size, "negative_count": negatives.size,
                                "negative_fraction": float(negatives.size / d.size),
                                "minimum": float(d.min()),
                                "negative_mean": float(negatives.mean()) if negatives.size else "",
                                "negative_q01": float(np.quantile(negatives, .01)) if negatives.size else ""})
    return metrics, low_stock, gate, negative_sr


def _member_evidence(partition: str, site: str, members: tuple[str, ...],
                     values: dict[str, np.ndarray]) -> tuple[list[dict], list[dict]]:
    cn_rows, flux_rows = [], []
    for index, member in enumerate(members):
        row = {"partition": partition, "site": site, "member_id": member}
        for target in CN:
            truth = float(values[f"{target}_truth"][index])
            predicted = float(values[f"{target}_predicted"][index])
            row.update({f"{target}_elm": truth, f"{target}_predicted": predicted,
                        f"{target}_physical_error": predicted - truth,
                        f"{target}_log_error": float(np.log(predicted) - np.log(truth))})
        cn_rows.append(row)
    for stage, prediction_name in (("gpp", "GPP_gated"), ("sr", "SR_predicted")):
        for resolution in ("hourly", "daily"):
            sufficient = _sufficient(values[f"{stage.upper()}_truth"], values[prediction_name],
                                     split=0, site=site, members=list(members), stage=stage,
                                     resolution=resolution)
            flux_rows.extend({"partition": partition, **{k: v for k, v in row.items() if k != "split_id"}}
                             for row in sufficient)
    return cn_rows, flux_rows


def _contour_thresholds(probability: np.ndarray) -> dict[float, float]:
    ranked = np.sort(probability.reshape(-1))[::-1]
    cumulative = np.cumsum(ranked)
    require(ranked.size == 40000 and abs(float(cumulative[-1]) - 1.0) <= 1e-12,
            "joint density mass invalid")
    return {mass: float(ranked[min(np.searchsorted(cumulative, mass), ranked.size - 1)])
            for mass in (.50, .75, .90, .99)}


def _joint_figure(site_values: dict[str, dict[str, np.ndarray]], output: Path) -> dict[str, Any]:
    pooled = [
        _scope(site_values, "pooled", key) for key in ("GPP_truth", "GPP_gated", "SR_truth", "SR_predicted")
    ]
    x_b = np.quantile(np.concatenate(pooled[:2]), (.001, .999), method="linear")
    y_b = np.quantile(np.concatenate(pooled[2:]), (.001, .999), method="linear")
    x_edges = np.linspace(float(x_b[0]), float(x_b[1]), 201)
    y_edges = np.linspace(float(y_b[0]), float(y_b[1]), 201)
    counts: dict[str, np.ndarray] = {"gpp_edges": x_edges, "sr_edges": y_edges}
    summary = []
    fig, axes = plt.subplots(2, 3, figsize=(15, 9), constrained_layout=True, sharex=True, sharey=True)
    for ax, scope in zip(axes.flat, SCOPES):
        for source, gpp_key, sr_key, color, style in (
            ("ELM", "GPP_truth", "SR_truth", "#0072B2", "solid"),
            ("surrogate", "GPP_gated", "SR_predicted", "#D55E00", "dashed"),
        ):
            gpp, sr = _scope(site_values, scope, gpp_key), _scope(site_values, scope, sr_key)
            histogram = np.histogram2d(gpp, sr, bins=(x_edges, y_edges))[0].astype(np.int64)
            require(histogram.shape == (200, 200) and histogram.sum() > 0, "joint histogram invalid")
            counts[f"{scope}_{source}_counts"] = histogram
            probability = histogram / histogram.sum()
            thresholds = _contour_thresholds(probability)
            levels = sorted(set(thresholds.values()))
            require(len(levels) == 4, "joint contour levels degenerate")
            contour = ax.contour((x_edges[:-1] + x_edges[1:]) / 2,
                                 (y_edges[:-1] + y_edges[1:]) / 2, probability.T,
                                 levels=levels, colors=color, linestyles=style, linewidths=1.35)
            labels = {value: f"{int(mass*100)}%" for mass, value in thresholds.items()}
            ax.clabel(contour, fmt=labels, fontsize=7, inline=True)
            summary.append({"scope": scope, "source": source, "in_range_count": int(histogram.sum()),
                            "total_count": int(gpp.size), "unit_mass": float(probability.sum()),
                            **{f"threshold_{int(mass*100)}": value for mass, value in thresholds.items()}})
        ax.set_title(scope)
        ax.set_xlim(x_b)
        ax.set_ylim(y_b)
        ax.grid(alpha=.15)
        ax.set_xlabel("Hourly GPP (gC/m²/day)")
        ax.set_ylabel("Hourly SR (gC/m²/day)")
    axes.flat[-1].axis("off")
    fig.legend(handles=[Line2D([0], [0], color="#0072B2", lw=2, label="ELM"),
                        Line2D([0], [0], color="#D55E00", lw=2, ls="--", label="Surrogate")],
               loc="lower right", bbox_to_anchor=(.92, .09))
    fig.suptitle("Fixed-test GPP–SR joint distributions: 50%, 75%, 90%, 99% enclosed mass")
    fig.savefig(output / "gpp_sr_joint_density.png", dpi=220)
    plt.close(fig)
    np.savez_compressed(output / "gpp_sr_joint_density_counts.npz", **counts)
    return {"grid_shape": [200, 200], "axis_quantile_bounds": [.001, .999],
            "global_shared_axes": True, "normalization": "in_range_unit_mass",
            "panels": summary}


def _heatmaps(rows: list[dict], output: Path) -> list[str]:
    files = []
    for target in (*CN, *FLUX):
        dimensions = ("physical", "natural_log") if target in CN else ("hourly", "daily")
        for dimension in dimensions:
            matching = [row for row in rows if row["target"] == target and
                        (row["scale"] if target in CN else row["resolution"]) == dimension]
            require(len(matching) == 10, "heatmap evidence incomplete")
            fig, axes = plt.subplots(4, 2, figsize=(12, 11), layout="constrained")
            for metric_index, metric_name in enumerate(METRICS):
                values = np.asarray([[next(float(row[metric_name]) for row in matching
                                           if row["partition"] == part and row["scope"] == scope)
                                      for scope in SCOPES] for part in ("training", "fixed_test")])
                lo, hi = float(values.min()), float(values.max())
                if metric_name == "bias":
                    span = max(abs(lo), abs(hi), 1e-12)
                    norm, cmap = TwoSlopeNorm(vmin=-span, vcenter=0, vmax=span), "RdBu_r"
                else:
                    norm, cmap = None, "viridis"
                    if lo == hi:
                        lo -= 1e-12; hi += 1e-12
                image = None
                for part_index, part in enumerate(("training", "fixed_test")):
                    ax = axes[metric_index, part_index]
                    data = values[part_index].reshape(5, 1)
                    image = ax.imshow(data, cmap=cmap, norm=norm,
                                      vmin=None if norm else lo, vmax=None if norm else hi,
                                      aspect="auto")
                    ax.set_yticks(range(5), SCOPES)
                    ax.set_xticks([0], ["value"])
                    ax.set_title(f"{part}: {819 if part == 'training' else 205} members")
                    for index, value in enumerate(data[:, 0]):
                        fraction = (value + span) / (2 * span) if metric_name == "bias" else (value - lo) / (hi - lo)
                        text_color = "white" if (metric_name == "bias" and abs(value) > .55 * span) or (
                            metric_name != "bias" and fraction < .48) else "black"
                        ax.text(0, index, f"{value:.4g}", ha="center", va="center",
                                color=text_color, fontsize=9)
                units = "unitless" if metric_name == "r2" else matching[0]["units"]
                fig.colorbar(image, ax=list(axes[metric_index, :]), label=f"{metric_name.upper()} ({units})",
                             shrink=.82)
            fig.suptitle(f"{target}: {dimension} | final model training versus fixed test")
            name = f"heatmap_{target.lower()}_{dimension}.png"
            fig.savefig(output / name, dpi=220)
            plt.close(fig)
            files.append(name)
    return files


def _parity(site_values: dict[str, dict[str, np.ndarray]], output: Path) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.5), layout="constrained")
    for ax, target in zip(axes, CN):
        truth = _scope(site_values, "pooled", f"{target}_truth")
        pred = _scope(site_values, "pooled", f"{target}_predicted")
        ax.scatter(truth, pred, s=8, alpha=.4, color="#0072B2")
        lo, hi = min(truth.min(), pred.min()), max(truth.max(), pred.max())
        ax.plot([lo, hi], [lo, hi], color="black", lw=1)
        ax.set(title=f"{target}, fixed test", xlabel=f"ELM ({OUTPUT_UNITS[target]})",
               ylabel=f"Surrogate ({OUTPUT_UNITS[target]})")
    fig.savefig(output / "cn_parity.png", dpi=220); plt.close(fig)
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.5), layout="constrained")
    for ax, target, key in zip(axes, FLUX, ("GPP_gated", "SR_predicted")):
        truth = _scope(site_values, "pooled", f"{target}_truth")
        pred = _scope(site_values, "pooled", key)
        index = np.linspace(0, truth.size - 1, min(truth.size, 60000), dtype=np.int64)
        ax.hexbin(truth[index], pred[index], gridsize=70, mincnt=1, bins="log", cmap="viridis")
        lo, hi = min(truth[index].min(), pred[index].min()), max(truth[index].max(), pred[index].max())
        ax.plot([lo, hi], [lo, hi], color="black", lw=1)
        ax.set(title=f"{target}, fixed test; 60,000 display points", xlabel=f"ELM ({OUTPUT_UNITS[target]})",
               ylabel=f"Surrogate ({OUTPUT_UNITS[target]})")
    fig.savefig(output / "flux_parity.png", dpi=220); plt.close(fig)


def evaluate(snapshot: CampaignSnapshot, engine: GeneralCoupledInference,
             run: dict, output: Path, *, fixture: bool = False,
             scratch: Path | None = None) -> dict[str, Any]:
    resolved = validate_run_config(run, snapshot)
    _validate_fit_binding(engine, resolved, snapshot)
    require(engine.manifest["fit_scope"] == "all_development" or fixture,
            "production evaluation requires all-development fit")
    require(not output.exists(), "evaluation output exists")
    output.mkdir(parents=True)
    require(scratch is not None and not scratch.exists(), "independent quantile scratch required")
    scratch.mkdir()
    train = _members(snapshot, "training", fixture=fixture)
    test = _members(snapshot, "fixed_test", fixture=fixture)
    require(not set(train).intersection(test) and
            (fixture or list(train) == engine.manifest["training_member_ids"]),
            "training/test identity mismatch")
    thresholds = {}
    for site in SITES:
        _, cn_truth, _ = snapshot.site_context(site, include_targets=True, members=train)
        require(cn_truth is not None and cn_truth.shape == (len(train), 2), "threshold source invalid")
        thresholds[site] = {target: float(np.quantile(cn_truth[:, i], .05, method="linear"))
                            for i, target in enumerate(CN)}
    write_json(output / "training_low_stock_thresholds.json", thresholds)
    metric_rows, low_rows, gate_rows, neg_rows, cn_rows, flux_rows = [], [], [], [], [], []
    joint = None
    for partition, members in (("training", train), ("fixed_test", test)):
        site_values = {}
        for site in SITES:
            start, end = resolved["site_windows"][site]
            require((snapshot.time_metadata[site]["origin_hour"] + start) % 24 == 0 and
                    (end - start) % 24 == 0, "daily paired coverage invalid")
            prediction = _infer(snapshot, engine, members, site, start, end, partition=partition)
            site_values[site] = _join_targets(snapshot, members, site, start, end, prediction)
            paired, sufficient = _member_evidence(partition, site, members, site_values[site])
            cn_rows.extend(paired); flux_rows.extend(sufficient)
        metrics, low, gates, neg = _metric_rows(partition, site_values, thresholds)
        metric_rows.extend(metrics); low_rows.extend(low); gate_rows.extend(gates); neg_rows.extend(neg)
        for target, prediction_name in (("GPP", "GPP_gated"), ("SR", "SR_predicted")):
            truth = _scope(site_values, "pooled", f"{target}_truth")
            predicted = _scope(site_values, "pooled", prediction_name)
            for resolution in ("hourly", "daily"):
                observed, estimate = (truth, predicted) if resolution == "hourly" else (_daily(truth), _daily(predicted))
                residual = np.asarray(estimate, dtype=np.float64) - np.asarray(observed, dtype=np.float64)
                np.save(scratch / f"residual_{partition}_{target}_{resolution}.npy", residual,
                        allow_pickle=False)
                del residual
        if partition == "fixed_test":
            joint = _joint_figure(site_values, output)
            _parity(site_values, output)
        del site_values
    require(len(metric_rows) == 80 and len(low_rows) == 40 and len(gate_rows) == 20 and
            len(neg_rows) == 20 and len(cn_rows) == 4 * (len(train) + len(test)) and
            len(flux_rows) == 16 * (len(train) + len(test)), "evaluation compact inventory mismatch")
    write_csv(output / "metrics.csv", metric_rows)
    write_csv(output / "low_stock_metrics.csv", low_rows)
    write_csv(output / "gpp_gate_diagnostics.csv", gate_rows)
    write_csv(output / "negative_sr_diagnostics.csv", neg_rows)
    write_csv(output / "cn_pairs.csv", cn_rows)
    write_csv(output / "member_flux_stats.csv", flux_rows)
    gaps = []
    for row in metric_rows:
        if row["partition"] != "fixed_test":
            continue
        training = next(item for item in metric_rows if item["partition"] == "training" and
                        all(item[key] == row[key] for key in ("scope", "target", "scale", "resolution")))
        gaps.append({"scope": row["scope"], "target": row["target"], "scale": row["scale"],
                     "resolution": row["resolution"], "units": row["units"],
                     **{f"test_minus_train_{name}": float(row[name]) - float(training[name]) for name in METRICS}})
    require(len(gaps) == 40, "training-test gap inventory invalid")
    write_csv(output / "training_testing_gaps.csv", gaps)
    heatmaps = _heatmaps(metric_rows, output)
    scratch_files = [{"name": path.name, "size_bytes": path.stat().st_size,
                      "sha256": sha256_file(path)} for path in sorted(scratch.glob("*.npy"))]
    require(len(scratch_files) == 8 and sum(item["size_bytes"] for item in scratch_files) <= 20 * 1024 ** 3,
            "quantile verification scratch cap invalid")
    files = [{"path": path.name, "size_bytes": path.stat().st_size, "sha256": sha256_file(path)}
             for path in sorted(output.iterdir()) if path.is_file()]
    report = {"schema": "three-stage-iter024-evaluation-v1", "result": "pass", "fixture_only": fixture,
              "partitions": {"training": len(train), "fixed_test": len(test)},
              "hourly_rows_per_flux_stage": {"training": 4 * len(train) * 60600,
                                              "fixed_test": 4 * len(test) * 60600},
              "daily_rule": "paired_complete_24_hour_mean", "target_free_inference": True,
              "training_or_fitting": False, "configuration_selection": False,
              "performance_threshold_applied": False, "gpp_gate_exact": True,
              "artifact_manifest_sha256": engine.artifact_manifest_sha256,
              "snapshot_sha256": snapshot.snapshot_sha256,
              "global_split_sha256": sha256_file(snapshot.split_path),
              "metric_rows": len(metric_rows), "cn_pairs": len(cn_rows),
              "member_flux_rows": len(flux_rows), "joint_density": joint,
              "figures": [*heatmaps, "cn_parity.png", "flux_parity.png", "gpp_sr_joint_density.png"],
              "quantile_verification_scratch": scratch_files,
              "files": files}
    write_json(output / "evaluation_report.json", report)
    return report
