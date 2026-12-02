#!/usr/bin/env python3
"""Frozen-population preflight, preparation, and 4096-step Iter009 sampling."""
from __future__ import annotations

import argparse
import gzip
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
ITER008 = REPO / "development/mcmc_optimization/slurm/iter008"
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(ITER008))
os.environ.setdefault("ITER008_CONFIG", str(ITER008 / "iter008_config.json"))
import run_iter008 as previous

from model_ELM.mcmc_three_stage_artifacts import (
    directory_size_bytes, sha256_file, write_json_exclusive,
)
from model_ELM.mcmc_three_stage_sampler import (
    finalize_sampler_run, random_state_equal, run_sampler_block,
)

CONFIG = Path(os.environ["ITER009_CONFIG"])
SITE_INDEX = {"ABBY": 0, "JERC": 1}
POLICIES = ("I1", "I2")
OLD_MOVE_INDEX = {"M0": 0, "M1": 1, "M2": 2}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def settings() -> tuple[dict, dict, object, Path, Path]:
    cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
    require(cfg["schema"] == "mcmc-optimization-iter009-config-v1", "config schema")
    require(sha256_file(REPO / "development/mcmc_optimization/MCMC_OPTIMIZATION_PLAN.md") == cfg["plan_sha256"], "plan identity")
    require(sha256_file(ITER008 / "iter008_config.json") == cfg["iter008_config_sha256"], "Iter008 config identity")
    require(cfg["sites"] == ["ABBY", "JERC"] and cfg["site_moves"] ==
            {"ABBY": ["M0", "M1", "M3"], "JERC": ["M1", "M2", "M3"]}, "site move matrix")
    require(cfg["walker_count"] == 64 and cfg["parameters"] == 18 and
            cfg["realizations_per_policy"] == 5 and cfg["steps"] == 4096 and
            cfg["checkpoints"] == list(range(512, 4097, 512)), "chain design")
    require(cfg["planned_submissions"] == 6 and cfg["additional_submissions"] == 10 and
            cfg["maximum_submissions"] == 16 and
            cfg["maximum_repeated_sampler_leaf_executions"] == 20 and
            cfg["storage_cap_bytes"] == 160 * 1024**3, "resource contract")
    require((cfg["account"], cfg["partition"], cfg["qos"]) ==
            ("chopinsong", "standard", "qual_qos_chopinsong"), "Puma allocation")
    require(cfg["walltime_hours"]["ABBY"] in (72, 96) and
            cfg["walltime_hours"]["JERC"] in (36, 48), "approved walltime envelope")
    for site in cfg["sites"]:
        submitted = CONFIG.parent / f"sample_{site.lower()}_iter009.slurm"
        script = submitted.read_text(encoding="utf-8")
        require(f"#SBATCH --time={cfg['walltime_hours'][site]}:00:00" in script and
                "#SBATCH --partition=standard" in script and
                "#SBATCH --account=chopinsong" in script and
                "#SBATCH --qos=qual_qos_chopinsong" in script,
                f"{site} submitted resources differ from config")
    gamma = 0.5 * 2.38 / math.sqrt(36.0)
    corrected = "repository_corrected_upstream_946e6642"
    expected = {
        "M0": {"DEMove": {"weight": .8, "sigma": 1e-5, "gamma0": None},
               "DESnookerMove": {"weight": .2, "gammas": 1.7, "implementation": corrected}},
        "M1": {"DEMove": {"weight": .8, "sigma": 1e-5, "gamma0": gamma},
               "DESnookerMove": {"weight": .2, "gammas": 1.7, "implementation": corrected}},
        "M2": {"StretchMove": {"a": 2.0, "weight": 1.0}},
        "M3": {"DEMove": {"weight": .5, "sigma": 1e-5, "gamma0": gamma},
               "DESnookerMove": {"weight": .5, "gammas": 1.7, "implementation": corrected}},
    }
    require(cfg["move_definitions"] == expected, "locked move definitions")
    old_cfg, frozen, observation, old_root = previous.settings()
    require(str(old_root) == cfg["iter008_root"] and
            sha256_file(old_root / "validation/approved_population_gate.json") ==
            cfg["iter008_population_gate_sha256"], "Iter008 population gate identity")
    return cfg, frozen, observation, Path(cfg["runtime_root"]), old_root


