#!/usr/bin/env python3
"""Deterministic structural fixtures for reusable calibration decisions.

Run only in the reviewed Iter014 compute-node validation package. These vectors
are synthetic and never enter a scientific posterior or parameter export.
"""
from __future__ import annotations

import argparse
import json
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from model_ELM.mcmc_calibration_config_v2 import _release_config, _validate_runtime
from model_ELM.mcmc_calibration_initialization import estimate_flux_ar1, select_pool_and_populations
from model_ELM.mcmc_calibration_science import cluster_families, select_representatives
from model_ELM.mcmc_calibration_derived import outcome_summary
from model_ELM.mcmc_calibration_synthesis import descriptive_outliers
from model_ELM.mcmc_three_stage_likelihood import FixedLikelihoodTarget
from synthesize_calibration import _transfer_sources, supported_pairs


def candidate_inventory(*, population_count: int, separated: bool) -> tuple[list[dict], dict]:
    rng = np.random.default_rng(140991)
    candidates, origins = [], []
    for population in range(population_count):
        for group in range(2):
            for member in range(16):
                if separated:
                    unit = np.clip((0.2 if group == 0 else 0.8)
                                   + rng.normal(0, 0.012, size=18), 0.01, 0.99)
                else:
                    unit = np.full(18, 0.5)
                index = len(candidates)
                identifier = f"synthetic_{index:04d}"
                vector = unit.tolist()
                candidates.append({"candidate_id": identifier, "unit": vector,
                                   "physical": vector})
                origins.append({"candidate_id": identifier,
                                "candidate_index": index,
                                "population_id": population, "unit": vector})
    return candidates, {"origins": origins,
                        "representative_indices": list(range(len(origins)))}


def test_families() -> dict:
    candidates, inventory = candidate_inventory(population_count=2, separated=True)
    limited = cluster_families(candidates, inventory)
    if (limited.get("assessment") != "not_assessable" or limited["eligible"]
            or limited["families"]):
        raise AssertionError("two-population fixture misclassified as qualified families")

    candidates, inventory = candidate_inventory(population_count=6, separated=False)
    unresolved = cluster_families(candidates, inventory)
    if unresolved["eligible"] or unresolved["families"]:
        raise AssertionError("identical-coordinate six-population fixture yielded families")

    candidates, inventory = candidate_inventory(population_count=6, separated=True)
    qualified = cluster_families(candidates, inventory)
    if (not qualified["eligible"] or qualified["selected_k"] != 2
            or len(qualified["families"]) != 2
            or any(len(row["populations"]) != 6 for row in qualified["families"])):
        raise AssertionError("six-population family methodology failed separated fixture")
    rng = np.random.default_rng(140992)
    errors = np.abs(rng.normal(1.0, 0.2, size=(len(candidates), 4)))
    errors[:16, 0] *= 0.2
    errors[-16:, 1] *= 0.2
    selected = select_representatives(candidates, {"errors": errors}, qualified)
    selected_count = sum(len(row["representatives"])
                         for row in selected["family_selection"])
    if (len(selected["family_selection"]) != 2 or selected_count <= 2
            or any(not row["representatives"] for row in selected["family_selection"])):
        raise AssertionError("qualified family representatives are missing")
    singleton = select_representatives(candidates, {"errors": errors},
                                       {**unresolved, "assignment": [None] * len(candidates)})
    if singleton["family_selection"] or not singleton["site_balanced_winner"]:
        raise AssertionError("unassessable family fixture did not retain site winner")
    seven_candidates, seven_inventory = candidate_inventory(
        population_count=7, separated=True)
    seven = cluster_families(seven_candidates, seven_inventory)
    if seven.get("assessment") != "not_assessable" or seven["eligible"]:
        raise AssertionError("seven-population fixture silently reused six-population method")
    with TemporaryDirectory(prefix="iter014_descriptive_fixture_") as scratch:
        descriptive_candidates = deepcopy(candidates)
        descriptive_origins = deepcopy(inventory["origins"])
        descriptive_candidates[0]["unit"] = [0.5] * 18
        descriptive_candidates[0]["physical"] = [0.5] * 18
        descriptive_origins[0]["unit"] = [0.5] * 18
        descriptive_input = {"candidates": descriptive_candidates,
                             "origins": descriptive_origins,
                             "run_balanced_representative_origin_indices":
                             inventory["representative_indices"]}
        outliers = descriptive_outliers("SYNTHETIC", descriptive_input,
                                       Path(scratch), fixture=True)
        if (outliers["representative_count"] != len(candidates)
                or not outliers["groups"]
                or not (Path(scratch) / "F04_SYNTHETIC_small_linkage_groups.png").is_file()
                or not (Path(scratch) / "F04_SYNTHETIC_small_linkage_groups.svg").is_file()
                or any(row["candidate_ids"] == [] for row in outliers["groups"])):
            raise AssertionError("descriptive outlier supplement or figure is incomplete")
    return {"two_population_assessment": limited["assessment"],
            "continuous_six_population_eligible": unresolved["eligible"],
            "separated_six_population_families": len(qualified["families"]),
            "seven_population_assessment": seven["assessment"],
            "selected_representatives": selected_count,
            "descriptive_outlier_groups": len(outliers["groups"])}


