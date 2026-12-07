#!/usr/bin/env python3
"""Measure, without changing gates, the failed PPE2 preflight comparisons."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_info, threadpool_limits

from model_ELM.mcmc_calibration_config import build_posterior, load_config
from model_ELM.mcmc_calibration_initialization import write_json_exclusive
from model_ELM.mcmc_three_stage_artifacts import sha256_file
from model_ELM.mcmc_three_stage_likelihood import FixedLikelihoodTarget

from preflight_ppe2 import _predict, _reference


def _scores(results: list) -> np.ndarray:
    return np.asarray([[
        row.log_prior, row.log_likelihood_gpp, row.log_likelihood_sr,
        row.log_likelihood_cn, row.log_posterior,
    ] for row in results], dtype=np.float64)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--site", required=True)
    parser.add_argument("--threads", type=int, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    config = load_config(args.config)
    if args.site not in config["sites"] or config["run_kind"] != "integration_validation_fixture":
        raise ValueError("diagnostic site or run kind differs from approved configuration")
    expected_threads = {"ABBY": 4, "JERC": 2, "OSBS": 4, "SOAP": 2}
    if (args.threads != expected_threads[args.site]
            or any(os.environ.get(name) != str(args.threads) for name in
                   ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"))):
        raise ValueError("diagnostic thread setting differs from failed leaf")
    physical = _reference(config, args.site)
    posterior = build_posterior(config, args.site, FixedLikelihoodTarget("L0"))
    with threadpool_limits(limits=args.threads):
        pools = threadpool_info()
        if any(pool["num_threads"] != args.threads for pool in pools):
            raise RuntimeError("actual diagnostic numerical thread pool differs")
        chunk16 = _predict(posterior, physical, 16)
        chunk1 = _predict(posterior, physical, 1)
        coordinate = posterior.sampling_geometry.physical_to_sampler(physical[:2])
        mapped = np.asarray([
            posterior.sampling_geometry.map_with_jacobian(row).physical for row in coordinate
        ], dtype=np.float64)
        original_scores = _scores(posterior.evaluate_batch(physical[:2]))
        mapped_scores = _scores(posterior.evaluate_batch(mapped))
        transformed = posterior.evaluate_sampling_batch(coordinate)
    chunk_comparisons = {}
    for key in ("gpp_raw", "gpp", "sr", "stocks"):
        left, right = chunk16[key], chunk1[key]
        tol = (config["flux_prediction_tolerance"] if key != "stocks"
               else config["prediction_tolerance"])
        difference = np.abs(left - right)
        bound = tol["absolute"] + tol["relative"] * np.abs(left)
        flat = int(np.argmax(difference))
        index = tuple(int(value) for value in np.unravel_index(flat, difference.shape))
        chunk_comparisons[key] = {
            "shape": list(left.shape), "maximum_absolute_difference": float(difference[index]),
            "maximum_relative_difference": float(np.max(difference / np.maximum(np.abs(left), 1e-30))),
            "exceedance_count": int(np.sum(difference > bound)),
            "maximum_location": list(index),
            "reference_value": float(left[index]), "chunk1_value": float(right[index]),
            "limit_at_maximum": float(bound[index]),
        }
    sampling_scores = _scores([row.physical for row in transformed])
    sampling_target = np.asarray([row.log_sampling_posterior for row in transformed])
    jacobian = np.asarray([row.log_abs_det_jacobian for row in transformed])
    physical_difference = np.abs(mapped - physical[:2])
    report = {
        "schema": "mcmc-iter014-ppe2-preflight-diagnostic-v1", "site": args.site,
        "threads": args.threads, "thread_pools": pools,
        "source_config_sha256": sha256_file(args.config),
        "locked_thresholds": {"flux": config["flux_prediction_tolerance"],
                              "stock": config["prediction_tolerance"],
                              "scores": config["source_score_tolerance"]},
        "chunk16_vs_chunk1": chunk_comparisons,
        "coordinate": {
            "maximum_physical_absolute_roundtrip": float(np.max(physical_difference)),
            "maximum_physical_relative_roundtrip": float(np.max(
                physical_difference / np.maximum(np.abs(physical[:2]), 1e-30))),
            "physical_input": physical[:2].tolist(), "mapped_physical": mapped.tolist(),
            "original_physical_scores": original_scores.tolist(),
            "mapped_physical_scores": mapped_scores.tolist(),
            "sampling_physical_scores": sampling_scores.tolist(),
            "sampling_target_scores": sampling_target.tolist(),
            "analytical_jacobian": jacobian.tolist(),
            "original_vs_mapped_target_max_abs": float(np.max(np.abs(
                original_scores[:, 4] - mapped_scores[:, 4]))),
            "mapped_vs_sampling_physical_target_max_abs": float(np.max(np.abs(
                mapped_scores[:, 4] - sampling_scores[:, 4]))),
            "sampling_density_identity_max_abs": float(np.max(np.abs(
                sampling_target - sampling_scores[:, 4] - jacobian))),
        },
        "nonproposal_surrogate_evaluations": 38,
        "fixture_proposals": 0,
        "classification": "diagnostic_only_no_gate_change",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    write_json_exclusive(args.output, report)
    print(f"ITER014_PPE2_PREFLIGHT_DIAGNOSTIC_PASS site={args.site}", flush=True)


if __name__ == "__main__":
    main()
