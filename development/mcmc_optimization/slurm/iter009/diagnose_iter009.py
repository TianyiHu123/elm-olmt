#!/usr/bin/env python3
"""Validate the complete Iter009 matrix and produce bounded diagnostics and figures."""
from __future__ import annotations

from collections import Counter, defaultdict
import csv
import json
import math
import os
from pathlib import Path
import sys

import arviz as az
import emcee
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

REPO = Path("/xdisk/chopinsong/tianyihu/elm-olmt-mcmc")
sys.path.insert(0, str(REPO))
sys.path.insert(0, os.environ["ITER009_SUBMITTED_ROOT"])
from run_iter009 import settings, require
import run_iter008 as previous
from model_ELM.mcmc_prior import PARAMETER_NAMES
from model_ELM.mcmc_three_stage_artifacts import (
    directory_size_bytes, sha256_file, write_json_exclusive,
)
from model_ELM.mcmc_three_stage_sampler_geometry import _sigmoid

STEPS = 4096
WINDOWS = {"primary": (2048, 4096), "sensitivity_1025": (1024, 4096),
           "sensitivity_1537": (1536, 4096), "sensitivity_3073": (3072, 4096)}
BLOCKS = {f"block_{i+1}": (512*i, 512*(i+1)) for i in range(8)}
WIDE = {f"window_{i+1}": (1024*i, 1024*(i+1)) for i in range(4)}
COMPONENTS = ("log_physical_posterior", "log_prior", "log_likelihood_gpp",
              "log_likelihood_sr", "log_likelihood_cn", "log_abs_det_jacobian")


def diagnostic_dir(root: Path) -> Path:
    attempt = int(os.environ.get("ITER009_ATTEMPT", "1"))
    require(1 <= attempt <= 11, "diagnostic attempt scope")
    return root / "diagnostics" / f"attempt_{attempt:03d}"


def finite_median(array) -> float | None:
    values = np.asarray(array, dtype=float)
    values = values[np.isfinite(values)]
    return float(np.median(values)) if len(values) else None


def ledger_summary(path: Path) -> dict:
    transitions = Counter()
    per_step = defaultdict(Counter)
    identifiers = defaultdict(set)
    retained = Counter()
    accepted_by_step = np.zeros(STEPS, dtype=np.int64)
    per_move = defaultdict(Counter)
    per_walker = defaultdict(Counter)
    per_block_move_walker = defaultdict(Counter)
    events = Counter()
    accepted_endpoints = Counter()
    retained_endpoints = Counter()
    for line in path.open(encoding="utf-8"):
        if not line.strip():
            continue
        row = json.loads(line)
        step = int(row["global_step"])
        if row.get("schema") == "mcmc-iter006-retained-state-v1":
            require(0 <= step <= STEPS, "retained step range")
            retained[step] += 1
            for parameter in row.get("physical_endpoint_parameters", ()):
                index = PARAMETER_NAMES.index(parameter)
                side = "lower" if float(row["u"][index]) <= .5 else "upper"
                retained_endpoints[(parameter, side)] += 1
            continue
        transition = row.get("transition")
        require(transition in ("generated", "examined", "completed", "failed", "unexamined") and
                1 <= step <= STEPS, "proposal transition and step")
        transitions[transition] += 1
        per_step[step][transition] += 1
        if transition == "generated":
            identifier = row["proposal_id"]
            require(identifier not in identifiers[step], "duplicate proposal ID")
            identifiers[step].add(identifier)
        if transition == "completed":
            move = row["move"]
            walker = int(row["walker"])
            block = (step - 1) // 512
            require(0 <= walker < 64, "walker range")
            per_move[move]["proposals"] += 1
            per_walker[walker]["proposals"] += 1
            per_block_move_walker[(block, move, walker)]["proposals"] += 1
            if row["accepted"]:
                accepted_by_step[step - 1] += 1
                per_move[move]["accepted"] += 1
                per_walker[walker]["accepted"] += 1
                per_block_move_walker[(block, move, walker)]["accepted"] += 1
            for event in row.get("events", ()):
                key = (event.get("kind", "unknown"), event.get("parameter", "unknown"),
                       event.get("side", "unknown"))
                events[key] += 1
                if row["accepted"] and key[0] in ("natural_physical_endpoint", "physical_repair"):
                    accepted_endpoints[key[1:]] += 1
    expected = STEPS * 64
    require(transitions == Counter({"generated": expected, "examined": expected,
                                    "completed": expected}), "complete proposal transitions")
    require(len(retained) == STEPS + 1 and
            all(retained[i] == 64 for i in range(STEPS + 1)), "retained states")
    require(len(per_step) == STEPS and all(
        per_step[i]["generated"] == per_step[i]["examined"] ==
        per_step[i]["completed"] == len(identifiers[i]) == 64
        for i in range(1, STEPS + 1)), "per-step proposal accounting")
    return {"transition_counts": dict(transitions),
            "accepted_by_step": accepted_by_step.tolist(),
            "per_move": {key: dict(value) for key, value in per_move.items()},
            "per_walker": {str(key): dict(value) for key, value in per_walker.items()},
            "per_block_move_walker": [
                {"block": block + 1, "move": move, "walker": walker, **dict(counts)}
                for (block, move, walker), counts in sorted(per_block_move_walker.items())],
            "numerical_events": [
                {"kind": kind, "parameter": parameter, "side": side, "count": count}
                for (kind, parameter, side), count in sorted(events.items())],
            "accepted_endpoints": [
                {"parameter": parameter, "side": side, "count": count}
                for (parameter, side), count in sorted(accepted_endpoints.items())],
            "retained_endpoints": [
                {"parameter": parameter, "side": side, "count": count}
                for (parameter, side), count in sorted(retained_endpoints.items())]}


def dwell(movement: np.ndarray) -> tuple[float, int]:
    lengths = []
    for walker in range(64):
        current = 0
        for moved in movement[:, walker]:
            if moved:
                lengths.append(current)
                current = 0
            else:
                current += 1
        lengths.append(current)
    return float(np.median(lengths)), int(max(lengths))