def test_ar1_fallback() -> dict:
    rng = np.random.default_rng(140993)
    unit = rng.uniform(0.1, 0.9, size=(32, 18))
    observed = np.sin(np.arange(80) / 8.0) + 1.0
    predictions = np.tile(observed, (32, 1)) + rng.normal(0, 0.08, size=(32, 80))
    sigma = np.full(80, 0.1)
    sparse = estimate_flux_ar1(unit=unit, predictions=predictions,
                               observed=observed, observation_sigma=sigma,
                               surrogate_rmse=0.05, days=np.arange(80) * 2)
    invalid = estimate_flux_ar1(unit=unit, predictions=predictions,
                                observed=observed, observation_sigma=sigma,
                                surrogate_rmse=0.05, days=np.arange(80) * 365)
    if (sparse["qualified"] or invalid["qualified"]
            or "fewer_than_30_estimation_adjacent_pairs" not in sparse["reasons"]
            or "invalid_estimation_harmonic_fit" not in invalid["reasons"]):
        raise AssertionError("AR(1) synthetic qualification failure was not preserved")
    fallback = FixedLikelihoodTarget("L0")
    if fallback.target_id != "L0" or fallback.gpp_rho is not None or fallback.sr_rho is not None:
        raise AssertionError("explicit independent-flux fallback is invalid")
    return {"sparse_reasons": sparse["reasons"],
            "invalid_harmonic_reasons": invalid["reasons"],
            "fallback_target": fallback.identity()}


def test_transfers_and_outcomes() -> dict:
    sites = ["ABBY", "JERC", "OSBS", "SOAP"]
    all_pairs = supported_pairs(sites, None)
    limited_pairs = supported_pairs(sites, [["ABBY", "JERC"]])
    if len(all_pairs) != 12 or limited_pairs != {("ABBY", "JERC")}:
        raise AssertionError("configured transfer availability is wrong")
    try:
        supported_pairs(sites, [["ABBY", "JERC"], ["ABBY", "JERC"]])
    except ValueError:
        pass
    else:
        raise AssertionError("duplicate transfer pair was accepted")
    base = {"candidate_inventory": {"candidates": [
                {"candidate_id": "one", "unit": [0.5] * 18,
                 "physical": [0.5] * 18, "balance_score": 0.0}]},
            "selection": {"site_balanced_winner": "one", "family_selection": []}}
    if len(_transfer_sources(base, maximum=3)) != 1:
        raise AssertionError("singleton transfer representative was lost")
    outcome = outcome_summary(site="ABBY", families={"families": []},
                              selection=base["selection"],
                              route={"target_ids": ["L0", "W8"]}, transfer=None)
    if (outcome["selected_representative_count"] != 1
            or outcome["selected_range_interpretable"]
            or not outcome["l0_fallback"]
            or outcome["cross_site_supported"]):
        raise AssertionError("singleton/no-transfer outcome was misclassified")
    return {"all_site_pairs": len(all_pairs),
            "configured_site_pairs": len(limited_pairs),
            "selected_representatives": outcome["selected_representative_count"]}


def test_configured_inventory(config_path: Path) -> dict:
    approved = json.loads(config_path.read_text(encoding="utf-8"))
    alternate = deepcopy(approved["surrogate"])
    alternate["release_id"] = "synthetic_release_0042"
    alternate["release_root"] = "/synthetic/only/release_0042"
    parsed = _release_config(alternate)
    if (parsed.release_id != alternate["release_id"]
            or str(parsed.release_root) != alternate["release_root"]):
        raise AssertionError("configured surrogate release identifier was hardcoded")
    production_shape = deepcopy(approved)
    production_shape.update(run_kind="production",
                            production_authority_id="synthetic_validation_only",
                            sobol_count=2048, populations=6, steps=16,
                            maximum_production_proposals_planned=1)
    _validate_runtime(production_shape)
    class SyntheticGeometry:
        @staticmethod
        def physical_to_sampler(physical: np.ndarray) -> np.ndarray:
            return np.log(physical / (1.0 - physical))

    pool_sizes = {}
    for candidate_count, population_count in ((512, 1), (2048, 2)):
        rng = np.random.default_rng(141501 + candidate_count)
        unit = rng.uniform(0.1, 0.9, size=(candidate_count, 18))
        scores = {f"{target}_physical": rng.normal(size=candidate_count)
                  for target in ("L1", "W8")}
        selected = select_pool_and_populations(
            unit=unit, physical=unit, scores=scores, targets=("L1", "W8"),
            population_seeds=[142501 + index for index in range(population_count)],
            geometry=SyntheticGeometry(), walkers=64)
        indices = [int(index) for row in selected["populations"]
                   for index in row["candidate_indices"]]
        if len(indices) != 64 * population_count or len(indices) != len(set(indices)):
            raise AssertionError("configured inventory yielded overlapping populations")
        pool_sizes[str(candidate_count)] = len(selected["pool"])
    return {"alternate_release_id_structurally_parsed": parsed.release_id,
            "alternate_release_scientific_activation": "not_attempted_without_matching_artifacts",
            "production_shape_authority": "synthetic_validation_only_no_execution",
            "pool_sizes_by_candidate_count": pool_sizes}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, required=True)
    args = parser.parse_args()
    report = {"schema": "iter014-reusable-synthetic-validation-v1",
              "run_kind": "integration_validation_fixture",
              "families": test_families(),
              "ar1": test_ar1_fallback(),
              "transfers": test_transfers_and_outcomes(),
              "configured_inventory": test_configured_inventory(args.config),
              "scientific_evaluations": 0, "fixture_proposals": 0}
    print(json.dumps(report, sort_keys=True, allow_nan=False), flush=True)


if __name__ == "__main__":
    main()
