#!/usr/bin/env python3
"""Fixed-four-thread, development-only PPE2 production-path numerical preflight."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import resource
import time

import numpy as np
from threadpoolctl import threadpool_info, threadpool_limits

from development.mcmc_optimization.slurm.iter014.preflight_ppe2 import (
    _predict, _score_matrix, _validate_gap_ar1_reference,
    _within_prediction_tolerance, reference_keys,
)
from model_ELM.mcmc_calibration_config import build_posterior, load_config
from model_ELM.mcmc_calibration_initialization import write_json_exclusive, write_npz_exclusive
from model_ELM.mcmc_calibration_sampling import sampler_identity, submitted_package_identity
from model_ELM.mcmc_prior import Prior18
from model_ELM.mcmc_three_stage_artifacts import sha256_file
from model_ELM.mcmc_three_stage_likelihood import (
    FixedLikelihoodTarget, fixed_gap_ar1_gaussian_log_likelihood,
)
from model_ELM.mcmc_three_stage_sampler import sampler_identity as normalize_identity


EXPECTED_COUNTS = {
    "ABBY": (333, 1083), "JERC": (463, 2046),
    "OSBS": (414, 952), "SOAP": (252, 1068),
}


def _reference(config: dict, site: str) -> tuple[list[str], np.ndarray]:
    split_path = Path(config["surrogate"]["snapshot_root"]) / "splits/member_split.json"
    if sha256_file(split_path) != config["surrogate"]["split_sha256"]:
        raise RuntimeError("PPE2 development split identity mismatch")
    split = json.loads(split_path.read_text(encoding="utf-8"))
    if split.get("development_count") != 819 or split.get("fixed_test_count") != 205:
        raise RuntimeError("PPE2 development/fixed-test counts differ")
    member_ids = split["development_member_ids_ranked"][:16]
    if len(member_ids) != 16 or set(member_ids) & set(split["fixed_test_member_ids_ranked"]):
        raise RuntimeError("reference vectors overlap the protected fixed test")
    unit_path = Path(config["prior"]["design_root"]) / "sobol18_1024_unit.txt"
    if sha256_file(unit_path) != config["prior"]["expected_source_hashes"][unit_path.name]:
        raise RuntimeError("PPE2 design unit table changed")
    unit = np.loadtxt(unit_path, dtype=np.float64)
    indices = [int(member[1:]) - 1 for member in member_ids]
    prior = Prior18.from_directory(config["prior"]["prior_id"],
                                   config["prior"]["design_root"])
    physical = np.asarray(prior.inverse_unit(unit[indices]), dtype=np.float64)
    if physical.shape != (16, 18) or not np.all(prior.support_mask(physical)):
        raise RuntimeError("PPE2 development reference vectors are outside prior support")
    return member_ids, physical


def _check_scores(config: dict, scores: np.ndarray) -> None:
    tolerance = config["source_score_tolerance"]
    if (scores.ndim != 2 or scores.shape[1] != 5
            or not np.all(np.isfinite(scores))
            or np.max(np.abs(np.sum(scores[:, :4], axis=1) - scores[:, 4]))
               > tolerance["component_sum_absolute"]):
        raise RuntimeError("production preflight physical-score component sum failed")


def _check_companions(config: dict, reference: np.ndarray,
                      other: np.ndarray) -> list[float]:
    tolerance = config["source_score_tolerance"]
    delta = np.max(np.abs(reference - other), axis=0)
    if (max(delta[0], delta[3]) > tolerance["prior_and_cn_absolute"]
            or max(delta[1], delta[2], delta[4])
               > tolerance["flux_and_physical_absolute"]):
        raise RuntimeError("production score depends on proposal companions")
    return delta.tolist()


def _manual_likelihood(config: dict, posterior: object,
                       prediction: dict, scores: np.ndarray) -> dict:
    tolerance = config["source_score_tolerance"]
    gaussian = {}
    for name, column in (("GPP", 1), ("SR", 2)):
        operator = posterior.gpp_operator if name == "GPP" else posterior.sr_operator
        predicted = operator.aggregate_predictions(prediction[name.lower()][0], posterior.start)
        variance = np.square(operator.observation_sigma) + operator.surrogate_rmse ** 2
        manual = float(-0.5 * np.sum(
            np.square(operator.observed - predicted) / variance
            + np.log(2.0 * np.pi * variance), dtype=np.float64))
        if abs(manual - scores[0, column]) > tolerance["flux_and_physical_absolute"]:
            raise RuntimeError(f"production {name} Gaussian likelihood reference failed")
        gaussian[name] = manual
    soil = posterior.observations.soil_cn
    residual = (np.log(soil.observed_stocks)
                - np.log(soil.depth_fraction * prediction["stocks"][0])
                + soil.total_bias_correction)
    covariance = soil.covariance_by_cv[config["cn_observation_cv"]]
    sign, logdet = np.linalg.slogdet(covariance)
    if sign != 1 or not np.array_equal(covariance, covariance.T):
        raise RuntimeError("production joint C/N covariance is not symmetric positive definite")
    cn = float(-0.5 * (residual @ np.linalg.solve(covariance, residual)
                       + logdet + 2.0 * np.log(2.0 * np.pi)))
    if abs(cn - scores[0, 3]) > tolerance["prior_and_cn_absolute"]:
        raise RuntimeError("production joint C/N reference failed")
    return {"GPP": gaussian["GPP"], "SR": gaussian["SR"], "CN": cn}


def _identity_smoke(config: dict, site: str, source_manifest: Path,
                    output: Path) -> str:
    """Construct and normalize the actual sampler identity without proposals."""
    target = FixedLikelihoodTarget("L0")
    target_path = output / "identity_target.json"
    population_path = output / "identity_population.json"
    summary_path = output / "identity_initialization.json"
    write_json_exclusive(target_path, target.identity())
    write_json_exclusive(population_path, {"role": "preflight_only", "site": site})
    write_json_exclusive(summary_path, {
        "role": "preflight_only", "site": site,
        "source_manifest_sha256": sha256_file(source_manifest),
        "package_manifest_sha256": sha256_file(
            source_manifest.with_name("package.sha256"))})
    identity = sampler_identity(
        config, site=site, target=target, target_path=target_path,
        population_path=population_path, summary_path=summary_path,
        seed=config["sampler_seed_base"] + 1000 * config["site_indices"][site],
        run_id=f"{config['iteration_id']}_{site.lower()}_preflight_identity",
        chain_role=f"{config['iteration_id']}_preflight_only",
        threads=config["numerical_library_threads"],
        source_manifest=source_manifest, run_kind="production_validation",
        target_slot=0, population_id=0)
    normalized, digest = normalize_identity(identity)
    if (normalized["prior_id"] != config["prior"]["prior_id"]
            or normalized["coordinate_system_id"]
               != config["coordinate"]["coordinate_system_id"]
            or normalized["scientific_configuration_sha256"]
               != config["_validated_source_sha256"]
            or normalized["run_kind"] != "production_validation"):
        raise RuntimeError("production identity construction differs from configuration")
    write_json_exclusive(output / "identity_smoke.json", normalized)
    return digest


def run(config_path: Path, site: str, source_manifest: Path,
        attempt: int) -> dict:
    started = time.perf_counter()
    config = load_config(config_path)
    if (config["run_kind"] != "production" or site not in config["sites"]
            or config["numerical_library_threads"] != 4
            or config["member_chunk"] != 16
            or not 1 <= attempt <= config["shared_retry_submissions"] + 1):
        raise ValueError("production preflight differs from approved setting")
    if any(os.environ.get(name) != "4" for name in (
            "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
            "NUMEXPR_NUM_THREADS")):
        raise RuntimeError("four-thread numerical environment is not active")
    submitted = (Path(config["runtime_root"]) / "submitted").resolve()
    if (not source_manifest.is_file()
            or not source_manifest.resolve().is_relative_to(submitted)):
        raise ValueError("preflight source manifest is outside submitted package")
    output = (Path(config["runtime_root"]) / "preflight" / site
              / f"attempt_{attempt:03d}")
    output.mkdir(parents=True, exist_ok=False)
    member_ids, physical = _reference(config, site)
    load_start = time.perf_counter()
    posterior = build_posterior(config, site, FixedLikelihoodTarget("L0"))
    load_seconds = time.perf_counter() - load_start
    if (posterior.gpp_operator.count, posterior.sr_operator.count) != EXPECTED_COUNTS[site]:
        raise RuntimeError("released PPE2 observation counts differ")
    with threadpool_limits(limits=4):
        pools = threadpool_info()
        if not pools or any(pool.get("num_threads") != 4 for pool in pools):
            raise RuntimeError("actual numerical-library thread pools are not four-thread")
        predictions = {}
        timings = {}
        for chunk in (16, 1, 2, 4):
            begin = time.perf_counter()
            predictions[chunk] = _predict(posterior, physical, chunk)
            timings[str(chunk)] = time.perf_counter() - begin
            _within_prediction_tolerance(config, predictions[16], predictions[chunk])
        replay = _predict(posterior, physical, 16)
        if any(not np.array_equal(predictions[16][key], replay[key])
               for key in reference_keys()):
            raise RuntimeError("fixed four-thread, chunk-16 replay differs")
        raw_engine = posterior.release.engine.engine
        raw = np.empty_like(predictions[16]["gpp"])
        gated = np.empty_like(raw)
        sr = np.empty_like(raw)
        cn = raw_engine.predict_to_arrays(
            physical, site=site, forcing=posterior.forcing, time=posterior.time,
            start=posterior.start, end=posterior.end,
            gpp_raw_output=raw, gpp_output=gated, sr_output=sr, member_chunk=1)
        direct = {"gpp_raw": raw, "gpp": gated, "sr": sr,
                  "stocks": np.asarray(cn, dtype=np.float64)}
        _within_prediction_tolerance(config, predictions[16], direct)
        score_contexts = {}
        direct_score_diagnostics = {}
        for target in (FixedLikelihoodTarget("L0"),
                       FixedLikelihoodTarget("L1", 0.5, 0.5),
                       FixedLikelihoodTarget("W8")):
            active = build_posterior(config, site, target)
            scores = {}
            for size in (1, 7, 16, 32):
                batch = np.concatenate((physical, physical))[:size]
                scores[size] = _score_matrix(active.evaluate_batch(batch))
                _check_scores(config, scores[size])
            deltas = {str(size): _check_companions(
                config, scores[1], scores[size][:1]) for size in (7, 16, 32)}
            _check_companions(config, scores[16], scores[32][:16])
            active.member_chunk = 1
            direct_scores = _score_matrix(active.evaluate_batch(physical))
            active.member_chunk = config["member_chunk"]
            _check_scores(config, direct_scores)
            component_delta = np.max(np.abs(scores[16] - direct_scores), axis=0)
            tolerance = config["source_score_tolerance"]
            if (max(component_delta[0], component_delta[3])
                    > tolerance["prior_and_cn_absolute"]
                    or max(component_delta[1], component_delta[2], component_delta[4])
                    > tolerance["flux_and_physical_absolute"]):
                raise RuntimeError(f"production {target.target_id} direct chunk-1 score parity failed")
            left = scores[16][:, 4]
            right = direct_scores[:, 4]
            pairwise_left = left[:, None] - left[None, :]
            pairwise_right = right[:, None] - right[None, :]
            ranking_flips = int(np.count_nonzero(
                np.triu((np.abs(pairwise_left) > config["ranking_tie_absolute"])
                        & (np.sign(pairwise_left) != np.sign(pairwise_right)), 1)))
            if ranking_flips:
                raise RuntimeError(f"production {target.target_id} direct chunk-1 ranking differs")
            direct_score_diagnostics[target.target_id] = {
                "component_max_abs_delta": component_delta.tolist(),
                "rank_inversions_beyond_tie": ranking_flips,
                "direct_reference_chunk": 1,
            }
            score_contexts[target.target_id] = {
                "scores": scores, "first_vector_companion_max_abs": deltas}
        l0 = score_contexts["L0"]["scores"][16]
        w8 = score_contexts["W8"]["scores"][16]
        manual = _manual_likelihood(config, posterior, predictions[16], l0)
        if abs(8.0 * manual["CN"] - w8[0, 3]) > 1e-10:
            raise RuntimeError("production W8 C/N weighting differs")
        _validate_gap_ar1_reference(config["source_score_tolerance"]["prior_and_cn_absolute"])
        for name, operator, days, column in (
                ("GPP", posterior.gpp_operator, posterior.gpp_calendar_days, 1),
                ("SR", posterior.sr_operator, posterior.sr_calendar_days, 2)):
            values = operator.aggregate_predictions(
                predictions[16][name.lower()][0], posterior.start)
            expected = fixed_gap_ar1_gaussian_log_likelihood(
                operator.observed, values, operator.observation_sigma,
                operator.surrogate_rmse, days, 0.5)
            actual = score_contexts["L1"]["scores"][1][0, column]
            if abs(expected - actual) > 5e-5:
                raise RuntimeError(f"production L1 {name} reference differs")
        mapped = posterior.sampling_geometry.physical_to_sampler(physical[:2])
        sampling = posterior.evaluate_sampling_batch(mapped)
        physical_scores = l0[:2]
        for index, row in enumerate(sampling):
            if (not np.isfinite(row.log_sampling_posterior)
                    or abs(row.physical.log_posterior + row.log_abs_det_jacobian
                           - row.log_sampling_posterior) > 1e-9
                    or abs(row.physical.log_posterior - physical_scores[index, 4]) > 5e-5):
                raise RuntimeError("production physical/sampling target accounting differs")
        prior = posterior.prior
        invalid = physical[0].copy()
        invalid[0] = prior.upper[0] * 2.0
        if (not np.isfinite(prior.log_density(physical[0]))
                or bool(prior.support_mask(invalid))
                or np.isfinite(prior.log_density(invalid))):
            raise RuntimeError("production prior support handling differs")
        saturated = np.full(18, 1000.0)
        try:
            posterior.sampling_geometry.sampler_to_unit(saturated)
        except Exception as error:
            if getattr(error, "details", {}).get("kind") != "unit_saturation":
                raise
        else:
            raise RuntimeError("PPE2 unit endpoint was accepted")
        pools_after = threadpool_info()
        if any(pool.get("num_threads") != 4 for pool in pools_after):
            raise RuntimeError("numerical-library thread pool changed during preflight")
    identity_sha = _identity_smoke(config, site, source_manifest, output)
    reference_path = output / "reference.npz"
    write_npz_exclusive(reference_path, physical=physical, **predictions[16],
                        l0=l0, l1=score_contexts["L1"]["scores"][16], w8=w8)
    report = {
        "schema": "mcmc-iter015-production-preflight-v1", "result": "pass",
        "site": site, "attempt": attempt, "run_kind": "production",
        "scientific_configuration_sha256": config["_validated_source_sha256"],
        "execution_checksum_manifest_sha256": sha256_file(source_manifest),
        "execution_package_manifest_sha256": submitted_package_identity(
            config, source_manifest)["execution_package_manifest_sha256"],
        "execution_package_id": source_manifest.resolve().parent.name,
        "development_member_ids": member_ids,
        "observation_counts": {"GPP": posterior.gpp_operator.count,
                               "SR": posterior.sr_operator.count},
        "threads": 4, "thread_pools_before": pools,
        "thread_pools_after": pools_after, "member_chunk": 16,
        "direct_released_reference_chunk": 1,
        "prediction_timings_seconds": timings,
        "cold_posterior_load_seconds": load_seconds,
        "elapsed_seconds": time.perf_counter() - started,
        "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "manual_likelihood": manual,
        "score_companion_max_abs": {
            key: value["first_vector_companion_max_abs"]
            for key, value in score_contexts.items()},
        "direct_score_parity": direct_score_diagnostics,
        "identity_smoke_sha256": identity_sha,
        "reference_sha256": sha256_file(reference_path),
        "nonproposal_surrogate_evaluations": 16 * 6 + 3 * (1 + 7 + 16 + 32 + 16) + 2,
        "fixture_proposals": 0,
    }
    write_json_exclusive(output / "preflight_report.json", report)
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--site", required=True)
    parser.add_argument("--source-manifest", required=True, type=Path)
    parser.add_argument("--attempt", type=int, default=1)
    args = parser.parse_args()
    report = run(args.config, args.site, args.source_manifest, args.attempt)
    print(f"ITER015_PRODUCTION_PREFLIGHT_PASS site={args.site} "
          f"evaluations={report['nonproposal_surrogate_evaluations']}", flush=True)


if __name__ == "__main__":
    main()
