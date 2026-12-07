#!/usr/bin/env python3
"""Capture a fixed PPE1 numerical reference before the selected surrogate merge.

This program is an approved compute-node work unit. It never reads ELM targets,
modifies historical products, or creates sampler proposals.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_info

from model_ELM.mcmc_three_stage_likelihood import (
    FixedLikelihoodTarget,
    fixed_gap_ar1_gaussian_log_likelihood,
    gaussian_log_likelihood,
    joint_cn_log_likelihood,
)
from model_ELM.mcmc_three_stage_observations import ObservationReleaseConfig
from model_ELM.mcmc_three_stage_posterior import load_three_stage_posterior
from model_ELM.mcmc_three_stage_release import (
    CONFIG_SCHEMA, IMPLEMENTATION_ID, ThreeStageReleaseConfig,
)


def sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def require(ok: bool, message: str) -> None:
    if not ok:
        raise RuntimeError(message)


def read_bound(path: Path, expected: str) -> dict:
    require(path.is_file() and sha(path) == expected, f"source hash mismatch: {path}")
    value = json.loads(path.read_text(encoding="utf-8"))
    require(isinstance(value, dict), f"expected JSON object: {path}")
    return value


def exclusive_json(path: Path, value: dict) -> None:
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def target_from_file(path: Path, expected_hash: str, route: dict, site: str) -> FixedLikelihoodTarget:
    record = read_bound(path, expected_hash)
    require(record.get("schema") == "mcmc-calibration-immutable-target-v1", "target schema")
    require(record.get("site") == site, "target site")
    require(record.get("routing_sha256") == route["_sha256"], "target routing binding")
    identity = record["likelihood_target"]
    require(identity in route["targets"], "target not in immutable route")
    target = FixedLikelihoodTarget(
        target_id=identity["target_id"],
        gpp_rho=identity["gpp_rho"],
        sr_rho=identity["sr_rho"],
    )
    require(target.identity() == identity, "target identity mismatch")
    return target


def flux_score(operator, predicted: np.ndarray, days: np.ndarray, rho: float | None) -> float:
    if rho is None:
        return gaussian_log_likelihood(
            operator.observed, predicted, operator.observation_sigma, operator.surrogate_rmse,
        )
    return fixed_gap_ar1_gaussian_log_likelihood(
        operator.observed, predicted, operator.observation_sigma,
        operator.surrogate_rmse, days, rho,
    )


def build_posterior(config: dict, scientific: dict, selected: dict, site: str):
    release = ThreeStageReleaseConfig(
        schema=CONFIG_SCHEMA, implementation_id=IMPLEMENTATION_ID,
        prior_id="ppe1", release_id="release_0001",
        release_root=Path(scientific["surrogate_release_root"]),
        snapshot_root=Path(scientific["snapshot_root"]),
        uncertainty_root=Path(scientific["uncertainty_root"]),
        uncertainty_handoff_sha256=scientific["uncertainty_handoff_sha256"],
        uncertainty_manifest_sha256=scientific["uncertainty_manifest_sha256"],
        uncertainty_validation_sha256=scientific["uncertainty_validation_sha256"],
        source_file=Path(scientific["surrogate_source_file"]),
        release_manifest_sha256=scientific["surrogate_release_manifest_sha256"],
        catalog_sha256=scientific["surrogate_catalog_sha256"],
        snapshot_sha256=scientific["snapshot_sha256"],
    )
    observation = ObservationReleaseConfig(
        schema=selected["schema"], release_root=Path(selected["release_root"]),
        release_id=selected["release_id"], snapshot_root=Path(selected["snapshot_root"]),
        catalog_sha256=selected["catalog_sha256"],
        release_manifest_sha256=selected["release_manifest_sha256"],
        validation_report_sha256=selected["validation_report_sha256"],
        snapshot_sha256=selected["snapshot_sha256"],
    )
    return load_three_stage_posterior(
        site=site, prior_id="ppe1", prior_root=scientific["ppe1_root"],
        surrogate_release=release, observation_release=observation,
        gpp_resolution="daily", sr_resolution="daily", cn_observation_cv=0.30,
        include_cn=True, start=720, end=61320, member_chunk=16,
        sampling_coordinate_system=config["coordinate_system_id"],
        likelihood_target=FixedLikelihoodTarget(),
    )


def capture_site(config: dict, scientific: dict, selected: dict, site: str, output_root: Path) -> dict:
    historical = Path(config["historical_root"]) / "initialization" / site
    cache_path = historical / "sobol_predictions.npz"
    require(sha(cache_path) == config["cache_sha256"][site], "historical Sobol cache hash")
    route_path = historical / "routing.json"
    route = read_bound(route_path, config["routing_sha256"][site])
    route["_sha256"] = config["routing_sha256"][site]
    require(route["site"] == site and route["target_ids"] == ["L1", "W8"], "historical route")
    targets = [FixedLikelihoodTarget()]
    targets.append(target_from_file(
        historical / "target_L1.json", config["target_l1_sha256"][site], route, site,
    ))
    targets.append(target_from_file(
        historical / "target_W8.json", config["target_w8_sha256"][site], route, site,
    ))
    require([target.target_id for target in targets] == ["L0", "L1", "W8"], "reference targets")

    indices = np.asarray(config["reference_cache_indices"], dtype=np.int64)
    require(indices.shape == (32,) and np.unique(indices).size == 32, "reference index count")
    with np.load(cache_path, allow_pickle=False) as cache:
        require(set(cache.files) == {"unit", "physical", "gpp", "sr", "stocks_full", "candidate_id"},
                "historical cache keys")
        require(cache["unit"].shape == (2048, 18), "historical unit cache shape")
        require(cache["physical"].shape == (2048, 18), "historical physical cache shape")
        require(np.array_equal(cache["candidate_id"], np.arange(2048)), "candidate IDs")
        original_unit = np.asarray(cache["unit"][indices], dtype=np.float64)
        original_physical = np.asarray(cache["physical"][indices], dtype=np.float64)
        cached_gpp = np.asarray(cache["gpp"][indices], dtype=np.float64)
        cached_sr = np.asarray(cache["sr"][indices], dtype=np.float64)
        cached_stocks = np.asarray(cache["stocks_full"][indices], dtype=np.float64)
    require(np.all((original_unit > 0.0) & (original_unit < 1.0)), "unit boundary")
    require(np.unique(original_physical, axis=0).shape[0] == 32, "duplicate historical vectors")

    posterior = build_posterior(config, scientific, selected, site)
    require(np.all(posterior.prior.support_mask(original_physical)), "historical prior support")
    sampler = np.log(original_unit) - np.log1p(-original_unit)
    mapped = [posterior.sampling_geometry.map_with_jacobian(row) for row in sampler]
    physical = np.asarray([item.physical for item in mapped], dtype=np.float64)
    unit = np.asarray([item.unit for item in mapped], dtype=np.float64)
    jacobian = np.asarray([item.log_abs_det_jacobian for item in mapped], dtype=np.float64)
    require(np.all(posterior.prior.support_mask(physical)), "mapped prior support")
    require(np.all(np.isfinite(jacobian)), "nonfinite Jacobian")
    require(np.allclose(unit, original_unit, rtol=0, atol=5e-16), "sampler unit round trip")
    require(np.allclose(physical, original_physical, rtol=1e-12, atol=0), "historical physical map")

    # Iter012 used 16-member calls. Match that call size; selected members have
    # different companions than in the cache. Predict and score the mapped
    # physical vectors so the stored transformed target is one exact state.
    predictions = []
    for first in range(0, 32, 16):
        prediction = posterior.release.engine.predict(
            physical[first:first + 16], site=site,
            forcing=posterior.forcing, time=posterior.time,
            start=720, end=61320, member_chunk=16,
        )
        require(prediction.provenance.get("contains_elm_truth") is False, "ELM target leakage")
        predictions.append(prediction)
    raw = np.concatenate([np.asarray(item.gpp_raw, dtype=np.float64) for item in predictions])
    gated = np.concatenate([np.asarray(item.gpp, dtype=np.float64) for item in predictions])
    sr = np.concatenate([np.asarray(item.sr, dtype=np.float64) for item in predictions])
    stocks = np.concatenate([
        np.column_stack((item.totsomc, item.totsomn)).astype(np.float64)
        for item in predictions
    ])
    require(raw.shape == gated.shape == sr.shape == (32, 60600), "hourly prediction shape")
    require(stocks.shape == (32, 2) and np.all(stocks > 0), "stock shape/support")
    require(np.all(np.isfinite(raw)) and np.all(np.isfinite(gated)) and np.all(np.isfinite(sr)),
            "nonfinite flux prediction")
    require(np.array_equal(gated, np.maximum(0.0, raw)), "hard_zero_v1 gate")
    gpp = np.asarray([posterior.gpp_operator.aggregate_predictions(row, 720) for row in gated])
    sr_daily = np.asarray([posterior.sr_operator.aggregate_predictions(row, 720) for row in sr])
    flux_gpp_delta = np.abs(gpp - cached_gpp)
    flux_sr_delta = np.abs(sr_daily - cached_sr)
    stock_delta = np.abs(stocks - cached_stocks)
    exclusive_json(output_root / f"{site}_cache_parity.json", {
        "site": site,
        "role": "diagnostic_not_same_batch_or_thread_parity_gate",
        "approved_comparator": "postmerge_to_premerge_same_setting",
        "prediction_batch_size": 16,
        "physical_source": "boundary_v2_map_of_historical_prior_unit",
        "maximum_delta": {
            "gpp_daily": float(flux_gpp_delta.max()),
            "sr_daily": float(flux_sr_delta.max()),
            "stocks_full": float(stock_delta.max()),
        },
        "failed_element_counts": {
            "gpp_daily": int(np.count_nonzero(flux_gpp_delta > 1e-5 + 1e-10 * np.abs(cached_gpp))),
            "sr_daily": int(np.count_nonzero(flux_sr_delta > 1e-5 + 1e-10 * np.abs(cached_sr))),
            "stocks_full": int(np.count_nonzero(stock_delta > 1e-8 + 1e-10 * np.abs(cached_stocks))),
        },
    })
    # The cache supplies historical physical vectors. Its ABBY predictions were
    # made with one thread and different batch companions, so this comparison
    # does not implement the approved same-batch thread-parity gate. Preserve
    # measured deltas; post-merge parity uses this fresh four-thread reference.

    prior = np.asarray(posterior.prior.log_density(physical), dtype=np.float64)
    require(prior.shape == (32,) and np.all(np.isfinite(prior)), "physical prior density")
    soil = posterior.observations.soil_cn
    depth = stocks * soil.depth_fraction[None, :]
    base_cn = np.asarray([
        joint_cn_log_likelihood(
            soil.observed_stocks, row, soil.depth_fraction,
            soil.total_bias_correction, soil.covariance_by_cv[0.30],
        ) for row in stocks
    ], dtype=np.float64)
    components = np.empty((3, 32, 6), dtype=np.float64)
    for t, target in enumerate(targets):
        for i in range(32):
            ll_gpp = flux_score(posterior.gpp_operator, gpp[i], posterior.gpp_calendar_days, target.gpp_rho)
            ll_sr = flux_score(posterior.sr_operator, sr_daily[i], posterior.sr_calendar_days, target.sr_rho)
            ll_cn = base_cn[i] * target.cn_weight
            physical_score = prior[i] + ll_gpp + ll_sr + ll_cn
            components[t, i] = (prior[i], ll_gpp, ll_sr, ll_cn, physical_score,
                                physical_score + jacobian[i])
    require(np.all(np.isfinite(components)), "nonfinite reference component")

    site_root = output_root / site
    site_root.mkdir(parents=True, exist_ok=False)
    archive = site_root / "reference.npz"
    with archive.open("xb") as stream:
        np.savez_compressed(
            stream, cache_index=indices, original_unit=original_unit,
            original_physical=original_physical, sampler=sampler, unit=unit,
            physical=physical,
            jacobian=jacobian, gpp_raw_hourly=raw,
            gpp_gated_hourly=gated, sr_hourly=sr, stocks_full=stocks,
            stocks_depth=depth, gpp_daily=gpp, sr_daily=sr_daily,
            cached_gpp_daily=cached_gpp, cached_sr_daily=cached_sr,
            cached_stocks_full=cached_stocks,
            gpp_observed=posterior.gpp_operator.observed,
            sr_observed=posterior.sr_operator.observed,
            gpp_obs_sigma=posterior.gpp_operator.observation_sigma,
            sr_obs_sigma=posterior.sr_operator.observation_sigma,
            gpp_calendar_days=posterior.gpp_calendar_days,
            sr_calendar_days=posterior.sr_calendar_days,
            components=components,
        )
    summary = {
        "schema": "mcmc-iter014-ppe1-premerge-site-reference-v1",
        "site": site, "cache_indices": indices.tolist(),
        "target_id_order": [target.target_id for target in targets],
        "target_identity": [target.identity() for target in targets],
        "n_gpp": posterior.gpp_operator.count, "n_sr": posterior.sr_operator.count,
        "window": [720, 61320], "member_chunk": 16, "threads": 4,
        "physical_prior": prior.tolist(),
        "observation_stocks": soil.observed_stocks.tolist(),
        "depth_fraction": soil.depth_fraction.tolist(),
        "fixed_bias": soil.total_bias_correction.tolist(),
        "covariance_cv30": soil.covariance_by_cv[0.30].tolist(),
        "source_hashes": {
            "cache": config["cache_sha256"][site],
            "routing": config["routing_sha256"][site],
            "target_l1": config["target_l1_sha256"][site],
            "target_w8": config["target_w8_sha256"][site],
            "scientific_inputs": config["scientific_inputs_sha256"],
            "observation_selection": config["observation_selection_sha256"],
        },
        "numerical_events": [list(item.events) for item in mapped],
        "max_cache_delta": {
            "gpp_daily": float(flux_gpp_delta.max()),
            "sr_daily": float(flux_sr_delta.max()),
            "stocks_full": float(stock_delta.max()),
            "mapped_physical": float(np.abs(physical - original_physical).max()),
        },
        "surrogate_evaluations": 32,
        "archive": str(archive), "archive_sha256": sha(archive),
    }
    exclusive_json(site_root / "summary.json", summary)
    return {"site": site, "summary_sha256": sha(site_root / "summary.json"),
            "archive_sha256": sha(archive), "surrogate_evaluations": 32}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, required=True)
    args = parser.parse_args()
    config = json.loads(args.config.read_text(encoding="utf-8"))
    require(config["schema"] == "mcmc-iter014-premerge-reference-v1", "config schema")
    require(Path.cwd().resolve() == Path(config["repository_root"]), "worktree cwd")
    require(config["sites"] == ["ABBY", "JERC"], "reference sites")
    require(config["window"] == [720, 61320] and config["member_chunk"] == 16,
            "reference window/chunk")
    require(config["threads"] == 4 and config["maximum_nonproposal_evaluations"] == 64,
            "reference thread/evaluation contract")
    for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        require(os.environ.get(name) == "4", f"thread environment {name}")
    scientific = read_bound(Path(config["scientific_inputs"]), config["scientific_inputs_sha256"])
    selected = read_bound(Path(config["observation_selection"]), config["observation_selection_sha256"])
    require(scientific["prior_id"] == "ppe1", "scientific prior")
    require(selected["release_id"] == "release_0002", "observation release")
    output_root = Path(config["output_root"])
    output_root.mkdir(parents=True, exist_ok=False)
    records = [capture_site(config, scientific, selected, site, output_root) for site in config["sites"]]
    require(sum(item["surrogate_evaluations"] for item in records) == 64, "evaluation count")
    manifest = {
        "schema": "mcmc-iter014-ppe1-premerge-reference-manifest-v1",
        "config_sha256": sha(args.config), "plan_sha256": config["plan_sha256"],
        "base_commit": config["base_commit"], "records": records,
        "surrogate_evaluations": 64, "proposals": 0,
        "software": {"python": sys.version, "numpy": np.__version__},
        "threadpools": threadpool_info(),
    }
    exclusive_json(output_root / "manifest.json", manifest)
    require(sum(p.stat().st_size for p in output_root.rglob("*")) <= config["maximum_new_root_bytes"],
            "storage cap")
    print("ITER014_PPE1_PREMERGE_REFERENCE_PASS evaluations=64 proposals=0", flush=True)


if __name__ == "__main__":
    main()
