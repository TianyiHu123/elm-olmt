#!/usr/bin/env python3
"""Validate the complete fixed Iter008 screen and derive comparison evidence."""
from __future__ import annotations

from collections import Counter, defaultdict
import csv
import json
import math
import os
from pathlib import Path
import sys

import emcee
import numpy as np

REPO = Path("/xdisk/chopinsong/tianyihu/elm-olmt-mcmc")
sys.path.insert(0, str(REPO))
sys.path.insert(0, os.environ["ITER008_SUBMITTED_ROOT"])
from run_iter008 import settings, posterior_for, require
from model_ELM.mcmc_prior import PARAMETER_NAMES
from model_ELM.mcmc_three_stage_artifacts import directory_size_bytes, sha256_file, write_json_exclusive
from model_ELM.mcmc_three_stage_sampler_geometry import _sigmoid

WINDOWS = {"startup": (0, 128), "middle": (128, 256),
           "late_1": (256, 384), "late_2": (384, 512),
           "late_combined": (256, 512)}


def finite_median(values: np.ndarray) -> float | None:
    finite = np.asarray(values, dtype=float)
    finite = finite[np.isfinite(finite)]
    return float(np.median(finite)) if finite.size else None


def ledger_summary(path: Path) -> dict:
    transitions = Counter()
    per_step = defaultdict(Counter)
    per_move = defaultdict(Counter)
    per_walker = defaultdict(Counter)
    per_block_move_walker = defaultdict(Counter)
    events = Counter()
    proposal_ids = defaultdict(set)
    retained = Counter()
    retained_exact_endpoints = Counter()
    accepted_endpoint_events = Counter()
    for line in path.open(encoding="utf-8"):
        if not line.strip():
            continue
        row = json.loads(line)
        transition = row.get("transition")
        step = int(row["global_step"])
        if row.get("schema") == "mcmc-iter006-retained-state-v1":
            retained[step] += 1
            for parameter in row.get("physical_endpoint_parameters", ()):
                parameter_index = PARAMETER_NAMES.index(parameter)
                side = "lower" if float(row["u"][parameter_index]) <= 0.5 else "upper"
                retained_exact_endpoints[(step, parameter, side)] += 1
            continue
        if transition not in ("generated", "examined", "completed", "failed", "unexamined"):
            raise RuntimeError(f"unexpected proposal transition {transition}")
        transitions[transition] += 1
        per_step[step][transition] += 1
        if transition == "generated":
            identifier = row["proposal_id"]
            require(identifier not in proposal_ids[step], f"duplicate proposal ID at {step}")
            proposal_ids[step].add(identifier)
        if transition == "completed":
            move = row["move"]
            walker = int(row["walker"])
            block = (step - 1) // 128
            per_move[move]["completed"] += 1
            per_walker[walker]["completed"] += 1
            per_block_move_walker[(block, move, walker)]["completed"] += 1
            if row["accepted"]:
                per_step[step]["accepted"] += 1
                per_move[move]["accepted"] += 1
                per_walker[walker]["accepted"] += 1
                per_block_move_walker[(block, move, walker)]["accepted"] += 1
            for event in row.get("events", ()):
                events[(event.get("kind", "unknown"), event.get("parameter", "unknown"),
                        event.get("side", "unknown"))] += 1
                if row["accepted"] and event.get("kind") in ("natural_physical_endpoint", "physical_repair"):
                    accepted_endpoint_events[(event.get("parameter", "unknown"), event.get("side", "unknown"))] += 1
    require(transitions == Counter({"generated": 32768, "examined": 32768,
                                    "completed": 32768}), "proposal terminal accounting")
    require(all(retained[step] == 64 for step in range(513)) and len(retained) == 513,
            "retained-state accounting")
    require(len(per_step) == 512 and all(per_step[step]["generated"] == 64 and
            per_step[step]["examined"] == 64 and per_step[step]["completed"] == 64 and
            len(proposal_ids[step]) == 64 for step in range(1, 513)),
            "per-step proposal accounting")
    require(sum(per_move[move]["completed"] for move in per_move) == 32768,
            "per-move proposal accounting")
    return {
        "transition_counts": dict(transitions),
        "accepted_by_step": [per_step[step]["accepted"] for step in range(1, 513)],
        "moves": {key: dict(value) for key, value in per_move.items()},
        "walkers": {str(key): dict(value) for key, value in per_walker.items()},
        "block_move_walker_acceptance": [
            {"block": block + 1, "move": move, "walker": walker,
             "accepted": counts["accepted"], "proposals": counts["completed"]}
            for (block, move, walker), counts in sorted(per_block_move_walker.items())],
        "numerical_events": [{"kind": kind, "parameter": parameter, "side": side,
                              "count": count} for (kind, parameter, side), count in sorted(events.items())],
        "accepted_endpoint_events": [{"parameter": parameter, "side": side, "count": count}
                                      for (parameter, side), count in sorted(accepted_endpoint_events.items())],
        "retained_exact_physical_endpoints": [
            {"step": step, "parameter": parameter, "side": side, "count": count}
            for (step, parameter, side), count in sorted(retained_exact_endpoints.items())],
    }


