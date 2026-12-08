#!/usr/bin/env python3
"""Bind reviewed site selections to exact PPE2 ELM templates and export rows."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from model_ELM.mcmc_calibration_config import load_config
from model_ELM.mcmc_calibration_initialization import write_json_exclusive
from model_ELM.mcmc_calibration_sampling import submitted_package_identity
from model_ELM.mcmc_parameter_export import _production_candidate_rows
from model_ELM.mcmc_three_stage_artifacts import sha256_file


TEMPLATES = {
    "ABBY": ("clm_params_c211124.nc",
             "3876806bdaf2c432dde41db748b139b962068f6c1b0a1c86324c60eaf91042e9"),
    "JERC": ("clm_params_c211124.nc",
             "3876806bdaf2c432dde41db748b139b962068f6c1b0a1c86324c60eaf91042e9"),
    "OSBS": ("clm_params_c211124.nc",
             "3876806bdaf2c432dde41db748b139b962068f6c1b0a1c86324c60eaf91042e9"),
    "SOAP": ("clm_params_c211124_0.nc",
             "b861e45f0af779c8bff314532fd5bb7b7cdec1460a4fbe3f70105e0e42dbe77f"),
}


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def prepare(config_path: Path, source_manifest: Path, attempt: int) -> Path:
    config = load_config(config_path)
    if config["run_kind"] != "production" or set(config["sites"]) != set(TEMPLATES):
        raise ValueError("parameter export requires the approved four PPE2 sites")
    package = submitted_package_identity(config, source_manifest)
    root = Path(config["runtime_root"])
    synthesis = root / "synthesis" / f"attempt_{attempt:03d}"
    complete = _read(synthesis / "COMPLETE.json")
    if (complete.get("run_kind") != "production"
            or complete.get("scientific_configuration_sha256")
               != config["_validated_source_sha256"]):
        raise ValueError("cross-site synthesis completion identity mismatch")
    parameter_file = Path(config["prior"]["design_root"]) / "NEON_ppe2_vertc_parmfile"
    if sha256_file(parameter_file) != config["prior"]["expected_source_hashes"][
            "NEON_ppe2_vertc_parmfile"]:
        raise ValueError("authoritative PPE2 parameter list changed")
    sites = {}
    for site in config["sites"]:
        product = root / "products" / site
        inventory_path = product / "candidate_inventory.json"
        selection_path = product / "selection.json"
        manifest_path = product / "product_manifest.json"
        inventory = _read(inventory_path)
        selection = _read(selection_path)
        manifest = _read(manifest_path)
        if (inventory.get("site") != site
                or selection.get("site", site) != site
                or manifest.get("site") != site
                or manifest.get("run_kind") != "production"
                or manifest.get("scientific_configuration_sha256")
                   != config["_validated_source_sha256"]
                or manifest.get("files", {}).get("candidate_inventory.json")
                   != sha256_file(inventory_path)
                or manifest.get("files", {}).get("selection.json")
                   != sha256_file(selection_path)):
            raise RuntimeError(f"{site} selected product identity differs")
        review_path = root / "reviews" / f"site_selection_{site}.json"
        review = _read(review_path)
        if (review.get("schema") != "mcmc-iter015-independent-site-selection-review-v1"
                or review.get("result") != "pass"
                or review.get("role") != "independent_read_only"
                or review.get("reviewer_agent") in (None, "", "/root")
                or review.get("site") != site
                or review.get("scientific_configuration_sha256")
                   != config["_validated_source_sha256"]
                or review.get("candidate_inventory_sha256")
                   != sha256_file(inventory_path)
                or review.get("selection_sha256") != sha256_file(selection_path)
                or review.get("product_manifest_sha256") != sha256_file(manifest_path)):
            raise RuntimeError(f"{site} independent scientific-selection review is missing")
        template_name, template_sha = TEMPLATES[site]
        template = Path(config["prior"]["design_root"]) / site / template_name
        if sha256_file(template) != template_sha:
            raise RuntimeError(f"{site} exact PPE2 control template changed")
        sites[site] = {
            "candidate_inventory": str(inventory_path),
            "candidate_inventory_sha256": sha256_file(inventory_path),
            "product_manifest": str(manifest_path),
            "product_manifest_sha256": sha256_file(manifest_path),
            "selection": str(selection_path),
            "selection_sha256": sha256_file(selection_path),
            "selection_review": str(review_path),
            "selection_review_sha256": sha256_file(review_path),
            "candidate_ids": _production_candidate_rows(inventory, selection),
            "control_file": str(template), "control_file_sha256": template_sha,
            "selection_rationale":
                "row1_site_balanced_winner;rows2_3_greedy_maximin_prior_unit_among_site_Pareto_top_balance_decile;winner_only_if_fewer_than_three",
        }
    output = synthesis / "export_config.json"
    write_json_exclusive(output, {
        "schema": "mcmc-parameter-export-v3", "run_kind": "production",
        "scientific_configuration": str(config_path.resolve()),
        "scientific_configuration_sha256": config["_validated_source_sha256"],
        "execution_checksum_manifest": package["execution_checksum_manifest_path"],
        "execution_checksum_manifest_sha256":
            package["execution_checksum_manifest_sha256"],
        "execution_package_manifest": package["execution_package_manifest_path"],
        "execution_package_manifest_sha256":
            package["execution_package_manifest_sha256"],
        "parameter_file": str(parameter_file),
        "parameter_file_sha256": sha256_file(parameter_file),
        "output_root": str(root / "exports" / f"attempt_{attempt:03d}"),
        "sites": sites,
    })
    return output


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--source-manifest", required=True, type=Path)
    parser.add_argument("--attempt", type=int, default=1)
    args = parser.parse_args()
    path = prepare(args.config, args.source_manifest, args.attempt)
    print(f"ITER015_EXPORT_CONFIG_PASS sha256={sha256_file(path)}", flush=True)


if __name__ == "__main__":
    main()
