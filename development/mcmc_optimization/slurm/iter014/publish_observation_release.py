#!/usr/bin/env python3
"""Publish independently reviewed release_0003 with catalog written last."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil

from development.mcmc_optimization.slurm.iter002 import run_iter002 as base
from development.mcmc_optimization.slurm.iter014.validate_observation_stage import (
    POLICIES, SITES, _site, read_json,
)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def verify_tree(root: Path, expected_manifest_sha256: str, reference: Path) -> dict:
    manifest_path = root / "release_manifest.json"
    require(manifest_path.is_file()
            and base.sha256(manifest_path) == expected_manifest_sha256,
            "reviewed release manifest identity mismatch")
    manifest = read_json(manifest_path)
    require(manifest.get("schema") == "mcmc-observation-release-manifest-v2"
            and manifest.get("release") == "release_0003"
            and manifest.get("result") == "validated"
            and manifest.get("sites") == list(SITES)
            and manifest.get("prior_id") == "ppe2"
            and manifest.get("observation_policies") == {
                site: {"gpp": POLICIES[site],
                       "sr": "provided_or_relative_10_percent_floor_0p05_v1"}
                for site in SITES
            }, "reviewed four-site release schema/policy mismatch")
    records = manifest["files"]
    names = [item["path"] for item in records]
    require(len(names) == len(set(names)) and names,
            "reviewed release file inventory empty/duplicate")
    actual = {
        path.relative_to(root).as_posix() for path in root.rglob("*") if path.is_file()
    } - {"release_manifest.json", "catalog.json"}
    require(set(names) == actual, "staged release manifest does not cover every payload")
    for item in records:
        path = (root / item["path"]).resolve()
        require(path.is_relative_to(root.resolve()) and path.is_file()
                and path.stat().st_size == item["size_bytes"]
                and base.sha256(path) == item["sha256"],
                f"reviewed release payload mismatch: {item['path']}")
    validation = read_json(root / "validation_report.json")
    require(validation.get("result") == "pass"
            and set(validation.get("sites", {})) == set(SITES),
            "reviewed staged validation result mismatch")
    for site in SITES:
        _site(root, reference, site)
    require(base.tree_size(root) <= 256 * 1024 * 1024,
            "reviewed release exceeds 256 MiB cap")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--review", type=Path, required=True)
    parser.add_argument("--expected-manifest-sha256", required=True)
    args = parser.parse_args()
    cfg = read_json(args.config)
    require(cfg.get("schema") == "mcmc-iter014-observation-preparation-config-v1",
            "publication configuration schema")
    stage = Path(cfg["staging_root"])
    destination = Path(cfg["published_root"])
    reference = Path(cfg["reference_release_root"])
    require(stage.is_dir() and not destination.exists(),
            "staged source missing or release_0003 already published")
    review = read_json(args.review)
    require(review.get("outcome") == "pass"
            and review.get("manifest_sha256") == args.expected_manifest_sha256
            and review.get("reviewer_role") == "independent_read_only",
            "independent staged release review missing or unbound")
    verify_tree(stage, args.expected_manifest_sha256, reference)
    temporary = destination.parent / f".{destination.name}.iter014_tmp_{os.getpid()}"
    require(not temporary.exists(), "publication temporary root already exists")
    shutil.copytree(stage, temporary)
    verify_tree(temporary, args.expected_manifest_sha256, reference)
    catalog = {
        "schema": "mcmc-observation-release-catalog-v1",
        "current_release": "release_0003",
        "release_path": str(destination),
        "release_manifest_sha256": args.expected_manifest_sha256,
        "published_at_utc": datetime.now(timezone.utc).isoformat(),
        "decision": "observation_release_0003_published",
    }
    # The catalog is the final payload created in the temporary release tree.
    base.dump_json(temporary / "catalog.json", catalog)
    require(base.tree_size(temporary) <= 256 * 1024 * 1024,
            "catalog would exceed published release cap")
    os.replace(temporary, destination)
    verify_tree(destination, args.expected_manifest_sha256, reference)
    require(read_json(destination / "catalog.json") == catalog,
            "published catalog identity mismatch")
    report = {
        "schema": "mcmc-iter014-observation-publication-v1", "result": "pass",
        "release_root": str(destination),
        "catalog_sha256": base.sha256(destination / "catalog.json"),
        "release_manifest_sha256": base.sha256(destination / "release_manifest.json"),
        "published_size_bytes": base.tree_size(destination),
        "review_sha256": base.sha256(args.review),
    }
    runtime_root = stage.parents[1]
    base.dump_json(runtime_root / "validation/observation_publication.json", report)
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
