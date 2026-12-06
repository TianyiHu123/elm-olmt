"""Reusable cached-prediction Sobol initialization for fixed three-stage targets."""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import emcee
import numpy as np

from .mcmc_three_stage_initialization import scrambled_sobol_prefix
from .mcmc_three_stage_likelihood import (
    FixedLikelihoodTarget, fixed_gap_ar1_gaussian_log_likelihood,
    gaussian_log_likelihood, joint_cn_log_likelihood,
)
from .mcmc_three_stage_posterior import ThreeStagePosterior


def write_json_exclusive(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def write_npz_exclusive(path: Path, **arrays: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        np.savez_compressed(stream, **arrays)


def predict_inventory(posterior: ThreeStagePosterior, *, count: int, seed: int,
                      batch_size: int = 16) -> dict[str, np.ndarray]:
    """Run the frozen surrogate exactly once for each distinct Sobol state."""
    if count != 2048 or batch_size <= 0 or posterior.prior.prior_id != "ppe1":
        raise ValueError("unsupported production inventory configuration")
    unit = scrambled_sobol_prefix(dimension=18, count=count, seed=seed)
    if len(np.unique(unit, axis=0)) != count:
        raise RuntimeError("scrambled Sobol inventory contains duplicate coordinates")
    physical = np.asarray(posterior.prior.inverse_unit(unit), dtype=np.float64)
    if not np.all(posterior.prior.support_mask(physical)):
        raise RuntimeError("Sobol inverse map escaped the exact PPE1 prior")
    gpp = np.empty((count, posterior.gpp_operator.count), dtype=np.float64)
    sr = np.empty((count, posterior.sr_operator.count), dtype=np.float64)
    stocks = np.empty((count, 2), dtype=np.float64)
    for start in range(0, count, batch_size):
        stop = min(count, start + batch_size)
        prediction = posterior.release.engine.predict(
            physical[start:stop], site=posterior.site,
            forcing=posterior.forcing, time=posterior.time,
            start=posterior.start, end=posterior.end,
            member_chunk=posterior.member_chunk,
        )
        if prediction.provenance.get("contains_elm_truth") is not False:
            raise RuntimeError("surrogate prediction indicates ELM target leakage")
        for local, index in enumerate(range(start, stop)):
            gpp[index] = posterior.gpp_operator.aggregate_predictions(
                np.asarray(prediction.gpp[local], dtype=np.float64), posterior.start)
            sr[index] = posterior.sr_operator.aggregate_predictions(
                np.asarray(prediction.sr[local], dtype=np.float64), posterior.start)
            stocks[index] = (float(prediction.totsomc[local]), float(prediction.totsomn[local]))
    if (not np.all(np.isfinite(gpp)) or not np.all(np.isfinite(sr))
            or not np.all(np.isfinite(stocks)) or np.any(stocks <= 0)):
        raise RuntimeError("Sobol inventory contains nonfinite or nonpositive predictions")
    return {"unit": unit, "physical": physical, "gpp": gpp, "sr": sr,
            "stocks_full": stocks, "candidate_id": np.arange(count, dtype=np.int64)}


def _correlation(values: np.ndarray, days: np.ndarray, lag: int) -> tuple[float | None, int]:
    lookup = {int(day): index for index, day in enumerate(days)}
    pairs = [(lookup[int(day)-lag], index) for index, day in enumerate(days)
             if int(day)-lag in lookup]
    if len(pairs) < 2:
        return None, len(pairs)
    left = np.asarray([values[i] for i, _ in pairs], dtype=np.float64)
    right = np.asarray([values[j] for _, j in pairs], dtype=np.float64)
    if np.std(left) == 0 or np.std(right) == 0:
        return None, len(pairs)
    result = float(np.corrcoef(left, right)[0, 1])
    return (result if math.isfinite(result) else None), len(pairs)


def _representatives(unit: np.ndarray, errors: np.ndarray) -> list[int]:
    if errors.ndim != 1 or len(errors) != len(unit) or not np.all(np.isfinite(errors)):
        raise ValueError("invalid estimation-period representative errors")
    ordered = np.lexsort((np.arange(len(errors)), errors))
    eligible = ordered[:len(errors) // 4]
    chosen = [int(ordered[0])]
    while len(chosen) < 8:
        remaining = eligible[~np.isin(eligible, np.asarray(chosen))]
        distance = np.min(np.sqrt(np.mean(
            (unit[remaining, None, :] - unit[np.asarray(chosen)][None, :, :]) ** 2,
            axis=2)), axis=1)
        best = np.lexsort((remaining, errors[remaining], -distance))[0]
        chosen.append(int(remaining[best]))
    return chosen


def estimate_flux_ar1(*, unit: np.ndarray, predictions: np.ndarray,
                      observed: np.ndarray, observation_sigma: np.ndarray,
                      surrogate_rmse: float, days: np.ndarray) -> dict[str, Any]:
    """Select and assess fixed AR(1) using estimation dates only."""
    count = len(observed)
    split = (2 * count) // 3
    if predictions.shape != (len(unit), count) or split < 4:
        raise ValueError("insufficient aligned flux observations")
    if not np.all(np.diff(days) > 0):
        raise ValueError("flux observation days are not strictly increasing")
    sigma = np.sqrt(np.square(observation_sigma) + surrogate_rmse ** 2)
    standardized = (observed[None, :] - predictions) / sigma[None, :]
    errors = np.sqrt(np.mean(np.square(standardized[:, :split]), axis=1))
    selected = _representatives(unit, errors)
    calendar = np.asarray(days[:split], dtype=np.float64)
    phase = 2.0 * math.pi * np.mod(calendar, 365.0) / 365.0
    design = np.column_stack((np.ones(split), np.sin(phase), np.cos(phase)))
    harmonic_valid = int(np.linalg.matrix_rank(design)) == 3
    estimates: list[float] = []
    per_state = []
    pair_count = int(np.sum(np.diff(days[:split]) == 1))
    for index in selected:
        residual = standardized[index, :split]
        if harmonic_valid:
            coefficients = np.linalg.lstsq(design, residual, rcond=None)[0]
            detrended = residual - design @ coefficients
            rho, actual_pairs = _correlation(detrended, days[:split], 1)
        else:
            coefficients = np.full(3, np.nan)
            rho, actual_pairs = None, pair_count
        if rho is not None:
            estimates.append(rho)
        per_state.append({"candidate_id": index, "estimation_rms": float(errors[index]),
                          "mean": float(coefficients[0]) if harmonic_valid else None,
                          "harmonic_sin": float(coefficients[1]) if harmonic_valid else None,
                          "harmonic_cos": float(coefficients[2]) if harmonic_valid else None,
                          "lag1": rho, "adjacent_pairs": actual_pairs})
    median = float(np.median(estimates)) if len(estimates) == 8 else None
    reasons = []
    if pair_count < 30:
        reasons.append("fewer_than_30_estimation_adjacent_pairs")
    if not harmonic_valid:
        reasons.append("invalid_estimation_harmonic_fit")
    if median is None or not 0.20 < median < 1.0:
        reasons.append("median_correlation_outside_qualified_range")
    qualified = not reasons
    later = []
    for index in selected:
        residual = standardized[index, split:]
        rho_lag1, pairs1 = _correlation(residual, days[split:], 1)
        if qualified and len(residual) > 1:
            gaps = np.diff(days[split:])
            innovation = residual[1:] - np.power(median, gaps) * residual[:-1]
            innovation_days = days[split+1:]
            innovation_lag1, innovation_pairs1 = _correlation(innovation, innovation_days, 1)
            innovation_lag7, innovation_pairs7 = _correlation(innovation, innovation_days, 7)
        else:
            innovation = np.asarray([], dtype=np.float64)
            innovation_lag1 = innovation_lag7 = None
            innovation_pairs1 = innovation_pairs7 = 0
        later.append({"candidate_id": index, "lag1": rho_lag1,
                      "adjacent_pairs": pairs1, "innovation_lag1": innovation_lag1,
                      "innovation_lag7": innovation_lag7,
                      "innovation_pairs_lag1": innovation_pairs1,
                      "innovation_pairs_lag7": innovation_pairs7,
                      "residual_bias": float(np.mean(residual)) if residual.size else None,
                      "residual_variance": float(np.var(residual)) if residual.size else None,
                      "innovation_bias": float(np.mean(innovation)) if innovation.size else None,
                      "innovation_variance": float(np.var(innovation)) if innovation.size else None})
    later_medians = [row["lag1"] for row in later if row["lag1"] is not None]
    later_median = float(np.median(later_medians)) if later_medians else None
    warnings = []
    if int(np.sum(np.diff(days[split:]) == 1)) < 30:
        warnings.append("inadequate_later_adjacent_coverage")
    if qualified and later_median is not None and abs(later_median - median) > 0.20:
        warnings.append("later_correlation_difference_above_0.20")
    return {"split_index": split, "total_observations": count,
            "estimation_days": [int(days[0]), int(days[split-1])],
            "assessment_days": [int(days[split]), int(days[-1])],
            "estimation_adjacent_pairs": pair_count,
            "assessment_adjacent_pairs": int(np.sum(np.diff(days[split:]) == 1)),
            "representatives": selected, "state_estimates": per_state,
            "median_estimation_rho": median, "qualified": qualified,
            "reasons": reasons, "assessment": later,
            "median_assessment_rho": later_median, "warnings": warnings}


def score_inventory(posterior: ThreeStagePosterior, cache: dict[str, np.ndarray],
                    targets: tuple[FixedLikelihoodTarget, FixedLikelihoodTarget]) -> dict[str, np.ndarray]:
    """Rescore immutable cached predictions without a surrogate call."""
    count = len(cache["physical"])
    prior = np.asarray(posterior.prior.log_density(cache["physical"]), dtype=np.float64)
    soil = posterior.observations.soil_cn
    covariance = soil.covariance_by_cv[posterior.cn_observation_cv]
    cn = np.asarray([joint_cn_log_likelihood(
        soil.observed_stocks, cache["stocks_full"][index], soil.depth_fraction,
        soil.total_bias_correction, covariance) for index in range(count)], dtype=np.float64)
    scores: dict[str, np.ndarray] = {"log_prior": prior, "log_cn_unweighted": cn}
    for target in targets:
        gpp = np.empty(count, dtype=np.float64)
        sr = np.empty(count, dtype=np.float64)
        for name, output, operator, days, rho in (
            ("gpp", gpp, posterior.gpp_operator, posterior.gpp_calendar_days, target.gpp_rho),
            ("sr", sr, posterior.sr_operator, posterior.sr_calendar_days, target.sr_rho),
        ):
            for index in range(count):
                values = cache[name][index]
                if rho is None:
                    output[index] = gaussian_log_likelihood(
                        operator.observed, values, operator.observation_sigma, operator.surrogate_rmse)
                else:
                    output[index] = fixed_gap_ar1_gaussian_log_likelihood(
                        operator.observed, values, operator.observation_sigma,
                        operator.surrogate_rmse, days, rho)
        scores[f"{target.target_id}_gpp"] = gpp
        scores[f"{target.target_id}_sr"] = sr
        scores[f"{target.target_id}_cn_weighted"] = target.cn_weight * cn
        scores[f"{target.target_id}_physical"] = prior + gpp + sr + target.cn_weight * cn
    if not all(np.all(np.isfinite(value)) for value in scores.values()):
        raise RuntimeError("cached-prediction target rescoring is nonfinite")
    return scores


def _rms_to_one(unit: np.ndarray, point: np.ndarray) -> np.ndarray:
    return np.sqrt(np.mean((unit - point[None, :]) ** 2, axis=1))


def select_pool_and_populations(*, unit: np.ndarray, physical: np.ndarray,
                                scores: dict[str, np.ndarray], targets: tuple[str, str],
                                population_seeds: list[int], geometry: Any) -> dict[str, Any]:
    """Deterministic 640-state pool and six disjoint 64-walker starts."""
    count = len(unit)
    if count != 2048 or len(physical) != count or len(population_seeds) != 6:
        raise ValueError("production pool input shape mismatch")
    rank = {target: np.lexsort((np.arange(count), -scores[f"{target}_physical"]))
            for target in targets}
    shortlist = set(map(int, rank[targets[0]][:count//4])) | set(map(int, rank[targets[1]][:count//4]))
    pool = []
    used: set[int] = set()
    for target in targets:
        for index in rank[target][:128]:
            item = int(index)
            if item not in used:
                pool.append(item)
                used.add(item)
    remaining = np.asarray(sorted(shortlist - used), dtype=np.int64)
    if pool and remaining.size:
        minimum = np.full(len(remaining), np.inf)
        for item in pool:
            minimum = np.minimum(minimum, _rms_to_one(unit[remaining], unit[item]))
    else:
        minimum = np.full(len(remaining), np.inf)
    while len(pool) < min(640, len(shortlist)) and len(remaining):
        order = np.lexsort((remaining, -minimum))
        position = int(order[0])
        chosen = int(remaining[position])
        pool.append(chosen)
        remaining = np.delete(remaining, position)
        minimum = np.delete(minimum, position)
        if len(remaining):
            minimum = np.minimum(minimum, _rms_to_one(unit[remaining], unit[chosen]))
    if len(pool) < 384:
        raise RuntimeError("favorable shortlist cannot supply six disjoint populations")
    pool_members = set(pool)
    populations: list[list[int]] = [[] for _ in range(6)]
    global_used: set[int] = set()
    for target in targets:
        target_added = [0] * 6
        ordinal = 0
        for item in rank[target]:
            index = int(item)
            if index not in pool_members or index in global_used:
                continue
            population = ordinal % 6
            if target_added[population] >= 16:
                break
            populations[population].append(index)
            global_used.add(index)
            target_added[population] += 1
            ordinal += 1
            if sum(target_added) == 96:
                break
        if target_added != [16] * 6:
            raise RuntimeError("pool cannot supply disjoint target anchors")
    for population in range(6):
        rng = np.random.default_rng(population_seeds[population])
        tie_order = rng.permutation(np.asarray(pool, dtype=np.int64))
        while len(populations[population]) < 64:
            available = np.asarray([i for i in tie_order if int(i) not in global_used], dtype=np.int64)
            if not len(available):
                raise RuntimeError("pool cannot supply disjoint diversity walkers")
            distances = np.min(np.sqrt(np.mean(
                (unit[available, None, :] - unit[np.asarray(populations[population])][None, :, :]) ** 2,
                axis=2)), axis=1)
            selected = int(available[int(np.argmax(distances))])
            populations[population].append(selected)
            global_used.add(selected)
    reports = []
    for population, selected in enumerate(populations):
        indices = np.asarray(selected, dtype=np.int64)
        chosen_unit = unit[indices]
        chosen_physical = physical[indices]
        if len(np.unique(chosen_physical, axis=0)) != 64:
            raise RuntimeError("starting population contains duplicate physical states")
        sampler = np.asarray(geometry.physical_to_sampler(chosen_physical), dtype=np.float64)
        centered = chosen_unit - np.mean(chosen_unit, axis=0)
        singular = np.linalg.svd(centered, compute_uv=False)
        separation = np.inf
        for row in range(63):
            separation = min(separation, float(np.min(_rms_to_one(chosen_unit[row+1:], chosen_unit[row]))))
        if (not np.all(np.isfinite(sampler)) or np.min(np.ptp(chosen_unit, axis=0)) <= 1e-6
                or singular[-1] / singular[0] <= 1e-6 or separation <= 0
                or not emcee.ensemble.walkers_independent(sampler)):
            raise RuntimeError(f"starting population {population} fails actual sampler geometry")
        reports.append({"population_id": population, "seed": population_seeds[population],
                        "candidate_indices": selected, "sampler": sampler,
                        "minimum_prior_unit_span": float(np.min(np.ptp(chosen_unit, axis=0))),
                        "singular_ratio": float(singular[-1] / singular[0]),
                        "minimum_separation": separation})
    return {"pool": pool, "shortlist_size": len(shortlist), "populations": reports}
