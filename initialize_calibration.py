#!/usr/bin/env python3
"""Configuration-driven, independently executable three-stage calibration initialization."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from model_ELM.mcmc_calibration_config import build_posterior, load_config
from model_ELM.mcmc_calibration_initialization import (
    estimate_flux_ar1, predict_inventory, score_inventory,
    select_pool_and_populations, write_json_exclusive, write_npz_exclusive,
)
from model_ELM.mcmc_calibration_sampling import submitted_package_identity
from model_ELM.mcmc_three_stage_artifacts import sha256_file
from model_ELM.mcmc_three_stage_likelihood import FixedLikelihoodTarget
from model_ELM.mcmc_three_stage_initialization import scrambled_sobol_prefix


def initialize(config_path: Path, site: str,
               resume_cache_manifest: Path | None = None,
               source_manifest: Path | None = None) -> dict:
    config = load_config(config_path)
    configured = config.get("schema") == "mcmc-calibration-scientific-config-v2"
    source_hash = None
    package_identity = None
    if configured:
        submitted = (Path(config["runtime_root"]) / "submitted").resolve()
        if (source_manifest is None or not source_manifest.is_file()
                or not source_manifest.resolve().is_relative_to(submitted)):
            raise ValueError("configured initialization requires submitted source manifest")
        package_identity = submitted_package_identity(config, source_manifest)
        source_hash = package_identity["execution_checksum_manifest_sha256"]
    posterior = build_posterior(config, site)
    site_index = config["site_indices"][site]
    seed = config["sobol_seed_base"] + site_index
    if seed == config["original_ppe_sobol_seed"]:
        raise ValueError("calibration Sobol seed duplicates the PPE design")
    output = Path(config["runtime_root"]) / "initialization" / site
    output.mkdir(parents=True, exist_ok=True)
    cache_path = output / "sobol_predictions.npz"
    score_path = output / "target_scores.npz"
    route_path = output / "routing.json"
    run_kind = config.get("run_kind", "historical_ppe1_production")
    config_sha256 = sha256_file(config_path)
    if resume_cache_manifest is None:
        if any(path.exists() for path in (cache_path, route_path, score_path)):
            raise FileExistsError("initialization cache already exists; explicit recovery manifest required")
        cache = predict_inventory(posterior, count=config["sobol_count"], seed=seed)
        cache["run_kind"] = np.asarray(run_kind)
        cache["source_config_sha256"] = np.asarray(config_sha256)
        if configured:
            cache["source_manifest_sha256"] = np.asarray(source_hash)
            cache["package_manifest_sha256"] = np.asarray(
                package_identity["execution_package_manifest_sha256"])
        write_npz_exclusive(cache_path, **cache)
        diagnostics = {}
        for variable in ("gpp", "sr"):
            operator = getattr(posterior, f"{variable}_operator")
            diagnostics[variable] = estimate_flux_ar1(
                unit=cache["unit"], predictions=cache[variable],
                observed=operator.observed, observation_sigma=operator.observation_sigma,
                surrogate_rmse=operator.surrogate_rmse,
                days=getattr(posterior, f"{variable}_calendar_days"),
            )
        rho_gpp = diagnostics["gpp"]["median_estimation_rho"] if diagnostics["gpp"]["qualified"] else None
        rho_sr = diagnostics["sr"]["median_estimation_rho"] if diagnostics["sr"]["qualified"] else None
        fallback = rho_gpp is None and rho_sr is None
        first = FixedLikelihoodTarget("L0") if fallback else FixedLikelihoodTarget("L1", rho_gpp, rho_sr)
        targets = (first, FixedLikelihoodTarget("W8"))
        route = {"schema": "mcmc-calibration-target-route-v1", "site": site,
                 "run_kind": run_kind,
                 "target_ids": [target.target_id for target in targets],
                 "target_slots": {target.target_id: index for index, target in enumerate(targets)},
                 "l0_fallback": fallback,
                 "fallback_reason": {variable: diagnostics[variable]["reasons"]
                                     for variable in ("gpp", "sr")} if fallback else None,
                 "flux_diagnostics": diagnostics,
                 "targets": [target.identity() for target in targets],
                 "source_config_sha256": config_sha256,
                 "source_manifest_sha256": source_hash,
                 "source_manifest_path": str(source_manifest.resolve()) if configured else None,
                 "package_manifest_sha256": (package_identity["execution_package_manifest_sha256"]
                                             if configured else None),
                 "package_manifest_path": (package_identity["execution_package_manifest_path"]
                                           if configured else None),
                 "sobol_prediction_sha256": sha256_file(cache_path)}
        write_json_exclusive(route_path, route)
        scores = score_inventory(posterior, cache, targets)
        scores["run_kind"] = np.asarray(run_kind)
        scores["source_config_sha256"] = np.asarray(config_sha256)
        if configured:
            scores["source_manifest_sha256"] = np.asarray(source_hash)
            scores["package_manifest_sha256"] = np.asarray(
                package_identity["execution_package_manifest_sha256"])
        write_npz_exclusive(score_path, **scores)
        new_evaluations = len(cache["physical"])
    else:
        recovery = json.loads(resume_cache_manifest.read_text(encoding="utf-8"))
        if (recovery.get("schema") != "mcmc-calibration-cache-recovery-v1"
                or recovery.get("site") != site or recovery.get("sobol_seed") != seed
                or recovery.get("config_sha256") != sha256_file(config_path)):
            raise ValueError("cached initialization recovery identity mismatch")
        for name, path in (("sobol_predictions_sha256", cache_path),
                           ("routing_sha256", route_path),
                           ("target_scores_sha256", score_path)):
            if sha256_file(path) != recovery[name]:
                raise ValueError(f"cached initialization recovery {name} mismatch")
        route = json.loads(route_path.read_text(encoding="utf-8"))
        if (route["site"] != site or route["source_config_sha256"] != sha256_file(config_path)
                or route["sobol_prediction_sha256"] != recovery["sobol_predictions_sha256"]):
            raise ValueError("cached target route does not match recovery source")
        with np.load(cache_path, allow_pickle=False) as stored:
            cache = {name: np.asarray(stored[name]) for name in stored.files}
        with np.load(score_path, allow_pickle=False) as stored:
            scores = {name: np.asarray(stored[name]) for name in stored.files}
        labels = (cache.get("run_kind"), cache.get("source_config_sha256"),
                  scores.get("run_kind"), scores.get("source_config_sha256"),
                  route.get("run_kind"))
        historical_unlabelled = (run_kind == "historical_ppe1_production"
                                 and all(value is None for value in labels))
        if not historical_unlabelled and (
            str(labels[0]) != run_kind or str(labels[1]) != config_sha256
            or str(labels[2]) != run_kind or str(labels[3]) != config_sha256
            or labels[4] != run_kind
        ):
            raise ValueError("cached initialization fixture/production provenance mismatch")
        if configured and (str(cache.get("source_manifest_sha256"))
                           != route.get("source_manifest_sha256")
                           or str(scores.get("source_manifest_sha256"))
                           != route.get("source_manifest_sha256")
                           or source_hash != route.get("source_manifest_sha256")
                           or str(cache.get("package_manifest_sha256"))
                              != route.get("package_manifest_sha256")
                           or str(scores.get("package_manifest_sha256"))
                              != route.get("package_manifest_sha256")
                           or package_identity["execution_package_manifest_sha256"]
                              != route.get("package_manifest_sha256")):
            raise ValueError("cached submitted-source identity mismatch")
        expected_unit = scrambled_sobol_prefix(dimension=18, count=config["sobol_count"], seed=seed)
        count = config["sobol_count"]
        if (cache["unit"].shape != (count, 18)
                or not np.array_equal(cache["unit"], expected_unit)
                or not np.array_equal(cache["physical"], posterior.prior.inverse_unit(expected_unit))
                or not np.all(posterior.prior.support_mask(cache["physical"]))
                or cache["gpp"].shape != (count, posterior.gpp_operator.count)
                or cache["sr"].shape != (count, posterior.sr_operator.count)
                or cache["stocks_full"].shape != (count, 2)):
            raise ValueError("cached Sobol inventory is incompatible with configured site operators")
        if not all(np.all(np.isfinite(cache[name])) for name in ("gpp", "sr", "stocks_full")):
            raise ValueError("cached scientific predictions are nonfinite")
        if route["target_ids"] not in (["L1", "W8"], ["L0", "W8"]):
            raise ValueError("cached target route has unsupported production targets")
        targets = tuple(FixedLikelihoodTarget(row["target_id"], row["gpp_rho"], row["sr_rho"])
                        for row in route["targets"])
        if [target.identity() for target in targets] != route["targets"]:
            raise ValueError("cached immutable target definitions differ")
        if not all(value.shape == (count,) and np.all(np.isfinite(value))
                   for key, value in scores.items() if key not in (
                       "run_kind", "source_config_sha256", "source_manifest_sha256",
                       "package_manifest_sha256")):
            raise ValueError("cached target scores have invalid shape or value")
        new_evaluations = 0
    population_seeds = [config["population_seed_base"] + 100 * site_index + p
                        for p in range(config["populations"])]
    selected = select_pool_and_populations(
        unit=cache["unit"], physical=cache["physical"], scores=scores,
        targets=tuple(target.target_id for target in targets),
        population_seeds=population_seeds, geometry=posterior.sampling_geometry,
        walkers=config["walkers"])
    populations = []
    for report in selected["populations"]:
        population_id = report["population_id"]
        indices = np.asarray(report["candidate_indices"], dtype=np.int64)
        path = output / f"population_{population_id}.npz"
        write_npz_exclusive(path, candidate_indices=indices,
                            unit=cache["unit"][indices],
                            physical=cache["physical"][indices],
                            sampler=np.asarray(report["sampler"], dtype=np.float64),
                            run_kind=np.asarray(run_kind),
                            source_config_sha256=np.asarray(config_sha256),
                            source_manifest_sha256=np.asarray(
                                route.get("source_manifest_sha256") or ""),
                            package_manifest_sha256=np.asarray(
                                route.get("package_manifest_sha256") or ""))
        populations.append({key: value for key, value in report.items()
                            if key not in ("candidate_indices", "sampler")}
                           | {"candidate_indices": indices.tolist(), "path": str(path),
                              "sha256": sha256_file(path)})
    for target in targets:
        write_json_exclusive(output / f"target_{target.target_id}.json", {
            "schema": "mcmc-calibration-immutable-target-v1", "site": site,
            "run_kind": run_kind,
            "likelihood_target": target.identity(),
            "source_config_sha256": config_sha256,
            "source_manifest_sha256": route.get("source_manifest_sha256"),
            "package_manifest_sha256": route.get("package_manifest_sha256"),
            "routing_sha256": sha256_file(output / "routing.json"),
            "score_cache_sha256": sha256_file(score_path),
        })
    summary = {"schema": "mcmc-calibration-initialization-v1", "site": site,
               "run_kind": run_kind,
               "source_config_sha256": config_sha256,
               "source_manifest_sha256": route.get("source_manifest_sha256"),
               "source_manifest_path": route.get("source_manifest_path"),
               "package_manifest_sha256": route.get("package_manifest_sha256"),
               "package_manifest_path": route.get("package_manifest_path"),
               "sobol_seed": seed, "sobol_count": len(cache["physical"]),
               "sobol_prediction_sha256": sha256_file(cache_path),
               "score_cache_sha256": sha256_file(score_path),
               "routing_sha256": sha256_file(output / "routing.json"),
               "target_ids": route["target_ids"],
               "pool_indices": selected["pool"], "pool_size": len(selected["pool"]),
               "shortlist_size": selected["shortlist_size"],
               "populations": populations,
               "surrogate_evaluations": len(cache["physical"]),
               "surrogate_evaluations_this_attempt": new_evaluations,
               "cache_recovery_manifest_sha256": (sha256_file(resume_cache_manifest)
                                                  if resume_cache_manifest else None),
               "source_provenance": posterior._provenance()}
    write_json_exclusive(output / "initialization.json", summary)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--site", required=True)
    parser.add_argument("--resume-cache-manifest", type=Path)
    parser.add_argument("--source-manifest", type=Path)
    args = parser.parse_args()
    report = initialize(args.config, args.site, args.resume_cache_manifest,
                        args.source_manifest)
    print(f"CALIBRATION_INITIALIZATION_PASS site={args.site} pool={report['pool_size']}", flush=True)


if __name__ == "__main__":
    main()