def predictions(posterior, z: np.ndarray, task_id: int) -> list[dict]:
    steps = (2304, 2560, 2816, 3072, 3328, 3584, 3840, 4096)
    walkers = [(7 * task_id + 11 * index) % 64 for index in range(8)]
    coordinates = np.asarray([z[step, walker] for step, walker in zip(steps, walkers)])
    theta = np.asarray([posterior.sampling_geometry.map_with_jacobian(row).physical
                        for row in coordinates])
    inference = posterior.release.engine.predict(
        theta, site=posterior.site, forcing=posterior.forcing, time=posterior.time,
        start=posterior.start, end=posterior.end, member_chunk=posterior.member_chunk)
    require(inference.provenance.get("contains_elm_truth") is False,
            "prediction target leakage")
    soil = posterior.observations.soil_cn
    result = []
    for index, (step, walker) in enumerate(zip(steps, walkers)):
        gpp = posterior.gpp_operator.aggregate_predictions(
            np.asarray(inference.gpp[index]), posterior.start)
        sr = posterior.sr_operator.aggregate_predictions(
            np.asarray(inference.sr[index]), posterior.start)
        require((len(gpp), len(sr)) == ({"ABBY": (333, 1083),
                                        "JERC": (463, 2046)}[posterior.site]),
                "prediction day counts")
        depth = (np.asarray([inference.totsomc[index], inference.totsomn[index]]) *
                 np.asarray(soil.depth_fraction))
        result.append({"step": step, "walker": walker,
                       "gpp_mean": float(np.mean(gpp)),
                       "sr_mean": float(np.mean(sr)),
                       "gpp_rmse": float(np.sqrt(np.mean(
                           (gpp - posterior.gpp_operator.observed)**2))),
                       "sr_rmse": float(np.sqrt(np.mean(
                           (sr - posterior.sr_operator.observed)**2))),
                       "depth_adjusted_cn": depth.tolist(),
                       "observed_cn": np.asarray(soil.observed_stocks).tolist()})
    return result


