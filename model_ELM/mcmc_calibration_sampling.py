"""Configuration-driven production M3 sampling and exact target/restart fixtures."""
from __future__ import annotations

import json
import math
import time
from pathlib import Path
from typing import Any

import emcee
import numpy as np

from .mcmc_calibration_config import REPO, build_posterior
from .mcmc_calibration_initialization import write_json_exclusive
from .mcmc_prior import Prior18
from .mcmc_three_stage_artifacts import sha256_file
from .mcmc_three_stage_likelihood import FixedLikelihoodTarget
from .mcmc_three_stage_sampler import (
    finalize_sampler_run, random_state_equal, run_sampler_block,
)


def _read(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("calibration artifact is not a JSON object")
    return value


def load_target_and_population(config: dict[str, Any], site: str, target_slot: int,
                               population_id: int) -> tuple[FixedLikelihoodTarget, Path, np.ndarray, dict]:
    if (site not in config["sites"] or target_slot not in (0, 1)
            or not 0 <= population_id < config["populations"]):
        raise ValueError("site, target, or population is outside approved scope")
    root = Path(config["runtime_root"]) / "initialization" / site
    summary_path = root / "initialization.json"
    summary = _read(summary_path)
    route_path = root / "routing.json"
    if summary["routing_sha256"] != sha256_file(route_path):
        raise ValueError("routing artifact changed after initialization")
    route = _read(route_path)
    expected_run_kind = config.get("run_kind", "historical_ppe1_production")
    if (expected_run_kind == "integration_validation_fixture"
            and (summary.get("run_kind") != expected_run_kind
                 or route.get("run_kind") != expected_run_kind
                 or route.get("source_config_sha256") != config.get("_validated_source_sha256"))):
        raise ValueError("initialization fixture identity mismatch")
    target_id = route["target_ids"][target_slot]
    if (target_slot == 0 and target_id not in ("L0", "L1")) or (target_slot == 1 and target_id != "W8"):
        raise ValueError("production target slot does not match frozen route")
    target_path = root / f"target_{target_id}.json"
    payload = _read(target_path)
    if (payload["routing_sha256"] != sha256_file(route_path)
            or payload["source_config_sha256"] != route["source_config_sha256"]):
        raise ValueError("immutable target source identity mismatch")
    if expected_run_kind == "integration_validation_fixture" \
            and payload.get("run_kind") != expected_run_kind:
        raise ValueError("target fixture label mismatch")
    identity = payload["likelihood_target"]
    target = FixedLikelihoodTarget(target_id, identity["gpp_rho"], identity["sr_rho"])
    if target.identity() != identity:
        raise ValueError("immutable target definition mismatch")
    if len(summary.get("populations", ())) != config["populations"]:
        raise ValueError("configured population inventory mismatch")
    population = summary["populations"][population_id]
    population_path = Path(population["path"])
    if population["sha256"] != sha256_file(population_path):
        raise ValueError("population payload identity mismatch")
    with np.load(population_path, allow_pickle=False) as values:
        sampler = np.asarray(values["sampler"], dtype=np.float64)
        physical = np.asarray(values["physical"], dtype=np.float64)
        if expected_run_kind == "integration_validation_fixture" and (
            str(values["run_kind"]) != expected_run_kind
            or str(values["source_config_sha256"]) != config["_validated_source_sha256"]
        ):
            raise ValueError("population fixture label mismatch")
    if (sampler.shape != (config["walkers"], 18)
            or physical.shape != (config["walkers"], 18)
            or not np.all(np.isfinite(sampler))):
        raise ValueError("population coordinates are invalid")
    return target, population_path, sampler, {"summary": summary, "route": route,
                                               "target_path": target_path,
                                               "physical": physical}


def sampler_identity(config: dict[str, Any], *, site: str, target: FixedLikelihoodTarget,
                     target_path: Path, population_path: Path, summary_path: Path,
                     seed: int, run_id: str, chain_role: str, threads: int) -> dict[str, Any]:
    if threads not in (1, 2, 4):
        raise ValueError("unapproved production thread setting")
    prior = Prior18.from_directory("ppe1", config["_scientific"]["ppe1_root"])
    gamma = 0.5 * 2.38 / math.sqrt(36.0)
    package_manifest = Path(config["runtime_root"]) / "submitted/source.sha256"
    return {
        "run_id": run_id, "site": site, "chain_role": chain_role,
        "prior_id": "ppe1", "parameter_names": list(prior.names),
        "posterior_target_sha256": sha256_file(target_path),
        "pool_sha256": sha256_file(summary_path),
        "walker_sha256": sha256_file(population_path),
        "walker_coordinates_sha256": sha256_file(population_path),
        "emcee_version": emcee.__version__,
        "move_configuration": {
            "DEMove": {"weight": .5, "sigma": 1e-5, "gamma0": gamma},
            "DESnookerMove": {"weight": .5, "gammas": 1.7,
                              "implementation": "repository_corrected_upstream_946e6642"},
        },
        "seed": seed, "nwalkers": 64, "ndim": 18,
        "coordinate_system_id": "ppe1_prior_unit_logit_boundary_v2",
        "geometry_source_sha256": sha256_file(REPO / "model_ELM/mcmc_three_stage_sampler_geometry.py"),
        "sampler_source_sha256": sha256_file(REPO / "model_ELM/mcmc_three_stage_sampler.py"),
        "posterior_source_sha256": sha256_file(REPO / "model_ELM/mcmc_three_stage_posterior.py"),
        "corrected_move_source_sha256": sha256_file(REPO / "model_ELM/mcmc_corrected_de_snooker.py"),
        "numerical_policy_sha256": sha256_file(REPO / "development/mcmc_optimization/slurm/iter006/numerical_policy.json"),
        "execution_checksum_manifest_sha256": sha256_file(package_manifest),
        "release_manifest_sha256": config["_scientific"]["surrogate_release_manifest_sha256"],
        "population_path": str(population_path), "likelihood_target_id": target.target_id,
        "numerical_library_threads": threads,
    }


def validate_chain(run: Path, posterior: Any, *, steps: int, target: FixedLikelihoodTarget,
                   walkers: int = 64) -> dict[str, Any]:
    backend = emcee.backends.HDFBackend(str(run / "active_backend.h5"), read_only=True)
    if backend.iteration != steps or backend.shape != (walkers, 18):
        raise RuntimeError("calibration backend has incorrect step/walker geometry")
    chain = backend.get_chain()
    probability = backend.get_log_prob()
    blobs = backend.get_blobs()
    if not np.all(np.isfinite(chain)) or not np.all(np.isfinite(probability)):
        raise RuntimeError("calibration chain contains nonfinite retained coordinates or scores")
    if not all(np.all(np.isfinite(blobs[name])) for name in (
            "log_physical_posterior", "log_prior", "log_likelihood_gpp",
            "log_likelihood_sr", "log_likelihood_cn", "log_abs_det_jacobian")):
        raise RuntimeError("calibration chain contains nonfinite component scores")
    physical = posterior.sampling_geometry.sampler_to_physical(chain.reshape(-1, 18))
    if not np.all(posterior.prior.support_mask(physical)):
        raise RuntimeError("calibration retained state violates configured physical support")
    components = (blobs["log_prior"] + blobs["log_likelihood_gpp"]
                  + blobs["log_likelihood_sr"] + blobs["log_likelihood_cn"])
    if (np.max(np.abs(blobs["log_physical_posterior"] - components)) > 1e-9
            or np.max(np.abs(probability - components - blobs["log_abs_det_jacobian"])) > 1e-9):
        raise RuntimeError("calibration component sum or Jacobian identity failed")
    completed = accepted = 0
    with (run / "proposal_ledger.jsonl").open(encoding="utf-8") as stream:
        for line in stream:
            if '"transition": "completed"' in line:
                completed += 1
                accepted += bool(json.loads(line)["accepted"])
    if completed != steps * walkers:
        raise RuntimeError("calibration ledger is incomplete")
    moved = int(np.sum(np.any(np.any(chain[1:] != chain[:-1], axis=2), axis=0)))
    return {"steps": steps, "walkers": walkers, "proposals": completed,
            "accepted_proposals": accepted, "moved_walkers": moved,
            "zero_movement": moved == 0,
            "target": target.identity(),
            "finite_retained_states": int(chain.shape[0] * chain.shape[1])}


def sample_production(config: dict[str, Any], *, site: str, task: int,
                      threads: int, attempt: int = 1) -> dict[str, Any]:
    if config.get("run_kind") == "integration_validation_fixture":
        raise ValueError("integration fixture cannot enter production sampling")
    if not 0 <= task < 12 or not 1 <= attempt <= 2:
        raise ValueError("production task or attempt outside contract")
    target_slot, population_id = divmod(task, 6)
    target, population_path, initial, metadata = load_target_and_population(
        config, site, target_slot, population_id)
    selected_threads = _read(Path(config["runtime_root"]) / "validation"
                             / "thread_selection_v2" / site / "selected_threads.json")
    if selected_threads["threads"] != threads:
        raise ValueError("production thread setting differs from preflight selection")
    posterior = build_posterior(config, site, target)
    if not np.all(posterior.prior.support_mask(metadata["physical"])):
        raise ValueError("starting physical population is outside PPE1 support")
    site_index = config["site_indices"][site]
    seed = config["sampler_seed_base"] + 1000 * site_index + 100 * target_slot + population_id
    run_id = f"iter012_{site.lower()}_{target.target_id.lower()}_p{population_id}_attempt_{attempt:03d}"
    identity = sampler_identity(
        config, site=site, target=target, target_path=metadata["target_path"],
        population_path=population_path,
        summary_path=Path(config["runtime_root"]) / "initialization" / site / "initialization.json",
        seed=seed, run_id=run_id, chain_role="iter012_production",
        threads=threads)
    run = (Path(config["runtime_root"]) / "runs" / site / target.target_id
           / f"population_{population_id}" / f"attempt_{attempt:03d}")
    for checkpoint in (512, 1024, 1536, 2048):
        run_sampler_block(posterior=posterior, initial_sampler_coordinates=initial,
                          run_directory=run, identity=identity,
                          target_iteration=checkpoint, checkpoint_interval=512,
                          resume=checkpoint != 512, move_id="M3")
    report = validate_chain(run, posterior, steps=2048, target=target)
    final = finalize_sampler_run(run, decision="iter012_production_complete")
    report.update({"site": site, "task": task, "target_slot": target_slot,
                   "population_id": population_id, "seed": seed, "attempt": attempt,
                   "threads": threads, "completed": final})
    write_json_exclusive(run / "sample_report.json", report)
    return report


def fixture_sampler_identity(config: dict[str, Any], *, site: str,
                             target: FixedLikelihoodTarget, target_path: Path,
                             population_path: Path, summary_path: Path,
                             target_slot: int, population_id: int,
                             threads: int, source_manifest: Path) -> dict[str, Any]:
    """Bind one bounded PPE2 fixture to every scientific and execution identity."""
    if (config.get("run_kind") != "integration_validation_fixture"
            or threads != config["cpus_per_task"]):
        raise ValueError("fixture run kind or numerical-library threads differ from contract")
    if not (0 <= target_slot < 2 and 0 <= population_id < config["populations"]):
        raise ValueError("fixture target or population outside contract")
    prior = Prior18.from_directory(config["prior"]["prior_id"],
                                   config["prior"]["design_root"])
    submitted_root = (Path(config["runtime_root"]) / "submitted").resolve()
    package_manifest = source_manifest.resolve()
    if not package_manifest.is_relative_to(submitted_root) or not package_manifest.is_file():
        raise ValueError("fixture submitted source manifest is missing or outside run root")
    gamma = 0.5 * 2.38 / math.sqrt(2.0 * len(prior.names))
    site_index = config["site_indices"][site]
    return {
        "run_id": (f"iter014_{site.lower()}_{target.target_id.lower()}_"
                   f"p{population_id}_fixture"),
        "site": site, "chain_role": "iter014_integration_validation_fixture",
        "run_kind": config["run_kind"],
        "scientific_configuration_sha256": config["_validated_source_sha256"],
        "prior_id": prior.prior_id, "parameter_names": list(prior.names),
        "posterior_target_sha256": sha256_file(target_path),
        "pool_sha256": sha256_file(summary_path),
        "walker_sha256": sha256_file(population_path),
        "walker_coordinates_sha256": sha256_file(population_path),
        "emcee_version": emcee.__version__,
        "move_configuration": {
            "DEMove": {"weight": 0.5, "sigma": 1e-5, "gamma0": gamma},
            "DESnookerMove": {"weight": 0.5, "gammas": 1.7,
                              "implementation": "repository_corrected_upstream_946e6642"},
        },
        "seed": (config["sampler_seed_base"] + 1000 * site_index
                 + 100 * target_slot + population_id),
        "nwalkers": config["walkers"], "ndim": len(prior.names),
        "coordinate_system_id": config["coordinate"]["coordinate_system_id"],
        "boundary_event_policy": True,
        "geometry_source_sha256": sha256_file(REPO / "model_ELM/mcmc_ppe2_sampler_geometry.py"),
        "sampler_source_sha256": sha256_file(REPO / "model_ELM/mcmc_three_stage_sampler.py"),
        "posterior_source_sha256": sha256_file(REPO / "model_ELM/mcmc_three_stage_posterior.py"),
        "corrected_move_source_sha256": sha256_file(REPO / "model_ELM/mcmc_corrected_de_snooker.py"),
        "numerical_policy_sha256": config["coordinate"]["numerical_policy_sha256"],
        "execution_checksum_manifest_sha256": sha256_file(package_manifest),
        "release_manifest_sha256": config["surrogate"]["release_manifest_sha256"],
        "inference_implementation_id": config["surrogate"]["implementation_id"],
        "inference_adapter_source_sha256": sha256_file(
            REPO / "model_ELM/mcmc_general_coupled_adapter.py"),
        "observation_release_id": config["observation"]["release_id"],
        "observation_manifest_sha256": config["observation"]["release_manifest_sha256"],
        "population_path": str(population_path),
        "likelihood_target_id": target.target_id,
        "numerical_library_threads": threads,
    }


def _reject_incompatible_restarts(*, posterior: Any, initial: np.ndarray,
                                  run: Path, identity: dict[str, Any]) -> list[str]:
    """Prove incompatible scientific identities fail before any proposal."""
    backend_path = run / "active_backend.h5"
    ledger_path = run / "proposal_ledger.jsonl"
    before_step = emcee.backends.HDFBackend(str(backend_path), read_only=True).iteration
    before_ledger = sha256_file(ledger_path)
    cases = {
        "prior": {"prior_id": "incompatible_prior"},
        "coordinate": {"coordinate_system_id": "incompatible_coordinate"},
        "surrogate": {"release_manifest_sha256": "0" * 64},
        "inference_implementation": {"inference_implementation_id": "incompatible_inference"},
        "observation": {"observation_manifest_sha256": "0" * 64},
        "site": {"site": "incompatible_site"},
        "target": {"likelihood_target_id": "incompatible_target"},
        "scientific_configuration": {"scientific_configuration_sha256": "0" * 64},
    }
    rejected = []
    for label, change in cases.items():
        changed = {**identity, **change}
        try:
            run_sampler_block(posterior=posterior, initial_sampler_coordinates=initial,
                              run_directory=run, identity=changed, target_iteration=8,
                              checkpoint_interval=4, resume=True, move_id="M3")
        except ValueError:
            pass
        else:
            raise RuntimeError(f"incompatible {label} restart was accepted")
        if (emcee.backends.HDFBackend(str(backend_path), read_only=True).iteration != before_step
                or sha256_file(ledger_path) != before_ledger):
            raise RuntimeError(f"incompatible {label} restart changed proposal state")
        rejected.append(label)
    return rejected


def sample_integration_fixture(config: dict[str, Any], *, site: str, task: int,
                               threads: int, source_manifest: Path,
                               attempt: int = 1) -> dict[str, Any]:
    """Run one of the sixteen approved full and exact-restart M3 pairs."""
    if (config.get("run_kind") != "integration_validation_fixture" or not 0 <= task < 4
            or not 1 <= attempt <= config["shared_retry_submissions"] + 1):
        raise ValueError("sampling task is outside Iter014 fixture scope")
    target_slot, population_id = divmod(task, config["populations"])
    target, population_path, initial, metadata = load_target_and_population(
        config, site, target_slot, population_id)
    posterior = build_posterior(config, site, target)
    if not np.all(posterior.prior.support_mask(metadata["physical"])):
        raise ValueError("fixture starting population violates physical prior support")
    summary_path = Path(config["runtime_root"]) / "initialization" / site / "initialization.json"
    identity = fixture_sampler_identity(
        config, site=site, target=target, target_path=metadata["target_path"],
        population_path=population_path, summary_path=summary_path,
        target_slot=target_slot, population_id=population_id, threads=threads,
        source_manifest=source_manifest)
    root = (Path(config["runtime_root"]) / "fixtures" / site / target.target_id
            / f"population_{population_id}" / f"attempt_{attempt:03d}")
    full, split = root / "uninterrupted", root / "restart"
    full_start = time.perf_counter()
    run_sampler_block(posterior=posterior, initial_sampler_coordinates=initial,
                      run_directory=full, identity=identity, target_iteration=8,
                      checkpoint_interval=4, move_id="M3")
    full_elapsed = time.perf_counter() - full_start
    split_start = time.perf_counter()
    run_sampler_block(posterior=posterior, initial_sampler_coordinates=initial,
                      run_directory=split, identity=identity, target_iteration=4,
                      checkpoint_interval=4, move_id="M3")
    rejected = _reject_incompatible_restarts(
        posterior=posterior, initial=initial, run=split, identity=identity)
    run_sampler_block(posterior=posterior, initial_sampler_coordinates=initial,
                      run_directory=split, identity=identity, target_iteration=8,
                      checkpoint_interval=4, resume=True, move_id="M3")
    split_elapsed = time.perf_counter() - split_start
    if not all(math.isfinite(value) and value > 0 for value in (full_elapsed, split_elapsed)):
        raise RuntimeError("fixture sampler elapsed time is invalid")
    comparison = compare_restart(full, split)
    full_report = validate_chain(full, posterior, steps=8, target=target,
                                 walkers=config["walkers"])
    split_report = validate_chain(split, posterior, steps=8, target=target,
                                  walkers=config["walkers"])
    if full_report["proposals"] + split_report["proposals"] != 1024:
        raise RuntimeError("fixture proposal accounting differs from approved pair")
    full_close = finalize_sampler_run(full, decision="iter014_validation_fixture_complete")
    split_close = finalize_sampler_run(split, decision="iter014_validation_fixture_replay_complete")
    report = {
        "schema": "iter014-m3-restart-fixture-v1", "run_kind": config["run_kind"],
        "site": site, "task": task, "attempt": attempt, "target_slot": target_slot,
        "population_id": population_id, "target": target.identity(),
        "seed": identity["seed"], "threads": threads,
        "scientific_configuration_sha256": config["_validated_source_sha256"],
        "identity_rejections": rejected, "comparison": comparison,
        "uninterrupted": full_report, "restart": split_report,
        "fixture_proposals": 1024,
        "proposal_timing": {
            "measurement": "walltime_including_checkpoint_io_and_restart_identity_rejections",
            "uninterrupted_seconds": full_elapsed,
            "restart_replay_seconds": split_elapsed,
            "uninterrupted_proposals_per_second": full_report["proposals"] / full_elapsed,
            "restart_replay_proposals_per_second": split_report["proposals"] / split_elapsed,
        },
        "nonproposal_startup_surrogate_evaluations": 2 * config["walkers"],
        "completed": {"uninterrupted": full_close, "restart": split_close},
    }
    write_json_exclusive(root / "fixture_report.json", report)
    return report


def compare_restart(full: Path, split: Path) -> dict[str, Any]:
    left = emcee.backends.HDFBackend(str(full / "active_backend.h5"), read_only=True)
    right = emcee.backends.HDFBackend(str(split / "active_backend.h5"), read_only=True)
    if left.iteration != 8 or right.iteration != 8:
        raise RuntimeError("restart fixture has incorrect step count")
    for method in ("get_chain", "get_log_prob", "get_blobs"):
        if not np.array_equal(getattr(left, method)(), getattr(right, method)()):
            raise RuntimeError(f"restart fixture differs in {method}")
    if not random_state_equal(left.get_last_sample().random_state,
                              right.get_last_sample().random_state):
        raise RuntimeError("restart fixture RNG state differs")
    if sha256_file(full / "proposal_ledger.jsonl") != sha256_file(split / "proposal_ledger.jsonl"):
        raise RuntimeError("restart fixture proposal ledger differs")
    return {"steps": 8, "walkers": 64, "proposals_per_path": 512,
            "ledger_sha256": sha256_file(full / "proposal_ledger.jsonl")}


def validate_target_restart(config: dict[str, Any], *, site: str, threads: int) -> dict[str, Any]:
    selected_threads = _read(Path(config["runtime_root"]) / "validation"
                             / "thread_selection_v2" / site / "selected_threads.json")
    if selected_threads["threads"] != threads:
        raise ValueError("restart thread setting differs from selected production setting")
    results = {}
    for target_slot in (0, 1):
        target, population_path, initial, metadata = load_target_and_population(config, site, target_slot, 0)
        posterior = build_posterior(config, site, target)
        seed = 124000 + 1000 * config["site_indices"][site] + 100 * target_slot
        run_id = f"iter012_{site.lower()}_{target.target_id.lower()}_restart_fixture"
        identity = sampler_identity(
            config, site=site, target=target, target_path=metadata["target_path"],
            population_path=population_path,
            summary_path=Path(config["runtime_root"]) / "initialization" / site / "initialization.json",
            seed=seed, run_id=run_id, chain_role="iter012_restart_fixture", threads=threads)
        root = Path(config["runtime_root"]) / "validation" / site / target.target_id
        full, split = root / "uninterrupted", root / "restart"
        run_sampler_block(posterior=posterior, initial_sampler_coordinates=initial,
                          run_directory=full, identity=identity, target_iteration=8,
                          checkpoint_interval=4, move_id="M3")
        run_sampler_block(posterior=posterior, initial_sampler_coordinates=initial,
                          run_directory=split, identity=identity, target_iteration=4,
                          checkpoint_interval=4, move_id="M3")
        run_sampler_block(posterior=posterior, initial_sampler_coordinates=initial,
                          run_directory=split, identity=identity, target_iteration=8,
                          checkpoint_interval=4, resume=True, move_id="M3")
        results[target.target_id] = compare_restart(full, split)
        wrong_slot = 1 - target_slot
        wrong_id = load_target_and_population(config, site, wrong_slot, 0)[3]["target_path"]
        wrong_identity = dict(identity)
        wrong_identity["posterior_target_sha256"] = sha256_file(wrong_id)
        try:
            run_sampler_block(posterior=posterior, initial_sampler_coordinates=initial,
                              run_directory=full, identity=wrong_identity,
                              target_iteration=9, checkpoint_interval=4,
                              resume=True, move_id="M3")
        except ValueError as exc:
            if "identity mismatch" not in str(exc):
                raise
        else:
            raise RuntimeError("cross-target resume was accepted")
    return {"site": site, "threads": threads, "targets": results,
            "fixture_proposals": 2048}
