#!/usr/bin/env python3
"""Twelve fresh 128-step M3 validation chains under exact target identities."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import emcee
import numpy as np

from common_iter011 import SITE_INDEX, TARGET_INDEX, require, read_json, settings, site_posterior, write_json
from model_ELM.mcmc_three_stage_artifacts import sha256_file
from model_ELM.mcmc_three_stage_sampler import finalize_sampler_run, run_sampler_block
from validate_iter011 import identity, target_for


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--site", choices=("ABBY", "JERC"), required=True)
    parser.add_argument("--task", type=int, required=True)
    parser.add_argument("--attempt", type=int, default=1)
    args = parser.parse_args()
    require(0 <= args.task < 6 and 1 <= args.attempt <= 7, "array/attempt scope")
    site = args.site
    cfg, frozen, _ = settings()
    root = Path(cfg["runtime_root"])
    route = read_json(root / "likelihood" / site / "routing.json")
    require(len(route["retained"]) == 3, "retained target routing")
    target_id = route["retained"][args.task // 2]
    population = ([0, 4] if site == "ABBY" else [0, 2])[args.task % 2]
    target = target_for(site, target_id, route)
    posterior = site_posterior(site, target)
    prep = root / "preparation" / site
    saved = read_json(prep / "populations.json")
    selected = saved["populations"][population]
    population_path = Path(selected["path"])
    inventory_path = prep / "inventory.json"
    inventory = read_json(inventory_path)["candidates"]
    require(len(selected["inventory_indices"]) == 64 and
            all(np.isfinite(inventory[index]["scores"][target_id])
                for index in selected["inventory_indices"]),
            "current target initialization scores")
    target_path = prep / f"target_{target_id}.json"
    target_sha = sha256_file(target_path)
    require(target_sha == saved["target_sha256"][target_id] and
            read_json(target_path)["likelihood_target"] == target.identity(),
            "current target freeze")
    with np.load(population_path, allow_pickle=False) as stored:
        initial = np.asarray(stored["sampler"], dtype=np.float64)
        require(np.array_equal(stored["inventory_indices"],
                               np.asarray(selected["inventory_indices"], dtype=np.int64)),
                "walker inventory linkage")
    require(initial.shape == (64, 18) and np.all(np.isfinite(initial)), "walker geometry")
    seed = (111000 + 1000 * SITE_INDEX[site] +
            100 * TARGET_INDEX[target_id] + population)
    run_id = f"iter011_{site.lower()}_{target_id.lower()}_p{population}_attempt_{args.attempt:03d}"
    locked_identity = identity(
        site, target_id, target_sha, population_path, root / "submitted/source.sha256",
        seed, run_id, frozen, sha256_file(inventory_path),
        chain_role="iter011_short_validation",
    )
    run = root / "validation" / site / "chains" / f"task_{args.task:02d}" / f"attempt_{args.attempt:03d}"
    run_sampler_block(posterior=posterior, initial_sampler_coordinates=initial,
                      run_directory=run, identity=locked_identity, target_iteration=64,
                      checkpoint_interval=64, move_id="M3")
    run_sampler_block(posterior=posterior, initial_sampler_coordinates=initial,
                      run_directory=run, identity=locked_identity, target_iteration=128,
                      checkpoint_interval=64, resume=True, move_id="M3")
    backend = emcee.backends.HDFBackend(str(run / "active_backend.h5"), read_only=True)
    require(backend.iteration == 128 and backend.shape == (64, 18), "short chain shape")
    blobs = backend.get_blobs()
    probabilities = backend.get_log_prob()
    physical = (blobs["log_prior"] + blobs["log_likelihood_gpp"] +
                blobs["log_likelihood_sr"] + blobs["log_likelihood_cn"])
    finite = np.isfinite(probabilities)
    require(np.any(finite) and np.max(np.abs(
        probabilities[finite] - physical[finite] - blobs["log_abs_det_jacobian"][finite]
    )) <= 1e-9, "component and Jacobian identity")
    completed_rows = 0
    accepted_rows = 0
    with (run / "proposal_ledger.jsonl").open(encoding="utf-8") as stream:
        for line in stream:
            if '"transition": "completed"' in line:
                completed_rows += 1
                accepted_rows += bool(json.loads(line)["accepted"])
    require(completed_rows == 128 * 64 and 0 < accepted_rows < completed_rows,
            "proposal accounting and movement")
    complete = finalize_sampler_run(run, decision="iter011_short_validation_complete")
    write_json(run / "sample_report.json", {
        "schema": "iter011-short-sampler-report-v1", "result": "pass",
        "site": site, "task": args.task, "attempt": args.attempt,
        "target_id": target_id, "target_sha256": target_sha,
        "population": population, "population_sha256": sha256_file(population_path),
        "seed": seed, "walkers": 64, "steps": 128,
        "checkpoint_steps": [64, 128], "proposals": completed_rows,
        "initial_evaluations": 64, "accepted_proposals": accepted_rows,
        "finite_retained_fraction": float(np.mean(finite)),
        "completed": complete,
    })
    print(f"ITER011_SAMPLER_PASS site={site} task={args.task} target={target_id} population={population}", flush=True)


if __name__ == "__main__":
    main()