def old_task(old_root: Path, site: str, policy: int, realization: int, move: str) -> dict:
    old_id = 15 * policy + 3 * realization + OLD_MOVE_INDEX[move]
    manifest = json.loads((old_root / "manifests" / f"{site}_tasks.json").read_text())
    row = manifest["tasks"][old_id]
    require(row["task_id"] == old_id and row["site"] == site and
            row["initialization"] == POLICIES[policy] and
            row["realization"] == realization and row["move"] == move,
            "Iter008 source task mapping")
    return row


def identity(site: str, frozen: dict, target_sha: str, task: dict,
             source_manifest: Path, attempt: int, role: str = "extended") -> dict:
    base_move = task["move"] if task["move"] in OLD_MOVE_INDEX else "M1"
    run_id = (f"iter009_preflight_{site.lower()}_{task['move']}_attempt_{attempt:03d}"
              if role == "preflight" else
              f"iter009_{site.lower()}_{task['task_id']:02d}_attempt_{attempt:03d}")
    value = previous.sampler_identity(
        site, frozen, target_sha, Path(task["population_path"]),
        task["pool_sha256"], task["population_sha256"], task["sampler_seed"],
        base_move, run_id,
        source_manifest,
    )
    cfg = json.loads(CONFIG.read_text())
    value["move_configuration"] = cfg["move_definitions"][task["move"]]
    value["chain_role"] = role
    return value


