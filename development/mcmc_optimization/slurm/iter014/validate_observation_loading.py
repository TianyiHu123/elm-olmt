#!/usr/bin/env python3
"""Same-process PPE1→PPE2→PPE1 observation compatibility and rejection fixture."""
from __future__ import annotations

import argparse
from dataclasses import fields, replace
import json
from pathlib import Path

import numpy as np

from model_ELM.mcmc_three_stage_artifacts import sha256_file
from model_ELM.mcmc_three_stage_observations import (
    ObservationReleaseConfig, load_three_stage_observations,
)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def release_config(payload: dict) -> ObservationReleaseConfig:
    names = {field.name for field in fields(ObservationReleaseConfig)}
    require(set(payload).issubset(names), "unknown observation release configuration fields")
    converted = dict(payload)
    for name in ("release_root", "snapshot_root"):
        converted[name] = Path(converted[name])
    converted["sites"] = tuple(converted["sites"])
    return ObservationReleaseConfig(**converted)


def release_hashes(name: str, config: ObservationReleaseConfig) -> dict[str, str]:
    root = config.release_root.resolve()
    manifest = json.loads((root / "release_manifest.json").read_text(encoding="utf-8"))
    records = manifest.get("files", ())
    paths = [record["path"] for record in records]
    require(paths and len(paths) == len(set(paths)), f"{name} release inventory")
    paths.extend(("catalog.json", "release_manifest.json"))
    result = {}
    for relative in paths:
        path = (root / relative).resolve()
        require(path.is_relative_to(root) and path.is_file(),
                f"{name} release path missing or escaping: {relative}")
        result[f"{name}/{relative}"] = sha256_file(path)
    return result


def compare_legacy(before: object, after: object, site: str) -> None:
    require(before.site == after.site == site
            and before.release_id == after.release_id == "release_0002"
            and before.coverage_policy == after.coverage_policy
            and before.release_catalog_sha256 == after.release_catalog_sha256
            and before.release_manifest_sha256 == after.release_manifest_sha256
            and before.validation_report_sha256 == after.validation_report_sha256
            and before.uncertainty_product_sha256 == after.uncertainty_product_sha256
            and before.soil_product_sha256 == after.soil_product_sha256
            and before.depth_source_sha256 == after.depth_source_sha256
            and before.forcing_hours == after.forcing_hours == 61320,
            f"{site} legacy release identity changed across loading")
    for key in (("GPP", "hourly"), ("GPP", "daily"),
                ("SR", "hourly"), ("SR", "daily")):
        left, right = before.flux[key], after.flux[key]
        require(left.count == right.count and left.surrogate_rmse == right.surrogate_rmse
                and len(left.forcing_hour_groups) == len(right.forcing_hour_groups),
                f"{site} legacy flux shape changed: {key}")
        np.testing.assert_array_equal(left.observed, right.observed)
        np.testing.assert_array_equal(left.observation_sigma, right.observation_sigma)
        for first, second in zip(left.forcing_hour_groups, right.forcing_hour_groups,
                                 strict=True):
            np.testing.assert_array_equal(first, second)
    for name in ("observed_stocks", "depth_fraction", "total_bias_correction"):
        np.testing.assert_array_equal(getattr(before.soil_cn, name),
                                      getattr(after.soil_cn, name))
    for cv in (0.2, 0.3, 0.5):
        np.testing.assert_array_equal(before.soil_cn.covariance_by_cv[cv],
                                      after.soil_cn.covariance_by_cv[cv])


def expect_rejected(site: str, config: ObservationReleaseConfig, label: str) -> str:
    try:
        load_three_stage_observations(site=site, config=config)
    except (ValueError, AssertionError) as error:
        return f"{label}: {type(error).__name__}: {error}"
    raise RuntimeError(f"incompatible observation combination accepted: {label}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    payload = json.loads(args.config.read_text(encoding="utf-8"))
    require(payload.get("schema") == "mcmc-iter014-observation-loader-validation-v1",
            "loader fixture configuration schema")
    old = release_config(payload["legacy"])
    new = release_config(payload["general"])
    old_sites = tuple(payload["legacy"]["sites"])
    new_sites = tuple(payload["general"]["sites"])
    require(old_sites == ("ABBY", "JERC")
            and new_sites == ("ABBY", "JERC", "OSBS", "SOAP"),
            "loader fixture site identity")
    before_hashes = release_hashes("old", old) | release_hashes("new", new)
    legacy_before = {site: load_three_stage_observations(site=site, config=old)
                     for site in old_sites}
    general = {site: load_three_stage_observations(site=site, config=new)
               for site in new_sites}
    legacy_after = {site: load_three_stage_observations(site=site, config=old)
                    for site in old_sites}
    for site in old_sites:
        compare_legacy(legacy_before[site], legacy_after[site], site)
    counts: dict[str, dict[str, int]] = {}
    for site, context in general.items():
        counts[site] = {name: context.operator(name, "daily").count for name in ("GPP", "SR")}
        require(counts[site] == payload["expected_daily_counts"][site]
                and context.forcing_hours == 61320,
                f"{site} general observation count/forcing mismatch")
    for site in old_sites:
        legacy_counts = {name: legacy_after[site].operator(name, "daily").count
                         for name in ("GPP", "SR")}
        require(legacy_counts == payload["expected_daily_counts"][site],
                f"{site} historical observation count changed")
    rejected = [
        expect_rejected("ABBY", replace(new, prior_id="ppe1"), "cross_prior"),
        expect_rejected("ABBY", replace(new, snapshot_sha256=old.snapshot_sha256),
                        "cross_snapshot"),
        expect_rejected("ABBY", replace(new,
            surrogate_release_manifest_sha256="0" * 64), "cross_surrogate"),
        expect_rejected("ABBY", replace(new, release_root=old.release_root,
            release_id="release_0002"), "cross_release_v2_to_v1"),
        expect_rejected("ABBY", replace(old, release_root=new.release_root,
            release_id="release_0003"), "cross_release_v1_to_v2"),
        expect_rejected("OSBS", old, "site_not_in_legacy_release"),
        expect_rejected("TNET", new, "site_not_in_general_release"),
        expect_rejected("ABBY", replace(new, sites=("ABBY", "JERC")),
                        "incomplete_general_site_set"),
    ]
    after_hashes = release_hashes("old", old) | release_hashes("new", new)
    require(before_hashes == after_hashes, "observation products changed during loading")
    report = {
        "schema": "mcmc-iter014-observation-loader-validation-result-v1",
        "result": "pass", "sequence": ["release_0002", "release_0003", "release_0002"],
        "general_daily_counts": counts,
        "legacy_sites": list(old_sites), "general_sites": list(new_sites),
        "rejected_incompatible_combinations": rejected,
        "release_file_hashes": after_hashes,
        "source_config_sha256": sha256_file(args.config),
        "surrogate_parameter_evaluations": 0, "fixture_proposals": 0,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")
    print("ITER014_OBSERVATION_LOADER_OLD_NEW_OLD_PASS", flush=True)


if __name__ == "__main__":
    main()