def dwell_lengths(moved: np.ndarray) -> list[int]:
    lengths = []
    for walker in range(moved.shape[1]):
        current = 0
        for did_move in moved[:, walker]:
            if did_move:
                lengths.append(current)
                current = 0
            else:
                current += 1
        lengths.append(current)
    return lengths


def prediction_summaries(posterior, z: np.ndarray, score: np.ndarray) -> list[dict]:
    median = float(np.median(score[-1]))
    final_walker = int(np.argmin(np.abs(score[-1] - median)))
    picks = [(128, 0), (256, 0), (512, 0), (512, final_walker)]
    coordinates = np.asarray([z[step, walker] for step, walker in picks])
    theta = np.asarray([posterior.sampling_geometry.map_with_jacobian(row).physical for row in coordinates])
    inference = posterior.release.engine.predict(theta, site=posterior.site,
                                                  forcing=posterior.forcing, time=posterior.time,
                                                  start=posterior.start, end=posterior.end,
                                                  member_chunk=posterior.member_chunk)
    require(inference.provenance.get("contains_elm_truth") is False, "prediction target leakage")
    result = []
    soil = posterior.observations.soil_cn
    for index, (step, walker) in enumerate(picks):
        gpp = posterior.gpp_operator.aggregate_predictions(np.asarray(inference.gpp[index]), posterior.start)
        sr = posterior.sr_operator.aggregate_predictions(np.asarray(inference.sr[index]), posterior.start)
        full = np.asarray([inference.totsomc[index], inference.totsomn[index]], dtype=float)
        depth = full * np.asarray(soil.depth_fraction, dtype=float)
        result.append({
            "step": step, "walker": walker, "selection": "fixed_walker_0" if index < 3 else "final_median_score",
            "gpp_days": len(gpp), "sr_days": len(sr),
            "gpp_predicted_mean": float(np.mean(gpp)),
            "sr_predicted_mean": float(np.mean(sr)),
            "gpp_observed_day_rmse": float(np.sqrt(np.mean((gpp - posterior.gpp_operator.observed)**2))),
            "sr_observed_day_rmse": float(np.sqrt(np.mean((sr - posterior.sr_operator.observed)**2))),
            "depth_adjusted_cn": depth.tolist(),
            "observed_cn": np.asarray(soil.observed_stocks, dtype=float).tolist(),
        })
    return result