def prepare(attempt: int) -> None:
    cfg, frozen, observation, root, old_root = settings()
    attempt_root = root / "preparation" / f"attempt_{attempt:03d}"
    attempt_root.mkdir(parents=True, exist_ok=False)
    gate = json.loads((old_root / "validation/approved_population_gate.json").read_text())
    require(gate["outcome"] == "pass", "historical population review")
    require(sha256_file(old_root / "reviews/population_review_attempt_003.json") ==
            gate["independent_population_review_sha256"], "review identity")
    require(sha256_file(old_root / "submitted/source.sha256") == gate["source_manifest_sha256"] and
            sha256_file(old_root / "submitted/package.sha256") == gate["package_manifest_sha256"],
            "Iter008 submitted source identity")
    report = {"schema": "mcmc-iter009-preparation-v1", "result": "pass",
              "attempt": attempt, "sites": {}, "population_gate_sha256": cfg["iter008_population_gate_sha256"]}
    for site in cfg["sites"]:
        old_manifest_path = old_root / "manifests" / f"{site}_tasks.json"
        require(sha256_file(old_manifest_path) == gate["site_manifest_sha256"][site],
                f"{site} old task manifest")
        posterior = previous.posterior_for(site, frozen, observation)
        target = previous.target_payload(site, frozen, observation, posterior)
        old_target_path = Path(json.loads(old_manifest_path.read_text())["target_path"])
        require(json.loads(old_target_path.read_text()) == target,
                f"{site} target unchanged")
        target_path = attempt_root / f"{site}_physical_target.json"
        write_json_exclusive(target_path, target)
        target_sha = sha256_file(target_path)
        require(target_sha == sha256_file(old_target_path), f"{site} target bytes")
        tasks = []
        populations = []
        for policy in range(2):
            for realization in range(5):
                source = old_task(old_root, site, policy, realization, "M0")
                population = Path(source["population_path"])
                population_dir = population.parent
                selection_path = population_dir / "selection.json"
                selection = json.loads(selection_path.read_text())
                pool_path = population_dir / "pool.npz"
                candidate_count = int(selection["candidate_count"])
                stage_path = population_dir / f"candidate_stage_{candidate_count}.npz"
                stage_diagnostic = json.loads((population_dir /
                    f"candidate_stage_{candidate_count}_diagnostic.json").read_text())
                require(candidate_count in (1024, 2048) and
                        stage_diagnostic["stage_pass"] and
                        stage_diagnostic["selection_outcome"] == "pass" and
                        sha256_file(stage_path) == stage_diagnostic["candidate_evidence_sha256"] and
                        sha256_file(pool_path) == source["pool_sha256"] ==
                        selection["pool_sha256"] and
                        selection["target_sha256"] == sha256_file(old_target_path) and
                        selection["population_sha256"] == source["population_sha256"] and
                        selection["candidate_seed"] == source["candidate_seed"] and
                        selection["selection_seed"] == source["selection_seed"],
                        "saved pool/candidate/selection provenance")
                expected_hash = gate["population_sha256"][site][str(15 * policy + 3 * realization)]
                require(sha256_file(population) == expected_hash == source["population_sha256"],
                        "saved population hash")
                with np.load(population, allow_pickle=False) as saved:
                    z = np.asarray(saved["sampler"], dtype=np.float64)
                    old_scores = np.asarray(saved["log_physical_posterior"], dtype=np.float64)
                    selected_indices = np.asarray(saved["candidate_index"], dtype=np.int64)
                with np.load(stage_path, allow_pickle=False) as candidates, \
                        np.load(pool_path, allow_pickle=False) as pool:
                    require(np.array_equal(selected_indices,
                                           np.asarray(selection["selected_indices"])) and
                            np.array_equal(pool["unit"],
                                           candidates["unit"][pool["candidate_index"]]) and
                            np.array_equal(pool["physical"],
                                           candidates["physical"][pool["candidate_index"]]),
                            "saved candidate/pool/walker linkage")
                require(z.shape == (64, 18) and np.all(np.isfinite(z)), "saved sampler coordinates")
                sampling = posterior.evaluate_sampling_batch(z)
                new_scores = np.asarray([row.physical.log_posterior for row in sampling])
                require(all(np.isfinite(row.log_sampling_posterior) for row in sampling) and
                        np.allclose(new_scores, old_scores, rtol=1e-7, atol=1e-8),
                        "saved population current target")
                populations.append({"initialization": POLICIES[policy], "realization": realization,
                                    "population_path": str(population), "population_sha256": expected_hash,
                                    "pool_path": str(pool_path), "pool_sha256": source["pool_sha256"],
                                    "selection_path": str(selection_path),
                                    "selection_sha256": sha256_file(selection_path),
                                    "candidate_stage_path": str(stage_path),
                                    "candidate_stage_sha256": sha256_file(stage_path),
                                    "maximum_score_difference": float(np.max(np.abs(new_scores - old_scores)))})
                for local_index, move in enumerate(cfg["site_moves"][site]):
                    task_id = 15 * policy + 3 * realization + local_index
                    source_move = move if move in OLD_MOVE_INDEX else "M1"
                    previous_row = old_task(old_root, site, policy, realization, source_move)
                    require(previous_row["population_sha256"] == expected_hash and
                            previous_row["pool_sha256"] == source["pool_sha256"],
                            "paired source population")
                    seed = (previous_row["sampler_seed"] if move != "M3" else
                            840000 + 1000 * SITE_INDEX[site] + 100 * policy + realization)
                    tasks.append({"task_id": task_id, "site": site,
                                  "initialization": POLICIES[policy], "realization": realization,
                                  "move": move, "move_configuration": cfg["move_definitions"][move],
                                  "sampler_seed": seed,
                                  "population_path": str(population),
                                  "population_sha256": expected_hash,
                                  "pool_sha256": source["pool_sha256"],
                                  "target_sha256": target_sha,
                                  "iter008_comparison_task_id": previous_row["task_id"] if move != "M3" else None,
                                  "output_base": str(root / "chains" / site / f"task_{task_id:02d}")})
        require([row["task_id"] for row in tasks] == list(range(30)) and
                len({row["sampler_seed"] for row in tasks}) == 30, "site task inventory")
        path = attempt_root / f"{site}_tasks.json"
        write_json_exclusive(path, {"schema": "mcmc-iter009-site-tasks-v1", "site": site,
                                    "target_path": str(target_path), "target_sha256": target_sha,
                                    "source_iter008_manifest_sha256": sha256_file(old_manifest_path),
                                    "tasks": tasks})
        report["sites"][site] = {"target_sha256": target_sha,
                                 "task_manifest_path": str(path),
                                 "task_manifest_sha256": sha256_file(path),
                                 "populations": populations}
    report["peak_rss_gib"] = float(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss) / 1024**2
    write_json_exclusive(attempt_root / "preparation_report.json", report)
    for site in cfg["sites"]:
        manifest = json.loads((attempt_root / f"{site}_tasks.json").read_text())
        previous.publish_selector(root / "manifests" / f"{site}_tasks.json", manifest)
    previous.publish_selector(root / "preparation/preparation_report.json", {
        "schema": "mcmc-iter009-preparation-selector-v1", "result": "pass",
        "attempt": attempt,
        "report_sha256": sha256_file(attempt_root / "preparation_report.json")})
    print("MCMC_ITER009_PREPARATION_PASS", flush=True)


