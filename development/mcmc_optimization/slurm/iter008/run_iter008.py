#!/usr/bin/env python3
"""Manifest-driven Iter008 release_0002 initialization and sampling screen."""
from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path
import resource
import sys
import time

import emcee
import numpy as np

REPO = Path("/xdisk/chopinsong/tianyihu/elm-olmt-mcmc")
HERE = REPO / "development/mcmc_optimization/slurm/iter008"
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "development/mcmc_optimization/slurm/iter005"))
sys.path.insert(0, str(REPO / "development/mcmc_optimization/slurm/iter006"))

import run_iter005 as old
from stage_c_refined import refine_initial_coordinates
from model_ELM.mcmc_prior import PPE1, Prior18
from model_ELM.mcmc_three_stage_artifacts import (
    canonical_json_sha256, directory_size_bytes, sha256_file, write_json_exclusive,
    write_npz_exclusive,
)
from model_ELM.mcmc_three_stage_initialization import (
    assess_stage_one, geometry_metrics, prior_aware_candidates,
    scrambled_sobol_prefix, select_candidate_pool, select_walkers,
    validate_pool_geometry, validate_walker_geometry,
)
from model_ELM.mcmc_three_stage_observations import ObservationReleaseConfig
from model_ELM.mcmc_three_stage_posterior import load_three_stage_posterior
from model_ELM.mcmc_three_stage_sampler import (
    finalize_sampler_run, random_state_equal, run_sampler_block,
)
from model_ELM.mcmc_three_stage_sampler_geometry import _sigmoid

CONFIG_PATH = Path(os.environ["ITER008_CONFIG"])
SCIENCE_PATH = REPO / "development/mcmc_optimization/slurm/iter006/scientific_inputs.json"
POLICY_PATH = REPO / "development/mcmc_optimization/slurm/iter006/numerical_policy.json"
SELECTION_PATH = Path("/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter007_observation_release_0002/submitted/release_0002_selection.json")
EXPECTED_COUNTS = {"ABBY": (333, 1083), "JERC": (463, 2046)}
MOVES = ("M0", "M1", "M2")
POLICIES = ("I1", "I2")


def require(ok: bool, message: str) -> None:
    if not ok:
        raise RuntimeError(message)


