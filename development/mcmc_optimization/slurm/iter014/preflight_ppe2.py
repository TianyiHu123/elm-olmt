#!/usr/bin/env python3
"""Bounded four-site PPE2 release, posterior, and threading preflight."""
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
from model_ELM.mcmc_three_stage_artifacts import sha256_file
from model_ELM.mcmc_three_stage_initialization import scrambled_sobol_prefix
from model_ELM.mcmc_three_stage_likelihood import (
    FixedLikelihoodTarget, fixed_gap_ar1_gaussian_log_likelihood,
)


def _reference(config: dict, site: str) -> np.ndarray:
    from model_ELM.mcmc_prior import Prior18
    prior = Prior18.from_directory(config["prior"]["prior_id"], config["prior"]["design_root"])
    seed = config["sobol_seed_base"] + config["site_indices"][site]
    unit = scrambled_sobol_prefix(dimension=18, count=16, seed=seed)
    physical = np.asarray(prior.inverse_unit(unit), dtype=np.float64)
    if physical.shape != (16, 18) or not np.all(prior.support_mask(physical)):
        raise RuntimeError("PPE2 benchmark reference is outside physical support")
    return physical


def _predict(posterior: object, physical: np.ndarray, chunk: int) -> dict[str, np.ndarray]:
    release = posterior.release.engine.predict(
        physical, site=posterior.site, forcing=posterior.forcing,
        time=posterior.time, start=posterior.start, end=posterior.end,
        member_chunk=chunk,
    )
    if release.provenance.get("contains_elm_truth") is not False:
        raise RuntimeError("PPE2 preflight detected upstream target leakage")
    result = {
        "gpp_raw": np.asarray(release.gpp_raw, dtype=np.float64),
        "gpp": np.asarray(release.gpp, dtype=np.float64),
        "sr": np.asarray(release.sr, dtype=np.float64),
        "stocks": np.column_stack((release.totsomc, release.totsomn)).astype(np.float64),
    }
    if (result["gpp"].shape != (16, posterior.end - posterior.start)
            or result["gpp_raw"].shape != result["gpp"].shape
            or result["sr"].shape != result["gpp"].shape
            or result["stocks"].shape != (16, 2)
            or not all(np.all(np.isfinite(value)) for value in result.values())
            or np.any(result["gpp"] < 0)
            or not np.array_equal(result["gpp"], np.maximum(result["gpp_raw"], 0))):
        raise RuntimeError("PPE2 inference output shape, finiteness or GPP gate failed")
    return result


def _score_matrix(results: list) -> np.ndarray:
    return np.asarray([[
        row.log_prior, row.log_likelihood_gpp, row.log_likelihood_sr,
        row.log_likelihood_cn, row.log_posterior,
    ] for row in results], dtype=np.float64)


