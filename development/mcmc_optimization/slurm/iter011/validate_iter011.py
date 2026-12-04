#!/usr/bin/env python3
"""Independent arithmetic, target identity and exact restart fixtures."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import emcee
import numpy as np

from common_iter011 import SITE_INDEX, TARGET_INDEX, require, read_json, settings, site_posterior, write_json
from model_ELM.mcmc_prior import PPE1, Prior18
from model_ELM.mcmc_three_stage_artifacts import sha256_file
from model_ELM.mcmc_three_stage_likelihood import (
    FixedLikelihoodTarget, fixed_gap_ar1_gaussian_log_likelihood,
    gaussian_log_likelihood,
)
from model_ELM.mcmc_three_stage_sampler import random_state_equal, run_sampler_block

REPO = Path("/xdisk/chopinsong/tianyihu/elm-olmt-mcmc")


def arithmetic_reference() -> dict:
    observed = np.asarray([1.4, -0.2, 0.6])
    predicted = np.asarray([1.0, 0.1, 1.1])
    observation_sigma = np.asarray([.3, .5, .4])
    surrogate_rmse = .2
    days = np.asarray([10, 11, 14])
    rho = .65
    sigma = np.sqrt(observation_sigma**2 + surrogate_rmse**2)
    covariance = sigma[:, None] * sigma[None, :] * rho ** np.abs(days[:, None] - days[None, :])
    residual = observed - predicted
    factor = np.linalg.cholesky(covariance)
    solved = np.linalg.solve(factor, residual)
    reference = -.5 * (float(solved @ solved) + 2 * np.sum(np.log(np.diag(factor)))
                        + len(days) * math.log(2 * math.pi))
    actual = fixed_gap_ar1_gaussian_log_likelihood(
        observed, predicted, observation_sigma, surrogate_rmse, days, rho)
    require(abs(actual - reference) <= 1e-12, "normalized irregular-calendar AR(1) reference")
    independent = gaussian_log_likelihood(observed, predicted, observation_sigma, surrogate_rmse)
    require(abs(independent - fixed_gap_ar1_gaussian_log_likelihood(
        observed, predicted, observation_sigma, surrogate_rmse, days, 1e-12)) <= 1e-10,
        "near-zero AR(1) independent limit")
    for invalid_days in (np.asarray([10, 10, 14]), np.asarray([11, 10, 14])):
        try:
            fixed_gap_ar1_gaussian_log_likelihood(
                observed, predicted, observation_sigma, surrogate_rmse, invalid_days, rho)
        except ValueError:
            pass
        else:
            raise RuntimeError("invalid calendar dates were accepted")
    return {"irregular_days": days.tolist(), "rho": rho,
            "normalized_reference": float(reference), "actual": actual,
            "independent_limit": independent}


def target_for(site: str, target_id: str, route: dict) -> FixedLikelihoodTarget:
    return (FixedLikelihoodTarget("L1", route["gpp_rho"], route["sr_rho"])
            if target_id == "L1" else FixedLikelihoodTarget(target_id))


def identity(site: str, target_id: str, target_sha: str, population_path: Path,
             package_manifest: Path, seed: int, run_id: str, frozen: dict,
             inventory_sha: str, chain_role: str = "iter011_validation_fixture") -> dict:
    gamma = .5 * 2.38 / math.sqrt(36.0)
    corrected = "repository_corrected_upstream_946e6642"
    population_sha = sha256_file(population_path)
    return {
        "run_id": run_id, "site": site, "chain_role": chain_role,
        "prior_id": PPE1, "parameter_names": list(Prior18.from_directory(PPE1, frozen["ppe1_root"]).names),
        "posterior_target_sha256": target_sha, "pool_sha256": inventory_sha,
        "walker_sha256": population_sha, "walker_coordinates_sha256": population_sha,
        "emcee_version": emcee.__version__,
        "move_configuration": {
            "DEMove": {"weight": .5, "sigma": 1e-5, "gamma0": gamma},
            "DESnookerMove": {"weight": .5, "gammas": 1.7, "implementation": corrected},
        },
        "seed": seed, "nwalkers": 64, "ndim": 18,
        "coordinate_system_id": "ppe1_prior_unit_logit_boundary_v2",
        "geometry_source_sha256": sha256_file(REPO / "model_ELM/mcmc_three_stage_sampler_geometry.py"),
        "sampler_source_sha256": sha256_file(REPO / "model_ELM/mcmc_three_stage_sampler.py"),
        "posterior_source_sha256": sha256_file(REPO / "model_ELM/mcmc_three_stage_posterior.py"),
        "corrected_move_source_sha256": sha256_file(REPO / "model_ELM/mcmc_corrected_de_snooker.py"),
        "numerical_policy_sha256": sha256_file(REPO / "development/mcmc_optimization/slurm/iter006/numerical_policy.json"),
        "execution_checksum_manifest_sha256": sha256_file(package_manifest),
        "release_manifest_sha256": frozen["surrogate_release_manifest_sha256"],
        "population_path": str(population_path), "likelihood_target_id": target_id,
    }


def compare_fixture(full: Path, split: Path) -> dict:
    first = emcee.backends.HDFBackend(str(full / "active_backend.h5"), read_only=True)
    second = emcee.backends.HDFBackend(str(split / "active_backend.h5"), read_only=True)
    require(first.iteration == second.iteration == 8, "fixture step count")
    for method in ("get_chain", "get_log_prob", "get_blobs"):
        require(np.array_equal(getattr(first, method)(), getattr(second, method)()),
                f"fixture exact {method}")
    require(random_state_equal(first.get_last_sample().random_state,
                               second.get_last_sample().random_state),
            "fixture RNG state")
    require(sha256_file(full / "proposal_ledger.jsonl") ==
            sha256_file(split / "proposal_ledger.jsonl"), "fixture proposal ledger")
    return {"steps": 8, "walkers": 64, "proposals_per_path": 512,
            "ledger_sha256": sha256_file(full / "proposal_ledger.jsonl")}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--site", choices=("ABBY", "JERC"), required=True)
    args = parser.parse_args()
    site = args.site
    cfg, frozen, _ = settings()
    root = Path(cfg["runtime_root"])
    route = read_json(root / "likelihood" / site / "routing.json")
    populations = read_json(root / "preparation" / site / "populations.json")
    inventory_path = root / "preparation" / site / "inventory.json"
    package_manifest = root / "submitted/source.sha256"
    require(package_manifest.is_file(), "submitted source manifest")
    arithmetic = arithmetic_reference()
    results = {}
    for target_id in route["retained"]:
        target = target_for(site, target_id, route)
        target_path = root / "preparation" / site / f"target_{target_id}.json"
        payload = read_json(target_path)
        target_sha = sha256_file(target_path)
        require(target_sha == populations["target_sha256"][target_id] and
                payload["likelihood_target"] == target.identity(), "target freeze")
        posterior = site_posterior(site, target)
        population_path = Path(populations["populations"][0]["path"])
        with np.load(population_path, allow_pickle=False) as pop:
            starting = np.asarray(pop["sampler"], dtype=np.float64)
        require(starting.shape == (64, 18), "fixture walker shape")
        seed = 112000 + 1000 * SITE_INDEX[site] + 100 * TARGET_INDEX[target_id]
        run_id = f"iter011_{site.lower()}_{target_id.lower()}_restart_fixture"
        locked_identity = identity(site, target_id, target_sha, population_path,
                                   package_manifest, seed, run_id, frozen,
                                   sha256_file(inventory_path))
        fixture_root = root / "validation" / site / "fixtures" / target_id
        full = fixture_root / "uninterrupted"
        split = fixture_root / "restart"
        run_sampler_block(posterior=posterior, initial_sampler_coordinates=starting,
                          run_directory=full, identity=locked_identity, target_iteration=8,
                          checkpoint_interval=4, move_id="M3")
        run_sampler_block(posterior=posterior, initial_sampler_coordinates=starting,
                          run_directory=split, identity=locked_identity, target_iteration=4,
                          checkpoint_interval=4, move_id="M3")
        run_sampler_block(posterior=posterior, initial_sampler_coordinates=starting,
                          run_directory=split, identity=locked_identity, target_iteration=8,
                          checkpoint_interval=4, resume=True, move_id="M3")
        equality = compare_fixture(full, split)
        wrong_target = next(other for other in route["retained"] if other != target_id)
        wrong_identity = dict(locked_identity)
        wrong_identity["posterior_target_sha256"] = populations["target_sha256"][wrong_target]
        try:
            run_sampler_block(posterior=posterior, initial_sampler_coordinates=starting,
                              run_directory=full, identity=wrong_identity, target_iteration=9,
                              checkpoint_interval=4, resume=True, move_id="M3")
        except ValueError as exc:
            require("identity mismatch" in str(exc), "cross-target rejection reason")
        else:
            raise RuntimeError("cross-target resume was not rejected")
        require(emcee.backends.HDFBackend(str(full / "active_backend.h5"), read_only=True).iteration == 8,
                "cross-target fixture unchanged")
        results[target_id] = {"target_sha256": target_sha, "posterior_target": target.identity(),
                              "population_sha256": sha256_file(population_path),
                              "seed": seed, "exact_restart": equality,
                              "cross_target_resume_rejected": True}
    write_json(root / "validation" / site / "likelihood_fixture.json",
              {"schema": "iter011-site-likelihood-validation-v1", "site": site,
               "result": "pass", "arithmetic": arithmetic, "targets": results,
               "fixture_proposals": len(results) * 2 * 8 * 64,
               "fixture_initial_evaluations": len(results) * 2 * 64})
    print(f"ITER011_LIKELIHOOD_FIXTURE_PASS site={site} targets={len(results)}", flush=True)


if __name__ == "__main__":
    main()