def diagnostic_json(value):
    """Tag nonfinite diagnostic values without changing the underlying gate."""
    if isinstance(value, float) and not math.isfinite(value):
        return {"nonfinite_float": "nan" if math.isnan(value) else
                "positive_infinity" if value > 0 else "negative_infinity"}
    if isinstance(value, dict):
        return {key: diagnostic_json(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [diagnostic_json(item) for item in value]
    return value


def publish_selector(path: Path, payload: dict) -> None:
    """Atomically move a small reviewed-attempt pointer; preserve attempt files."""
    temporary = path.with_name(f".{path.name}.{os.getpid()}.{time.time_ns()}.tmp")
    write_json_exclusive(temporary, payload)
    os.replace(temporary, path)


def settings() -> tuple[dict, dict, ObservationReleaseConfig, Path]:
    cfg = json.loads(CONFIG_PATH.read_text())
    require(cfg["schema"] == "mcmc-optimization-iter008-config-v1", "Iter008 config schema")
    require(sha256_file(REPO / "development/mcmc_optimization/MCMC_OPTIMIZATION_PLAN.md") == cfg["plan_sha256"], "plan identity")
    require(sha256_file(SCIENCE_PATH) == cfg["scientific_inputs_sha256"], "science inventory identity")
    require(sha256_file(POLICY_PATH) == cfg["numerical_policy_sha256"], "numerical policy identity")
    require(sha256_file(SELECTION_PATH) == cfg["observation_selection_sha256"], "observation selection identity")
    require(cfg["prior_id"] == PPE1 and cfg["sampling_coordinate_system"] == "ppe1_prior_unit_logit_boundary_v2", "prior/coordinate identity")
    require(cfg["candidate_stage_one"] == 1024 and cfg["candidate_maximum"] == 2048, "candidate budget")
    require(cfg["walker_count"] == 64 and cfg["steps"] == 512 and cfg["checkpoints"] == [128, 256, 512], "chain design")
    require(cfg["site_array"] == "0-29" and cfg["array_concurrency_cap"] is None, "uncapped arrays")
    require(cfg["additional_submissions"] == 10 and cfg["maximum_submissions"] == 15, "submission budget")
    require(cfg["maximum_repeated_sampler_leaf_executions"] == 20 and cfg["per_leaf_repeat_cap"] is None, "leaf retry budget")
    frozen = json.loads(SCIENCE_PATH.read_text())
    frozen_files = {
        "ppe1_parameter_sha256": Path(frozen["ppe1_root"]) / "NEON_ppe_vertc_parmfile",
        "ppe1_generator_sha256": Path(frozen["ppe1_root"]) / "generate_scramble_sobol.py",
        "ppe1_metadata_sha256": Path(frozen["ppe1_root"]) / "sobol18_1024_meta.json",
        "surrogate_release_manifest_sha256": Path(frozen["surrogate_release_root"]) / "release_manifest.json",
        "surrogate_catalog_sha256": Path(frozen["surrogate_release_root"]).parent / "catalog.json",
        "surrogate_parameter_constraints_sha256": Path(frozen["surrogate_release_root"]) / "interface/parameter_constraints.json",
        "uncertainty_handoff_sha256": Path(frozen["uncertainty_root"]) / "uncertainty_handoff.json",
        "uncertainty_manifest_sha256": Path(frozen["uncertainty_root"]) / "products_manifest.json",
        "uncertainty_validation_sha256": Path(frozen["uncertainty_root"]) / "final_validation_report.json",
        "snapshot_sha256": Path(frozen["snapshot_root"]) / "manifests/dataset_snapshot_r0001.json",
        "member_split_sha256": Path(frozen["snapshot_root"]) / "splits/member_split_1024_v1.json",
    }
    for key, path in frozen_files.items():
        require(sha256_file(path) == frozen[key], f"frozen dependency drift: {key}")
    selected = json.loads(SELECTION_PATH.read_text())
    require(selected["schema"] == "mcmc-three-stage-observation-config-v1" and selected["release_id"] == "release_0002", "release selection")
    obs = ObservationReleaseConfig(
        schema=selected["schema"], release_root=Path(selected["release_root"]),
        release_id=selected["release_id"], snapshot_root=Path(selected["snapshot_root"]),
        catalog_sha256=selected["catalog_sha256"],
        release_manifest_sha256=selected["release_manifest_sha256"],
        validation_report_sha256=selected["validation_report_sha256"],
        snapshot_sha256=selected["snapshot_sha256"],
    )
    obs.validate()
    for name, expected in (("catalog.json", obs.catalog_sha256),
                           ("release_manifest.json", obs.release_manifest_sha256),
                           ("validation_report.json", obs.validation_report_sha256)):
        require(sha256_file(obs.release_root / name) == expected, f"published observation {name} identity")
    require(selected["snapshot_root"] == frozen["snapshot_root"] and selected["snapshot_sha256"] == frozen["snapshot_sha256"], "forcing identity")
    root = Path(cfg["runtime_root"])
    return cfg, frozen, obs, root


def posterior_for(site: str, frozen: dict, obs: ObservationReleaseConfig):
    posterior = load_three_stage_posterior(
        site=site, prior_id=PPE1, prior_root=frozen["ppe1_root"],
        surrogate_release=old.release_config(frozen), observation_release=obs,
        gpp_resolution="daily", sr_resolution="daily", cn_observation_cv=0.30,
        include_cn=True, start=720, end=61320, member_chunk=16,
        sampling_coordinate_system="ppe1_prior_unit_logit_boundary_v2",
    )
    require((posterior.gpp_operator.count, posterior.sr_operator.count) == EXPECTED_COUNTS[site], f"{site} released observation counts")
    require(all(len(group) == 24 for group in posterior.gpp_operator.forcing_hour_groups), f"{site} GPP coverage")
    require(all(len(group) == 24 for group in posterior.sr_operator.forcing_hour_groups), f"{site} SR coverage")
    return posterior


def target_payload(site: str, frozen: dict, obs: ObservationReleaseConfig, posterior) -> dict:
    changed = dict(frozen)
    changed.update(observation_catalog_sha256=obs.catalog_sha256,
                   observation_manifest_sha256=obs.release_manifest_sha256,
                   observation_validation_sha256=obs.validation_report_sha256)
    target = old.new_target(changed, site, posterior)
    target["schema"] = "mcmc-iter008-physical-target-v1"
    target["observation_release_id"] = "release_0002"
    target["observation_selection_sha256"] = sha256_file(SELECTION_PATH)
    return target


def seed(kind: str, site: str, policy: int, realization: int, move: int = 0) -> int:
    base = {"candidate": 810000, "selection": 820000, "sampler": 830000}[kind]
    return base + 1000 * (0 if site == "ABBY" else 1) + 100 * policy + (10 * realization + move if kind == "sampler" else realization)


def move_configuration(move: str) -> dict:
    if move == "SN_PREFLIGHT":
        return {"DESnookerMove": {"weight": 1.0, "gammas": 1.7,
                                  "implementation": "repository_corrected_upstream_946e6642"}}
    if move == "M2":
        return {"StretchMove": {"a": 2.0, "weight": 1.0}}
    gamma = None if move == "M0" else 0.5 * 2.38 / math.sqrt(36.0)
    return {
        "DEMove": {"weight": 0.8, "sigma": 1e-5, "gamma0": gamma},
        "DESnookerMove": {"weight": 0.2, "gammas": 1.7,
                          "implementation": "repository_corrected_upstream_946e6642"},
    }


def sampler_identity(site: str, frozen: dict, target_sha: str, population: Path,
                     pool_sha: str, pop_sha: str, sampler_seed: int, move: str,
                     run_id: str, source_manifest: Path) -> dict:
    return {
        "run_id": run_id, "site": site, "chain_role": "screen",
        "prior_id": PPE1,
        "parameter_names": list(Prior18.from_directory(PPE1, frozen["ppe1_root"]).names),
        "posterior_target_sha256": target_sha, "pool_sha256": pool_sha,
        "walker_sha256": pop_sha, "walker_coordinates_sha256": pop_sha,
        "emcee_version": emcee.__version__, "move_configuration": move_configuration(move),
        "seed": sampler_seed, "nwalkers": 64, "ndim": 18,
        "coordinate_system_id": "ppe1_prior_unit_logit_boundary_v2",
        "geometry_source_sha256": sha256_file(REPO / "model_ELM/mcmc_three_stage_sampler_geometry.py"),
        "sampler_source_sha256": sha256_file(REPO / "model_ELM/mcmc_three_stage_sampler.py"),
        "posterior_source_sha256": sha256_file(REPO / "model_ELM/mcmc_three_stage_posterior.py"),
        "corrected_move_source_sha256": sha256_file(REPO / "model_ELM/mcmc_corrected_de_snooker.py"),
        "numerical_policy_sha256": sha256_file(POLICY_PATH),
        "execution_checksum_manifest_sha256": sha256_file(source_manifest),
        "release_manifest_sha256": frozen["surrogate_release_manifest_sha256"],
        "observation_selection_sha256": sha256_file(SELECTION_PATH),
        "population_path": str(population),
    }


def physical_scores(posterior, physical: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    scores = np.full(len(physical), -np.inf, dtype=np.float64)
    reasons = np.full(len(physical), "unexamined", dtype="U64")
    for start in range(0, len(physical), 16):
        block = posterior.evaluate_batch(physical[start:start + 16])
        for local, result in enumerate(block):
            index = start + local
            scores[index] = float(result.log_posterior)
            reasons[index] = result.evaluation_error or ("finite" if np.isfinite(scores[index]) else "nonfinite_density")
    return scores, reasons


def pairwise_median(unit: np.ndarray) -> float:
    return float(np.median(
        np.concatenate([np.linalg.norm(unit[i + 1:] - unit[i], axis=1)
                        for i in range(len(unit) - 1)])))


def i2_selection(unit: np.ndarray, scores: np.ndarray, indices: np.ndarray, selection_seed: int) -> np.ndarray:
    finite = np.flatnonzero(np.isfinite(scores))
    median = float(np.median(scores[finite]))
    quality = finite[scores[finite] >= median]
    require(len(quality) >= 64, "I2 finite candidate-quality pool too small")
    rng = np.random.Generator(np.random.PCG64(selection_seed))
    tie = np.empty(len(unit), dtype=np.int64)
    tie[rng.permutation(len(unit))] = np.arange(len(unit))
    start = quality[np.lexsort((tie[quality], indices[quality], -scores[quality]))][0]
    chosen = [int(start)]
    remaining = set(map(int, quality)) - set(chosen)
    while len(chosen) < 64:
        best = max(remaining, key=lambda index: (
            float(np.min(np.linalg.norm(unit[chosen] - unit[index], axis=1))),
            float(scores[index]), -int(tie[index]), -int(indices[index])))
        chosen.append(int(best))
        remaining.remove(int(best))
    return np.asarray(chosen, dtype=np.int64)


def choose_population(policy: int, unit: np.ndarray, physical: np.ndarray,
                      scores: np.ndarray, selection_seed: int,
                      diagnostics: dict | None = None) -> tuple[np.ndarray, np.ndarray, dict]:
    if diagnostics is None:
        diagnostics = {}
    indices = np.arange(len(unit), dtype=np.int64)
    pool = select_candidate_pool(unit=unit, physical=physical, log_posterior=scores,
                                 eligible=np.isfinite(scores), candidate_indices=indices)
    diagnostics["pool_count"] = int(len(pool))
    validate_pool_geometry(unit[pool])
    shadow_local = select_walkers(unit=unit[pool], log_posterior=scores[pool],
                                  candidate_indices=indices[pool], seed=selection_seed)
    shadow = pool[shadow_local]
    validate_walker_geometry(unit[shadow])
    diagnostics["shadow_i1_indices"] = shadow.tolist()
    if policy == 0:
        return pool, shadow, {"rule": "score_16_plus_maximin_48", "shadow_i1": None}
    chosen = i2_selection(unit, scores, indices, selection_seed)
    actual = validate_walker_geometry(unit[chosen])
    reference = geometry_metrics(unit[shadow])
    chosen_pairwise = pairwise_median(unit[chosen])
    shadow_pairwise = pairwise_median(unit[shadow])
    diagnostics["i2_comparison"] = {
        "selected_indices": chosen.tolist(),
        "minimum_pairwise_distance": actual.minimum_pairwise_distance,
        "shadow_minimum_pairwise_distance": reference.minimum_pairwise_distance,
        "median_pairwise_distance": chosen_pairwise,
        "shadow_median_pairwise_distance": shadow_pairwise,
        "mean_dimension_range": float(np.mean(actual.range_by_dimension)),
        "shadow_mean_dimension_range": float(np.mean(reference.range_by_dimension)),
        "minimum_distance_improved": bool(actual.minimum_pairwise_distance > reference.minimum_pairwise_distance),
        "median_distance_improved": bool(chosen_pairwise > shadow_pairwise),
        "mean_range_improved": bool(np.mean(actual.range_by_dimension) > np.mean(reference.range_by_dimension)),
        "minimum_selected_score": float(np.min(scores[chosen])),
        "finite_score_median": float(np.median(scores[np.isfinite(scores)])),
    }
    require(actual.minimum_pairwise_distance > reference.minimum_pairwise_distance,
            "I2 minimum separation improvement over shadow I1 failed")
    require(float(np.min(scores[chosen])) >= float(np.median(scores[np.isfinite(scores)])),
            "I2 candidate quality gate failed")
    return np.flatnonzero(np.isfinite(scores) & (scores >= np.median(scores[np.isfinite(scores)]))), chosen, {
        "rule": "top_half_score_then_maximin_64",
        "shadow_i1": {"minimum_pairwise_distance": reference.minimum_pairwise_distance,
                       "median_pairwise_distance": shadow_pairwise,
                       "mean_dimension_range": float(np.mean(reference.range_by_dimension))},
        "i2": {"minimum_pairwise_distance": actual.minimum_pairwise_distance,
               "median_pairwise_distance": chosen_pairwise,
               "mean_dimension_range": float(np.mean(actual.range_by_dimension))},
    }


def prepare_site(site: str, attempt: int) -> None:
    cfg, frozen, obs, root = settings()
    posterior = posterior_for(site, frozen, obs)
    target = target_payload(site, frozen, obs, posterior)
    require(1 <= attempt <= 11, "preparation attempt number")
    site_root = root / "populations" / site / f"attempt_{attempt:03d}"
    site_root.mkdir(parents=True, exist_ok=False)
    target_path = site_root / "physical_target.json"
    write_json_exclusive(target_path, target)
    target_sha = sha256_file(target_path)
    preflight_report = json.loads((root / "preflight" / "preflight_report.json").read_text())
    preflight_detail_path = root / "preflight" / f"attempt_{preflight_report['attempt']:03d}" / "preflight_report.json"
    require(preflight_report["result"] == "pass" and
            preflight_report["report_sha256"] == sha256_file(preflight_detail_path) and
            json.loads(preflight_detail_path.read_text())["sites"][site]["target_sha256"] == target_sha,
            "preflight/current production target identity")
    tasks = []
    for policy in range(2):
        for realization in range(5):
            pop_root = site_root / POLICIES[policy] / f"realization_{realization:02d}"
            pop_root.mkdir(parents=True, exist_ok=False)
            candidate_seed = seed("candidate", site, policy, realization)
            selection_seed = seed("selection", site, policy, realization)
            unit_all = scrambled_sobol_prefix(dimension=18, count=2048, seed=candidate_seed)
            selected = None
            first_scores = None
            first_reasons = None
            for count in (1024, 2048):
                unit = unit_all[:count]
                physical = prior_aware_candidates(posterior.prior, unit)
                if count == 1024:
                    scores, reasons = physical_scores(posterior, physical)
                    first_scores, first_reasons = scores, reasons
                else:
                    require(first_scores is not None and first_reasons is not None, "stage-one cache")
                    extra_scores, extra_reasons = physical_scores(posterior, physical[1024:])
                    scores = np.concatenate((first_scores, extra_scores))
                    reasons = np.concatenate((first_reasons, extra_reasons))
                candidate_evidence_path = pop_root / f"candidate_stage_{count}.npz"
                write_npz_exclusive(candidate_evidence_path, unit=unit, physical=physical,
                                    log_posterior=scores, reason=reasons)
                valid = np.isfinite(scores) & np.asarray(posterior.prior.support_mask(physical), dtype=bool)
                assessment = assess_stage_one(unit, valid)
                stage_evidence = {
                    "schema": "mcmc-iter008-candidate-stage-diagnostic-v1",
                    "site": site, "initialization": POLICIES[policy],
                    "realization": realization, "candidate_seed": candidate_seed,
                    "selection_seed": selection_seed, "candidate_count": count,
                    "finite_count": int(np.isfinite(scores).sum()),
                    "supported_finite_count": int(valid.sum()),
                    "candidate_evidence_sha256": sha256_file(candidate_evidence_path),
                    "assessment": diagnostic_json(assessment.to_dict()),
                    "stage_pass": bool(assessment.stage_pass),
                }
                stage_evidence_path = pop_root / f"candidate_stage_{count}_diagnostic.json"
                if not assessment.stage_pass:
                    stage_evidence["selection_outcome"] = "stage_rejected"
                    write_json_exclusive(stage_evidence_path, stage_evidence)
                    continue
                selection_diagnostics = {}
                try:
                    pool, walkers, rule = choose_population(
                        policy, unit, physical, scores, selection_seed, selection_diagnostics)
                except (ValueError, RuntimeError) as exc:
                    stage_evidence["selection_outcome"] = "selection_rejected"
                    stage_evidence["selection_diagnostics"] = selection_diagnostics
                    stage_evidence["exception_type"] = type(exc).__name__
                    stage_evidence["exception_message"] = str(exc)
                    write_json_exclusive(stage_evidence_path, stage_evidence)
                    continue
                stage_evidence["selection_outcome"] = "pass"
                stage_evidence["selection_diagnostics"] = selection_diagnostics
                write_json_exclusive(stage_evidence_path, stage_evidence)
                selected = (unit, physical, scores, reasons, pool, walkers, rule, assessment)
                break
            require(selected is not None, f"{site} {POLICIES[policy]} realization {realization} candidate/population gate failed")
            unit, physical, scores, reasons, pool, walkers, rule, assessment = selected
            write_npz_exclusive(pop_root / "candidates.npz", unit=unit, physical=physical,
                                log_posterior=scores, reason=reasons)
            write_npz_exclusive(pop_root / "pool.npz", candidate_index=pool,
                                unit=unit[pool], physical=physical[pool], log_posterior=scores[pool])
            theta = physical[walkers]
            z, refinement = refine_initial_coordinates(theta, posterior.sampling_geometry)
            mapped = np.asarray([posterior.sampling_geometry.map_with_jacobian(row).physical for row in z])
            require(np.all(np.isfinite(z)) and np.all(posterior.prior.support_mask(mapped)), "prepared population mapping/support")
            require(np.allclose(mapped, theta, rtol=1e-12, atol=0), "prepared population physical replay")
            sampling = posterior.evaluate_sampling_batch(z)
            require(all(np.isfinite(row.log_sampling_posterior) for row in sampling), "prepared current-target density")
            require(all(np.isclose(float(row.physical.log_posterior), float(scores[walkers[index]]),
                                   rtol=1e-7, atol=1e-8)
                        for index, row in enumerate(sampling)), "prepared cross-vector current-target score")
            write_npz_exclusive(pop_root / "population.npz", candidate_index=walkers,
                                physical=theta, unit=_sigmoid(z), sampler=z,
                                log_physical_posterior=np.asarray([row.physical.log_posterior for row in sampling]))
            write_json_exclusive(pop_root / "selection.json", {
                "schema": "mcmc-iter008-population-selection-v1", "site": site,
                "initialization": POLICIES[policy], "realization": realization,
                "candidate_seed": candidate_seed, "selection_seed": selection_seed,
                "candidate_count": len(unit), "finite_count": int(np.isfinite(scores).sum()),
                "assessment": assessment.to_dict(), "rule": rule,
                "selected_indices": walkers.tolist(), "refinement": refinement,
                "target_sha256": target_sha, "pool_sha256": sha256_file(pop_root / "pool.npz"),
                "population_sha256": sha256_file(pop_root / "population.npz"),
            })
            for move_index, move in enumerate(MOVES):
                task = 15 * policy + 3 * realization + move_index
                tasks.append({
                    "task_id": task, "site": site, "initialization": POLICIES[policy],
                    "realization": realization, "move": move,
                    "move_configuration": move_configuration(move),
                    "candidate_seed": candidate_seed, "selection_seed": selection_seed,
                    "sampler_seed": seed("sampler", site, policy, realization, move_index),
                    "population_path": str(pop_root / "population.npz"),
                    "population_sha256": sha256_file(pop_root / "population.npz"),
                    "pool_sha256": sha256_file(pop_root / "pool.npz"),
                    "target_sha256": target_sha,
                    "output_base": str(root / "chains" / site / f"task_{task:02d}"),
                })
    require([row["task_id"] for row in tasks] == list(range(30)), "site task index mapping")
    task_manifest = {
        "schema": "mcmc-iter008-site-tasks-v1", "site": site,
        "observation_selection_sha256": sha256_file(SELECTION_PATH),
        "target_sha256": target_sha, "target_path": str(target_path),
        "preparation_attempt": attempt, "tasks": tasks,
    }
    attempt_manifest_path = root / "manifests" / f"{site}_tasks_attempt_{attempt:03d}.json"
    write_json_exclusive(attempt_manifest_path, task_manifest)
    preparation_report = {
        "schema": "mcmc-iter008-site-preparation-v1", "site": site,
        "result": "pass", "target_sha256": target_sha,
        "attempt": attempt, "tasks_sha256": sha256_file(attempt_manifest_path),
        "population_count": 10, "task_count": 30,
        "peak_rss_gib": float(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss) / 1024**2,
    }
    write_json_exclusive(root / "manifests" / f"{site}_preparation_attempt_{attempt:03d}.json",
                         preparation_report)
    publish_selector(root / "manifests" / f"{site}_tasks.json", task_manifest)
    publish_selector(root / "manifests" / f"{site}_preparation.json", preparation_report)
    print(f"MCMC_ITER008_{site}_PREPARATION_PASS", flush=True)


def sample(site: str, task_id: int, attempt: int) -> None:
    cfg, frozen, obs, root = settings()
    require(site in cfg["sites"] and 0 <= task_id < 30 and 1 <= attempt <= 21, "sample task/attempt")
    gate_path = root / "validation" / "approved_population_gate.json"
    require(sha256_file(gate_path) == os.environ["ITER008_POPULATION_GATE_SHA"],
            "independently reviewed population gate identity")
    gate = json.loads(gate_path.read_text())
    require(gate["schema"] == "mcmc-iter008-approved-population-gate-v1" and
            gate["outcome"] == "pass", "population gate status")
    require(gate["source_manifest_sha256"] == sha256_file(Path(os.environ["ITER008_SOURCE_MANIFEST"])) and
            gate["package_manifest_sha256"] == os.environ["ITER008_PACKAGE_SHA"],
            "population gate source/package review identity")
    for name in cfg["sites"]:
        preparation = root / "manifests" / f"{name}_preparation.json"
        manifest_file = root / "manifests" / f"{name}_tasks.json"
        require(preparation.is_file() and json.loads(preparation.read_text())["result"] == "pass" and
                json.loads(preparation.read_text())["tasks_sha256"] == sha256_file(manifest_file) and
                gate["site_manifest_sha256"][name] == sha256_file(manifest_file),
                "both site population manifests required")
        all_tasks = json.loads(manifest_file.read_text())["tasks"]
        require(len(all_tasks) == 30 and all(
            gate["population_sha256"][name][str(row["task_id"])] == row["population_sha256"] and
            sha256_file(Path(row["population_path"])) == row["population_sha256"]
            for row in all_tasks), "all reviewed populations must remain byte-identical")
    manifest_path = root / "manifests" / f"{site}_tasks.json"
    manifest = json.loads(manifest_path.read_text())
    require(manifest["site"] == site and len(manifest["tasks"]) == 30, "site manifest")
    task = manifest["tasks"][task_id]
    require(task["task_id"] == task_id and task["site"] == site, "task mapping")
    population = Path(task["population_path"])
    require(sha256_file(population) == task["population_sha256"], "population identity")
    with np.load(population, allow_pickle=False) as saved:
        z = np.asarray(saved["sampler"], dtype=np.float64)
    require(z.shape == (64, 18) and np.all(np.isfinite(z)), "population coordinates")
    posterior = posterior_for(site, frozen, obs)
    actual_target = target_payload(site, frozen, obs, posterior)
    target_path = Path(manifest["target_path"])
    require(json.loads(target_path.read_text()) == actual_target and
            sha256_file(target_path) == task["target_sha256"], "current target identity")
    source_manifest = Path(os.environ["ITER008_SOURCE_MANIFEST"])
    identity = sampler_identity(site, frozen, task["target_sha256"], population,
                                task["pool_sha256"], task["population_sha256"],
                                task["sampler_seed"], task["move"],
                                f"iter008_{site.lower()}_{task_id:02d}_attempt_{attempt:03d}",
                                source_manifest)
    run_root = Path(task["output_base"]) / f"attempt_{attempt:03d}"
    require(not run_root.exists(), "attempt output already exists")
    started = time.perf_counter()
    for step in cfg["checkpoints"]:
        run_sampler_block(posterior=posterior, initial_sampler_coordinates=z,
                          run_directory=run_root, identity=identity,
                          target_iteration=step, checkpoint_interval=256 if step == 512 else 128,
                          resume=step != 128, move_id=task["move"])
    backend = emcee.backends.HDFBackend(str(run_root / "active_backend.h5"), read_only=True)
    require(backend.iteration == 512 and backend.get_chain().shape == (512, 64, 18), "chain length")
    require(int(np.sum(backend.accepted)) <= 512 * 64, "acceptance count")
    completed = finalize_sampler_run(run_root, decision="iter008_fixed_screen_complete")
    write_json_exclusive(run_root / "screen_report.json", {
        "schema": "mcmc-iter008-screen-report-v1", "result": "pass",
        "site": site, "task_id": task_id, "attempt": attempt,
        "job_id": str(os.environ["SLURM_JOB_ID"]), "move": task["move"],
        "identity_sha256": sha256_file(run_root / "identity.json"),
        "completed_sha256": sha256_file(run_root / "COMPLETED.json"),
        "population_sha256": task["population_sha256"],
        "proposal_count_expected": 32768,
        "accepted_count": int(np.sum(backend.accepted)),
        "elapsed_seconds": time.perf_counter() - started,
        "peak_rss_gib": float(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss) / 1024**2,
    })
    print(f"MCMC_ITER008_{site}_TASK_{task_id:02d}_PASS", flush=True)


def preflight(attempt: int) -> None:
    cfg, frozen, obs, root = settings()
    require(1 <= attempt <= 11, "preflight attempt number")
    source_manifest = Path(os.environ["ITER008_SOURCE_MANIFEST"])
    attempt_root = root / "preflight" / f"attempt_{attempt:03d}"
    attempt_root.mkdir(parents=True, exist_ok=False)
    result = {"schema": "mcmc-iter008-preflight-v1", "result": "pass",
              "attempt": attempt, "sites": {}}
    for site in cfg["sites"]:
        posterior = posterior_for(site, frozen, obs)
        target = target_payload(site, frozen, obs, posterior)
        target_path = attempt_root / site / "physical_target.json"
        target_path.parent.mkdir(parents=True, exist_ok=False)
        write_json_exclusive(target_path, target)
        target_sha = sha256_file(target_path)
        unit = scrambled_sobol_prefix(dimension=18, count=64, seed=800041 if site == "ABBY" else 800042)
        physical = prior_aware_candidates(posterior.prior, unit)
        z, _ = refine_initial_coordinates(physical, posterior.sampling_geometry)
        require(np.all(np.isfinite(z)), "preflight finite coordinates")
        require(all(np.isfinite(row.log_sampling_posterior)
                    for row in posterior.evaluate_sampling_batch(z)),
                "preflight population finite under release_0002")
        warm_candidate_times = []
        warm_sampler_times = []
        for _ in range(3):
            tick = time.perf_counter()
            physical_scores(posterior, physical[:16])
            warm_candidate_times.append(time.perf_counter() - tick)
            tick = time.perf_counter()
            posterior.evaluate_sampling_batch(z[:32])
            warm_sampler_times.append(time.perf_counter() - tick)
        projected_preparation_hours = (20480 / 16) * float(np.median(warm_candidate_times)) / 3600 * 1.3
        projected_chain_hours = 1024 * float(np.median(warm_sampler_times)) / 3600 * 1.3
        preparation_limit_hours = 6.4
        chain_limit_hours = 4.8 if site == "ABBY" else 6.4
        write_json_exclusive(attempt_root / site / "throughput_measurement.json", {
            "schema": "mcmc-iter008-preflight-throughput-v1",
            "site": site, "target_sha256": target_sha,
            "warm_candidate_batch16_seconds": warm_candidate_times,
            "warm_sampling_batch32_seconds": warm_sampler_times,
            "projected_preparation_hours": projected_preparation_hours,
            "projected_chain_hours": projected_chain_hours,
            "preparation_limit_hours": preparation_limit_hours,
            "chain_limit_hours": chain_limit_hours,
            "projection_margin": 1.3,
            "within_envelope": bool(projected_preparation_hours <= preparation_limit_hours and
                                    projected_chain_hours <= chain_limit_hours),
        })
        require(projected_preparation_hours <= preparation_limit_hours and
                projected_chain_hours <= chain_limit_hours,
                f"{site} preflight throughput projection exceeds approved resource envelope")
        first = posterior.evaluate_sampling_batch(z[:2])
        second = posterior.evaluate_sampling_batch(z[:2])
        same_vector_deltas = []
        cancellation_residuals = []
        for index, (a, b) in enumerate(zip(first, second)):
            fields = ("log_prior", "log_likelihood_gpp", "log_likelihood_sr",
                      "log_likelihood_cn", "log_posterior")
            deltas = {field: abs(float(getattr(a.physical, field)) -
                                 float(getattr(b.physical, field))) for field in fields}
            deltas["log_abs_det_jacobian"] = abs(float(a.log_abs_det_jacobian) -
                                                  float(b.log_abs_det_jacobian))
            deltas["log_sampling_posterior"] = abs(float(a.log_sampling_posterior) -
                                                    float(b.log_sampling_posterior))
            same_vector_deltas.append(deltas)
            require(all(value == 0.0 for value in deltas.values()), "same-vector target non-determinism")
            require(a.physical.evaluation_error is None and np.isfinite(a.log_sampling_posterior), "new target invalid")
            components = a.physical.log_prior + a.physical.log_likelihood_gpp + a.physical.log_likelihood_sr + a.physical.log_likelihood_cn
            require(abs(a.physical.log_posterior - components) <= 1e-10, "component sum")
            require(abs(a.log_sampling_posterior - a.physical.log_posterior - a.log_abs_det_jacobian) <= 1e-9, "Jacobian identity")
            stable_z = float(np.sum(-np.logaddexp(0.0, -z[index]) -
                                    np.logaddexp(0.0, z[index])))
            cancellation = abs(float(a.physical.log_prior) +
                               float(a.log_abs_det_jacobian) - stable_z)
            cancellation_residuals.append(cancellation)
            require(cancellation <= 1e-9, "stable-z prior/Jacobian cancellation")
        site_result = {"target_sha256": target_sha, "gpp_days": posterior.gpp_operator.count,
                       "sr_days": posterior.sr_operator.count, "moves": {},
                       "warm_candidate_batch16_seconds": warm_candidate_times,
                       "warm_sampling_batch32_seconds": warm_sampler_times,
                       "same_vector_absolute_deltas": same_vector_deltas,
                       "stable_z_cancellation_residuals": cancellation_residuals,
                       "projected_preparation_hours": projected_preparation_hours,
                       "projected_chain_hours": projected_chain_hours,
                       "throughput_measurement_sha256": sha256_file(attempt_root / site / "throughput_measurement.json")}
        for move in (*MOVES, "SN_PREFLIGHT"):
            fixture = attempt_root / site / move
            fixture.mkdir(parents=True, exist_ok=False)
            coords_path = fixture / "coordinates.npz"
            write_npz_exclusive(coords_path, sampler=z, physical=physical)
            identity = sampler_identity(site, frozen, target_sha, coords_path,
                                        sha256_file(coords_path), sha256_file(coords_path),
                                        840000 + (0 if site == "ABBY" else 100) +
                                        ((*MOVES, "SN_PREFLIGHT").index(move)),
                                        move, f"iter008_preflight_{site.lower()}_{move}", source_manifest)
            full = fixture / "full"
            split = fixture / "split"
            full_steps = 2 if move == "SN_PREFLIGHT" else 8
            split_steps = full_steps // 2
            run_sampler_block(posterior=posterior, initial_sampler_coordinates=z,
                              run_directory=full, identity=identity, target_iteration=full_steps,
                              checkpoint_interval=split_steps, move_id=move)
            run_sampler_block(posterior=posterior, initial_sampler_coordinates=z,
                              run_directory=split, identity=identity, target_iteration=split_steps,
                              checkpoint_interval=split_steps, move_id=move)
            run_sampler_block(posterior=posterior, initial_sampler_coordinates=z,
                              run_directory=split, identity=identity, target_iteration=full_steps,
                              checkpoint_interval=split_steps, resume=True, move_id=move)
            a = emcee.backends.HDFBackend(str(full / "active_backend.h5"), read_only=True)
            b = emcee.backends.HDFBackend(str(split / "active_backend.h5"), read_only=True)
            require(np.array_equal(a.get_chain(), b.get_chain()) and
                    np.array_equal(a.get_log_prob(), b.get_log_prob()) and
                    np.array_equal(a.get_blobs(), b.get_blobs()) and
                    np.array_equal(a.accepted, b.accepted) and
                    random_state_equal(a.get_last_sample().random_state, b.get_last_sample().random_state),
                    f"{site} {move} restart parity")
            audit_full = [json.loads(line) for line in (full / "proposal_ledger.jsonl").read_text().splitlines() if line]
            audit_split = [json.loads(line) for line in (split / "proposal_ledger.jsonl").read_text().splitlines() if line]
            require(audit_full == audit_split, f"{site} {move} logical audit restart parity")
            transitions = {name: [row for row in audit_full if row.get("transition") == name]
                           for name in ("generated", "examined", "completed", "failed", "unexamined")}
            observed_moves = {row["move"] for row in transitions["completed"]}
            allowed_moves = ({"StretchMove"} if move == "M2" else
                             {"DESnookerMove"} if move == "SN_PREFLIGHT" else
                             {"DEMove", "DESnookerMove"})
            require(all(len(transitions[name]) == full_steps * 64 for name in ("generated", "examined", "completed")) and
                    not transitions["failed"] and not transitions["unexamined"] and
                    observed_moves <= allowed_moves and
                    (move != "M1" or "DEMove" in observed_moves) and
                    (move not in ("M2", "SN_PREFLIGHT") or observed_moves == allowed_moves) and
                    len([row for row in audit_full if row.get("schema") == "mcmc-iter006-retained-state-v1"]) == (full_steps + 1) * 64,
                    f"{site} {move} proposal audit accounting")
            site_result["moves"][move] = {"result": "pass", "proposals_per_path": full_steps * 64,
                                            "observed_move_labels": sorted(observed_moves),
                                            "full_backend_sha256": sha256_file(full / "active_backend.h5"),
                                            "split_backend_sha256": sha256_file(split / "active_backend.h5")}
        result["sites"][site] = site_result
    result["peak_rss_gib"] = float(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss) / 1024**2
    result["runtime_size_bytes"] = directory_size_bytes(root)
    history_root = Path("/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter006_sampler_boundary_diagnostics/chains")
    measured_128 = {site: directory_size_bytes(history_root / site / "pilot") for site in cfg["sites"]}
    projected_screen_bytes = 60 * 4 * max(measured_128.values())
    projected_with_headroom = int(projected_screen_bytes * 1.5)
    result["historical_128_step_chain_bytes"] = measured_128
    result["projected_60_chain_bytes"] = projected_screen_bytes
    result["projected_with_preparation_diagnostics_and_retries_bytes"] = projected_with_headroom
    require(result["peak_rss_gib"] <= 16.0 and
            projected_with_headroom <= cfg["storage_cap_bytes"] and
            result["runtime_size_bytes"] + projected_with_headroom <= cfg["storage_cap_bytes"],
            "preflight memory/storage projection exceeds approved envelope")
    require(result["runtime_size_bytes"] < cfg["storage_cap_bytes"], "preflight storage cap")
    write_json_exclusive(attempt_root / "preflight_report.json", result)
    publish_selector(root / "preflight" / "preflight_report.json", {
        "schema": "mcmc-iter008-preflight-approval-v1", "result": "pass",
        "attempt": attempt, "report_sha256": sha256_file(attempt_root / "preflight_report.json")})
    print("MCMC_ITER008_PREFLIGHT_PASS", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("preflight", "prepare", "sample"))
    parser.add_argument("--site", choices=("ABBY", "JERC"))
    parser.add_argument("--task-id", type=int)
    parser.add_argument("--attempt", type=int, default=1)
    args = parser.parse_args()
    if args.mode == "preflight":
        require(args.site is None and args.task_id is None, "preflight arguments")
        preflight(args.attempt)
    elif args.mode == "prepare":
        require(args.site is not None and args.task_id is None, "prepare arguments")
        prepare_site(args.site, args.attempt)
    else:
        require(args.site is not None and args.task_id is not None, "sample arguments")
        sample(args.site, args.task_id, args.attempt)


if __name__ == "__main__":
    main()