def probe(config_path: Path, site: str, threads: int, attempt: int) -> None:
    config_started = time.perf_counter()
    config = load_config(config_path)
    config_load = time.perf_counter() - config_started
    if (config["run_kind"] != "integration_validation_fixture"
            or site not in config["sites"] or threads not in (1, 2, 4)):
        raise ValueError("PPE2 preflight site, thread or run kind differs from contract")
    for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        if os.environ.get(name) != str(threads):
            raise ValueError(f"numerical-library thread environment mismatch: {name}")
    if not 1 <= attempt <= config["shared_retry_submissions"] + 1:
        raise ValueError("preflight attempt is outside approved retry envelope")
    output = Path(config["runtime_root"]) / "preflight" / site / f"attempt_{attempt:03d}"
    output.mkdir(parents=True, exist_ok=True)
    physical = _reference(config, site)
    started = time.perf_counter()
    posterior = build_posterior(config, site, FixedLikelihoodTarget("L0"))
    cold_load = time.perf_counter() - started
    observations = posterior.observations
    expected_counts = {
        "ABBY": (333, 1083), "JERC": (463, 2046),
        "OSBS": (414, 952), "SOAP": (252, 1068),
    }
    if (posterior.gpp_operator.count, posterior.sr_operator.count) != expected_counts[site]:
        raise RuntimeError("PPE2 observation eligibility differs from published release")
    reference = None
    timings = {}
    chunks = (16, 1, 2, 4) if threads == 4 else (16,)
    with threadpool_limits(limits=threads):
        pools = threadpool_info()
        if any(pool["num_threads"] != threads for pool in pools):
            raise RuntimeError("actual numerical-library thread pool differs from setting")
        for chunk in chunks:
            executions = []
            elapsed = []
            for _ in range(3):
                begin = time.perf_counter()
                executions.append(_predict(posterior, physical, chunk))
                elapsed.append(time.perf_counter() - begin)
            for repeat in executions[1:]:
                if any(not np.array_equal(executions[0][key], repeat[key]) for key in reference_keys()):
                    raise RuntimeError("same-setting PPE2 prediction replay differs")
            if reference is None:
                reference = executions[0]
            _within_prediction_tolerance(config, reference, executions[0])
            timings[str(chunk)] = {"warmup_seconds": elapsed[0],
                                   "timed_seconds": elapsed[1:]}
        raw_engine = posterior.release.engine.engine
        raw = np.empty_like(reference["gpp"])
        gated = np.empty_like(raw)
        sr = np.empty_like(raw)
        cn = raw_engine.predict_to_arrays(
            physical, site=site, forcing=posterior.forcing, time=posterior.time,
            start=posterior.start, end=posterior.end, gpp_raw_output=raw,
            gpp_output=gated, sr_output=sr, member_chunk=1,
        )
        direct = {"gpp_raw": raw, "gpp": gated, "sr": sr,
                  "stocks": np.asarray(cn, dtype=np.float64)}
        _within_prediction_tolerance(config, reference, direct)
        l0_results, l0_timing = posterior.evaluate_batch_timed(physical)
        l0 = _score_matrix(l0_results)
        weighted = build_posterior(config, site, FixedLikelihoodTarget("W8"))
        w8_results, w8_timing = weighted.evaluate_batch_timed(physical)
        w8 = _score_matrix(w8_results)
        matched_physical = _score_matrix(posterior.evaluate_batch(physical[:2]))
        sampling = posterior.evaluate_sampling_batch(
            posterior.sampling_geometry.physical_to_sampler(physical[:2]))
    tol = config["source_score_tolerance"]
    for scores in (l0, w8, matched_physical):
        if (not np.all(np.isfinite(scores))
                or np.max(np.abs(np.sum(scores[:, :4], axis=1) - scores[:, 4]))
                > tol["component_sum_absolute"]):
            raise RuntimeError("PPE2 preflight physical score accounting failed")
    batch_delta = np.max(np.abs(l0[:2] - matched_physical), axis=0)
    if (max(batch_delta[0], batch_delta[3]) > tol["prior_and_cn_absolute"]
            or max(batch_delta[1], batch_delta[2], batch_delta[4])
            > tol["flux_and_physical_absolute"]):
        raise RuntimeError("PPE2 physical scores depend on companion batch")
    for index, result in enumerate(sampling):
        if (not np.isfinite(result.log_sampling_posterior)
                or abs(result.physical.log_posterior + result.log_abs_det_jacobian
                       - result.log_sampling_posterior) > tol["component_sum_absolute"]
                or abs(result.physical.log_posterior - matched_physical[index, 4])
                > tol["flux_and_physical_absolute"]):
            raise RuntimeError("PPE2 sampling coordinate target identity failed")
    independent = []
    for name, operator, values in (("GPP", posterior.gpp_operator, reference["gpp"][0]),
                                   ("SR", posterior.sr_operator, reference["sr"][0])):
        predicted = operator.aggregate_predictions(values, posterior.start)
        variance = np.square(operator.observation_sigma) + operator.surrogate_rmse ** 2
        manual = float(-0.5 * np.sum(
            np.square(operator.observed - predicted) / variance
            + np.log(2.0 * np.pi * variance), dtype=np.float64))
        component = l0[0, 1 if name == "GPP" else 2]
        if abs(manual - component) > tol["flux_and_physical_absolute"]:
            raise RuntimeError(f"PPE2 independent {name} Gaussian reference differs")
        independent.append(manual)
    soil = observations.soil_cn
    residual = (np.log(soil.observed_stocks)
                - np.log(soil.depth_fraction * reference["stocks"][0])
                + soil.total_bias_correction)
    covariance = soil.covariance_by_cv[config["cn_observation_cv"]]
    sign, logdet = np.linalg.slogdet(covariance)
    if sign != 1 or not np.array_equal(covariance, covariance.T):
        raise RuntimeError("PPE2 joint C/N covariance is not symmetric positive definite")
    manual_cn = float(-0.5 * (residual @ np.linalg.solve(covariance, residual)
                               + logdet + 2.0 * np.log(2.0 * np.pi)))
    if (abs(manual_cn - l0[0, 3]) > tol["prior_and_cn_absolute"]
            or abs(8.0 * manual_cn - w8[0, 3]) > tol["prior_and_cn_absolute"]):
        raise RuntimeError("PPE2 independent joint C/N reference differs")
    _validate_gap_ar1_reference(tol["prior_and_cn_absolute"])
    path = output / f"reference_threads_{threads}.npz"
    write_npz_exclusive(path, physical=physical, **reference, l0=l0, w8=w8)
    report = {
        "schema": "mcmc-iter014-ppe2-preflight-probe-v1", "site": site,
        "run_kind": config["run_kind"], "threads": threads, "attempt": attempt,
        "source_config_sha256": sha256_file(config_path),
        "validated_configuration_load_seconds": config_load,
        "cold_release_and_observation_load_seconds": cold_load,
        "posterior_timing": {"L0": l0_timing, "W8": w8_timing},
        "thread_pools": pools, "chunk_timings": timings,
        "direct_released_reference_chunk": 1,
        "inference_implementation_id": config["surrogate"]["implementation_id"],
        "matched_batch_score_max_abs": batch_delta.tolist(),
        "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "reference_sha256": sha256_file(path),
        "nonproposal_surrogate_evaluations": 16 * (len(chunks) * 3 + 1 + 2) + 4,
        "fixture_proposals": 0,
        "observation_counts": {"GPP": posterior.gpp_operator.count,
                               "SR": posterior.sr_operator.count},
        "independent_reference": {"GPP": independent[0], "SR": independent[1],
                                  "CN": manual_cn},
    }
    write_json_exclusive(output / f"probe_threads_{threads}.json", report)
    print(f"ITER014_PPE2_PREFLIGHT_PROBE_PASS site={site} threads={threads}", flush=True)


