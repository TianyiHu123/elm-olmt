"""Configuration-driven production M3 sampling and exact target/restart fixtures."""
from __future__ import annotations

import json
import math
import os
import resource
import time
from pathlib import Path
from typing import Any

import emcee
import numpy as np
from threadpoolctl import threadpool_info, threadpool_limits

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


def submitted_package_identity(config: dict[str, Any], source_manifest: Path) -> dict[str, str]:
    """Bind the reviewed source list and exact submitted execution package."""
    submitted = (Path(config["runtime_root"]) / "submitted").resolve()
    source = source_manifest.resolve()
    package = source.with_name("package.sha256")
    if (not source.is_file() or not source.is_relative_to(submitted)
            or source.parent == submitted or not package.is_file()
            or not package.is_relative_to(submitted)):
        raise ValueError("execution source/package manifests are outside submitted package")
    return {
        "execution_checksum_manifest_path": str(source),
        "execution_checksum_manifest_sha256": sha256_file(source),
        "execution_package_manifest_path": str(package),
        "execution_package_manifest_sha256": sha256_file(package),
        "execution_package_id": source.parent.name,
    }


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
    configured = config.get("schema") == "mcmc-calibration-scientific-config-v2"
    if configured:
        expected_sha = config["_validated_source_sha256"]
        if (summary.get("site") != site or route.get("site") != site
                or summary.get("run_kind") != expected_run_kind
                or route.get("run_kind") != expected_run_kind
                or route.get("source_config_sha256") != expected_sha
                or summary.get("source_config_sha256", expected_sha) != expected_sha
                or summary.get("sobol_prediction_sha256")
                   != sha256_file(root / "sobol_predictions.npz")
                or summary.get("score_cache_sha256")
                   != sha256_file(root / "target_scores.npz")
                or route.get("sobol_prediction_sha256")
                   != summary["sobol_prediction_sha256"]
                or summary.get("target_ids") != route.get("target_ids")):
            raise ValueError("initialization scientific/run identity mismatch")
        if expected_run_kind == "production":
            origin_path = Path(summary.get("source_manifest_path") or "")
            package_path = Path(summary.get("package_manifest_path") or "")
            if (not origin_path.is_file()
                    or not origin_path.resolve().is_relative_to(
                        (Path(config["runtime_root"]) / "submitted").resolve())
                    or summary.get("source_manifest_sha256")
                       != sha256_file(origin_path)
                    or route.get("source_manifest_sha256")
                       != summary["source_manifest_sha256"]
                    or route.get("source_manifest_path")
                       != summary["source_manifest_path"]
                    or not package_path.is_file()
                    or package_path != origin_path.with_name("package.sha256")
                    or summary.get("package_manifest_sha256")
                       != sha256_file(package_path)
                    or route.get("package_manifest_sha256")
                       != summary["package_manifest_sha256"]
                    or route.get("package_manifest_path")
                       != summary["package_manifest_path"]):
                raise ValueError("initialization submitted-source manifest mismatch")
    target_id = route["target_ids"][target_slot]
    if (target_slot == 0 and target_id not in ("L0", "L1")) or (target_slot == 1 and target_id != "W8"):
        raise ValueError("production target slot does not match frozen route")
    target_path = root / f"target_{target_id}.json"
    payload = _read(target_path)
    if (payload["routing_sha256"] != sha256_file(route_path)
            or payload["source_config_sha256"] != route["source_config_sha256"]):
        raise ValueError("immutable target source identity mismatch")
    if configured and (payload.get("run_kind") != expected_run_kind
                       or payload.get("source_config_sha256") != expected_sha
                       or (expected_run_kind == "production" and
                           payload.get("source_manifest_sha256")
                           != summary["source_manifest_sha256"])
                       or (expected_run_kind == "production" and
                           payload.get("package_manifest_sha256")
                           != summary["package_manifest_sha256"])
                       or payload.get("score_cache_sha256")
                       != summary["score_cache_sha256"]
                       or payload.get("site") != site):
        raise ValueError("target scientific/run identity mismatch")
    identity = payload["likelihood_target"]
    target = FixedLikelihoodTarget(target_id, identity["gpp_rho"], identity["sr_rho"])
    if target.identity() != identity:
        raise ValueError("immutable target definition mismatch")
    if len(summary.get("populations", ())) != config["populations"]:
        raise ValueError("configured population inventory mismatch")
    population = summary["populations"][population_id]
    population_path = Path(population["path"])
    if configured and (population.get("population_id") != population_id
                       or not population_path.resolve().is_relative_to(root.resolve())):
        raise ValueError("population path or index is outside configured initialization")
    if population["sha256"] != sha256_file(population_path):
        raise ValueError("population payload identity mismatch")
    with np.load(population_path, allow_pickle=False) as values:
        sampler = np.asarray(values["sampler"], dtype=np.float64)
        physical = np.asarray(values["physical"], dtype=np.float64)
        if configured and (
            str(values["run_kind"]) != expected_run_kind
            or str(values["source_config_sha256"]) != config["_validated_source_sha256"]
            or (expected_run_kind == "production" and
                str(values["source_manifest_sha256"])
                != summary["source_manifest_sha256"])
            or (expected_run_kind == "production" and
                str(values["package_manifest_sha256"])
                != summary["package_manifest_sha256"])
        ):
            raise ValueError("population scientific/run identity mismatch")
    if (sampler.shape != (config["walkers"], 18)
            or physical.shape != (config["walkers"], 18)
            or not np.all(np.isfinite(sampler))):
        raise ValueError("population coordinates are invalid")
    return target, population_path, sampler, {"summary": summary, "route": route,
                                               "target_path": target_path,
                                               "physical": physical}


