"""Aggregate compact Iter025 EFC leaves into EFC empirical surrogate-error products."""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

REPO = Path("/xdisk/chopinsong/tianyihu/elm-olmt")
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from development.three_stage_surrogate.slurm.iter025.compact_iter025 import SITES, TARGETS, write_csv, write_json
from development.three_stage_surrogate.slurm.iter025.run_robustness_iter025 import ROOT, checked_config, checked_manifest
from model_ELM.three_stage_data import require, sha256_file

METRICS = ("r2", "rmse", "mae", "bias", "residual_std")
RELATIONSHIPS = (("cn_vs_gpp", "cn_rms_log_error", "gpp_hourly_rmse"),
                 ("cn_vs_sr", "cn_rms_log_error", "sr_hourly_rmse"),
                 ("gpp_vs_sr", "gpp_hourly_rmse", "sr_hourly_rmse"))


def rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def stat(values: list[float]) -> dict[str, float]:
    x = np.asarray(values, dtype=np.float64)
    require(x.size > 0 and np.all(np.isfinite(x)), "aggregate statistic invalid")
    return {"mean": float(np.mean(x)), "median": float(np.median(x)),
            "sample_sd": float(np.std(x, ddof=1)) if x.size > 1 else 0.0,
            "q10": float(np.quantile(x, .10, method="linear")),
            "q25": float(np.quantile(x, .25, method="linear")),
            "q75": float(np.quantile(x, .75, method="linear")),
            "q90": float(np.quantile(x, .90, method="linear")),
            "minimum": float(np.min(x)), "maximum": float(np.max(x))}