def _old_ledger(old_root: Path, root: Path, site: str, old_task_id: int):
    relative = Path("chains") / site / f"task_{old_task_id:02d}" / "attempt_001/proposal_ledger.jsonl"
    original = old_root / relative
    if original.is_file():
        return original.open("rt", encoding="utf-8")
    archive = root / "archive/iter008_ledgers" / site / f"task_{old_task_id:02d}" / "attempt_001/proposal_ledger.jsonl.gz"
    require(archive.is_file(), "historical comparison ledger unavailable")
    return gzip.open(archive, "rt", encoding="utf-8")


def first_512_parity(root: Path, old_root: Path, site: str, task: dict, run: Path) -> dict:
    old_id = task["iter008_comparison_task_id"]
    if old_id is None:
        return {"status": "new_M3_no_historical_counterpart"}
    old_run = old_root / "chains" / site / f"task_{old_id:02d}" / "attempt_001"
    old = emcee.backends.HDFBackend(str(old_run / "active_backend.h5"), read_only=True)
    new = emcee.backends.HDFBackend(str(run / "active_backend.h5"), read_only=True)
    require(old.iteration == new.iteration == 512 and
            np.array_equal(old.get_chain(), new.get_chain()) and
            np.array_equal(old.get_log_prob(), new.get_log_prob()) and
            np.array_equal(old.get_blobs(), new.get_blobs()) and
            np.array_equal(old.accepted, new.accepted) and
            random_state_equal(old.get_last_sample().random_state,
                               new.get_last_sample().random_state),
            "first 512 backend/restart mismatch")
    n = 0
    with _old_ledger(old_root, root, site, old_id) as historical, \
            (run / "proposal_ledger.jsonl").open("rt", encoding="utf-8") as current:
        for a, b in zip(historical, current, strict=True):
            left = json.loads(a)
            right = json.loads(b)
            for row in (left, right):
                row.pop("run_id", None)
                row.pop("chain_role", None)
                if "proposal_id" in row:
                    parts = row["proposal_id"].split("/")
                    require(len(parts) == 7 and parts[3:] == [
                        str(row["global_step"]), str(row["move_call"]),
                        str(row["split"]), str(row["walker"])],
                        "proposal ID fields do not match ledger row")
                    row["proposal_id"] = "/".join(parts[3:])
            require(left == right, f"first 512 proposal mismatch at ledger row {n}")
            n += 1
    require(n > 512 * 64 * 3, "first 512 ledger incomplete")
    return {"status": "pass", "old_task_id": old_id,
            "old_backend_sha256": sha256_file(old_run / "active_backend.h5"),
            "old_ledger_rows": n,
            "new_step_512_backend_sha256": sha256_file(run / "active_backend.h5")}


