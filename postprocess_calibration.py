#!/usr/bin/env python3
"""Independent scientific post-processing of completed calibration chains."""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np

from model_ELM.mcmc_calibration_config import build_posterior, load_config
from model_ELM.mcmc_calibration_figures import plot_site
from model_ELM.mcmc_calibration_initialization import write_json_exclusive, write_npz_exclusive
from model_ELM.mcmc_calibration_science import (
    cluster_families, collect_site, common_metrics, compensation_summary,
    development_envelope, equivalence_pairs, parameter_ranges,
    predict_unique, select_representatives, stoichiometry_summary,
)


def postprocess(config_path: Path, site: str) -> dict:
    config = load_config(config_path)
    posterior = build_posterior(config, site)
    output = Path(config["runtime_root"]) / "products" / site
    output.mkdir(parents=True, exist_ok=True)
    candidates, inventory = collect_site(config, site)
    if any(run["zero_movement"] for run in inventory["runs"]):
        write_json_exclusive(output / "unhealthy_chains.json", {
            "site": site, "runs": [run for run in inventory["runs"] if run["zero_movement"]]})
        raise RuntimeError("zero-movement chain cannot supply operational candidates")
    predictions = predict_unique(posterior, candidates)
    metrics = common_metrics(posterior, predictions)
    families = cluster_families(candidates, inventory)
    selection = select_representatives(candidates, metrics, families)
    with np.load(Path(config["runtime_root"]) / "initialization" / site
                 / "sobol_predictions.npz", allow_pickle=False) as stored:
        sobol = {name: np.asarray(stored[name]) for name in stored.files}
    ranges = parameter_ranges(candidates, selection, metrics, sobol, posterior.prior.names)
    compensation = compensation_summary(candidates, families, sobol, posterior.prior.names)
    stoichiometry = stoichiometry_summary(candidates, metrics, families, selection)
    equivalence = equivalence_pairs(candidates, predictions, metrics, selection, posterior)
    envelope = development_envelope(config, posterior)
    route_path = Path(config["runtime_root"]) / "initialization" / site / "routing.json"
    import json
    route = json.loads(route_path.read_text(encoding="utf-8"))
    target_winners = []
    for target_id in route["target_ids"]:
        origin = max((row for row in inventory["origins"] if row["target_id"] == target_id),
                     key=lambda row: (row["log_physical_target"], -row["population_id"],
                                      -row["step"], -row["walker"]))
        target_winners.append({"target_id": target_id, "candidate_id": origin["candidate_id"],
                               "run_id": origin["run_id"], "population_id": origin["population_id"],
                               "step": origin["step"], "walker": origin["walker"],
                               "score_within_target_only": origin["log_physical_target"]})
    for index, candidate in enumerate(candidates):
        candidate["family"] = families["assignment"][index]
        candidate["family_radius_outlier"] = families["outlier"][index]
        candidate["common_errors"] = metrics["errors"][index].tolist()
        candidate["balance_score"] = selection["balance_score"][index]
        candidate["site_pareto"] = selection["site_pareto_mask"][index]
        candidate["predicted_stocks_depth"] = predictions["stocks_depth"][index].tolist()
        candidate["stock_relative_error"] = metrics["stock_relative_error"][index].tolist()
        candidate["joint_cn_mahalanobis_q"] = float(metrics["joint_cn_mahalanobis_q"][index])
    write_json_exclusive(output / "candidate_inventory.json", {
        "schema": "mcmc-calibration-candidates-v1", "site": site,
        "candidates": candidates, "origins": inventory["origins"],
        "run_balanced_representative_origin_indices": inventory["representative_indices"]})
    write_npz_exclusive(output / "candidate_predictions.npz", **predictions)
    write_npz_exclusive(output / "candidate_metrics.npz", **metrics)
    write_json_exclusive(output / "families.json", families)
    write_json_exclusive(output / "selection.json", selection)
    write_json_exclusive(output / "parameter_ranges.json", ranges)
    write_json_exclusive(output / "compensation.json", compensation)
    write_json_exclusive(output / "stoichiometry.json", stoichiometry)
    write_json_exclusive(output / "equivalence_pairs.json", {"pairs": equivalence})
    write_json_exclusive(output / "target_winners.json", {"winners": target_winners})
    write_json_exclusive(output / "chain_health.json", {
        "runs": inventory["runs"],
        "cross_population_agreement": inventory["cross_population_agreement"]})
    write_npz_exclusive(output / "ppe_development_envelope.npz",
                        **{f"{name}_q{q}": array[index]
                           for name, array in envelope["quantiles"].items()
                           for index, q in enumerate(("05", "50", "95"))})
    write_json_exclusive(output / "ppe_envelope_provenance.json", {
        key: value for key, value in envelope.items() if key != "quantiles"})
    figures = Path(config["runtime_root"]) / "figures"
    plot_site(site=site, output=figures, posterior=posterior,
              candidates=candidates, origins=inventory, predictions=predictions,
              metrics=metrics, families=families, selection=selection,
              ranges=ranges, envelope=envelope, route=route, sobol=sobol)
    local = next(row for row in candidates
                 if row["candidate_id"] == selection["site_balanced_winner"])
    report = {"schema": "mcmc-calibration-site-postprocessing-v1", "site": site,
              "raw_candidate_origins": inventory["raw_count"],
              "unique_candidates": inventory["unique_count"],
              "new_surrogate_evaluations": inventory["unique_count"],
              "family_partition_eligible": families["eligible"],
              "family_count": len(families["families"]),
              "site_pareto_size": selection["site_pareto_size"],
              "site_balanced_winner": selection["site_balanced_winner"],
              "local_reference_errors": local["common_errors"],
              "target_winners": target_winners,
              "development_envelope_population": envelope["population"],
              "chain_health": {"zero_movement_runs": 0,
                               "minimum_moved_walkers": min(row["moved_walkers"] for row in inventory["runs"])},
              "figure_groups": ["F02", "F03", "F04", "F05", "F08", "F09", "F10"],
              "interpretation": "explored_calibration_candidates_not_converged_posterior"}
    write_json_exclusive(output / "postprocessing_report.json", report)
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--site", required=True)
    args = parser.parse_args()
    report = postprocess(args.config, args.site)
    print(f"CALIBRATION_POSTPROCESS_PASS site={args.site} unique={report['unique_candidates']}", flush=True)


if __name__ == "__main__":
    main()
