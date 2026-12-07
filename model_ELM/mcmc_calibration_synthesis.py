"""Cache-only scientific supplements for configured-site calibration synthesis."""
from __future__ import annotations

import math
import json
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.cluster.hierarchy import fcluster, linkage
from scipy.spatial.distance import pdist
from sklearn.decomposition import PCA

from model_ELM.mcmc_calibration_initialization import write_json_exclusive
from model_ELM.mcmc_calibration_science import common_metrics, pareto_mask, tied_percentile_ranks
from model_ELM.mcmc_three_stage_artifacts import sha256_file


def _winner(errors: np.ndarray, ranks: np.ndarray, mask: np.ndarray) -> int:
    balance = np.max(ranks, axis=1)
    mean = np.mean(ranks, axis=1)
    return min(np.flatnonzero(mask), key=lambda i: (balance[i], mean[i], int(i)))


def sobol_comparison(root: Path, site: str, posterior: Any,
                     candidates: list[dict[str, Any]]) -> dict[str, Any]:
    """Compare fresh pre-calibration Sobol and explored errors without inference."""
    cache_path = root / "initialization" / site / "sobol_predictions.npz"
    route = json.loads((cache_path.parent / "routing.json").read_text(encoding="utf-8"))
    if sha256_file(cache_path) != route["sobol_prediction_sha256"]:
        raise RuntimeError("Sobol prediction cache differs from frozen routing identity")
    with np.load(cache_path,
                 allow_pickle=False) as stored:
        stocks = np.asarray(stored["stocks_full"], dtype=np.float64)
        predicted = {"gpp": np.asarray(stored["gpp"], dtype=np.float64),
                     "sr": np.asarray(stored["sr"], dtype=np.float64),
                     "stocks_depth": stocks * posterior.observations.soil_cn.depth_fraction[None, :]}
        sobol_ids = np.asarray(stored["candidate_id"]).tolist()
    sobol = common_metrics(posterior, predicted)
    with np.load(root / "products" / site / "candidate_metrics.npz",
                 allow_pickle=False) as stored:
        explored = np.asarray(stored["errors"], dtype=np.float64)
    before = sobol["errors"]
    initialization = json.loads((cache_path.parent / "initialization.json").read_text(encoding="utf-8"))
    expected_sobol_count = initialization["sobol_count"]
    if (type(expected_sobol_count) is not int or expected_sobol_count < 1
            or len(before) != expected_sobol_count or len(sobol_ids) != expected_sobol_count
            or len(explored) != len(candidates)):
        raise RuntimeError("Sobol/explored inventory count mismatch")
    combined = np.vstack((before, explored))
    ranks = tied_percentile_ranks(combined)
    before_front = pareto_mask(before)
    explored_front = pareto_mask(explored)
    before_winner = _winner(before, ranks[:len(before)], before_front)
    explored_winner = _winner(explored, ranks[len(before):], explored_front)
    result = {
        "schema": "mcmc-calibration-sobol-comparison-v1", "site": site,
        "reference": f"fresh_{expected_sobol_count}_precalibration_sobol_not_original_ppe_design",
        "error_order": ["gpp", "sr", "c_log_marginal", "n_log_marginal"],
        "rank_reference": "combined_sobol_and_explored_tied_percentiles",
        "sobol_count": len(before), "explored_count": len(explored),
        "sobol_pareto_count": int(np.sum(before_front)),
        "explored_pareto_count": int(np.sum(explored_front)),
        "sobol_median_errors": np.median(before, axis=0).tolist(),
        "explored_median_errors": np.median(explored, axis=0).tolist(),
        "sobol_best_individual_errors": np.min(before, axis=0).tolist(),
        "explored_best_individual_errors": np.min(explored, axis=0).tolist(),
        "sobol_balanced_winner": {"candidate_id": int(sobol_ids[before_winner]),
                                  "errors": before[before_winner].tolist(),
                                  "balance_score": float(np.max(ranks[before_winner]))},
        "explored_balanced_winner": {"candidate_id": candidates[explored_winner]["candidate_id"],
                                     "errors": explored[explored_winner].tolist(),
                                     "balance_score": float(np.max(ranks[len(before)+explored_winner]))},
        "sobol_errors": before.tolist(), "sobol_candidate_ids": sobol_ids,
        "explored_errors": explored.tolist(),
        "explored_candidate_ids": [row["candidate_id"] for row in candidates],
        "sobol_pareto_mask": before_front.tolist(),
        "explored_pareto_mask": explored_front.tolist(),
    }
    return result