def sample(site: str, task_id: int, attempt: int) -> None:
    cfg, frozen, observation, root, old_root = settings()
    require(site in SITE_INDEX and 0 <= task_id < 30 and 1 <= attempt <= 21,
            "task/attempt scope")
    gate_path = root / "validation/approved_preparation_gate.json"
    require(sha256_file(gate_path) == os.environ["ITER009_PREPARATION_GATE_SHA"],
            "independent preparation gate identity")
    gate = json.loads(gate_path.read_text())
    require(gate["outcome"] == "pass" and gate["source_manifest_sha256"] ==
            os.environ["ITER009_MANIFEST_SHA"] and gate["package_manifest_sha256"] ==
            os.environ["ITER009_PACKAGE_SHA"], "reviewed package identity")
    for name in cfg["sites"]:
        require(sha256_file(root / "manifests" / f"{name}_tasks.json") ==
                gate["site_manifest_sha256"][name], "both site manifests")
    manifest = json.loads((root / "manifests" / f"{site}_tasks.json").read_text())
    task = manifest["tasks"][task_id]
    require(task["task_id"] == task_id and task["site"] == site and
            task["move"] == cfg["site_moves"][site][task_id % 3] and
            task["move_configuration"] == cfg["move_definitions"][task["move"]],
            "task move/identity")
    population = Path(task["population_path"])
    require(sha256_file(population) == task["population_sha256"], "population identity")
    with np.load(population, allow_pickle=False) as saved:
        z = np.asarray(saved["sampler"], dtype=np.float64)
    posterior = previous.posterior_for(site, frozen, observation)
    target = previous.target_payload(site, frozen, observation, posterior)
    require(target == json.loads(Path(manifest["target_path"]).read_text()) and
            sha256_file(Path(manifest["target_path"])) == task["target_sha256"],
            "physical target identity")
    ident = identity(site, frozen, task["target_sha256"], task,
                     Path(os.environ["ITER009_SOURCE_MANIFEST"]), attempt)
    run = Path(task["output_base"]) / f"attempt_{attempt:03d}"
    require(not run.exists(), "attempt path exists")
    started = time.perf_counter()
    parity = None
    for step in cfg["checkpoints"]:
        run_sampler_block(posterior=posterior, initial_sampler_coordinates=z,
                          run_directory=run, identity=ident, target_iteration=step,
                          checkpoint_interval=512, resume=step != 512,
                          move_id=task["move"])
        if step == 512:
            parity = first_512_parity(root, old_root, site, task, run)
            write_json_exclusive(run / "first_512_parity.json", parity)
    backend = emcee.backends.HDFBackend(str(run / "active_backend.h5"), read_only=True)
    require(backend.iteration == 4096 and backend.get_chain().shape == (4096, 64, 18),
            "complete chain shape")
    completed = finalize_sampler_run(run, decision="iter009_fixed_extended_sampling_complete")
    write_json_exclusive(run / "sample_report.json", {
        "schema": "mcmc-iter009-sample-report-v1", "result": "pass",
        "site": site, "task_id": task_id, "attempt": attempt,
        "job_id": str(os.environ["SLURM_JOB_ID"]), "move": task["move"],
        "identity_sha256": sha256_file(run / "identity.json"),
        "completed_sha256": sha256_file(run / "COMPLETED.json"),
        "population_sha256": task["population_sha256"],
        "first_512_parity_sha256": sha256_file(run / "first_512_parity.json"),
        "proposal_count_expected": 64 * 4096,
        "accepted_count": int(np.sum(backend.accepted)),
        "elapsed_seconds": time.perf_counter() - started,
        "peak_rss_gib": float(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss) / 1024**2,
    })
    require(directory_size_bytes(root) <= cfg["storage_cap_bytes"], "new root storage cap")
    print(f"MCMC_ITER009_{site}_TASK_{task_id:02d}_PASS", flush=True)