def one_task(root: Path, site: str, task: dict, posterior, trace_writer,
             selected_attempts: dict) -> dict:
    task_id = task["task_id"]
    base = Path(task["output_base"])
    selected = selected_attempts[f"{site}/{task_id:02d}"]
    require(selected["site"] == site and selected["task_id"] == task_id,
            "selected task identity")
    run = base / f"attempt_{selected['attempt']:03d}"
    report_path = run / "screen_report.json"
    require(sha256_file(report_path) == selected["screen_report_sha256"],
            "reviewed selected screen report identity")
    report = json.loads(report_path.read_text())
    require(report["result"] == "pass" and report["site"] == site and report["task_id"] == task_id,
            "task report identity")
    marker = json.loads((run / "COMPLETED.json").read_text())
    identity_path = run / "identity.json"
    identity = json.loads(identity_path.read_text())
    require(marker["backend_sha256"] == sha256_file(run / "active_backend.h5") and
            marker["proposal_ledger_sha256"] == sha256_file(run / "proposal_ledger.jsonl") and
            marker["identity_sha256"] == sha256_file(identity_path) and
            report["identity_sha256"] == sha256_file(identity_path) and
            report["completed_sha256"] == sha256_file(run / "COMPLETED.json"),
            "completed artifact identity")
    require(identity["site"] == site and identity["prior_id"] == "ppe1" and
            identity["posterior_target_sha256"] == task["target_sha256"] and
            identity["walker_sha256"] == task["population_sha256"] and
            identity["walker_coordinates_sha256"] == task["population_sha256"] and
            identity["pool_sha256"] == task["pool_sha256"] and
            identity["seed"] == task["sampler_seed"] and
            identity["move_configuration"] == task["move_configuration"] and
            identity["coordinate_system_id"] == "ppe1_prior_unit_logit_boundary_v2" and
            identity["observation_selection_sha256"] ==
            json.loads((root / "manifests" / f"{site}_tasks.json").read_text())["observation_selection_sha256"],
            "sampler identity differs from locked task manifest")
    with np.load(task["population_path"], allow_pickle=False) as saved:
        initial = np.asarray(saved["sampler"], dtype=float)
    require(sha256_file(Path(task["population_path"])) == task["population_sha256"], "population identity")
    backend = emcee.backends.HDFBackend(str(run / "active_backend.h5"), read_only=True)
    chain = np.asarray(backend.get_chain(), dtype=float)
    logprob = np.asarray(backend.get_log_prob(), dtype=float)
    blobs = backend.get_blobs()
    require(chain.shape == (512, 64, 18) and blobs.shape[:2] == (512, 64), "chain/blob shape")
    require(np.all(np.isfinite(chain)), "finite retained coordinates")
    audit = ledger_summary(run / "proposal_ledger.jsonl")
    require(sum(audit["accepted_by_step"]) == int(np.sum(backend.accepted)) == report["accepted_count"],
            "backend/audit acceptance")
    z = np.concatenate((initial[None, :, :], chain), axis=0)
    unit = _sigmoid(z)
    jump = np.diff(unit, axis=0)
    jump_sq = jump**2
    total_jump_sq = np.sum(jump_sq, axis=2)
    moved = total_jump_sq > 0.0
    block = {}
    for name, (start, end) in WINDOWS.items():
        one = total_jump_sq[start:end]
        movement = moved[start:end]
        walker_mean = one.mean(axis=0)
        dwell = dwell_lengths(movement)
        block[name] = {
            "accepted": int(sum(audit["accepted_by_step"][start:end])),
            "proposals": int((end - start) * 64),
            "acceptance_fraction": float(sum(audit["accepted_by_step"][start:end]) / ((end - start) * 64)),
            "moving_walkers": int(np.sum(np.any(movement, axis=0))),
            "mean_squared_jump_including_zeros": float(np.mean(one)),
            "median_walker_mean_squared_jump": float(np.median(walker_mean)),
            "per_parameter_mean_squared_jump": np.mean(jump_sq[start:end], axis=(0, 1)).tolist(),
            "median_dwell_steps": float(np.median(dwell)),
            "maximum_dwell_steps": int(np.max(dwell)),
        }
    boundary = {}
    for name, (start, end) in WINDOWS.items():
        values = unit[start + 1:end + 1]
        boundary[name] = {
            "lower_001_by_parameter": np.mean(values <= 0.01, axis=(0, 1)).tolist(),
            "upper_099_by_parameter": np.mean(values >= 0.99, axis=(0, 1)).tolist(),
            "any_near_boundary_walker_fraction": float(np.mean(np.any((values <= 0.01) | (values >= 0.99), axis=2))),
        }
    for step in range(0, 513, 16):
        physical = np.asarray([posterior.sampling_geometry.map_with_jacobian(row).physical
                               for row in z[step]])
        for parameter, name in enumerate(posterior.prior.names):
            trace_writer.writerow([site, task_id, task["initialization"], task["realization"],
                                   task["move"], step, name,
                                   float(np.median(z[step, :, parameter])),
                                   float(np.median(unit[step, :, parameter])),
                                   float(np.median(physical[:, parameter]))])
    components = {name: {window: finite_median(blobs[start:end][name])
                         for window, (start, end) in WINDOWS.items()}
                  for name in blobs.dtype.names}
    predictions = prediction_summaries(posterior, z, logprob)
    return {
        "site": site, "task_id": task_id, "initialization": task["initialization"],
        "realization": task["realization"], "move": task["move"],
        "attempt": report["attempt"], "run_path": str(run),
        "seed": task["sampler_seed"], "population_sha256": task["population_sha256"],
        "elapsed_seconds": report["elapsed_seconds"],
        "acceptance_by_walker": (np.asarray(backend.accepted, dtype=float) / 512.0).tolist(),
        "audit": audit, "blocks": block, "boundary": boundary,
        "components": components, "predictions": predictions,
        "late_parameter_median_unit": np.median(unit[257:], axis=(0, 1)).tolist(),
        "late_parameter_iqr_unit": (np.quantile(unit[257:], 0.75, axis=(0, 1)) -
                                    np.quantile(unit[257:], 0.25, axis=(0, 1))).tolist(),
        "ensemble_mean_unit": np.mean(unit[1:], axis=1).tolist(),
    }