def descriptive_outliers(site: str, inventory: dict[str, Any],
                         figure_dir: Path, *, fixture: bool = False) -> dict[str, Any]:
    """Inventory small K=2–6 linkage groups without declaring posterior families."""
    candidates = inventory["candidates"]
    origins = inventory["origins"]
    representative = inventory["run_balanced_representative_origin_indices"]
    unit = np.asarray([origins[i]["unit"] for i in representative], dtype=np.float64)
    tree = linkage(pdist(unit) / math.sqrt(unit.shape[1]), method="average")
    labels = fcluster(tree, 6, criterion="maxclust")
    threshold = 0.05 * len(representative)
    small = []
    index = {row["candidate_id"]: row for row in candidates}
    for k in range(2, 7):
        current = fcluster(tree, k, criterion="maxclust")
        for label in sorted(np.unique(current)):
            members = np.flatnonzero(current == label)
            if len(members) >= threshold:
                continue
            ids = sorted({origins[representative[i]]["candidate_id"] for i in members})
            small.append({"k": k, "linkage_group": int(label),
                          "representative_count": len(members),
                          "population_ids": sorted({int(origins[representative[i]]["population_id"])
                                                    for i in members}),
                          "candidate_ids": ids,
                          "physical_vectors": {key: index[key]["physical"] for key in ids}})
    xy = PCA(n_components=2).fit_transform(unit)
    fig, ax = plt.subplots(figsize=(7.5, 5.5))
    ax.scatter(xy[:, 0], xy[:, 1], s=2, c="#c5c8ce", alpha=.45,
               label="run-balanced representatives")
    for group in (row for row in small if row["k"] == 6):
        members = labels == group["linkage_group"]
        ax.scatter(xy[members, 0], xy[members, 1], s=16, alpha=.8,
                   label=f"small linkage group {group['linkage_group']} (n={group['representative_count']})")
    ax.set(xlabel="PCA 1 (prior-unit coordinates)", ylabel="PCA 2",
           title=f"F04 {site}: descriptive small K=6 linkage groups")
    ax.legend(fontsize=7, loc="best")
    if fixture:
        fig.text(.5, .005, "Integration validation fixture — descriptive linkage only",
                 ha="center", va="bottom", fontsize=8, color="#7a3030")
    fig.tight_layout()
    path = figure_dir / f"F04_{site}_small_linkage_groups"
    fig.savefig(path.with_suffix(".png"), dpi=300, bbox_inches="tight")
    fig.savefig(path.with_suffix(".svg"), bbox_inches="tight")
    plt.close(fig)
    return {"schema": "mcmc-calibration-descriptive-outliers-v1", "site": site,
            **({"run_kind": "integration_validation_fixture",
                "usage": "integration_validation_fixture_only"} if fixture else {}),
            "clustering": "average_linkage_k2_to_k6_rms_prior_unit_representative_origins",
            "interpretation": "descriptive_small_groups_not_eligible_families_or_posterior_modes",
            "representative_count": len(representative),
            "small_group_threshold": threshold,
            "groups": small,
            "plotting_data": {"pca": xy.tolist(), "linkage_labels": labels.tolist(),
                              "representative_origin_indices": representative}}


def write_site_supplements(root: Path, site: str, posterior: Any,
                           inventory: dict[str, Any], *, fixture: bool = False,
                           output_root: Path | None = None) -> dict[str, Any]:
    destination = output_root if output_root is not None else root
    directory = destination / "cross_site" / "site_supplements" / site
    directory.mkdir(parents=True, exist_ok=False)
    comparison = sobol_comparison(root, site, posterior, inventory["candidates"])
    outliers = descriptive_outliers(site, inventory, destination / "figures", fixture=fixture)
    if fixture:
        comparison = {**comparison, "run_kind": "integration_validation_fixture",
                      "usage": "integration_validation_fixture_only"}
    write_json_exclusive(directory / "sobol_comparison.json", comparison)
    write_json_exclusive(directory / "descriptive_outliers.json", outliers)
    return {"comparison": comparison, "outliers": outliers}