def sampler_identity(config: dict[str, Any], *, site: str, target: FixedLikelihoodTarget,
                     target_path: Path, population_path: Path, summary_path: Path,
                     seed: int, run_id: str, chain_role: str, threads: int,
                     source_manifest: Path | None = None,
                     run_kind: str | None = None,
                     target_slot: int | None = None,
                     population_id: int | None = None) -> dict[str, Any]:
    if config.get("schema") == "mcmc-calibration-scientific-config-v2":
        return _configured_sampler_identity(
            config, site=site, target=target, target_path=target_path,
            population_path=population_path, summary_path=summary_path,
            seed=seed, run_id=run_id, chain_role=chain_role, threads=threads,
            source_manifest=source_manifest, run_kind=run_kind,
            target_slot=target_slot, population_id=population_id)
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
                      threads: int, attempt: int = 1,
                      source_manifest: Path | None = None) -> dict[str, Any]:
    if config.get("schema") == "mcmc-calibration-scientific-config-v2":
        return _sample_configured_production(
            config, site=site, task=task, threads=threads,
            attempt=attempt, source_manifest=source_manifest)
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


def _verified_threads(config: dict[str, Any], threads: int) -> list[dict[str, Any]]:
    if threads != config["numerical_library_threads"]:
        raise ValueError("numerical-library threads differ from approved configuration")
    names = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
             "NUMEXPR_NUM_THREADS")
    if any(os.environ.get(name) != str(threads) for name in names):
        raise ValueError("numerical-library thread environment differs from configuration")
    pools = threadpool_info()
    if not pools or any(pool.get("num_threads") != threads for pool in pools):
        raise RuntimeError("actual numerical-library thread pool differs from configuration")
    return pools