def efficiency(group: list[dict]) -> dict:
    series = np.stack([np.asarray(row["ensemble_mean_unit"], dtype=float) for row in group], axis=1)
    require(series.shape == (512, 5, 18), "independent ensemble series")
    try:
        tau_full = np.asarray(emcee.autocorr.integrated_time(series, tol=0), dtype=float)
        tau_half = np.asarray(emcee.autocorr.integrated_time(series[256:], tol=0), dtype=float)
    except Exception as exc:
        return {"status": "inadequate", "reason": f"autocorrelation estimator: {type(exc).__name__}"}
    valid = np.isfinite(tau_full) & np.isfinite(tau_half) & (tau_full > 0) & (512 >= 50 * tau_full) & (np.abs(tau_full - tau_half) <= 0.2 * tau_full)
    if not np.all(valid):
        return {"status": "inadequate", "valid_parameter_count": int(np.sum(valid)),
                "tau_full": tau_full.tolist(), "tau_half": tau_half.tolist(),
                "unit": "independent ensemble-mean time series; not walker-level posterior ESS"}
    ess = 512 * 5 / tau_full
    evaluations = 512 * 64 * 5
    hours = sum(float(row["elapsed_seconds"]) for row in group) / 3600
    return {"status": "estimable", "unit": "independent ensemble-mean time series",
            "tau": tau_full.tolist(), "ess": ess.tolist(),
            "ess_per_evaluation": (ess / evaluations).tolist(),
            "ess_per_hour": (ess / hours).tolist(),
            "mcse_unit_mean": (np.std(series, axis=(0, 1), ddof=1) / np.sqrt(ess)).tolist()}


