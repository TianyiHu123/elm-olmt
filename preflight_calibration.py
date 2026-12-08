#!/usr/bin/env python3
"""Bounded site threading preflight using only Iter011 starting populations."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import resource
import time

import numpy as np
from threadpoolctl import threadpool_info, threadpool_limits

from model_ELM.mcmc_calibration_config import build_posterior, load_config
from model_ELM.mcmc_calibration_initialization import write_json_exclusive, write_npz_exclusive
from model_ELM.mcmc_calibration_sampling import sampler_identity
from model_ELM.mcmc_three_stage_artifacts import sha256_file
from model_ELM.mcmc_three_stage_likelihood import FixedLikelihoodTarget
from model_ELM.mcmc_three_stage_sampler import run_sampler_block


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _prediction_batch(posterior, physical: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    result = posterior.release.engine.predict(
        physical, site=posterior.site, forcing=posterior.forcing,
        time=posterior.time, start=posterior.start, end=posterior.end,
        member_chunk=posterior.member_chunk)
    if result.provenance.get("contains_elm_truth") is not False:
        raise RuntimeError("preflight forward model indicates target leakage")
    gpp = np.asarray([posterior.gpp_operator.aggregate_predictions(
        np.asarray(result.gpp[index], dtype=np.float64), posterior.start)
        for index in range(len(physical))], dtype=np.float64)
    sr = np.asarray([posterior.sr_operator.aggregate_predictions(
        np.asarray(result.sr[index], dtype=np.float64), posterior.start)
        for index in range(len(physical))], dtype=np.float64)
    stocks = np.column_stack((np.asarray(result.totsomc, dtype=np.float64),
                              np.asarray(result.totsomn, dtype=np.float64)))
    if not all(np.all(np.isfinite(value)) for value in (gpp, sr, stocks)):
        raise RuntimeError("preflight produced nonfinite physical predictions")
    return gpp, sr, stocks


def probe(config_path: Path, site: str, threads: int) -> None:
    config = load_config(config_path)
    if site not in config["sites"] or threads not in (1, 2, 4):
        raise ValueError("site/thread setting outside approved preflight")
    if any(os.environ.get(name) != str(threads) for name in (
            "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS")):
        raise ValueError("numerical library thread environment differs from requested setting")
    old = Path(config["iter011_root"]) / "preparation" / site
    populations = _read(old / "populations.json")
    population_path = Path(populations["populations"][0]["path"])
    with np.load(population_path, allow_pickle=False) as stored:
        physical = np.asarray(stored["physical"], dtype=np.float64)
        sampler = np.asarray(stored["sampler"], dtype=np.float64)
        inventory_indices = np.asarray(stored["inventory_indices"], dtype=np.int64)
    if physical.shape != (64, 18) or sampler.shape != (64, 18):
        raise RuntimeError("Iter011 preflight-only population has invalid shape")
    output = Path(config["runtime_root"]) / "preflight" / site
    output.mkdir(parents=True, exist_ok=True)
    target = FixedLikelihoodTarget("L0")
    posterior = build_posterior(config, site, target)
    with threadpool_limits(limits=threads):
        pools = threadpool_info()
        if any(pool["num_threads"] != threads for pool in pools):
            raise RuntimeError("actual numerical thread pool differs from requested setting")
        batches = []
        timing = []
        for repetition in range(4):
            started = time.perf_counter()
            batches.append(_prediction_batch(posterior, physical[:32]))
            timing.append(time.perf_counter() - started)
        for batch in batches[1:]:
            if any(not np.array_equal(first, second) for first, second in zip(batches[0], batch)):
                raise RuntimeError("same-setting fixed prediction batch is nondeterministic")
        score_results, breakdown = posterior.evaluate_batch_timed(physical[:32])
        scores = np.asarray([[value.log_prior, value.log_likelihood_gpp,
                              value.log_likelihood_sr, value.log_likelihood_cn,
                              value.log_posterior] for value in score_results], dtype=np.float64)
        if not np.all(np.isfinite(scores)):
            raise RuntimeError("preflight source score comparison is nonfinite")
        inventory = _read(old / "inventory.json")["candidates"]
        source = np.asarray([[
            inventory[int(index)]["source_components"]["log_prior"],
            inventory[int(index)]["source_components"]["log_likelihood_gpp"],
            inventory[int(index)]["source_components"]["log_likelihood_sr"],
            inventory[int(index)]["source_components"]["log_likelihood_cn"],
            inventory[int(index)]["source_scores"]["L0"],
        ] for index in inventory_indices[:32]], dtype=np.float64)
        source_delta = np.max(np.abs(scores - source), axis=0)
        if (max(source_delta[0], source_delta[3]) > 1e-10
                or max(source_delta[1], source_delta[2], source_delta[4]) > 5e-5
                or np.max(np.abs(scores[:, :4].sum(axis=1) - scores[:, 4])) > 1e-9):
            raise RuntimeError("preflight Iter011 source-score tolerance class failed")
        fixture_seconds = []
        fixture_sizes = []
        fixture_details = []
        original_timed = posterior.evaluate_batch_timed
        inference_clock = {"surrogate_seconds": 0.0, "posterior_total_seconds": 0.0,
                           "prior_seconds": 0.0, "alignment_likelihood_seconds": 0.0,
                           "batch_calls": 0}
        def instrumented_batch(matrix):
            result, timing_parts = original_timed(matrix)
            for name in ("surrogate_seconds", "total_seconds", "prior_seconds",
                         "alignment_likelihood_seconds"):
                key = "posterior_total_seconds" if name == "total_seconds" else name
                inference_clock[key] += timing_parts[name]
            inference_clock["batch_calls"] += 1
            return result, timing_parts
        posterior.evaluate_batch_timed = instrumented_batch
        for pair_index in (0, 1):
            for key in inference_clock:
                inference_clock[key] = 0 if key == "batch_calls" else 0.0
            seed = 125000 + 1000 * config["site_indices"][site] + pair_index
            run_id = f"iter012_preflight_{site.lower()}_threads{threads}_pair{pair_index}"
            identity = sampler_identity(
                config, site=site, target=target, target_path=old / "target_L0.json",
                population_path=population_path, summary_path=old / "populations.json",
                seed=seed, run_id=run_id, chain_role="iter012_thread_timing_fixture",
                threads=threads)
            run = output / f"threads_{threads}" / f"pair_{pair_index}"
            before = resource.getrusage(resource.RUSAGE_SELF)
            started = time.perf_counter()
            run_sampler_block(posterior=posterior, initial_sampler_coordinates=sampler,
                              run_directory=run, identity=identity,
                              target_iteration=8, checkpoint_interval=8, move_id="M3")
            elapsed = time.perf_counter() - started
            after = resource.getrusage(resource.RUSAGE_SELF)
            files = [path for path in run.rglob("*") if path.is_file()]
            total_bytes = sum(path.stat().st_size for path in files)
            ledger_bytes = (run / "proposal_ledger.jsonl").stat().st_size
            backend_bytes = (run / "active_backend.h5").stat().st_size
            checkpoint_bytes = sum(path.stat().st_size for path in files
                                   if "checkpoints" in path.parts)
            cpu_seconds = ((after.ru_utime - before.ru_utime)
                           + (after.ru_stime - before.ru_stime))
            fixture_seconds.append(elapsed)
            fixture_sizes.append(total_bytes)
            fixture_details.append({"pair_index": pair_index, "elapsed_seconds": elapsed,
                "cpu_seconds": cpu_seconds,
                "allocated_cpu_utilization_fraction": cpu_seconds / (4.0 * elapsed),
                "process_cpu_to_wall_ratio": cpu_seconds / elapsed,
                "inference": dict(inference_clock),
                "sampler_audit_storage_overhead_seconds": max(
                    0.0, elapsed - inference_clock["posterior_total_seconds"]),
                "ledger_bytes": ledger_bytes, "backend_bytes": backend_bytes,
                "checkpoint_bytes": checkpoint_bytes, "total_bytes": total_bytes,
                "peak_rss_kib": after.ru_maxrss})
    write_npz_exclusive(output / f"predictions_threads_{threads}.npz",
                        gpp=batches[0][0], sr=batches[0][1], stocks=batches[0][2],
                        source_scores=scores)
    report = {"schema": "mcmc-calibration-thread-probe-v1", "site": site,
              "threads": threads, "pools": pools,
              "warmup_seconds": timing[0], "timed_batch_seconds": timing[1:],
              "source_score_breakdown_seconds": breakdown,
              "fixture_seconds": fixture_seconds, "fixture_storage_bytes": fixture_sizes,
              "fixture_details": fixture_details,
              "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              "process_user_seconds": resource.getrusage(resource.RUSAGE_SELF).ru_utime,
              "process_system_seconds": resource.getrusage(resource.RUSAGE_SELF).ru_stime,
              "batch_predictions_sha256": sha256_file(output / f"predictions_threads_{threads}.npz"),
              "historical_source_max_abs_delta": source_delta.tolist(),
              "prediction_calls": 128, "parity_calls": 32,
              "sampler_fixture_proposals": 1024,
              "sampler_fixture_initial_evaluations": 128}
    write_json_exclusive(output / f"probe_threads_{threads}.json", report)
    print(f"CALIBRATION_THREAD_PROBE_PASS site={site} threads={threads}", flush=True)


def choose(config_path: Path, site: str, selection_output: Path | None = None) -> None:
    config = load_config(config_path)
    output = Path(config["runtime_root"]) / "preflight" / site
    reports = {threads: _read(output / f"probe_threads_{threads}.json") for threads in (1, 2, 4)}
    predictions = {}
    for threads in (1, 2, 4):
        with np.load(output / f"predictions_threads_{threads}.npz", allow_pickle=False) as saved:
            predictions[threads] = {key: np.asarray(saved[key]) for key in saved.files}
    tol = config["prediction_tolerance"]
    parity = config["source_score_tolerance"]
    tie = config["ranking_tie_absolute"]
    reference = predictions[1]
    comparisons = {}
    numerical_eligibility = {1: {"eligible": True, "reasons": ["reference_setting"],
                                 "same_setting_replay": "passed_in_probe"}}
    for threads in (2, 4):
        maximum = {}
        exceed_counts = {}
        reasons = []
        for key in ("gpp", "sr", "stocks"):
            left = reference[key]
            right = predictions[threads][key]
            if left.shape != right.shape or not np.all(np.isfinite(right)):
                raise RuntimeError("thread prediction shape or finiteness differs")
            delta = np.abs(left - right)
            selected_tolerance = (config.get("flux_prediction_tolerance", tol)
                                  if key in ("gpp", "sr") else tol)
            exceeded = (delta > selected_tolerance["absolute"]
                        + selected_tolerance["relative"] * np.abs(left))
            exceed_counts[key] = int(np.sum(exceeded))
            if exceed_counts[key]:
                reasons.append(f"element_wise_{key}_prediction_parity_failed")
            maximum[key] = float(np.max(delta))
        left = reference["source_scores"]
        right = predictions[threads]["source_scores"]
        if left.shape != right.shape or not np.all(np.isfinite(right)):
            raise RuntimeError("thread component-score shape or finiteness differs")
        component_delta = np.max(np.abs(left - right), axis=0)
        for column in (0, 3):
            if component_delta[column] > parity["prior_and_cn_absolute"]:
                reasons.append(f"component_{column}_prior_cn_parity_failed")
        for column in (1, 2, 4):
            if component_delta[column] > parity["flux_and_physical_absolute"]:
                reasons.append(f"component_{column}_flux_physical_parity_failed")
        component_sum_delta = float(np.max(np.abs(
            right[:, 0] + right[:, 1] + right[:, 2] + right[:, 3] - right[:, 4])))
        if component_sum_delta > parity["component_sum_absolute"]:
            reasons.append("component_sum_parity_failed")
        ranking_flips = 0
        for first in range(len(left)):
            for second in range(first+1, len(left)):
                if (abs(left[first, 4] - left[second, 4]) > tie
                        and np.sign(left[first, 4] - left[second, 4])
                        != np.sign(right[first, 4] - right[second, 4])):
                    ranking_flips += 1
        if ranking_flips:
            reasons.append("material_candidate_ranking_change")
        comparisons[threads] = maximum
        numerical_eligibility[threads] = {
            "eligible": not reasons, "reasons": reasons,
            "prediction_max_abs": maximum, "prediction_exceed_counts": exceed_counts,
            "component_max_abs": component_delta.tolist(),
            "component_sum_max_abs": component_sum_delta,
            "ranking_flips_outside_tie": ranking_flips,
            "same_setting_replay": "passed_in_probe"}
    times = {threads: reports[threads]["fixture_seconds"] for threads in (1, 2, 4)}
    baseline = float(np.median(times[1]))
    eligible = [1]
    for threads in (2, 4):
        if (numerical_eligibility[threads]["eligible"]
                and float(np.median(times[threads])) <= 0.90 * baseline
                and all(new < old for new, old in zip(times[threads], times[1]))):
            eligible.append(threads)
    best_time = min(float(np.median(times[threads])) for threads in eligible)
    selected = min(threads for threads in eligible
                   if float(np.median(times[threads])) <=
                   best_time * (1.0 + config["thread_practical_tie_fraction"]))
    projected_hours_with_allowance = 1.30 * max(times[selected]) * (2048 / 8) / 3600.0
    projected_peak_rss_gb_with_allowance = (
        1.30 * reports[selected]["peak_rss_kib"] * 1024 / 1e9)
    projected_site_storage_gib_with_allowance = (
        1.30 * max(reports[selected]["fixture_storage_bytes"])
        * (2048 / 8) * 12 / 2**30)
    if projected_hours_with_allowance > config["production_walltime_hours"][site]:
        raise RuntimeError("conservative production runtime exceeds approved walltime")
    if projected_peak_rss_gb_with_allowance > config["memory_derived_gb"]:
        raise RuntimeError("conservative sampler RSS exceeds approved task memory")
    if projected_site_storage_gib_with_allowance > 24:
        raise RuntimeError("conservative site chain storage exceeds 64-GiB root allocation")
    report = {"schema": "mcmc-calibration-thread-selection-v1", "site": site,
              "threads": selected, "eligible_threads": eligible,
              "fixture_seconds": times, "prediction_parity_max_abs": comparisons,
              "numerical_eligibility": numerical_eligibility,
              "median_end_to_end_seconds": {str(n): float(np.median(times[n])) for n in times},
              "selection_rule": "10_percent_median_and_both_paired_fixtures_then_2_percent_tie",
              "flux_prediction_tolerance": config.get("flux_prediction_tolerance", tol),
              "stock_prediction_tolerance": config["prediction_tolerance"],
              "selection_revision": config.get("numerical_revision_id", "original_contract"),
              "projected_production_hours_with_30_percent_allowance": projected_hours_with_allowance,
              "projected_peak_rss_gb_with_30_percent_allowance": projected_peak_rss_gb_with_allowance,
              "projected_site_chain_storage_gib_with_30_percent_allowance": projected_site_storage_gib_with_allowance,
              "probes_sha256": {str(n): sha256_file(output / f"probe_threads_{n}.json") for n in times}}
    write_json_exclusive(selection_output or output / "selected_threads.json", report)
    print(f"CALIBRATION_THREAD_SELECTION_PASS site={site} threads={selected}", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--site", required=True)
    parser.add_argument("--mode", choices=("probe", "choose"), required=True)
    parser.add_argument("--threads", type=int)
    parser.add_argument("--selection-output", type=Path)
    parser.add_argument("--source-manifest", type=Path)
    parser.add_argument("--attempt", type=int, default=1)
    args = parser.parse_args()
    config = load_config(args.config)
    if config.get("run_kind") == "production" and config.get("schema") == "mcmc-calibration-scientific-config-v2":
        if args.mode != "probe" or args.threads != config["numerical_library_threads"] \
                or args.source_manifest is None or args.selection_output is not None:
            raise ValueError("production preflight requires the fixed numerical setting and submitted source")
        from development.mcmc_optimization.slurm.iter015.preflight_production import run
        report = run(args.config, args.site, args.source_manifest, args.attempt)
        print(f"ITER015_PRODUCTION_PREFLIGHT_PASS site={args.site} "
              f"evaluations={report['nonproposal_surrogate_evaluations']}", flush=True)
        return
    if args.mode == "probe":
        if args.threads is None:
            raise ValueError("probe requires --threads")
        probe(args.config, args.site, args.threads)
    else:
        choose(args.config, args.site, args.selection_output)


if __name__ == "__main__":
    main()