def _configured_sampler_identity(
    config: dict[str, Any], *, site: str, target: FixedLikelihoodTarget,
    target_path: Path, population_path: Path, summary_path: Path,
    seed: int, run_id: str, chain_role: str, threads: int,
    source_manifest: Path | None, run_kind: str | None,
    target_slot: int | None, population_id: int | None,
) -> dict[str, Any]:
    if (run_kind not in ("production", "production_validation")
            or target_slot not in (0, 1)
            or population_id is None
            or not 0 <= population_id < config["populations"]
            or site not in config["sites"]
            or threads != config["numerical_library_threads"]):
        raise ValueError("configured sampler identity is outside approved scope")
    if source_manifest is None:
        raise ValueError("configured sampler requires submitted source manifest")
    package_identity = submitted_package_identity(config, source_manifest)
    prior = Prior18.from_directory(config["prior"]["prior_id"],
                                   config["prior"]["design_root"])
    summary = _read(summary_path)
    gamma = 0.5 * 2.38 / math.sqrt(2.0 * len(prior.names))
    return {
        "run_id": run_id, "site": site, "site_index": config["site_indices"][site],
        "iteration_id": config["iteration_id"],
        "production_authority_id": config["production_authority_id"],
        "chain_role": chain_role, "run_kind": run_kind,
        "scientific_configuration_sha256": config["_validated_source_sha256"],
        "prior_id": prior.prior_id, "parameter_names": list(prior.names),
        "posterior_target_sha256": sha256_file(target_path),
        "pool_sha256": sha256_file(summary_path),
        "walker_sha256": sha256_file(population_path),
        "walker_coordinates_sha256": sha256_file(population_path),
        "initialization_source_manifest_sha256": summary["source_manifest_sha256"],
        "initialization_package_manifest_sha256": summary["package_manifest_sha256"],
        "emcee_version": emcee.__version__,
        "move_configuration": {
            "DEMove": {"weight": 0.5, "sigma": 1e-5, "gamma0": gamma},
            "DESnookerMove": {"weight": 0.5, "gammas": 1.7,
                              "implementation": "repository_corrected_upstream_946e6642"},
        },
        "seed": seed, "nwalkers": config["walkers"], "ndim": len(prior.names),
        "target_slot": target_slot, "population_id": population_id,
        "steps": config["steps"] if run_kind == "production" else 8,
        "checkpoints": config["checkpoints"] if run_kind == "production" else [4, 8],
        "retained_steps": config["retained_steps"],
        "coordinate_system_id": config["coordinate"]["coordinate_system_id"],
        "boundary_event_policy": True,
        "geometry_source_sha256": sha256_file(REPO / "model_ELM/mcmc_ppe2_sampler_geometry.py"),
        "sampler_source_sha256": sha256_file(REPO / "model_ELM/mcmc_three_stage_sampler.py"),
        "posterior_source_sha256": sha256_file(REPO / "model_ELM/mcmc_three_stage_posterior.py"),
        "corrected_move_source_sha256": sha256_file(REPO / "model_ELM/mcmc_corrected_de_snooker.py"),
        "numerical_policy_sha256": config["coordinate"]["numerical_policy_sha256"],
        **package_identity,
        "release_manifest_sha256": config["surrogate"]["release_manifest_sha256"],
        "surrogate_catalog_sha256": config["surrogate"]["catalog_sha256"],
        "snapshot_sha256": config["surrogate"]["snapshot_sha256"],
        "split_sha256": config["surrogate"]["split_sha256"],
        "uncertainty_handoff_sha256": config["surrogate"]["uncertainty_handoff_sha256"],
        "inference_implementation_id": config["surrogate"]["implementation_id"],
        "inference_adapter_source_sha256": sha256_file(
            REPO / "model_ELM/mcmc_general_coupled_adapter.py"),
        "observation_release_id": config["observation"]["release_id"],
        "observation_manifest_sha256": config["observation"]["release_manifest_sha256"],
        "population_path": str(population_path),
        "likelihood_target_id": target.target_id,
        "numerical_library_threads": threads,
        "allocated_cpus_per_task": config["cpus_per_task"],
    }