def one_task(root: Path, site: str, task: dict, posterior, selected: dict,
             trace_writer, component_writer) -> dict:
    task_id = task["task_id"]
    choice = selected[f"{site}/{task_id:02d}"]
    attempt = int(choice["attempt"])
    run = Path(task["output_base"]) / f"attempt_{attempt:03d}"
    report_path = run / "sample_report.json"
    require(sha256_file(report_path) == choice["sample_report_sha256"],
            "selected report hash")
    report = json.loads(report_path.read_text())
    marker = json.loads((run / "COMPLETED.json").read_text())
    ident_path = run / "identity.json"
    ident = json.loads(ident_path.read_text())
    require(report["result"] == "pass" and report["site"] == site and
            report["task_id"] == task_id and
            marker["backend_sha256"] == sha256_file(run / "active_backend.h5") and
            marker["proposal_ledger_sha256"] == sha256_file(run / "proposal_ledger.jsonl") and
            marker["identity_sha256"] == sha256_file(ident_path) and
            report["identity_sha256"] == sha256_file(ident_path) and
            report["completed_sha256"] == sha256_file(run / "COMPLETED.json"),
            "completed artifact identity")
    require(ident["site"] == site and ident["prior_id"] == "ppe1" and
            ident["coordinate_system_id"] == "ppe1_prior_unit_logit_boundary_v2" and
            ident["posterior_target_sha256"] == task["target_sha256"] and
            ident["move_configuration"] == task["move_configuration"] and
            ident["seed"] == task["sampler_seed"] and
            ident["walker_sha256"] == task["population_sha256"],
            "task sampler identity")
    require(sha256_file(run / "first_512_parity.json") ==
            report["first_512_parity_sha256"], "parity identity")
    parity = json.loads((run / "first_512_parity.json").read_text())
    require(parity["status"] == ("pass" if task["move"] != "M3" else
                                 "new_M3_no_historical_counterpart"),
            "historical first-512 parity")
    for step in range(512, 4097, 512):
        checkpoint = run / "checkpoints" / f"step_{step:04d}"
        check = json.loads((checkpoint / "manifest.json").read_text())
        require(check["step"] == step and
                check["backend_sha256"] == sha256_file(checkpoint / "backend.h5"),
                "checkpoint identity")
    with np.load(task["population_path"], allow_pickle=False) as saved:
        initial = np.asarray(saved["sampler"], dtype=np.float64)
    backend = emcee.backends.HDFBackend(str(run / "active_backend.h5"), read_only=True)
    chain = np.asarray(backend.get_chain(), dtype=np.float64)
    logprob = np.asarray(backend.get_log_prob(), dtype=np.float64)
    blobs = backend.get_blobs()
    require(chain.shape == (STEPS, 64, 18) and blobs.shape[:2] == (STEPS, 64) and
            np.all(np.isfinite(chain)), "raw chain and blob shape")
    require(np.max(np.abs(logprob - blobs["log_physical_posterior"] -
                          blobs["log_abs_det_jacobian"])) <= 1e-9,
            "sampling/physical density identity")
    component_sum = (blobs["log_prior"] + blobs["log_likelihood_gpp"] +
                     blobs["log_likelihood_sr"] + blobs["log_likelihood_cn"])
    require(np.max(np.abs(component_sum - blobs["log_physical_posterior"])) <= 1e-10,
            "component sum")
    audit = ledger_summary(run / "proposal_ledger.jsonl")
    require(sum(audit["accepted_by_step"]) == int(np.sum(backend.accepted)) ==
            report["accepted_count"], "ledger/backend acceptance")
    z = np.concatenate((initial[None, :, :], chain), axis=0)
    unit = _sigmoid(z)
    physical = posterior.prior.inverse_unit(unit.reshape(-1, 18)).reshape(unit.shape)
    for step in (0, 512, 1024, 2048, 3072, 4096):
        for walker in (0, 17, 63):
            mapped = posterior.sampling_geometry.map_with_jacobian(z[step, walker]).physical
            require(np.allclose(physical[step, walker], mapped, rtol=1e-12,
                                atol=1e-12), "vectorized physical summary parity")
    jump = np.diff(unit, axis=0)
    squared = np.sum(jump * jump, axis=2)
    moving = squared > 0
    blocks = {}
    for name, (start, end) in {**BLOCKS, **WIDE}.items():
        sample = squared[start:end]
        movement = moving[start:end]
        dwell_median, dwell_maximum = dwell(movement)
        accepted = sum(audit["accepted_by_step"][start:end])
        blocks[name] = {"accepted": accepted,
                        "acceptance_fraction": accepted / (64 * (end - start)),
                        "moving_walkers": int(np.sum(np.any(movement, axis=0))),
                        "mean_squared_jump_including_zeros": float(np.mean(sample)),
                        "median_walker_mean_squared_jump": float(np.median(
                            np.mean(sample, axis=0))),
                        "median_dwell_steps": dwell_median,
                        "maximum_dwell_steps": dwell_maximum,
                        "lower_001": np.mean(unit[start+1:end+1] <= .01,
                                             axis=(0, 1)).tolist(),
                        "upper_099": np.mean(unit[start+1:end+1] >= .99,
                                             axis=(0, 1)).tolist()}
        for field in ("log_physical_posterior", "log_prior", "log_likelihood_gpp",
                      "log_likelihood_sr", "log_likelihood_cn"):
            component_writer.writerow([site, task_id, task["initialization"],
                                       task["realization"], task["move"], name,
                                       field, finite_median(blobs[field][start:end])])
    for step in range(0, STEPS + 1, 16):
        for parameter, name in enumerate(PARAMETER_NAMES):
            trace_writer.writerow([site, task_id, task["initialization"],
                                   task["realization"], task["move"], step, name,
                                   float(np.median(unit[step, :, parameter])),
                                   float(np.median(physical[step, :, parameter]))])
    primary = physical[2049:]
    median_physical = np.median(primary, axis=(0, 1))
    iqr_physical = (np.quantile(primary, .75, axis=(0, 1)) -
                    np.quantile(primary, .25, axis=(0, 1)))
    interval_physical = np.quantile(primary, [.05, .95], axis=(0, 1))
    picks = np.arange(2048, 4096, 128)
    physical_draws = np.asarray([posterior.sampling_geometry.map_with_jacobian(row).physical
                                 for step in picks for row in chain[step]])
    physical_summary = {"median": np.median(physical_draws, axis=0).tolist(),
                        "q05": np.quantile(physical_draws, .05, axis=0).tolist(),
                        "q95": np.quantile(physical_draws, .95, axis=0).tolist()}
    np.savez_compressed(diagnostic_dir(root) / "per_run" /
                        f"{site}_task_{task_id:02d}.npz",
                        ensemble_median_unit=np.median(unit[1:], axis=1),
                        ensemble_median_physical=np.median(physical[1:], axis=1),
                        physical_draws=physical_draws,
                        sampling_log_posterior_median=np.median(logprob, axis=1),
                        physical_log_posterior_median=np.median(
                            blobs["log_physical_posterior"], axis=1),
                        components=np.stack([np.median(blobs[field], axis=1)
                                             for field in COMPONENTS], axis=1))
    return {"site": site, "task_id": task_id, "initialization": task["initialization"],
            "realization": task["realization"], "move": task["move"],
            "run_path": str(run), "attempt": attempt,
            "population_sha256": task["population_sha256"],
            "elapsed_seconds": report["elapsed_seconds"],
            "blocks": blocks, "audit": audit,
            "primary_median_physical": median_physical.tolist(),
            "primary_iqr_physical": iqr_physical.tolist(),
            "primary_q05_physical": interval_physical[0].tolist(),
            "primary_q95_physical": interval_physical[1].tolist(),
            "physical_summary": physical_summary,
            "predictions": predictions(posterior, z, task_id),
            "acceptance_by_walker": (np.asarray(backend.accepted) / STEPS).tolist()}