def reference_keys() -> tuple[str, ...]:
    return ("gpp_raw", "gpp", "sr", "stocks")


def _validate_gap_ar1_reference(tolerance: float) -> None:
    observed = np.asarray([1.0, 2.0, 4.0])
    predicted = np.asarray([1.1, 1.8, 3.7])
    sigma = np.asarray([0.2, 0.3, 0.4])
    days = np.asarray([0, 1, 4], dtype=np.int64)
    rmse, rho = 0.1, 0.5
    variance = sigma * sigma + rmse * rmse
    z = (observed - predicted) / np.sqrt(variance)
    correlations = np.asarray([rho, rho ** 3])
    innovation_variance = 1.0 - correlations * correlations
    manual = -0.5 * float(
        z[0] * z[0] + np.log(2.0 * np.pi * variance[0])
        + np.sum(np.square(z[1:] - correlations * z[:-1]) / innovation_variance
                 + np.log(2.0 * np.pi * variance[1:] * innovation_variance))
    )
    actual = fixed_gap_ar1_gaussian_log_likelihood(
        observed, predicted, sigma, rmse, days, rho)
    if abs(actual - manual) > tolerance:
        raise RuntimeError("PPE2 gap-aware L1 AR(1) reference differs")


def _within_prediction_tolerance(config: dict, left: dict, right: dict) -> None:
    for key in reference_keys():
        a, b = left[key], right[key]
        tol = (config["flux_prediction_tolerance"] if key in ("gpp_raw", "gpp", "sr")
               else config["prediction_tolerance"])
        if (a.shape != b.shape or not np.all(np.isfinite(b))
                or np.any(np.abs(a - b) > tol["absolute"] + tol["relative"] * np.abs(a))):
            raise RuntimeError(f"PPE2 {key} source/chunk prediction parity failed")