def _configured_task(config: dict[str, Any], task: int) -> tuple[str, int, int]:
    per_site = 2 * config["populations"]
    if not 0 <= task < len(config["sites"]) * per_site:
        raise ValueError("global production array task outside configured mapping")
    site = config["sites"][task // per_site]
    target_slot, population_id = divmod(task % per_site, config["populations"])
    return site, target_slot, population_id


def _run_configured_blocks(
    config: dict[str, Any], *, posterior: Any, initial: np.ndarray,
    run: Path, identity: dict[str, Any], checkpoints: list[int],
    interval: int, threads: int, resume_first: bool = False,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    with threadpool_limits(limits=threads):
        pools_before = _verified_threads(config, threads)
        for index, checkpoint in enumerate(checkpoints):
            run_sampler_block(
                posterior=posterior, initial_sampler_coordinates=initial,
                run_directory=run, identity=identity, target_iteration=checkpoint,
                checkpoint_interval=interval,
                resume=resume_first or index > 0, move_id="M3")
        pools_after = _verified_threads(config, threads)
    return pools_before, pools_after


def _sample_configured_production(
    config: dict[str, Any], *, site: str | None, task: int,
    threads: int, attempt: int, source_manifest: Path | None,
) -> dict[str, Any]:
    if config["run_kind"] != "production":
        raise ValueError("production sampler requires production configuration")
    mapped_site, target_slot, population_id = _configured_task(config, task)
    if site is not None and site != mapped_site:
        raise ValueError("site argument differs from configured array task")
    if not 1 <= attempt <= config["maximum_production_leaf_retries"] + 1:
        raise ValueError("production attempt exceeds leaf retry limit")
    target, population_path, initial, metadata = load_target_and_population(
        config, mapped_site, target_slot, population_id)
    posterior = build_posterior(config, mapped_site, target)
    if not np.all(posterior.prior.support_mask(metadata["physical"])):
        raise ValueError("starting physical population violates configured support")
    site_index = config["site_indices"][mapped_site]
    seed = config["sampler_seed_base"] + 1000 * site_index + 100 * target_slot + population_id
    run_id = (f"{config['iteration_id']}_{mapped_site.lower()}_"
              f"{target.target_id.lower()}_p{population_id}_attempt_{attempt:03d}")
    identity = sampler_identity(
        config, site=mapped_site, target=target, target_path=metadata["target_path"],
        population_path=population_path,
        summary_path=Path(config["runtime_root"]) / "initialization" / mapped_site
                     / "initialization.json",
        seed=seed, run_id=run_id, chain_role=f"{config['iteration_id']}_production",
        threads=threads, source_manifest=source_manifest, run_kind="production",
        target_slot=target_slot, population_id=population_id)
    run = (Path(config["runtime_root"]) / "runs" / mapped_site / target.target_id
           / f"population_{population_id}" / f"attempt_{attempt:03d}")
    pools_before, pools_after = _run_configured_blocks(
        config, posterior=posterior, initial=initial, run=run,
        identity=identity, checkpoints=config["checkpoints"],
        interval=config["checkpoints"][0], threads=threads)
    report = validate_chain(run, posterior, steps=config["steps"], target=target,
                            walkers=config["walkers"])
    final = finalize_sampler_run(run, decision=f"{config['iteration_id']}_production_complete")
    report.update({"site": mapped_site, "task": task, "target_slot": target_slot,
                   "population_id": population_id, "seed": seed, "attempt": attempt,
                   "threads": threads, "thread_pools_before": pools_before,
                   "thread_pools_after": pools_after,
                   "scientific_configuration_sha256": config["_validated_source_sha256"],
                   "execution_package_manifest_sha256":
                       identity["execution_package_manifest_sha256"],
                   "run_kind": "production", "completed": final})
    write_json_exclusive(run / "sample_report.json", report)
    return report


def sample_production_validation(
    config: dict[str, Any], *, task: int, threads: int,
    source_manifest: Path, attempt: int = 1,
) -> dict[str, Any]:
    """Exercise the production sampler and identity on eight bounded pairs."""
    if (config.get("run_kind") != "production"
            or not 0 <= task < len(config["sites"]) * 2
            or not 1 <= attempt <= config["shared_retry_submissions"] + 1):
        raise ValueError("production-path validation task or attempt outside contract")
    site = config["sites"][task // 2]
    target_slot = task % 2
    population_id = 0
    target, population_path, initial, metadata = load_target_and_population(
        config, site, target_slot, population_id)
    posterior = build_posterior(config, site, target)
    posterior.run_kind = "production_validation"
    if not np.all(posterior.prior.support_mask(metadata["physical"])):
        raise ValueError("validation starting population violates configured support")
    seed = (config["sampler_seed_base"] + 1000 * config["site_indices"][site]
            + 100 * target_slot + population_id)
    run_id = (f"{config['iteration_id']}_{site.lower()}_"
              f"{target.target_id.lower()}_p{population_id}_validation_{attempt:03d}")
    identity = sampler_identity(
        config, site=site, target=target, target_path=metadata["target_path"],
        population_path=population_path,
        summary_path=Path(config["runtime_root"]) / "initialization" / site
                     / "initialization.json",
        seed=seed, run_id=run_id,
        chain_role=f"{config['iteration_id']}_production_path_validation",
        threads=threads, source_manifest=source_manifest,
        run_kind="production_validation", target_slot=target_slot,
        population_id=population_id)
    root = (Path(config["runtime_root"]) / "validation" / "production_path"
            / site / target.target_id / f"attempt_{attempt:03d}")
    full = root / "uninterrupted"
    restart = root / "restart"
    def artifact_bytes(directory: Path) -> dict[str, int]:
        files = [path for path in directory.rglob("*") if path.is_file()]
        return {
            "total": sum(path.stat().st_size for path in files),
            "ledger": (directory / "proposal_ledger.jsonl").stat().st_size,
            "backend": (directory / "active_backend.h5").stat().st_size,
            "checkpoints": sum(path.stat().st_size for path in files
                               if "checkpoints" in path.parts),
        }
    started = time.perf_counter()
    full_pools_before, full_pools_after = _run_configured_blocks(
        config, posterior=posterior, initial=initial, run=full, identity=identity,
        checkpoints=[8], interval=4, threads=threads)
    full_seconds = time.perf_counter() - started
    started = time.perf_counter()
    split_pools_before, split_pools_after = _run_configured_blocks(
        config, posterior=posterior, initial=initial, run=restart, identity=identity,
        checkpoints=[4], interval=4, threads=threads)
    rejected = _reject_incompatible_restarts(
        posterior=posterior, initial=initial, run=restart, identity=identity)
    _, split_pools_after = _run_configured_blocks(
        config, posterior=posterior, initial=initial, run=restart, identity=identity,
        checkpoints=[8], interval=4, threads=threads, resume_first=True)
    split_seconds = time.perf_counter() - started
    comparison = compare_restart(full, restart, walkers=config["walkers"])
    full_report = validate_chain(full, posterior, steps=8, target=target,
                                 walkers=config["walkers"])
    split_report = validate_chain(restart, posterior, steps=8, target=target,
                                  walkers=config["walkers"])
    if (full_report["proposals"] != config["walkers"] * 8
            or split_report["proposals"] != config["walkers"] * 8):
        raise RuntimeError("production-path fixture proposal accounting mismatch")
    full_close = finalize_sampler_run(
        full, decision=f"{config['iteration_id']}_validation_uninterrupted_complete")
    split_close = finalize_sampler_run(
        restart, decision=f"{config['iteration_id']}_validation_restart_complete")
    full_bytes = artifact_bytes(full)
    restart_bytes = artifact_bytes(restart)
    report = {
        "schema": "mcmc-production-path-validation-v1",
        "run_kind": "production_validation", "site": site, "task": task,
        "target_slot": target_slot, "population_id": population_id,
        "target": target.identity(), "seed": seed, "attempt": attempt,
        "scientific_configuration_sha256": config["_validated_source_sha256"],
        "source_manifest_sha256": sha256_file(source_manifest),
        "execution_package_manifest_sha256":
            identity["execution_package_manifest_sha256"],
        "identity_rejections": rejected, "comparison": comparison,
        "uninterrupted": full_report, "restart": split_report,
        "fixture_proposals": 2 * config["walkers"] * 8,
        "nonproposal_startup_surrogate_evaluations": 2 * config["walkers"],
        "uninterrupted_seconds": full_seconds,
        "restart_seconds": split_seconds,
        "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "uninterrupted_artifact_bytes": full_bytes,
        "restart_artifact_bytes": restart_bytes,
        "thread_pools": {
            "uninterrupted_before": full_pools_before,
            "uninterrupted_after": full_pools_after,
            "restart_before": split_pools_before,
            "restart_after": split_pools_after,
        },
        "completed": {"uninterrupted": full_close, "restart": split_close},
    }
    write_json_exclusive(root / "fixture_report.json", report)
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


def compare_restart(full: Path, split: Path, *, walkers: int = 64) -> dict[str, Any]:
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
    return {"steps": 8, "walkers": walkers, "proposals_per_path": walkers * 8,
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