def policy_diagnostics(group: list[dict], root: Path,
                       window: tuple[int, int] = WINDOWS["primary"]) -> dict:
    require(len(group) == 5 and {row["realization"] for row in group} == set(range(5)),
            "five independent realization inventory")
    start, end = window
    length = end - start
    series = np.stack([
        np.load(diagnostic_dir(root) / "per_run" /
                f"{row['site']}_task_{row['task_id']:02d}.npz")
        ["ensemble_median_physical"][start:end] for row in group], axis=0)
    require(series.shape == (5, length, 18), "independent physical ensemble median series")
    # Five independent ensembles are five chains. The 64 interacting walkers in
    # each ensemble are summarized before this calculation.
    rhat = []
    bulk_ess = []
    tau = []
    tau_half = []
    for parameter in range(18):
        values = series[:, :, parameter]
        try:
            rhat.append(float(az.rhat(values, method="rank")))
            bulk_ess.append(float(az.ess(values, method="bulk")))
            old_shape = values.T[:, :, None]
            full = float(emcee.autocorr.integrated_time(old_shape, tol=0)[0])
            half = float(emcee.autocorr.integrated_time(old_shape[length//2:], tol=0)[0])
        except Exception:
            rhat.append(None)
            bulk_ess.append(None)
            full = float("nan")
            half = float("nan")
        tau.append(full if math.isfinite(full) else None)
        tau_half.append(half if math.isfinite(half) else None)
    tau_ok = [a is not None and b is not None and a > 0 and
              length >= 50*a and abs(a-b) <= .2*a
              for a, b in zip(tau, tau_half)]
    rhat_ok = [value is not None and math.isfinite(value) and value <= 1.01
               for value in rhat]
    sustained = [row["blocks"]["block_7"]["moving_walkers"] >= 48 and
                 row["blocks"]["block_8"]["moving_walkers"] >= 48 and
                 row["blocks"]["block_7"]["median_walker_mean_squared_jump"] > 0 and
                 row["blocks"]["block_8"]["median_walker_mean_squared_jump"] > 0
                 for row in group]
    means = np.mean(series, axis=(0, 1))
    sd = np.std(series, axis=(0, 1), ddof=1)
    mcse = [float(sd[i] / np.sqrt(bulk_ess[i]))
            if bulk_ess[i] is not None and bulk_ess[i] > 0 else None
            for i in range(18)]
    cpu_hours = sum(4 * row["elapsed_seconds"] / 3600 for row in group)
    information_per_cpu_hour = [float(value / cpu_hours) if value is not None else None
                                for value in bulk_ess]
    return {"initialization": group[0]["initialization"],
            "window_steps": [start + 1, end],
            "sustained_by_realization": sustained,
            "sustained_count": sum(sustained),
            "rhat_ensemble_median_physical": rhat,
            "bulk_ess_ensemble_median_physical": bulk_ess,
            "tau_ensemble_median_physical": tau,
            "tau_last_half": tau_half,
            "tau_adequate_by_parameter": tau_ok,
            "rhat_adequate_by_parameter": rhat_ok,
            "mcse_ensemble_median_physical": mcse,
            "mean_ensemble_median_physical": means.tolist(),
            "descriptive_ess_per_cpu_hour": information_per_cpu_hour,
            "all_parameter_time_series_adequate": all(tau_ok) and all(rhat_ok)}


def configuration_diagnostics(site: str, move: str, rows: list[dict], root: Path) -> dict:
    group = [row for row in rows if row["site"] == site and row["move"] == move]
    require(len(group) == 10, "configuration ten runs")
    policies = [policy_diagnostics([row for row in group if row["initialization"] == name],
                                   root) for name in ("I1", "I2")]
    scale = np.median(np.asarray([row["primary_iqr_physical"] for row in group]), axis=0)
    medians = np.asarray([row["primary_median_physical"] for row in group])
    ratios = np.ptp(medians, axis=0) / np.maximum(scale, 1e-15)
    q05 = np.asarray([row["primary_q05_physical"] for row in group])
    q95 = np.asarray([row["primary_q95_physical"] for row in group])
    intervals_overlap = np.all(q05[:, None, :] <= q95[None, :, :], axis=(0, 1))
    cross_start_ok = bool(np.all(ratios <= .25) and np.all(intervals_overlap))
    stable = []
    for row in group:
        series = np.load(diagnostic_dir(root) / "per_run" /
                         f"{site}_task_{row['task_id']:02d}.npz")["ensemble_median_physical"]
        early = np.median(series[2048:3072], axis=0)
        late = np.median(series[3072:4096], axis=0)
        stable.append(bool(np.all(np.abs(late-early) <= .25 * np.maximum(scale, 1e-15))))
    eligible = (all(policy["sustained_count"] >= 4 for policy in policies) and
                all(policy["all_parameter_time_series_adequate"] for policy in policies) and
                cross_start_ok and all(stable))
    sensitivities = {}
    for name, window in WINDOWS.items():
        if name == "primary":
            continue
        sensitivity_policies = [policy_diagnostics(
            [row for row in group if row["initialization"] == policy], root, window)
            for policy in ("I1", "I2")]
        start, end = window
        sensitivity_medians = np.asarray([
            np.median(np.load(diagnostic_dir(root) / "per_run" /
                      f"{site}_task_{row['task_id']:02d}.npz")
                      ["ensemble_median_physical"][start:end], axis=0)
            for row in group])
        sensitivities[name] = {
            "window_steps": [start + 1, end],
            "policies": sensitivity_policies,
            "maximum_cross_run_median_range_over_primary_iqr": float(np.max(
                np.ptp(sensitivity_medians, axis=0) / np.maximum(scale, 1e-15)))}
    return {"site": site, "move": move, "policies": policies,
            "sensitivity_windows": sensitivities,
            "cross_run_median_range_over_iqr": ratios.tolist(),
            "all_pairwise_90pct_intervals_overlap": intervals_overlap.tolist(),
            "cross_start_adequate": cross_start_ok,
            "final_two_1024_stable_by_run": stable,
            "convergence_eligible": eligible,
            "median_primary_physical_log_posterior": float(np.median([
                np.median(np.load(diagnostic_dir(root) / "per_run" /
                                  f"{site}_task_{row['task_id']:02d}.npz")
                          ["physical_log_posterior_median"][2048:]) for row in group])),
            "median_cpu_hours": float(np.median([4 * row["elapsed_seconds"] / 3600
                                                   for row in group]))}


def efficiency_comparison(site: str, eligible: list[dict], rows: list[dict], root: Path) -> dict:
    if len(eligible) < 2:
        return {"status": "inconclusive", "reason": "fewer than two converged configurations"}
    scores = {}
    for config in eligible:
        move = config["move"]
        by_pair = {}
        for row in rows:
            if row["site"] != site or row["move"] != move:
                continue
            series = np.load(diagnostic_dir(root) / "per_run" /
                             f"{site}_task_{row['task_id']:02d}.npz")["ensemble_median_physical"][2048:]
            tau = np.asarray(emcee.autocorr.integrated_time(series[:, None, :], tol=0))
            if not (np.all(np.isfinite(tau)) and np.all(tau > 0) and
                    np.all(2048 >= 50 * tau)):
                return {"status": "inconclusive",
                        "reason": "individual-run autocorrelation inadequate for paired efficiency"}
            ess = 2048 / tau
            cpu_hours = 4 * row["elapsed_seconds"] / 3600
            by_pair[(row["initialization"], row["realization"])] = float(
                np.min(ess) / cpu_hours)
        scores[move] = by_pair
    rng = np.random.default_rng(20261201)
    comparisons = []
    moves = sorted(scores)
    for first_index, first in enumerate(moves):
        for second in moves[first_index+1:]:
            keys = sorted(scores[first])
            require(keys == sorted(scores[second]) and len(keys) == 10, "paired efficiency")
            ratio = np.asarray([scores[first][key] / scores[second][key]
                                for key in keys])
            boot = np.median(ratio[rng.integers(0, 10, size=(10000, 10))], axis=1)
            comparisons.append({"first": first, "second": second,
                                "paired_ratio": ratio.tolist(),
                                "median_ratio": float(np.median(ratio)),
                                "ratio_95pct_interval": np.quantile(boot, [.025, .975]).tolist()})
    winners = []
    for candidate in moves:
        if all((row["first"] == candidate and row["median_ratio"] >= 1.2 and
                row["ratio_95pct_interval"][0] > 1) or
               (row["second"] == candidate and 1 / row["median_ratio"] >= 1.2 and
                row["ratio_95pct_interval"][1] < 1)
               for row in comparisons if candidate in (row["first"], row["second"])):
            winners.append(candidate)
    return {"status": "winner" if len(winners) == 1 else "inconclusive",
            "winner": winners[0] if len(winners) == 1 else None,
            "measure": "minimum parameter ensemble-median ESS per CPU-hour",
            "comparisons": comparisons}


def make_figures(site: str, rows: list[dict], root: Path, configurations: list[dict]) -> dict:
    subset = [row for row in rows if row["site"] == site]
    moves = sorted({row["move"] for row in subset})
    colors = dict(zip(moves, ("#276a9e", "#d07b2d", "#3d936b")))
    figures = root / "figures" / diagnostic_dir(root).name / site
    figures.mkdir(parents=True, exist_ok=False)
    paths = {}
    # 1. Posterior evolution: independent ensemble trajectories and group median.
    fig, axes = plt.subplots(2, 1, figsize=(11, 7), sharex=True)
    for ax, policy in zip(axes, ("I1", "I2")):
        for move in moves:
            traces = []
            for row in subset:
                if row["move"] == move and row["initialization"] == policy:
                    trace = np.load(diagnostic_dir(root) / "per_run" /
                                    f"{site}_task_{row['task_id']:02d}.npz")
                    series = trace["physical_log_posterior_median"]
                    traces.append(series)
                    ax.plot(np.arange(1, STEPS+1), series, color=colors[move], alpha=.13,
                            linewidth=.6)
            ax.plot(np.arange(1, STEPS+1), np.median(traces, axis=0),
                    color=colors[move], label=move, linewidth=1.7)
        for step in range(512, 4097, 512):
            ax.axvline(step, color="gray", alpha=.15, linewidth=.7)
        ax.set_ylabel(f"{policy} physical log posterior")
        ax.legend(ncol=3)
    axes[-1].set_xlabel("Step")
    fig.tight_layout()
    path = figures / "posterior_evolution.png"
    fig.savefig(path, dpi=160)
    plt.close(fig)
    paths["posterior_evolution"] = str(path)
    # 2. Acceptance, movement, dwell by successive 512-step block.
    fig, axes = plt.subplots(3, 1, figsize=(10, 9), sharex=True)
    for move in moves:
        group = [row for row in subset if row["move"] == move]
        for ax, field in zip(axes, ("acceptance_fraction", "moving_walkers",
                                    "maximum_dwell_steps")):
            values = np.asarray([[row["blocks"][f"block_{b}"][field]
                                  for b in range(1, 9)] for row in group])
            center = np.median(values, axis=0)
            ax.plot(range(1, 9), center, label=move, color=colors[move])
            ax.fill_between(range(1, 9), np.min(values, axis=0),
                            np.max(values, axis=0), alpha=.13, color=colors[move])
    for ax, label in zip(axes, ("Acceptance", "Moving walkers", "Maximum dwell steps")):
        ax.set_ylabel(label)
        ax.legend(ncol=3)
    axes[-1].set_xlabel("512-step block")
    fig.tight_layout()
    path = figures / "acceptance_movement_dwell.png"
    fig.savefig(path, dpi=160)
    plt.close(fig)
    paths["acceptance_movement_dwell"] = str(path)
    # 3. Four parameter trajectories, independent spread, boundary occupancy.
    indices = [PARAMETER_NAMES.index(name) for name in ("k_s2", "k_s4", "leafcn", "frootcn")]
    fig, axes = plt.subplots(5, 1, figsize=(10, 12), sharex=False)
    for ax, index in zip(axes[:4], indices):
        for move in moves:
            values = np.asarray([
                np.load(diagnostic_dir(root) / "per_run" /
                        f"{site}_task_{row['task_id']:02d}.npz")
                ["ensemble_median_physical"][:, index]
                for row in subset if row["move"] == move])
            x = np.arange(1, STEPS+1)
            ax.plot(x, np.median(values, axis=0), color=colors[move], label=move)
            ax.fill_between(x, np.min(values, axis=0), np.max(values, axis=0),
                            color=colors[move], alpha=.1)
        ax.set_ylabel(PARAMETER_NAMES[index])
    boundary = np.asarray([
        np.median([np.asarray(row["blocks"]["block_8"]["lower_001"]) +
                   np.asarray(row["blocks"]["block_8"]["upper_099"])
                   for row in subset if row["move"] == move], axis=0)
        for move in moves])
    axes[4].imshow(boundary, aspect="auto", interpolation="nearest", cmap="magma")
    axes[4].set_yticks(range(len(moves)), moves)
    axes[4].set_xticks(range(18), PARAMETER_NAMES, rotation=90)
    axes[4].set_ylabel("Late boundary occupancy")
    axes[0].legend(ncol=3)
    axes[3].set_xlabel("Step")
    fig.tight_layout()
    path = figures / "parameter_traces_boundaries.png"
    fig.savefig(path, dpi=160)
    plt.close(fig)
    paths["parameter_traces_boundaries"] = str(path)
    # 4. Selected physical marginals and joint configuration comparison.
    fig, axes = plt.subplots(2, 2, figsize=(10, 8))
    for move in moves:
        draws = np.concatenate([
            np.load(diagnostic_dir(root) / "per_run" /
                    f"{site}_task_{row['task_id']:02d}.npz")["physical_draws"]
            for row in subset if row["move"] == move], axis=0)
        for ax, name in zip(axes.flat[:3], ("k_s4", "leafcn", "frootcn")):
            values = draws[:, PARAMETER_NAMES.index(name)]
            ax.hist(values, bins=40, density=True, histtype="step", linewidth=1.5,
                    label=move, color=colors[move])
            ax.set_xlabel(name)
        axes.flat[3].scatter(draws[::20, PARAMETER_NAMES.index("k_s4")],
                            draws[::20, PARAMETER_NAMES.index("frootcn")],
                            s=2, alpha=.16, label=move, color=colors[move])
    axes.flat[3].set_xlabel("k_s4")
    axes.flat[3].set_ylabel("frootcn")
    axes.flat[0].legend()
    axes.flat[3].legend()
    fig.tight_layout()
    path = figures / "marginal_joint_distributions.png"
    fig.savefig(path, dpi=160)
    plt.close(fig)
    paths["marginal_joint_distributions"] = str(path)
    # 5. Component trajectories and bounded prediction distributions.
    fig, axes = plt.subplots(3, 2, figsize=(11, 11))
    for move in moves:
        group = [row for row in subset if row["move"] == move]
        components = np.asarray([
            np.load(diagnostic_dir(root) / "per_run" /
                    f"{site}_task_{row['task_id']:02d}.npz")["components"]
            for row in group])
        for ax, field in zip(axes.flat[:3], ("log_likelihood_gpp",
                                            "log_likelihood_sr", "log_likelihood_cn")):
            index = COMPONENTS.index(field)
            ax.plot(np.arange(1, STEPS+1),
                    np.median(components[:, :, index], axis=0), color=colors[move],
                    label=move)
            ax.set_ylabel(field)
        gpp = [item["gpp_rmse"] for row in group for item in row["predictions"]]
        sr = [item["sr_rmse"] for row in group for item in row["predictions"]]
        axes.flat[3].scatter(gpp, sr, s=8, alpha=.4, color=colors[move], label=move)
        for index, ax in enumerate((axes.flat[4], axes.flat[5])):
            predicted = [item["depth_adjusted_cn"][index]
                         for row in group for item in row["predictions"]]
            observed = group[0]["predictions"][0]["observed_cn"][index]
            ax.hist(predicted, bins=35, density=True, histtype="step",
                    linewidth=1.4, color=colors[move], label=move)
            ax.axvline(observed, color="black", alpha=.4, linewidth=.8)
            ax.set_xlabel("Depth-adjusted C" if index == 0 else "Depth-adjusted N")
    axes.flat[3].set_xlabel("GPP daily RMSE")
    axes.flat[3].set_ylabel("SR daily RMSE")
    axes.flat[0].legend()
    axes.flat[3].legend()
    axes.flat[4].legend()
    fig.tight_layout()
    path = figures / "components_predictions.png"
    fig.savefig(path, dpi=160)
    plt.close(fig)
    paths["components_predictions"] = str(path)
    return paths


def main() -> None:
    cfg, frozen, observation, root, _ = settings()
    gate = json.loads((root / "validation/all_sampling_tasks_accounted.json").read_text())
    require(gate["schema"] == "mcmc-iter009-all-sampling-tasks-accounted-v1" and
            gate["outcome"] == "pass" and len(gate["selected_attempts"]) == 60,
            "complete terminal-accounting gate")
    selected = gate["selected_attempts"]
    output = diagnostic_dir(root)
    (output / "per_run").mkdir(parents=True, exist_ok=False)
    rows = []
    with (output / "trace_medians_every_16_steps.csv").open("x", newline="") as trace_handle, \
            (output / "component_windows.csv").open("x", newline="") as component_handle:
        trace_writer = csv.writer(trace_handle)
        component_writer = csv.writer(component_handle)
        trace_writer.writerow(("site", "task_id", "initialization", "realization",
                               "move", "step", "parameter", "median_unit", "median_physical"))
        component_writer.writerow(("site", "task_id", "initialization", "realization",
                                   "move", "window", "component", "median_log_likelihood"))
        for site in cfg["sites"]:
            posterior = previous.posterior_for(site, frozen, observation)
            manifest = json.loads((root / "manifests" / f"{site}_tasks.json").read_text())
            require(len(manifest["tasks"]) == 30 and
                    [row["task_id"] for row in manifest["tasks"]] == list(range(30)),
                    "site task manifest")
            for task in manifest["tasks"]:
                rows.append(one_task(root, site, task, posterior, selected,
                                     trace_writer, component_writer))
    require(len(rows) == 60, "all sixty diagnostic runs")
    comparisons = []
    site_decisions = {}
    figures = {}
    for site in cfg["sites"]:
        for policy in ("I1", "I2"):
            for realization in range(5):
                pair = [row for row in rows if row["site"] == site and
                        row["initialization"] == policy and
                        row["realization"] == realization]
                require(len(pair) == 3 and
                        len({row["population_sha256"] for row in pair}) == 1,
                        "matched population move comparison")
        configs = [configuration_diagnostics(site, move, rows, root)
                   for move in cfg["site_moves"][site]]
        comparisons.extend(configs)
        eligible = [row for row in configs if row["convergence_eligible"]]
        efficiency = efficiency_comparison(site, eligible, rows, root)
        site_decisions[site] = efficiency
        figures[site] = make_figures(site, rows, root, configs)
    result = {"schema": "mcmc-iter009-extended-comparison-v1",
              "result": "pass", "runs": 60, "proposals": 60*64*4096,
              "windows": WINDOWS, "blocks": BLOCKS, "wide_windows": WIDE,
              "tasks": rows, "configurations": comparisons,
              "site_decisions": site_decisions, "figures": figures,
              "ess_unit": "independent ensemble-median physical-parameter time series; not walker-level posterior-draw ESS",
              "prediction_scope": "eight fixed primary-window states per run; descriptive unless convergence passes",
              "runtime_size_bytes": directory_size_bytes(root)}
    require(result["runtime_size_bytes"] <= cfg["storage_cap_bytes"],
            "new root storage cap")
    write_json_exclusive(output / "comparison.json", result)
    write_json_exclusive(output / "comparison_compact.json",
                         {key: value for key, value in result.items() if key != "tasks"})
    with (output / "configuration_table.csv").open("x", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(("site", "move", "sustained_I1", "sustained_I2",
                         "max_cross_run_median_range_over_iqr", "rhat_max_I1",
                         "rhat_max_I2", "tau_adequate_I1", "tau_adequate_I2",
                         "convergence_eligible", "median_cpu_hours"))
        for row in comparisons:
            policies = row["policies"]
            writer.writerow((row["site"], row["move"],
                             policies[0]["sustained_count"], policies[1]["sustained_count"],
                             max(row["cross_run_median_range_over_iqr"]),
                             max((v for v in policies[0]["rhat_ensemble_median_physical"] if v is not None), default=""),
                             max((v for v in policies[1]["rhat_ensemble_median_physical"] if v is not None), default=""),
                             sum(policies[0]["tau_adequate_by_parameter"]),
                             sum(policies[1]["tau_adequate_by_parameter"]),
                             row["convergence_eligible"], row["median_cpu_hours"]))
    with (output / "per_run_metrics.csv").open("x", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(("site", "move", "initialization", "realization", "task_id",
                         "cpu_hours", "late_acceptance", "late_moving_walkers",
                         "late_max_dwell", "physical_log_posterior_median",
                         "gpp_likelihood_median", "sr_likelihood_median",
                         "cn_likelihood_median", "gpp_rmse_median",
                         "sr_rmse_median", "predicted_c_median", "predicted_n_median"))
        for row in rows:
            run_data = np.load(output / "per_run" /
                               f"{row['site']}_task_{row['task_id']:02d}.npz")
            components = run_data["components"][2048:]
            predicted = row["predictions"]
            writer.writerow((row["site"], row["move"], row["initialization"],
                             row["realization"], row["task_id"],
                             4 * row["elapsed_seconds"] / 3600,
                             row["blocks"]["block_8"]["acceptance_fraction"],
                             row["blocks"]["block_8"]["moving_walkers"],
                             row["blocks"]["block_8"]["maximum_dwell_steps"],
                             float(np.median(components[:, 0])),
                             float(np.median(components[:, 2])),
                             float(np.median(components[:, 3])),
                             float(np.median(components[:, 4])),
                             float(np.median([item["gpp_rmse"] for item in predicted])),
                             float(np.median([item["sr_rmse"] for item in predicted])),
                             float(np.median([item["depth_adjusted_cn"][0] for item in predicted])),
                             float(np.median([item["depth_adjusted_cn"][1] for item in predicted]))))
    lines = ["# Iter009 — extended MCMC configuration and convergence assessment", "",
             "All 60 fresh 64-walker × 4,096-step runs and 15,728,640 proposals are accounted for.",
             "The primary analysis window is steps 2049–4096; earlier and shorter windows are sensitivity checks, not presumed converged draws.",
             "", "## Decision and numerical evidence", "",
             "| Site | Move | Late movement I1/I2 | Max cross-run median difference / IQR | R-hat max I1/I2 | Adequate tau parameters I1/I2 | Convergence |",
             "| --- | --- | --- | ---: | --- | --- | --- |"]
    for row in comparisons:
        p = row["policies"]
        rhat = [max((v for v in q["rhat_ensemble_median_physical"] if v is not None),
                    default=float("nan")) for q in p]
        lines.append(f"| {row['site']} | {row['move']} | {p[0]['sustained_count']}/5, {p[1]['sustained_count']}/5 | {max(row['cross_run_median_range_over_iqr']):.3f} | {rhat[0]:.3f}/{rhat[1]:.3f} | {sum(p[0]['tau_adequate_by_parameter'])}/18, {sum(p[1]['tau_adequate_by_parameter'])}/18 | {'pass' if row['convergence_eligible'] else 'not established'} |")
    lines.extend(["", "A configuration needs every declared validity, late-movement, stationarity, independent-ensemble and cross-start gate before an information-per-CPU-hour ranking.",
                  "R-hat, ESS and MCSE summarize five independent ensemble-median physical-parameter time series per initialization. Interacting walkers are not counted as independent chains; these are not posterior-draw ESS or calibrated intervals.", ""])
    for site in cfg["sites"]:
        decision = site_decisions[site]
        lines.append(f"**{site}:** {decision['status']}" +
                     (f"; recommended move {decision['winner']}." if decision.get("winner") else
                      "; no defensible configuration winner under the predeclared gates."))
        for config in [row for row in comparisons if row["site"] == site]:
            conditions = []
            if any(p["sustained_count"] < 4 for p in config["policies"]):
                conditions.append("late movement")
            if not all(config["final_two_1024_stable_by_run"]):
                conditions.append("final-window stationarity")
            if not config["cross_start_adequate"]:
                conditions.append("cross-run physical agreement")
            if any(not p["all_parameter_time_series_adequate"] for p in config["policies"]):
                conditions.append("independent-ensemble R-hat or autocorrelation")
            lines.append(f"- {config['move']}: " +
                         ("all convergence checks pass" if not conditions else
                          "convergence unestablished due to " + ", ".join(conditions)) +
                         f"; median runtime {config['median_cpu_hours']:.2f} CPU-hours per run.")
    lines.extend(["", "## ESS, MCSE, computational cost and realization variation", "",
                  "Bulk ESS and MCSE below summarize independent ensemble-median physical-parameter time series; values are descriptive when the convergence gate fails.",
                  "", "| Site | Move | Min bulk ESS I1/I2 | k_s4 MCSE I1/I2 | frootcn MCSE I1/I2 | Min ESS per CPU-hour I1/I2 |",
                  "| --- | --- | --- | --- | --- | --- |"])
    ks4_index = PARAMETER_NAMES.index("k_s4")
    root_index = PARAMETER_NAMES.index("frootcn")
    for config in comparisons:
        p = config["policies"]
        ess = [min((v for v in q["bulk_ess_ensemble_median_physical"] if v is not None),
                   default=float("nan")) for q in p]
        information = [min((v for v in q["descriptive_ess_per_cpu_hour"] if v is not None),
                           default=float("nan")) for q in p]
        mcse_ks4 = [q["mcse_ensemble_median_physical"][ks4_index] for q in p]
        mcse_root = [q["mcse_ensemble_median_physical"][root_index] for q in p]
        lines.append(f"| {config['site']} | {config['move']} | {ess[0]:.1f}/{ess[1]:.1f} | {mcse_ks4[0] if mcse_ks4[0] is not None else float('nan'):.3g}/{mcse_ks4[1] if mcse_ks4[1] is not None else float('nan'):.3g} | {mcse_root[0] if mcse_root[0] is not None else float('nan'):.3g}/{mcse_root[1] if mcse_root[1] is not None else float('nan'):.3g} | {information[0]:.3g}/{information[1]:.3g} |")
    lines.extend(["", "For every configuration, all ten realization-level observations, including unfavorable runs, appear in `per_run_metrics.csv`. Per-parameter R-hat, ESS, MCSE, tau and cost values are in `comparison.json`.",
                  "", "## Analysis-window sensitivity", "",
                  "| Site | Move | Window | Max physical-median range / primary IQR | Max R-hat I1/I2 | Adequate tau I1/I2 |",
                  "| --- | --- | --- | ---: | --- | --- |"])
    for config in comparisons:
        for name, sensitivity in config["sensitivity_windows"].items():
            p = sensitivity["policies"]
            rhat = [max((v for v in q["rhat_ensemble_median_physical"] if v is not None),
                        default=float("nan")) for q in p]
            lines.append(f"| {config['site']} | {config['move']} | {sensitivity['window_steps'][0]}–{sensitivity['window_steps'][1]} | {sensitivity['maximum_cross_run_median_range_over_primary_iqr']:.3f} | {rhat[0]:.3f}/{rhat[1]:.3f} | {sum(p[0]['tau_adequate_by_parameter'])}/18, {sum(p[1]['tau_adequate_by_parameter'])}/18 |")
    lines.extend(["", "## Likelihood and bounded prediction comparisons", "",
                  "The values below are medians across the ten realization-level medians per site/move; brackets give their min–max range. Prediction values use eight fixed primary-window states per run.",
                  "", "| Site | Move | GPP/SR/CN log likelihood | GPP RMSE | SR RMSE | Predicted C/N versus observed C/N |",
                  "| --- | --- | --- | --- | --- | --- |"])
    for config in comparisons:
        group = [row for row in rows if row["site"] == config["site"] and
                 row["move"] == config["move"]]
        component_values = []
        prediction_values = []
        for row in group:
            data = np.load(output / "per_run" /
                           f"{row['site']}_task_{row['task_id']:02d}.npz")
            component_values.append(np.median(data["components"][2048:, 2:5], axis=0))
            prediction_values.append([
                np.median([item["gpp_rmse"] for item in row["predictions"]]),
                np.median([item["sr_rmse"] for item in row["predictions"]]),
                np.median([item["depth_adjusted_cn"][0] for item in row["predictions"]]),
                np.median([item["depth_adjusted_cn"][1] for item in row["predictions"]])])
        components = np.asarray(component_values)
        values = np.asarray(prediction_values)
        observed_cn = group[0]["predictions"][0]["observed_cn"]
        describe = lambda series: f"{np.median(series):.3g} [{np.min(series):.3g}, {np.max(series):.3g}]"
        lines.append(f"| {config['site']} | {config['move']} | {' / '.join(describe(components[:, i]) for i in range(3))} | {describe(values[:, 0])} | {describe(values[:, 1])} | {describe(values[:, 2])} / {describe(values[:, 3])} vs {observed_cn[0]:.3g} / {observed_cn[1]:.3g} |")
    lines.extend(["", "## Figures and supporting tables", ""])
    for site in cfg["sites"]:
        lines.append(f"### {site}")
        lines.append("")
        for key, path in figures[site].items():
            lines.append(f"- {key.replace('_', ' ').capitalize()}: `{path}`")
        lines.append("")
    lines.extend([f"- Configuration table: `{output / 'configuration_table.csv'}`",
                  f"- All 60 realization-level metrics: `{output / 'per_run_metrics.csv'}`",
                  f"- Component-window table: `{output / 'component_windows.csv'}`",
                  f"- Parameter trace table: `{output / 'trace_medians_every_16_steps.csv'}`",
                  f"- Full comparison and all per-run results: `{output / 'comparison.json'}` and `{output / 'per_run'}`",
                  "", "## Limits", "",
                  "Prediction comparisons use eight deterministic primary-window states per run and remain descriptive if convergence is not established. The 90% interval overlap and cross-run median gates are deliberately strict. Unfavorable runs remain in every table and figure. No observation, prior, surrogate, likelihood or campaign-plan change was made.", ""])
    (output / "summary.md").write_text("\n".join(lines), encoding="utf-8")
    published_summary = root / "diagnostics/summary.md"
    temporary_summary = root / "diagnostics" / f".summary_{output.name}.tmp"
    temporary_summary.write_text("\n".join(lines), encoding="utf-8")
    os.replace(temporary_summary, published_summary)
    print("MCMC_ITER009_DIAGNOSTICS_PASS", flush=True)


if __name__ == "__main__":
    main()