def summarize(source: list[dict], keys: tuple[str, ...], value_names: tuple[str, ...],
              label: str) -> list[dict]:
    grouped: dict[tuple[str, ...], dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    for row in source:
        key = tuple(row[item] for item in keys)
        for name in value_names:
            grouped[key][name].append(float(row[name]))
    return [{**dict(zip(keys, key)), label: name, **stat(values)}
            for key in sorted(grouped) for name, values in grouped[key].items()]


def _covariance(source: list[dict], *, prefix: str, site: str, split_id: int | None = None) -> list[dict]:
    matrix = np.asarray([[float(row[f"TOTSOMC_{prefix}"]), float(row[f"TOTSOMN_{prefix}"])] for row in source])
    require(matrix.shape[0] > 1 and np.all(np.isfinite(matrix)), "C/N covariance input invalid")
    cov = np.cov(matrix, rowvar=False, ddof=0)
    corr = np.corrcoef(matrix, rowvar=False)
    output = []
    for i, target in enumerate(TARGETS):
        for j, other in enumerate(TARGETS):
            base = {"site": site, "row_target": target, "column_target": other}
            if split_id is None:
                base.update({"member_balanced_log_error_covariance": float(cov[i, j]),
                             "member_balanced_log_error_correlation": float(corr[i, j]),
                             "equal_weight_members": len(source)})
            else:
                base = {"split_id": split_id, **base,
                        "log_error_covariance": float(cov[i, j]),
                        "log_error_correlation": float(corr[i, j]), "member_count": len(source)}
            output.append(base)
    return output


def aggregate(leaves: list[Path], output: Path, manifest_sha: str,
              snapshot_sha: str, split_sha: str) -> dict:
    require(not output.exists(), "aggregate output already exists")
    output.mkdir(parents=True)
    mapping = {
        "metric_distribution.csv": "metrics.csv",
        "gpp_gate_distribution.csv": "gpp_gate_comparison.csv",
        "error_propagation_members.csv": "error_propagation.csv",
        "depth_error_distribution.csv": "depth_error_dependence.csv",
        "cn_member_errors.csv": "cn_member_errors.csv",
        "cn_depth_member_errors.csv": "cn_depth_member_errors.csv",
        "member_flux_stats.csv": "member_flux_stats.csv",
        "stock_thresholds.csv": "stock_thresholds.csv",
        "stock_error_contributions.csv": "stock_error_contributions.csv",
        "cn_ratio_log_errors.csv": "cn_ratio_log_errors.csv",
        "hourly_residual_histograms.csv": "hourly_residual_histograms.csv",
        "negative_sr_diagnostics.csv": "negative_sr.csv",
        "gpp_sr_correlations.csv": "gpp_sr_correlations.csv",
    }
    tables: dict[str, list[dict[str, str]]] = {}
    for out_name, source_name in mapping.items():
        combined = []
        for split_id, path in enumerate(leaves):
            block = rows(path / "compact" / source_name)
            require(block and all(int(row["split_id"]) == split_id for row in block),
                    f"aggregate split identity invalid: {out_name} {split_id}")
            combined.extend(block)
        write_csv(output / out_name, combined)
        tables[out_name] = combined
    require(len(tables["metric_distribution.csv"]) == 1600 and
            len(tables["gpp_gate_distribution.csv"]) == 200 and
            len(tables["cn_member_errors.csv"]) == 13120 and
            len(tables["depth_error_distribution.csv"]) == 1280,
            "historical compatibility inventory invalid")

    metric_rows = tables["metric_distribution.csv"]
    key = ("stage", "partition", "site", "target", "scale", "resolution")
    write_csv(output / "metric_summary.csv", summarize(metric_rows, key, METRICS, "metric"))
    metric_lookup = {(int(row["split_id"]), *(row[item] for item in key)): row for row in metric_rows}
    gaps = []
    for split_id in range(20):
        for stage, site, target, scale, resolution in sorted({
                (row["stage"], row["site"], row["target"], row["scale"], row["resolution"])
                for row in metric_rows if int(row["split_id"]) == split_id}):
            base = (stage, site, target, scale, resolution)
            training = metric_lookup[(split_id, stage, "training", site, target, scale, resolution)]
            validation = metric_lookup[(split_id, stage, "validation", site, target, scale, resolution)]
            gaps.append({"split_id": split_id, "stage": stage, "site": site, "target": target,
                         "scale": scale, "resolution": resolution,
                         "r2_train_minus_validation": float(training["r2"]) - float(validation["r2"]),
                         "rmse_validation_minus_train": float(validation["rmse"]) - float(training["rmse"]),
                         "mae_validation_minus_train": float(validation["mae"]) - float(training["mae"]),
                         "absolute_bias_validation_minus_train": abs(float(validation["bias"])) - abs(float(training["bias"])),
                         "residual_std_validation_minus_train": float(validation["residual_std"]) - float(training["residual_std"])})
    write_csv(output / "training_validation_gaps.csv", gaps)
    gap_names = ("r2_train_minus_validation", "rmse_validation_minus_train",
                 "mae_validation_minus_train", "absolute_bias_validation_minus_train",
                 "residual_std_validation_minus_train")
    gap_summary = summarize(gaps, ("stage", "site", "target", "scale", "resolution"), gap_names, "gap_metric")
    write_csv(output / "training_validation_gap_summary.csv",
              [{**row, "positive_means_validation_degradation": True} for row in gap_summary])

    cn = tables["cn_member_errors.csv"]
    per_rep_cov = []
    for split_id in range(20):
        for site in SITES:
            selected = [row for row in cn if int(row["split_id"]) == split_id and row["site"] == site]
            require(len(selected) == 164, "per-repetition C/N row count invalid")
            per_rep_cov.extend(_covariance(selected, prefix="log_error", site=site, split_id=split_id))
    write_csv(output / "cn_log_covariance.csv", per_rep_cov)
    grouped: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for row in cn:
        grouped[(row["site"], row["member_id"])].append(row)
    balanced = []
    for (site, member), block in sorted(grouped.items()):
        require(len(block) in (4, 5), "member balance appearance invalid")
        item = {"site": site, "member_id": member, "validation_appearances": len(block)}
        for target in TARGETS:
            for source, field in (("physical", "physical_error"), ("log", "log_error")):
                x = np.asarray([float(row[f"{target}_{field}"]) for row in block])
                item[f"{target}_mean_{source}_error"] = float(np.mean(x))
                item[f"{target}_rms_{source}_error"] = float(np.sqrt(np.mean(x * x)))
        balanced.append(item)
    require(len(balanced) == 3276 and sum(int(row["validation_appearances"]) == 5 for row in balanced) == 16,
            "member-balanced inventory invalid")
    write_csv(output / "cn_member_balanced.csv", balanced)
    balanced_summary = []
    balanced_cov = []
    for site in (*SITES, "pooled"):
        selected = balanced if site == "pooled" else [row for row in balanced if row["site"] == site]
        require(len(selected) == (3276 if site == "pooled" else 819), "balanced site count invalid")
        for target in TARGETS:
            for name in ("mean_physical_error", "rms_physical_error", "mean_log_error", "rms_log_error"):
                balanced_summary.append({"site": site, "target": target, "member_balanced_metric": name,
                                         "equal_weight_member_rows": len(selected),
                                         **stat([float(row[f"{target}_{name}"]) for row in selected])})
        if site == "pooled":
            write_csv(output / "pooled_cn_member_balanced_covariance.csv",
                      _covariance(selected, prefix="mean_log_error", site=site))
        else:
            balanced_cov.extend(_covariance(selected, prefix="mean_log_error", site=site))
    write_csv(output / "cn_member_balanced_summary.csv", balanced_summary)
    write_csv(output / "cn_member_balanced_covariance.csv", balanced_cov)

    propagation = tables["error_propagation_members.csv"]
    prop_group: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for row in propagation:
        prop_group[(row["site"], row["member_id"])].append(row)
    prop_balanced = []
    for (site, member), block in sorted(prop_group.items()):
        prop_balanced.append({"site": site, "member_id": member,
                              "validation_appearances": len(block),
                              **{f"mean_{name}": float(np.mean([float(row[name]) for row in block]))
                                 for name in ("cn_rms_log_error", "gpp_hourly_rmse", "sr_hourly_rmse")}})
    require(len(prop_balanced) == 3276, "balanced propagation inventory invalid")
    write_csv(output / "error_propagation_member_balanced.csv", prop_balanced)
    prop_summary = summarize(prop_balanced, ("site",),
                             ("mean_cn_rms_log_error", "mean_gpp_hourly_rmse", "mean_sr_hourly_rmse"),
                             "member_balanced_metric")
    prop_summary = [{"site": row["site"], "member_balanced_metric": row["member_balanced_metric"],
                     "equal_weight_member_rows": 819, **{key: value for key, value in row.items()
                                                       if key not in ("site", "member_balanced_metric")}}
                    for row in prop_summary]
    # Preserve pooled rows as separate equal-member site/pooled summaries.
    prop_summary.extend({"site": "pooled", "member_balanced_metric": name,
                         "equal_weight_member_rows": 3276,
                         **stat([float(row[name]) for row in prop_balanced])}
                        for name in ("mean_cn_rms_log_error", "mean_gpp_hourly_rmse", "mean_sr_hourly_rmse"))
    write_csv(output / "error_propagation_member_balanced_summary.csv", prop_summary)
    correlations = []
    balanced_correlations = []
    for site in (*SITES, "pooled"):
        for split_id in range(20):
            selected = [row for row in propagation if int(row["split_id"]) == split_id and
                        (site == "pooled" or row["site"] == site)]
            for label, left, right in RELATIONSHIPS:
                x = np.asarray([float(row[left]) for row in selected])
                y = np.asarray([float(row[right]) for row in selected])
                correlations.append({"split_id": split_id, "site": site, "relationship": label,
                                     "x_metric": left, "y_metric": right,
                                     "pearson_correlation": float(np.corrcoef(x, y)[0, 1]),
                                     "member_rows": len(selected)})
        selected = prop_balanced if site == "pooled" else [row for row in prop_balanced if row["site"] == site]
        for label, left, right in RELATIONSHIPS:
            x = np.asarray([float(row[f"mean_{left}"]) for row in selected])
            y = np.asarray([float(row[f"mean_{right}"]) for row in selected])
            balanced_correlations.append({"site": site, "relationship": label,
                                          "x_metric": f"mean_{left}", "y_metric": f"mean_{right}",
                                          "pearson_correlation": float(np.corrcoef(x, y)[0, 1]),
                                          "equal_weight_member_rows": len(selected)})
    write_csv(output / "error_propagation_correlations.csv", correlations)
    corr_summary = summarize(correlations, ("site", "relationship"), ("pearson_correlation",), "metric")
    write_csv(output / "error_propagation_correlation_summary.csv",
              [{"site": row["site"], "relationship": row["relationship"], "repetition_count": 20,
                **{key: value for key, value in row.items() if key not in ("site", "relationship", "metric")}}
               for row in corr_summary])
    write_csv(output / "error_propagation_member_balanced_correlations.csv", balanced_correlations)

    gate = tables["gpp_gate_distribution.csv"]
    write_csv(output / "gpp_gate_summary.csv",
              summarize(gate, ("site", "resolution"),
                        ("gated_minus_raw_r2", "raw_minus_gated_rmse"), "paired_difference"))
    depth = tables["depth_error_distribution.csv"]
    write_csv(output / "depth_error_summary.csv",
              summarize(depth, ("site", "row", "column"), ("covariance", "correlation"), "statistic"))
    joint = tables["gpp_sr_correlations.csv"]
    joint_summary = summarize(joint, ("site", "source"), ("pearson_gpp_sr",), "metric")
    write_csv(output / "gpp_sr_correlation_summary.csv",
              [{"site": row["site"], "source": row["source"], "repetition_count": 20,
                **{key: value for key, value in row.items() if key not in ("site", "source", "metric")}}
               for row in joint_summary])
    ratio = tables["cn_ratio_log_errors.csv"]
    ratio_summary = []
    for site in (*SITES, "pooled"):
        selected = ratio if site == "pooled" else [row for row in ratio if row["site"] == site]
        x = np.asarray([float(row["cn_ratio_log_error"]) for row in selected])
        ratio_summary.append({"site": site, "count": len(x), "mean": float(x.mean()),
                              "rmse": float(np.sqrt(np.mean(x * x))),
                              "residual_std": float(np.std(x, ddof=0)),
                              "q01": float(np.quantile(x, .01)), "q05": float(np.quantile(x, .05)),
                              "q50": float(np.quantile(x, .50)), "q95": float(np.quantile(x, .95)),
                              "q99": float(np.quantile(x, .99))})
    write_csv(output / "cn_ratio_log_error_summary.csv", ratio_summary)
    depth_member = tables["cn_depth_member_errors.csv"]
    depth_group: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for row in depth_member:
        depth_group[(row["site"], row["member_id"])].append(row)
    balanced_depth_cov = []
    labels = ("surrogate_C", "surrogate_N", "depth_C", "depth_N")
    for site in SITES:
        selected = [block for (active_site, _), block in sorted(depth_group.items()) if active_site == site]
        matrix = np.asarray([[np.mean([float(row[f"{label}_log_error"]) for row in block]) for label in labels]
                             for block in selected])
        require(matrix.shape == (819, 4), "member-balanced depth matrix invalid")
        cov, corr = np.cov(matrix, rowvar=False, ddof=0), np.corrcoef(matrix, rowvar=False)
        for i, label in enumerate(labels):
            for j, other in enumerate(labels):
                balanced_depth_cov.append({"site": site, "row": label, "column": other,
                                           "covariance": float(cov[i, j]), "correlation": float(corr[i, j]),
                                           "equal_weight_members": 819})
    write_csv(output / "depth_member_balanced_covariance.csv", balanced_depth_cov)

    fig, axes = plt.subplots(2, 2, figsize=(11, 7), constrained_layout=True)
    for ax, stage, resolution in zip(axes.flat, ("gpp", "gpp", "sr", "sr"),
                                     ("hourly", "daily", "hourly", "daily")):
        values = [float(row["rmse"]) for row in metric_rows if row["stage"] == stage and
                  row["resolution"] == resolution and row["partition"] == "validation" and row["site"] == "pooled"]
        ax.hist(values, bins=10)
        ax.set(title=f"Pooled held-out {stage.upper()} {resolution} RMSE", xlabel="gC m^-2 day^-1", ylabel="repetitions")
    fig.savefig(output / "metric_distribution.png", dpi=160)
    plt.close(fig)
    fig, axes = plt.subplots(1, 2, figsize=(11, 4), constrained_layout=True)
    for ax, target in zip(axes, TARGETS):
        for site in SITES:
            selected = [row for row in tables["stock_error_contributions.csv"] if row["site"] == site and
                        row["target"] == target and row["training_quantile"] in ("0.01", "0.05", "0.1")]
            means = [np.mean([float(row["squared_log_error_share"]) for row in selected if row["training_quantile"] == str(q)])
                     for q in (.01, .05, .1)]
            ax.plot((1, 5, 10), means, marker="o", label=site)
        ax.set(title=f"{target} low-stock squared log-error share", xlabel="Training stock percentile", ylabel="Share")
        ax.legend()
    fig.savefig(output / "stock_error_contributions.png", dpi=160)
    plt.close(fig)
    # The split-0 figure is labeled as split-0 evidence; joint grids differ across repetitions.
    import shutil
    shutil.copy2(leaves[0] / "compact/gpp_sr_joint.png", output / "gpp_sr_joint_split00.png")
    provenance = {"schema": "three-stage-ppe2-iter025-provenance-v1", "population": "EFC_PPE2_819_development_only",
                  "sites": list(SITES), "split_manifest_sha256": manifest_sha,
                  "dataset_id": "NEON_ppe2_vertc_efc_l3s3",
                  "snapshot_sha256": snapshot_sha,
                  "global_split_sha256": split_sha,
                  "final_configuration_sha256": "4ce6f62dc90fa26ebab9e83efa8bf4afffd594baa23135a54877f51c6a023c35",
                  "gpp_output_policy": "hard_zero_v1", "residual_convention": "prediction minus ELM",
                  "fixed_test_access": False, "all_development_fit": False, "release_modified": False,
                  "leaf_reports": [{"split_id": i, "path": str(path / "leaf_report.json"),
                                    "sha256": sha256_file(path / "leaf_report.json")} for i, path in enumerate(leaves)]}
    write_json(output / "provenance.json", provenance)
    handoff = {"schema": "three-stage-ppe2-iter025-uncertainty-handoff-v1",
               "basis": "twenty overlapping held-out EFC PPE2 development repetitions through independent four-site complete chains",
               "population": "EFC_PPE2_819_development_only", "sites": list(SITES),
               "dataset_id": "NEON_ppe2_vertc_efc_l3s3",
               "snapshot_sha256": snapshot_sha, "global_split_sha256": split_sha,
               "gpp_output_policy": "hard_zero_v1", "residual_convention": "prediction minus ELM",
               "cn_member_errors": "cn_member_errors.csv", "cn_log_covariance": "cn_log_covariance.csv",
               "cn_member_balanced": "cn_member_balanced.csv",
               "cn_member_balanced_summary": "cn_member_balanced_summary.csv",
               "cn_member_balanced_covariance": "cn_member_balanced_covariance.csv",
               "flux_metric_distribution": "metric_distribution.csv", "flux_metric_summary": "metric_summary.csv",
               "gpp_gate_distribution": "gpp_gate_distribution.csv",
               "error_propagation": "error_propagation_members.csv",
               "error_propagation_member_balanced": "error_propagation_member_balanced.csv",
               "error_propagation_member_balanced_summary": "error_propagation_member_balanced_summary.csv",
               "error_propagation_member_balanced_correlations": "error_propagation_member_balanced_correlations.csv",
               "depth_dependence": "depth_error_distribution.csv",
               "compact_evidence": ["member_flux_stats.csv", "cn_depth_member_errors.csv",
                                    "hourly_residual_histograms.csv", "stock_error_contributions.csv"],
               "selection_interface": "select mean validation physical hourly/daily flux RMSE/bias; mean member-balanced C/N mean_log_error; ordered site 2x2 member-balanced log covariance",
               "member_balancing": "average each site/member over four or five held-out appearances, then equal-weight 819 members per site; covariance ddof=0",
               "cn_target_provenance": {"ordered_targets": list(TARGETS),
                                        "TOTSOMC": {"definition": "soil1-soil4 full-profile integral over the validated active decomposition column", "units": "gC/m^2"},
                                        "TOTSOMN": {"definition": "soil1-soil4 full-profile integral over the validated active decomposition column", "units": "gN/m^2"},
                                        "included_pools": ["soil1", "soil2", "soil3", "soil4"],
                                        "excluded_pools": ["litter", "coarse_woody_debris"],
                                        "active_layer_mask": "validated ELM active decomposition-column mask; first nlevdecomp=10 soil layers",
                                        "layer_thickness_source": "ELM initVerticalMod DZSOI layer thicknesses corresponding to the active mask",
                                        "integration_depth": "full validated active decomposition column through bottom interface ZISOI[10] of the tenth active layer",
                                        "source_concentrations": "soil pool C and N in gC/m^3 and gN/m^3 multiplied by layer-specific DZSOI",
                                        "neon_depth_correction_applied_to_surrogate": False},
               "flux_units": "gC/m^2/day for hourly values and paired complete-24-hour daily mean rates",
               "fixed_test_access": False,
               "limitations": ["hourly errors are serially correlated", "GPP and SR errors may be cross-correlated",
                               "validation sets overlap", "four sites only", "chains train on 655 rather than final 819 members",
                               "surrogate error is separate from observation uncertainty, final depth operator and likelihood"]}
    write_json(output / "uncertainty_handoff.json", handoff)
    files = {path.name: {"size_bytes": path.stat().st_size, "sha256": sha256_file(path)}
             for path in output.iterdir() if path.is_file()}
    products_manifest = {"schema": "three-stage-ppe2-iter025-products-manifest-v1", "result": "pass",
                         "dataset_id": "NEON_ppe2_vertc_efc_l3s3",
                         "snapshot_sha256": snapshot_sha, "global_split_sha256": split_sha,
                         "fixed_test_access": False, "all_development_fit": False,
                         "gpp_output_policy": "hard_zero_v1", "release_modified": False, "files": files}
    write_json(output / "products_manifest.json", products_manifest)
    report = {"schema": "three-stage-ppe2-iter025-aggregate-v1", "result": "pass", "repetitions": 20,
              "metric_distribution_rows": len(metric_rows), "cn_member_rows": len(cn),
              "cn_member_balanced_rows": len(balanced), "cn_covariance_rows": len(per_rep_cov),
              "cn_member_balanced_covariance_rows": len(balanced_cov),
              "gpp_gate_rows": len(gate), "products_manifest_sha256": sha256_file(output / "products_manifest.json"),
              "uncertainty_handoff_sha256": sha256_file(output / "uncertainty_handoff.json")}
    write_json(output / "aggregate_report.json", report)
    require(sum(path.stat().st_size for path in output.iterdir() if path.is_file()) <= 5 * 1024 ** 3,
            "aggregate successful product target exceeded")
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    config, snapshot = checked_config(args.config)
    _, digest = checked_manifest(snapshot)
    accepted_map = ROOT / "manifests/accepted_leaf_attempts.json"
    require(accepted_map.is_file(), "accepted leaf attempt map missing")
    accepted = json.loads(accepted_map.read_text())
    require(accepted["schema"] == "three-stage-iter025-accepted-leaves-v1" and
            accepted["split_manifest_sha256"] == digest and
            set(accepted["leaves"]) == {str(i) for i in range(20)},
            "accepted leaf attempt map invalid")
    paths = []
    for i in range(20):
        record = accepted["leaves"][str(i)]
        path = Path(record["path"])
        require(path.is_relative_to(ROOT / (f"runs/pilot_{i}" if i < 2 else "runs/production")) and
                path.is_dir() and sha256_file(path / "leaf_report.json") == record["leaf_report_sha256"],
                f"accepted leaf {i} path/hash invalid")
        paths.append(path)
    for i, path in enumerate(paths):
        report = json.loads((path / "leaf_report.json").read_text())
        require(report["result"] == "pass" and report["split_id"] == i and
                report["repeated_split_manifest_sha256"] == digest and
                sha256_file(path / "compact/compact_report.json") == report["compact_report_sha256"],
                f"leaf {i} identity invalid")
        compact = json.loads((path / "compact/compact_report.json").read_text())
        for name, identity in compact["files"].items():
            file = path / "compact" / name
            require(file.stat().st_size == identity["size_bytes"] and sha256_file(file) == identity["sha256"],
                    f"leaf {i} compact file changed: {name}")
    aggregate(paths, args.output, digest, snapshot.snapshot_sha256,
              sha256_file(snapshot.split_path))


if __name__ == "__main__":
    main()