def aggregate(config_path: Path, site: str, attempt: int) -> None:
    config = load_config(config_path)
    root = Path(config["runtime_root"]) / "preflight" / site / f"attempt_{attempt:03d}"
    loader_path = root / "observation_loader.json"
    loader = json.loads(loader_path.read_text(encoding="utf-8"))
    if (loader.get("result") != "pass"
            or loader.get("source_config_sha256")
            != sha256_file(config_path.parent / "observation_loader_config.json")):
        raise RuntimeError("old-new-old observation loader gate is missing or incompatible")
    reports = [json.loads((root / f"probe_threads_{threads}.json").read_text(encoding="utf-8"))
               for threads in (1, 2, 4)]
    config_hash = sha256_file(config_path)
    for threads, report in zip((1, 2, 4), reports, strict=True):
        expected_evaluations = 244 if threads == 4 else 100
        reference_path = root / f"reference_threads_{threads}.npz"
        if (report.get("schema") != "mcmc-iter014-ppe2-preflight-probe-v1"
                or report.get("site") != site or report.get("threads") != threads
                or report.get("attempt") != attempt
                or report.get("run_kind") != "integration_validation_fixture"
                or report.get("direct_released_reference_chunk") != 1
                or report.get("inference_implementation_id")
                != config["surrogate"]["implementation_id"]
                or report.get("source_config_sha256") != config_hash
                or report.get("nonproposal_surrogate_evaluations") != expected_evaluations
                or report.get("fixture_proposals") != 0
                or report.get("reference_sha256") != sha256_file(reference_path)):
            raise RuntimeError(f"PPE2 thread-{threads} probe input identity mismatch")
    arrays = []
    for threads in (1, 2, 4):
        with np.load(root / f"reference_threads_{threads}.npz", allow_pickle=False) as stored:
            arrays.append({key: np.asarray(stored[key]) for key in stored.files})
    reference = arrays[2]
    cross_thread_diagnostics = {}
    for threads, other in zip((1, 2), arrays[:2], strict=True):
        if not np.array_equal(reference["physical"], other["physical"]):
            raise RuntimeError("PPE2 diagnostic thread physical states differ")
        predictions = {}
        for key in reference_keys():
            left, right = reference[key], other[key]
            if (left.shape != right.shape or not np.all(np.isfinite(left))
                    or not np.all(np.isfinite(right))):
                raise RuntimeError(f"PPE2 diagnostic thread {key} shape or finiteness differs")
            policy = (config["flux_prediction_tolerance"]
                      if key in ("gpp_raw", "gpp", "sr")
                      else config["prediction_tolerance"])
            absolute = np.abs(left - right)
            reference_magnitude = float(np.max(np.abs(left)))
            predictions[key] = {
                "max_absolute_difference": float(np.max(absolute)),
                "reference_max_absolute_magnitude": reference_magnitude,
                "relative_to_reference_max_magnitude": (
                    float(np.max(absolute)) / reference_magnitude
                    if reference_magnitude else None),
                "diagnostic_tolerance_exceedances": int(np.count_nonzero(
                    absolute > policy["absolute"] + policy["relative"] * np.abs(left))),
            }
        scores = {}
        for key in ("l0", "w8"):
            left, right = reference[key], other[key]
            if (left.shape != right.shape or not np.all(np.isfinite(left))
                    or not np.all(np.isfinite(right))):
                raise RuntimeError(f"PPE2 diagnostic thread {key} score shape or finiteness differs")
            absolute = np.abs(left - right)
            left_order = left[:, 4, None] - left[:, 4][None, :]
            right_order = right[:, 4, None] - right[:, 4][None, :]
            scores[key] = {
                "max_absolute_difference_by_component": np.max(absolute, axis=0).tolist(),
                "reference_max_absolute_magnitude_by_component":
                    np.max(np.abs(left), axis=0).tolist(),
                "rank_inversions_beyond_approved_tie": int(np.count_nonzero(
                    (np.abs(left_order) > config["ranking_tie_absolute"])
                    & (np.sign(left_order) != np.sign(right_order)))),
            }
        cross_thread_diagnostics[str(threads)] = {
            "interpretation": "performance_and_thread_sensitivity_diagnostic_only",
            "prediction": predictions, "score": scores,
        }
    report = {
        "schema": "mcmc-iter014-ppe2-preflight-aggregate-v1", "site": site,
        "result": "pass", "source_config_sha256": sha256_file(config_path),
        "scientific_acceptance_threads": 4,
        "member_chunk": config["member_chunk"],
        "cross_thread_acceptance_policy": "four_thread_scientific_acceptance_v1",
        "cross_thread_diagnostic_threads": [1, 2],
        "cross_thread_diagnostics": cross_thread_diagnostics,
        "probe_report_sha256": {str(n): sha256_file(root / f"probe_threads_{n}.json")
                                for n in (1, 2, 4)},
        "nonproposal_surrogate_evaluations": sum(row["nonproposal_surrogate_evaluations"]
                                                 for row in reports),
        "fixture_proposals": 0,
    }
    write_json_exclusive(root / "aggregate.json", report)
    print(f"ITER014_PPE2_PREFLIGHT_AGGREGATE_PASS site={site}", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--site", required=True)
    parser.add_argument("--threads", type=int)
    parser.add_argument("--attempt", type=int, default=1)
    parser.add_argument("--phase", choices=("probe", "aggregate"), required=True)
    args = parser.parse_args()
    if args.phase == "probe":
        if args.threads is None:
            raise ValueError("probe requires a numerical-library thread setting")
        probe(args.config, args.site, args.threads, args.attempt)
    else:
        aggregate(args.config, args.site, args.attempt)


if __name__ == "__main__":
    main()