def main() -> None:
    cfg, frozen, obs, root = settings()
    accounting_gate = json.loads((root / "validation" / "all_sampling_tasks_accounted.json").read_text())
    require(accounting_gate["schema"] == "mcmc-iter008-all-sampling-tasks-accounted-v1" and
            accounting_gate["outcome"] == "pass" and
            len(accounting_gate["selected_attempts"]) == 60,
            "complete reviewed per-task terminal accounting gate")
    selected_attempts = accounting_gate["selected_attempts"]
    output = root / "diagnostics"
    output.mkdir(exist_ok=True)
    rows = []
    trace_path = output / "trace_medians_every_16_steps.csv"
    with trace_path.open("x", newline="", encoding="utf-8") as handle:
        trace_writer = csv.writer(handle)
        trace_writer.writerow(["site", "task_id", "initialization", "realization", "move", "step", "parameter", "median_logit", "median_unit", "median_physical"])
        for site in cfg["sites"]:
            posterior = posterior_for(site, frozen, obs)
            manifest = json.loads((root / "manifests" / f"{site}_tasks.json").read_text())
            require(len(manifest["tasks"]) == 30 and [row["task_id"] for row in manifest["tasks"]] == list(range(30)), "task manifest completeness")
            for task in manifest["tasks"]:
                rows.append(one_task(root, site, task, posterior, trace_writer, selected_attempts))
    require(len(rows) == 60, "complete screen")
    comparison = []
    paired = []
    for site in cfg["sites"]:
        for policy in ("I1", "I2"):
            for realization in range(5):
                triple = {row["move"]: row for row in rows if row["site"] == site and
                          row["initialization"] == policy and row["realization"] == realization}
                require(set(triple) == {"M0", "M1", "M2"} and
                        len({row["population_sha256"] for row in triple.values()}) == 1,
                        "paired same-population move contrast")
                baseline = triple["M0"]["blocks"]["late_combined"]["mean_squared_jump_including_zeros"]
                paired.append({"site": site, "initialization": policy, "realization": realization,
                               "population_sha256": triple["M0"]["population_sha256"],
                               "late_squared_jump_difference_M1_minus_M0":
                               triple["M1"]["blocks"]["late_combined"]["mean_squared_jump_including_zeros"] - baseline,
                               "late_squared_jump_difference_M2_minus_M0":
                               triple["M2"]["blocks"]["late_combined"]["mean_squared_jump_including_zeros"] - baseline})
    for site in cfg["sites"]:
        for move in ("M0", "M1", "M2"):
            policies = []
            for policy in ("I1", "I2"):
                group = [row for row in rows if row["site"] == site and row["move"] == move and row["initialization"] == policy]
                require(len(group) == 5 and {row["realization"] for row in group} == set(range(5)), "five realization completeness")
                sustained = [row["blocks"]["late_1"]["moving_walkers"] >= 48 and
                             row["blocks"]["late_2"]["moving_walkers"] >= 48 and
                             row["blocks"]["late_combined"]["median_walker_mean_squared_jump"] > 0
                             for row in group]
                policies.append({"policy": policy, "sustained_count": sum(sustained),
                                 "sustained_by_realization": sustained,
                                 "late_mean_squared_jump": [row["blocks"]["late_combined"]["mean_squared_jump_including_zeros"] for row in group],
                                 "late_parameter_medians": [row["late_parameter_median_unit"] for row in group],
                                 "efficiency": efficiency(group)})
            eligible = all(row["sustained_count"] >= 4 for row in policies)
            all_rows = [row for row in rows if row["site"] == site and row["move"] == move]
            scale = np.median(np.asarray([row["late_parameter_iqr_unit"] for row in all_rows]), axis=0)
            medians = [np.asarray(policy_row["late_parameter_medians"]) for policy_row in policies]
            within_spread = [np.ptp(values, axis=0) for values in medians]
            between_difference = np.abs(np.median(medians[0], axis=0) - np.median(medians[1], axis=0))
            comparison.append({"site": site, "move": move,
                               "sustained_exploration_eligible": eligible,
                               "median_within_run_iqr_unit": scale.tolist(),
                               "within_policy_median_ranges_unit": [value.tolist() for value in within_spread],
                               "initializations": policies,
                               "cross_initialization_median_unit_difference": between_difference.tolist()})
    summary = {"schema": "mcmc-iter008-comparison-v1", "result": "pass",
               "screen_tasks": 60, "screen_proposals": 1966080,
               "runtime_size_bytes": directory_size_bytes(root),
               "windows": WINDOWS, "tasks": rows, "comparison": comparison,
               "paired_move_contrasts": paired,
               "rhat": "not_reported; independent ensemble construction only",
               "decision": "fixed_screen_evidence_pending_independent_review_and_approved_rule"}
    require(summary["runtime_size_bytes"] <= cfg["storage_cap_bytes"], "Iter008 output cap")
    write_json_exclusive(output / "comparison.json", summary)
    compact = {key: value for key, value in summary.items() if key != "tasks"}
    write_json_exclusive(output / "comparison_compact.json", compact)
    print("MCMC_ITER008_DIAGNOSTICS_PASS", flush=True)


if __name__ == "__main__":
    main()
