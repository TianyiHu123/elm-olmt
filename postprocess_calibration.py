#!/usr/bin/env python3
"""Independent scientific post-processing of completed calibration chains."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from model_ELM.mcmc_calibration_config import build_posterior, load_config
from model_ELM.mcmc_calibration_figures import plot_site
from model_ELM.mcmc_calibration_initialization import write_json_exclusive, write_npz_exclusive
from model_ELM.mcmc_calibration_science import (
    cluster_families, collect_site, common_metrics, compensation_summary,
    development_envelope, equivalence_pairs, parameter_ranges,
    ppe2_development_domain_diagnostic, predict_unique,
    select_representatives, stoichiometry_summary,
)
from model_ELM.mcmc_calibration_sampling import (
    load_target_and_population, submitted_package_identity,
)
from model_ELM.mcmc_three_stage_artifacts import sha256_file


def postprocess(config_path: Path, site: str, *, attempt: int = 1,
                source_manifest: Path | None = None) -> dict:
    config = load_config(config_path)
    fixture = config.get("run_kind") == "integration_validation_fixture"
    configured = config.get("schema") == "mcmc-calibration-scientific-config-v2"
    if configured and not 1 <= attempt <= config["shared_retry_submissions"] + 1:
        raise ValueError("post-processing attempt is outside the approved retry scope")
    source_hash = None
    package_identity = None
    if configured:
        submitted = (Path(config["runtime_root"]) / "submitted").resolve()
        if (source_manifest is None or not source_manifest.is_file()
                or not source_manifest.resolve().is_relative_to(submitted)):
            raise ValueError("configured post-processing requires submitted source manifest")
        package_identity = submitted_package_identity(config, source_manifest)
        source_hash = package_identity["execution_checksum_manifest_sha256"]
    def labeled(payload: dict) -> dict:
        return ({**payload, "run_kind": config["run_kind"],
                 "usage": ("integration_validation_fixture_only" if fixture
                           else "explored_calibration_candidates"),
                 "scientific_configuration_sha256": config["_validated_source_sha256"],
                 "execution_checksum_manifest_sha256": source_hash,
                 "execution_package_manifest_sha256":
                     package_identity["execution_package_manifest_sha256"]}
                if configured else payload)
    posterior = build_posterior(config, site)
    root = Path(config["runtime_root"])
    cache_path = root / "initialization" / site / "sobol_predictions.npz"
    if configured:
        initialization = json.loads((cache_path.parent / "initialization.json").read_text(
            encoding="utf-8"))
        routing = json.loads((cache_path.parent / "routing.json").read_text(
            encoding="utf-8"))
        if (initialization.get("sobol_prediction_sha256") != sha256_file(cache_path)
                or routing.get("sobol_prediction_sha256") != sha256_file(cache_path)
                or initialization.get("site") != site or routing.get("site") != site
                or initialization.get("run_kind") != config["run_kind"]
                or routing.get("run_kind") != config["run_kind"]
                or routing.get("source_config_sha256")
                   != config["_validated_source_sha256"]):
            raise ValueError("Sobol cache identity differs from frozen initialization")
        load_target_and_population(config, site, 0, 0)
    with np.load(cache_path, allow_pickle=False) as stored:
        sobol = {name: np.asarray(stored[name]) for name in stored.files}
    if configured and (str(sobol.get("run_kind")) != config["run_kind"]
                    or str(sobol.get("source_config_sha256"))
                    != config["_validated_source_sha256"]
                    or (not fixture and str(sobol.get("source_manifest_sha256"))
                        != initialization.get("source_manifest_sha256"))
                    or (not fixture and str(sobol.get("package_manifest_sha256"))
                        != initialization.get("package_manifest_sha256"))):
        raise ValueError("Sobol cache is not bound to the configured run")
    published_output = root / "products" / site
    if configured:
        if published_output.exists():
            raise FileExistsError("post-processing product is already published")
        output = root / "staging" / "postprocess" / site / f"attempt_{attempt:03d}"
        output.mkdir(parents=True, exist_ok=False)
    else:
        output = published_output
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
    ranges = parameter_ranges(candidates, selection, metrics, sobol, posterior.prior.names)
    compensation = compensation_summary(candidates, families, sobol, posterior.prior.names)
    stoichiometry = stoichiometry_summary(candidates, metrics, families, selection)
    equivalence = equivalence_pairs(candidates, predictions, metrics, selection, posterior)
    envelope = development_envelope(config, posterior)
    domain = (ppe2_development_domain_diagnostic(config, posterior, candidates, selection)
              if configured and not fixture else None)
    route_path = cache_path.parent / "routing.json"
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
    write_json_exclusive(output / "candidate_inventory.json", labeled({
        "schema": "mcmc-calibration-candidates-v1", "site": site,
        "candidates": candidates, "origins": inventory["origins"],
        "run_balanced_representative_origin_indices": inventory["representative_indices"]}))
    prediction_payload = ({**predictions, "run_kind": np.asarray(config["run_kind"]),
                           "scientific_configuration_sha256": np.asarray(
                               config["_validated_source_sha256"]),
                           "execution_checksum_manifest_sha256": np.asarray(source_hash),
                           "execution_package_manifest_sha256": np.asarray(
                               package_identity["execution_package_manifest_sha256"])}
                          if configured else predictions)
    metric_payload = ({**metrics, "run_kind": np.asarray(config["run_kind"]),
                      "scientific_configuration_sha256": np.asarray(
                          config["_validated_source_sha256"]),
                      "execution_checksum_manifest_sha256": np.asarray(source_hash),
                      "execution_package_manifest_sha256": np.asarray(
                          package_identity["execution_package_manifest_sha256"])}
                      if configured else metrics)
    write_npz_exclusive(output / "candidate_predictions.npz", **prediction_payload)
    write_npz_exclusive(output / "candidate_metrics.npz", **metric_payload)
    write_json_exclusive(output / "families.json", labeled(families))
    write_json_exclusive(output / "selection.json", labeled(selection))
    write_json_exclusive(output / "parameter_ranges.json", labeled(ranges))
    write_json_exclusive(output / "compensation.json", labeled(compensation))
    write_json_exclusive(output / "stoichiometry.json", labeled(stoichiometry))
    write_json_exclusive(output / "equivalence_pairs.json", labeled({"pairs": equivalence}))
    write_json_exclusive(output / "target_winners.json", labeled({"winners": target_winners}))
    write_json_exclusive(output / "chain_health.json", labeled({
        "runs": inventory["runs"],
        "cross_population_agreement": inventory["cross_population_agreement"]}))
    envelope_payload = {f"{name}_q{q}": array[index]
                        for name, array in envelope["quantiles"].items()
                        for index, q in enumerate(("05", "50", "95"))}
    if configured:
        envelope_payload["run_kind"] = np.asarray(config["run_kind"])
        envelope_payload["scientific_configuration_sha256"] = np.asarray(
            config["_validated_source_sha256"])
        envelope_payload["execution_checksum_manifest_sha256"] = np.asarray(source_hash)
        envelope_payload["execution_package_manifest_sha256"] = np.asarray(
            package_identity["execution_package_manifest_sha256"])
    write_npz_exclusive(output / "ppe_development_envelope.npz", **envelope_payload)
    write_json_exclusive(output / "ppe_envelope_provenance.json", labeled({
        key: value for key, value in envelope.items() if key != "quantiles"}))
    if domain is not None:
        write_json_exclusive(output / "ppe2_development_domain.json", labeled(domain))
    figures = output / "figures" if configured else root / "figures"
    plot_site(site=site, output=figures, posterior=posterior,
              candidates=candidates, origins=inventory, predictions=predictions,
              metrics=metrics, families=families, selection=selection,
              ranges=ranges, envelope=envelope, route=route, sobol=sobol,
              fixture=fixture)
    local = next(row for row in candidates
                 if row["candidate_id"] == selection["site_balanced_winner"])
    report = {"schema": "mcmc-calibration-site-postprocessing-v1", "site": site,
              "run_kind": config.get("run_kind", "historical_ppe1_production"),
              **({"scientific_configuration_sha256": config["_validated_source_sha256"],
                  "execution_checksum_manifest_sha256": source_hash,
                  "execution_package_manifest_sha256":
                      package_identity["execution_package_manifest_sha256"]}
                 if configured else {}),
              "raw_candidate_origins": inventory["raw_count"],
              "unique_candidates": inventory["unique_count"],
              "new_surrogate_evaluations": inventory["unique_count"]
              + (domain["surrogate_vector_evaluations"] if domain is not None else 0),
              "development_domain_diagnostic_evaluations": (
                  domain["surrogate_vector_evaluations"] if domain is not None else 0),
              "family_partition_eligible": families["eligible"],
              "family_assessment": families.get("assessment", "assessed"),
              "family_count": len(families["families"]),
              "site_pareto_size": selection["site_pareto_size"],
              "site_balanced_winner": selection["site_balanced_winner"],
              "local_reference_errors": local["common_errors"],
              "target_winners": target_winners,
              "development_envelope_population": envelope["population"],
              "chain_health": {"zero_movement_runs": 0,
                               "minimum_moved_walkers": min(row["moved_walkers"] for row in inventory["runs"])},
              "figure_groups": ["F02", "F03", "F04", "F05", "F08", "F09", "F10"],
              "interpretation": ("integration_validation_fixture_only_no_production_candidate_claim"
                                 if fixture else "explored_calibration_candidates_not_converged_posterior")}
    write_json_exclusive(output / "postprocessing_report.json", report)
    if configured:
        if not fixture:
            files = {str(path.relative_to(output)): sha256_file(path)
                     for path in sorted(output.rglob("*")) if path.is_file()}
            write_json_exclusive(output / "product_manifest.json", {
                "schema": "mcmc-calibration-site-product-manifest-v1",
                "run_kind": config["run_kind"], "site": site,
                "scientific_configuration_sha256": config["_validated_source_sha256"],
                "execution_checksum_manifest_sha256": source_hash,
                "execution_checksum_manifest_path": str(source_manifest.resolve()),
                "execution_package_manifest_sha256":
                    package_identity["execution_package_manifest_sha256"],
                "execution_package_manifest_path":
                    package_identity["execution_package_manifest_path"],
                "execution_package_id": package_identity["execution_package_id"],
                "initialization_sha256": sha256_file(
                    root / "initialization" / site / "initialization.json"),
                "files": files,
            })
        if published_output.exists():
            raise FileExistsError("post-processing product was published during this attempt")
        published_output.parent.mkdir(parents=True, exist_ok=True)
        output.rename(published_output)
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--site", required=True)
    parser.add_argument("--attempt", type=int, default=1)
    parser.add_argument("--source-manifest", type=Path)
    args = parser.parse_args()
    report = postprocess(args.config, args.site, attempt=args.attempt,
                         source_manifest=args.source_manifest)
    print(f"CALIBRATION_POSTPROCESS_PASS site={args.site} unique={report['unique_candidates']}", flush=True)


if __name__ == "__main__":
    main()
