#!/usr/bin/env python3
"""Measure L0/W8 and rank effects of a failed PPE2 chunk-invariance gate."""
from __future__ import annotations

import argparse
import os
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_info, threadpool_limits

from model_ELM.mcmc_calibration_config import build_posterior, load_config
from model_ELM.mcmc_calibration_initialization import write_json_exclusive
from model_ELM.mcmc_three_stage_artifacts import sha256_file
from model_ELM.mcmc_three_stage_likelihood import (
    FixedLikelihoodTarget, gaussian_log_likelihood, joint_cn_log_likelihood,
)

from preflight_ppe2 import _predict, _reference


def _score(posterior: object, physical: np.ndarray,
           predictions: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
    prior = np.asarray(posterior.prior.log_density(physical), dtype=np.float64)
    if prior.shape != (16,) or not np.all(np.isfinite(prior)):
        raise RuntimeError("chunk score reference has invalid physical prior")
    gpp = np.empty(16, dtype=np.float64)
    sr = np.empty(16, dtype=np.float64)
    cn = np.empty(16, dtype=np.float64)
    soil = posterior.observations.soil_cn
    for index in range(16):
        gpp_pred = posterior.gpp_operator.aggregate_predictions(
            predictions["gpp"][index], posterior.start)
        sr_pred = posterior.sr_operator.aggregate_predictions(
            predictions["sr"][index], posterior.start)
        gpp[index] = gaussian_log_likelihood(
            posterior.gpp_operator.observed, gpp_pred,
            posterior.gpp_operator.observation_sigma,
            posterior.gpp_operator.surrogate_rmse,
        )
        sr[index] = gaussian_log_likelihood(
            posterior.sr_operator.observed, sr_pred,
            posterior.sr_operator.observation_sigma,
            posterior.sr_operator.surrogate_rmse,
        )
        cn[index] = joint_cn_log_likelihood(
            soil.observed_stocks, predictions["stocks"][index],
            soil.depth_fraction, soil.total_bias_correction,
            soil.covariance_by_cv[posterior.cn_observation_cv],
        )
    l0 = prior + gpp + sr + cn
    w8 = prior + gpp + sr + 8.0 * cn
    return {"prior": prior, "gpp": gpp, "sr": sr, "cn": cn,
            "l0": l0, "w8": w8}


def _difference(left: np.ndarray, right: np.ndarray) -> dict[str, object]:
    diff = np.abs(left - right)
    index = int(np.argmax(diff))
    return {"maximum_absolute": float(diff[index]),
            "median_absolute": float(np.median(diff)),
            "argmax_member": index,
            "reference_at_maximum": float(left[index]),
            "chunk1_at_maximum": float(right[index])}


def _rank_inversions(left: np.ndarray, right: np.ndarray, tie: float) -> int:
    a = left[:, None] - left[None, :]
    b = right[:, None] - right[None, :]
    upper = np.triu(np.ones(a.shape, dtype=bool), k=1)
    return int(np.sum(upper & (np.abs(a) > tie) & (np.sign(a) != np.sign(b))))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--site", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    config = load_config(args.config)
    if args.site not in config["sites"] or config["run_kind"] != "integration_validation_fixture":
        raise ValueError("chunk-score diagnostic site or run kind outside approved scope")
    for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        if os.environ.get(name) != "4":
            raise ValueError("chunk-score diagnostic requires frozen four-thread setting")
    physical = _reference(config, args.site)
    posterior = build_posterior(config, args.site, FixedLikelihoodTarget("L0"))
    with threadpool_limits(limits=4):
        pools = threadpool_info()
        if any(pool["num_threads"] != 4 for pool in pools):
            raise RuntimeError("actual numerical thread pool differs from four")
        chunk16 = _predict(posterior, physical, 16)
        chunk1 = _predict(posterior, physical, 1)
    score16 = _score(posterior, physical, chunk16)
    score1 = _score(posterior, physical, chunk1)
    changes = {name: _difference(score16[name], score1[name]) for name in score16}
    ranking = {name: _rank_inversions(score16[name], score1[name],
                                     config["ranking_tie_absolute"])
               for name in ("l0", "w8")}
    release_tol = {"absolute": 1e-6, "relative": 1e-6}
    release_exceedances = {}
    for name in ("gpp_raw", "gpp", "sr", "stocks"):
        left, right = chunk16[name], chunk1[name]
        release_exceedances[name] = int(np.sum(
            np.abs(left - right)
            > release_tol["absolute"] + release_tol["relative"] * np.abs(left)))
    report = {
        "schema": "mcmc-iter014-ppe2-chunk-score-impact-v1",
        "site": args.site, "threads": 4, "thread_pools": pools,
        "source_config_sha256": sha256_file(args.config),
        "surrogate_release_manifest_sha256": config["surrogate"]["release_manifest_sha256"],
        "physical_reference_seed": config["sobol_seed_base"] + config["site_indices"][args.site],
        "member_count": 16, "chunks": [16, 1],
        "score_component_changes": changes,
        "score_rank_inversions_beyond_1e-4_tie": ranking,
        "score_components_chunk16": {name: value.tolist() for name, value in score16.items()},
        "score_components_chunk1": {name: value.tolist() for name, value in score1.items()},
        "release_witness_tolerance": release_tol,
        "release_tolerance_exceedance_counts_on_new_full_window_batch": release_exceedances,
        "locked_iter014_thresholds": {"flux": config["flux_prediction_tolerance"],
                                     "stock": config["prediction_tolerance"],
                                     "scores": config["source_score_tolerance"],
                                     "rank_tie": config["ranking_tie_absolute"]},
        "nonproposal_surrogate_evaluations": 32,
        "fixture_proposals": 0,
        "classification": "diagnostic_only_no_gate_change",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    write_json_exclusive(args.output, report)
    print(f"ITER014_PPE2_CHUNK_SCORE_IMPACT_PASS site={args.site}", flush=True)


if __name__ == "__main__":
    main()