def preflight(attempt: int) -> None:
    cfg, frozen, observation, root, old_root = settings()
    run = root / "preflight" / f"attempt_{attempt:03d}"
    run.mkdir(parents=True, exist_ok=False)
    result = {"schema": "mcmc-iter009-preflight-v1", "result": "pass",
              "attempt": attempt, "sites": {}}
    old_worst = {"ABBY": 5 + 48 / 3600, "JERC": 2 + 26 / 60 + 15 / 3600}
    walls = cfg["walltime_hours"]
    for site in cfg["sites"]:
        posterior = previous.posterior_for(site, frozen, observation)
        target = previous.target_payload(site, frozen, observation, posterior)
        (run / site).mkdir(parents=True, exist_ok=False)
        historical = old_task(old_root, site, 0, 0, "M1")
        require(sha256_file(Path(historical["population_path"])) ==
                historical["population_sha256"], "preflight population hash")
        with np.load(historical["population_path"], allow_pickle=False) as saved:
            z = np.asarray(saved["sampler"], dtype=np.float64)
        first = posterior.evaluate_sampling_batch(z[:2])
        second = posterior.evaluate_sampling_batch(z[:2])
        require(all(a.log_sampling_posterior == b.log_sampling_posterior and
                    a.physical.log_posterior == b.physical.log_posterior
                    for a, b in zip(first, second)), "same-vector target determinism")
        for row in first:
            p = row.physical
            require(abs(p.log_posterior -
                        (p.log_prior + p.log_likelihood_gpp + p.log_likelihood_sr +
                         p.log_likelihood_cn)) <= 1e-10, "component sum")
            require(abs(row.log_sampling_posterior - p.log_posterior -
                        row.log_abs_det_jacobian) <= 1e-9, "sampling density")
        warm = []
        for _ in range(3):
            tick = time.perf_counter()
            posterior.evaluate_sampling_batch(z[:32])
            warm.append(time.perf_counter() - tick)
        projected_warm = 8192 * float(np.median(warm)) * 1.3 / 3600
        projected_historical = old_worst[site] * 8 * 1.3
        old_throughput_path = old_root / "preflight/attempt_002" / site / "throughput_measurement.json"
        old_throughput = json.loads(old_throughput_path.read_text())
        old_raw_warm = float(old_throughput["projected_chain_hours"]) / 1.3
        require(old_raw_warm > 0, "Iter008 warm throughput")
        observed_to_warm_ratio = old_worst[site] / old_raw_warm
        calibrated_warm = projected_warm * observed_to_warm_ratio
        old_ledger = old_root / "chains" / site / "task_00/attempt_001/proposal_ledger.jsonl"
        tick = time.perf_counter()
        old_ledger_sha = sha256_file(old_ledger)
        hash_seconds = time.perf_counter() - tick
        require(hash_seconds > 0, "ledger hash throughput")
        old_ledger_bytes = old_ledger.stat().st_size
        old_backend_bytes = (old_root / "chains" / site /
                             "task_00/attempt_001/active_backend.h5").stat().st_size
        hash_bytes_per_second = old_ledger_bytes / hash_seconds
        # Eight 512-step blocks rehash cumulative ledgers/backends at 1+...+8
        # size units. Eightfold historical work contains 8*(1/4+1/2+1)=14 units.
        # The 22 extra units cover cumulative rehash and snapshot-copy growth.
        extra_audit_hours = (22 * (old_ledger_bytes + old_backend_bytes) /
                             hash_bytes_per_second / 3600)
        site_result = {"target": target, "warm_batch32_seconds": warm,
                       "raw_uncalibrated_warm_projection_hours": projected_warm,
                       "iter008_warm_measurement_sha256": sha256_file(old_throughput_path),
                       "iter008_observed_to_raw_warm_ratio": observed_to_warm_ratio,
                       "calibrated_warm_projection_hours": calibrated_warm,
                       "projected_historical_hours": projected_historical,
                       "iter008_ledger_sha256": old_ledger_sha,
                       "measured_ledger_hash_seconds": hash_seconds,
                       "projected_extra_cumulative_audit_hours": extra_audit_hours,
                       "eighty_percent_wall_hours": .8 * walls[site], "moves": {}}
        for move in cfg["site_moves"][site]:
            fixture = run / site / move
            task = {"task_id": 0, "move": move,
                    "population_path": historical["population_path"],
                    "population_sha256": historical["population_sha256"],
                    "pool_sha256": historical["pool_sha256"],
                    "sampler_seed": 850000 + 100 * SITE_INDEX[site] +
                                    cfg["site_moves"][site].index(move)}
            old_manifest = json.loads((old_root / "manifests" /
                                       f"{site}_tasks.json").read_text())
            target_sha = sha256_file(Path(old_manifest["target_path"]))
            ident = identity(site, frozen, target_sha, task,
                             Path(os.environ["ITER009_SOURCE_MANIFEST"]), attempt,
                             role="preflight")
            full = fixture / "full"
            split = fixture / "split"
            full_started = time.perf_counter()
            run_sampler_block(posterior=posterior, initial_sampler_coordinates=z,
                              run_directory=full, identity=ident, target_iteration=8,
                              checkpoint_interval=4, move_id=move)
            full_seconds = time.perf_counter() - full_started
            run_sampler_block(posterior=posterior, initial_sampler_coordinates=z,
                              run_directory=split, identity=ident, target_iteration=4,
                              checkpoint_interval=4, move_id=move)
            run_sampler_block(posterior=posterior, initial_sampler_coordinates=z,
                              run_directory=split, identity=ident, target_iteration=8,
                              checkpoint_interval=4, resume=True, move_id=move)
            a = emcee.backends.HDFBackend(str(full / "active_backend.h5"), read_only=True)
            b = emcee.backends.HDFBackend(str(split / "active_backend.h5"), read_only=True)
            require(np.array_equal(a.get_chain(), b.get_chain()) and
                    np.array_equal(a.get_log_prob(), b.get_log_prob()) and
                    np.array_equal(a.get_blobs(), b.get_blobs()) and
                    np.array_equal(a.accepted, b.accepted) and
                    random_state_equal(a.get_last_sample().random_state,
                                       b.get_last_sample().random_state),
                    f"{site} {move} restart parity")
            transition_counts = {name: 0 for name in ("generated", "examined", "completed")}
            retained_count = 0
            ledger_rows = 0
            with (full / "proposal_ledger.jsonl").open(encoding="utf-8") as first_ledger, \
                    (split / "proposal_ledger.jsonl").open(encoding="utf-8") as second_ledger:
                for first_line, second_line in zip(first_ledger, second_ledger, strict=True):
                    first_row = json.loads(first_line)
                    require(first_row == json.loads(second_line),
                            f"{site} {move} proposal audit restart mismatch")
                    ledger_rows += 1
                    if first_row.get("schema") == "mcmc-iter006-retained-state-v1":
                        retained_count += 1
                    else:
                        require(first_row["transition"] in transition_counts,
                                "preflight unexpected proposal transition")
                        transition_counts[first_row["transition"]] += 1
            require(transition_counts == {"generated": 512, "examined": 512,
                                          "completed": 512} and retained_count == 9 * 64,
                    f"{site} {move} proposal/retained accounting")
            site_result["moves"][move] = {"status": "pass", "steps": 8,
                                            "full_seconds": full_seconds,
                                            "ledger_rows": ledger_rows,
                                            "proposal_transitions": transition_counts,
                                            "retained_states": retained_count,
                                            "full_backend_sha256": sha256_file(full / "active_backend.h5"),
                                            "split_backend_sha256": sha256_file(split / "active_backend.h5")}
        m1_seconds = site_result["moves"]["M1"]["full_seconds"]
        move_ratio = max(1.0, site_result["moves"]["M3"]["full_seconds"] / m1_seconds)
        site_result["maximum_move_to_M1_fixture_time_ratio"] = move_ratio
        site_result["projected_with_audit_hours"] = (
            max(calibrated_warm, projected_historical) * move_ratio + extra_audit_hours)
        write_json_exclusive(run / site / "throughput.json", site_result)
        require(site_result["projected_with_audit_hours"] <= .8 * walls[site],
                f"{site} throughput exceeds approved walltime gate")
        result["sites"][site] = site_result
    result["peak_rss_gib"] = float(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss) / 1024**2
    result["projected_base_bytes"] = 91_000_000_000
    result["runtime_size_bytes"] = directory_size_bytes(root)
    require(result["peak_rss_gib"] <= 16 and
            result["projected_base_bytes"] + result["runtime_size_bytes"] <
            cfg["storage_cap_bytes"], "memory/storage gate")
    write_json_exclusive(run / "preflight_report.json", result)
    previous.publish_selector(root / "preflight/preflight_report.json", {
        "schema": "mcmc-iter009-preflight-approval-v1", "result": "pass",
        "attempt": attempt, "report_sha256": sha256_file(run / "preflight_report.json")})
    print("MCMC_ITER009_PREFLIGHT_PASS", flush=True)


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
        require(args.site is None and args.task_id is None, "prepare arguments")
        prepare(args.attempt)
    else:
        require(args.site is not None and args.task_id is not None, "sample arguments")
        sample(args.site, args.task_id, args.attempt)


if __name__ == "__main__":
    main()
