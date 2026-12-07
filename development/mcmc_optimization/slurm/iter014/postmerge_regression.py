#!/usr/bin/env python3
"""Compare the staged selected-source merge to the locked PPE1 four-thread reference."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_info

from model_ELM.mcmc_coupled_adapter import (
    EXPECTED_UNIT_SOURCE_HASHES,
    PPE1_SELECTED_COMPAT_UNIT_SOURCE_HASHES,
    PPE1_SELECTED_SOURCE_COMPATIBILITY_ID,
    _classify_unit_source_hashes,
    load_ppe1_coupled_release,
)
from model_ELM.mcmc_three_stage_sampler import _load_or_create_identity
from premerge_reference import (
    build_posterior, capture_site, exclusive_json, read_bound, require, sha,
)


FLUX_PREDICTION_ABSOLUTE = 1e-5
FLUX_PREDICTION_RELATIVE = 1e-10
STOCK_PREDICTION_ABSOLUTE = 1e-8
STOCK_PREDICTION_RELATIVE = 1e-10
FLUX_SCORE_ABSOLUTE = 5e-5
PRIOR_CN_SCORE_ABSOLUTE = 1e-10
COMPONENT_SUM_ABSOLUTE = 1e-9
RANK_TIE_ABSOLUTE = 1e-4


def compare_numeric(reference: np.ndarray, current: np.ndarray, *, absolute: float,
                    relative: float = 0.0) -> dict:
    require(reference.shape == current.shape, "regression array shape mismatch")
    require(np.all(np.isfinite(reference)) and np.all(np.isfinite(current)),
            "regression array contains nonfinite values")
    delta = np.abs(current - reference)
    failed = delta > absolute + relative * np.abs(reference)
    return {"maximum_absolute_delta": float(delta.max()),
            "failed_elements": int(np.count_nonzero(failed)),
            "shape": list(current.shape)}


def compare_site(reference_root: Path, current_root: Path, site: str) -> dict:
    before = json.loads((reference_root / site / "summary.json").read_text())
    after = json.loads((current_root / site / "summary.json").read_text())
    for key in ("site", "cache_indices", "target_id_order", "target_identity",
                "n_gpp", "n_sr", "window", "member_chunk", "threads",
                "observation_stocks", "depth_fraction", "fixed_bias",
                "covariance_cv30", "source_hashes", "numerical_events"):
        require(before[key] == after[key], f"PPE1 summary identity changed: {site}/{key}")
    require(after["target_id_order"] == ["L0", "L1", "W8"], "reference target order")
    exact_keys = (
        "cache_index", "original_unit", "original_physical", "sampler", "unit",
        "physical", "jacobian", "cached_gpp_daily", "cached_sr_daily",
        "cached_stocks_full", "gpp_observed", "sr_observed", "gpp_obs_sigma",
        "sr_obs_sigma", "gpp_calendar_days", "sr_calendar_days",
    )
    flux_keys = ("gpp_raw_hourly", "gpp_gated_hourly", "sr_hourly",
                 "gpp_daily", "sr_daily")
    stock_keys = ("stocks_full", "stocks_depth")
    arrays = {}
    with np.load(reference_root / site / "reference.npz", allow_pickle=False) as old, \
            np.load(current_root / site / "reference.npz", allow_pickle=False) as new:
        require(set(old.files) == set(new.files), "PPE1 reference archive field set changed")
        for key in exact_keys:
            require(np.array_equal(old[key], new[key]), f"PPE1 exact array changed: {site}/{key}")
        for key in flux_keys:
            arrays[key] = compare_numeric(
                old[key], new[key], absolute=FLUX_PREDICTION_ABSOLUTE,
                relative=FLUX_PREDICTION_RELATIVE,
            )
        for key in stock_keys:
            arrays[key] = compare_numeric(
                old[key], new[key], absolute=STOCK_PREDICTION_ABSOLUTE,
                relative=STOCK_PREDICTION_RELATIVE,
            )
        old_components = np.asarray(old["components"], dtype=np.float64)
        new_components = np.asarray(new["components"], dtype=np.float64)
        require(old_components.shape == new_components.shape == (3, 32, 6),
                "PPE1 component array shape")
        for column, name in enumerate(("prior", "gpp", "sr", "cn", "physical", "sampling")):
            tolerance = (PRIOR_CN_SCORE_ABSOLUTE if name in ("prior", "cn")
                         else FLUX_SCORE_ABSOLUTE)
            arrays[f"component_{name}"] = compare_numeric(
                old_components[:, :, column], new_components[:, :, column],
                absolute=tolerance,
            )
        old_sum = np.abs(old_components[:, :, :4].sum(axis=2) - old_components[:, :, 4])
        new_sum = np.abs(new_components[:, :, :4].sum(axis=2) - new_components[:, :, 4])
        require(float(old_sum.max()) <= COMPONENT_SUM_ABSOLUTE, "reference component sum")
        require(float(new_sum.max()) <= COMPONENT_SUM_ABSOLUTE, "merged component sum")
        new_jacobian_gap = np.abs(new_components[:, :, 4] + new["jacobian"][None, :]
                                  - new_components[:, :, 5])
        require(float(new_jacobian_gap.max()) <= COMPONENT_SUM_ABSOLUTE,
                "merged physical/sampling target identity")
        rank_inversions = 0
        for target in range(3):
            for first in range(32):
                for second in range(first + 1, 32):
                    old_gap = old_components[target, first, 4] - old_components[target, second, 4]
                    new_gap = new_components[target, first, 4] - new_components[target, second, 4]
                    if abs(old_gap) > RANK_TIE_ABSOLUTE and np.sign(old_gap) != np.sign(new_gap):
                        rank_inversions += 1
    arrays["physical_prior_summary"] = compare_numeric(
        np.asarray(before["physical_prior"]), np.asarray(after["physical_prior"]),
        absolute=PRIOR_CN_SCORE_ABSOLUTE,
    )
    result = {"site": site, "arrays": arrays,
              "reference_archive_sha256": sha(reference_root / site / "reference.npz"),
              "merged_archive_sha256": sha(current_root / site / "reference.npz"),
              "rank_inversions_outside_tie": rank_inversions,
              "component_sum_max": float(new_sum.max()),
              "sampling_identity_max": float(new_jacobian_gap.max()),
              "surrogate_evaluations": 32}
    require(all(item["failed_elements"] == 0 for item in arrays.values()),
            f"PPE1 numerical parity failed: {site}")
    require(rank_inversions == 0, f"PPE1 rank inversion: {site}")
    return result


def validate_source_rejection(prior, scientific: dict) -> dict:
    require(_classify_unit_source_hashes(PPE1_SELECTED_COMPAT_UNIT_SOURCE_HASHES)
            == PPE1_SELECTED_SOURCE_COMPATIBILITY_ID, "selected source classification")
    mixed = dict(EXPECTED_UNIT_SOURCE_HASHES)
    mixed["three_stage_inference.py"] = PPE1_SELECTED_COMPAT_UNIT_SOURCE_HASHES[
        "three_stage_inference.py"]
    try:
        _classify_unit_source_hashes(mixed)
    except ValueError as error:
        require("source identity mismatch" in str(error), "mixed source rejection reason")
    else:
        raise RuntimeError("mixed inference/spinup source pair was accepted")
    try:
        load_ppe1_coupled_release(
            prior=prior,
            release_root=scientific["surrogate_release_root"],
            snapshot_root=scientific["snapshot_root"],
            source_file=Path(__file__),
            uncertainty_root=scientific["uncertainty_root"],
        )
    except ValueError as error:
        require("not the imported worktree implementation" in str(error),
                "wrong source root rejection reason")
    else:
        raise RuntimeError("wrong source root was accepted")
    return {"selected_source_pair": "accepted_provisionally",
            "mixed_source_pair": "rejected", "wrong_source_root": "rejected"}


def validate_historical_checkpoint(path: Path, expected_sha256: str,
                                   expected_checkpoint_sha256: str) -> dict:
    require(sha(path) == expected_sha256, "historical checkpoint identity file changed")
    stored = json.loads(path.read_text(encoding="utf-8"))
    run_root = path.parent
    digest = _load_or_create_identity(run_root, stored, resume=True)
    checkpoint = run_root / "checkpoints" / "step_2048" / "manifest.json"
    require(sha(checkpoint) == expected_checkpoint_sha256,
            "historical checkpoint manifest changed")
    saved = json.loads(checkpoint.read_text(encoding="utf-8"))
    require(saved["identity_sha256"] == digest, "historical checkpoint identity hash")
    require(sha(Path(saved["backend_path"])) == saved["backend_sha256"],
            "historical checkpoint backend hash")
    rejected = []
    for field, replacement in (
        ("prior_id", "ppe2"),
        ("coordinate_system_id", "ppe2_prior_unit_logit_boundary_v1"),
        ("release_manifest_sha256", "0" * 64),
        ("site", "SOAP"),
        ("posterior_target_sha256", "0" * 64),
        ("execution_checksum_manifest_sha256", "0" * 64),
    ):
        wrong = dict(stored)
        wrong[field] = replacement
        try:
            _load_or_create_identity(run_root, wrong, resume=True)
        except ValueError:
            rejected.append(field)
        else:
            raise RuntimeError(f"historical checkpoint accepted incompatible {field}")
    return {"identity_path": str(path), "identity_file_sha256": expected_sha256,
            "checkpoint_manifest_sha256": sha(checkpoint), "identity_sha256": digest,
            "accepted_original": True, "rejected_fields": rejected,
            "proposals_started": 0}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, required=True)
    args = parser.parse_args()
    config = json.loads(args.config.read_text(encoding="utf-8"))
    require(config["schema"] == "mcmc-iter014-postmerge-ppe1-regression-v1", "config schema")
    reference_config = read_bound(Path(config["reference_config"]),
                                  config["reference_config_sha256"])
    reference_root = Path(config["reference_root"])
    require(sha(reference_root / "manifest.json") == config["reference_manifest_sha256"],
            "premerge reference manifest identity")
    old_manifest = json.loads((reference_root / "manifest.json").read_text())
    require(old_manifest["config_sha256"] == config["reference_config_sha256"],
            "premerge reference/config binding")
    require(old_manifest["base_commit"] == config["base_commit"]
            and old_manifest["plan_sha256"] == config["plan_sha256"],
            "premerge reference governing identity")
    require(old_manifest["surrogate_evaluations"] == 64 and old_manifest["proposals"] == 0,
            "premerge reference work count")
    sites = ("ABBY", "JERC")
    reference_records = old_manifest["records"]
    require([item["site"] for item in reference_records] == list(sites),
            "premerge reference site order")
    for item in reference_records:
        site = item["site"]
        require(item["surrogate_evaluations"] == 32, "premerge site evaluation count")
        require(sha(reference_root / site / "reference.npz") == item["archive_sha256"],
                f"premerge reference archive hash changed: {site}")
        require(sha(reference_root / site / "summary.json") == item["summary_sha256"],
                f"premerge reference summary hash changed: {site}")
    scientific = read_bound(Path(reference_config["scientific_inputs"]),
                            reference_config["scientific_inputs_sha256"])
    selected = read_bound(Path(reference_config["observation_selection"]),
                          reference_config["observation_selection_sha256"])
    pools = threadpool_info()
    require(bool(pools) and all(item["num_threads"] == 4 for item in pools),
            "actual four-thread pools")
    output_root = Path(config["output_root"])
    output_root.mkdir(parents=True, exist_ok=False)
    capture_records = [
        capture_site(reference_config, scientific, selected, site, output_root)
        for site in sites
    ]
    comparisons = [compare_site(reference_root, output_root, site) for site in sites]
    posterior = build_posterior(reference_config, scientific, selected, "ABBY")
    require(posterior.release.validated_release.source_compatibility_id
            == PPE1_SELECTED_SOURCE_COMPATIBILITY_ID,
            "PPE1 selected source compatibility identity")
    negative = validate_source_rejection(posterior.prior, scientific)
    checkpoints = [validate_historical_checkpoint(
        Path(config["historical_identity_paths"][site]),
        config["historical_identity_sha256"][site],
        config["historical_checkpoint_manifest_sha256"][site],
    ) for site in sites]
    report = {"schema": "mcmc-iter014-postmerge-ppe1-regression-report-v1",
              "reference_manifest_sha256": config["reference_manifest_sha256"],
              "reference_config_sha256": config["reference_config_sha256"],
              "submitted_config_sha256": sha(args.config),
              "source_compatibility_id": PPE1_SELECTED_SOURCE_COMPATIBILITY_ID,
              "capture_records": capture_records, "comparisons": comparisons,
              "negative_source_fixtures": negative,
              "historical_checkpoints": checkpoints,
              "actual_threadpools": pools,
              "surrogate_evaluations": 64, "proposals": 0,
              "result": "pass"}
    exclusive_json(output_root / "regression_report.json", report)
    print("ITER014_PPE1_POSTMERGE_REGRESSION_PASS evaluations=64 proposals=0", flush=True)


if __name__ == "__main__":
    main()
