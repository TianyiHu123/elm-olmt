#!/usr/bin/env python3
"""Publish the reviewed F11 within-target score-axis correction."""
from __future__ import annotations

import argparse
import json
import os
import shutil
from pathlib import Path

from model_ELM.mcmc_calibration_config import load_config
from model_ELM.mcmc_calibration_figures import plot_cross_site
from model_ELM.mcmc_calibration_initialization import write_json_exclusive
from model_ELM.mcmc_three_stage_artifacts import sha256_file


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _replace_json(path: Path, value: dict) -> None:
    temporary = path.with_suffix(path.suffix + ".correction_tmp")
    with temporary.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    os.replace(temporary, path)


def correct(config_path: Path) -> dict:
    config = load_config(config_path)
    sites = config["sites"]
    if len(sites) != 2:
        raise ValueError("F11 correction requires the approved two-site production")
    root = Path(config["runtime_root"])
    archive = root / "failed_attempts" / "synthesis_f11_original_completed_output"
    for relative in ("figures/F11_chain_health_threading.png",
                     "figures/F11_chain_health_threading.svg",
                     "figures/plotting_manifest.json", "synthesis_pass.json",
                     "synthesis_outputs.sha256"):
        if not (archive / relative).is_file():
            raise RuntimeError(f"original gated synthesis evidence missing: {relative}")
    figures = root / "figures"
    stem = "F11_chain_health_threading"
    old_hashes = {suffix: sha256_file(archive / "figures" / f"{stem}.{suffix}")
                  for suffix in ("png", "svg")}
    if any(sha256_file(figures / f"{stem}.{suffix}") != old_hashes[suffix]
           for suffix in ("png", "svg")):
        raise RuntimeError("original F11 differs from archived completed synthesis")
    products = {}
    for site in sites:
        directory = root / "products" / site
        products[site] = {
            "runs": _read(directory / "chain_health.json")["runs"],
            "cross_population_agreement": _read(directory / "chain_health.json")["cross_population_agreement"],
            "ranges": _read(directory / "parameter_ranges.json"),
            "local_reference_errors": _read(directory / "postprocessing_report.json")["local_reference_errors"],
        }
    performance = {site: _read(root / "validation" / "thread_selection_v2"
                               / site / "selected_threads.json") for site in sites}
    transfer = _read(root / "cross_site" / "transferability.json")["results"]
    staging = root / "cross_site" / "f11_correction_staging"
    staging.mkdir(parents=True, exist_ok=False)
    plot_cross_site(output=staging, sites=sites, site_products=products,
                    transfer=transfer, performance=performance)
    for suffix in ("png", "svg"):
        os.replace(staging / f"{stem}.{suffix}", figures / f"{stem}.{suffix}")
    shutil.rmtree(staging)
    new_hashes = {suffix: sha256_file(figures / f"{stem}.{suffix}")
                  for suffix in ("png", "svg")}
    if old_hashes == new_hashes:
        raise RuntimeError("F11 correction did not change the archived figure")
    plotting_path = figures / "plotting_manifest.json"
    plotting = _read(plotting_path)
    if len(plotting["figures"]["F11"]) != 1:
        raise RuntimeError("unexpected F11 manifest cardinality")
    plotting["figures"]["F11"][0]["png_sha256"] = new_hashes["png"]
    plotting["figures"]["F11"][0]["svg_sha256"] = new_hashes["svg"]
    plotting["figure_correction"] = {
        "status": "reviewed_F11_within_target_centering",
        "original_archive": str(archive),
        "original_synthesis_output_manifest_sha256": sha256_file(archive / "synthesis_outputs.sha256"),
    }
    _replace_json(plotting_path, plotting)
    summary_path = root / "summary.md"
    summary = summary_path.read_text(encoding="utf-8")
    marker = "## Reviewed F11 figure correction"
    if marker in summary:
        raise RuntimeError("F11 summary correction already exists")
    with summary_path.open("a", encoding="utf-8") as stream:
        stream.write("\n" + marker + "\n\n"
                     "F11 displays each L1 or W8 population's terminal-half median "
                     "physical-target score minus the median among that target's six "
                     "populations. The within-target centering exposes population spread "
                     "and prohibits interpretation of absolute score differences between "
                     "the distinct L1 and W8 objectives. The original completed figure "
                     "and synthesis gate are preserved under "
                     "`failed_attempts/synthesis_f11_original_completed_output/`.\n")
    synthesis_path = root / "cross_site" / "synthesis_report.json"
    synthesis = _read(synthesis_path)
    synthesis["plotting_manifest_sha256"] = sha256_file(plotting_path)
    synthesis["summary_sha256"] = sha256_file(summary_path)
    synthesis["figure_correction"] = {
        "status": "within_target_centered_F11",
        "original_job_id": "24972274", "original_hashes": old_hashes,
        "corrected_hashes": new_hashes,
    }
    _replace_json(synthesis_path, synthesis)
    report = {
        "schema": "mcmc-calibration-f11-correction-v1",
        "interpretation": "within_target_centered_no_absolute_cross_target_score_comparison",
        "original_synthesis_job_id": "24972274",
        "original_archive": str(archive),
        "original_output_manifest_sha256": sha256_file(archive / "synthesis_outputs.sha256"),
        "original_f11_sha256": old_hashes,
        "corrected_f11_sha256": new_hashes,
        "plotting_manifest_sha256": sha256_file(plotting_path),
        "summary_sha256": sha256_file(summary_path),
        "synthesis_report_sha256": sha256_file(synthesis_path),
        "new_surrogate_evaluations": 0,
        "new_sampler_proposals": 0,
    }
    write_json_exclusive(root / "cross_site" / "f11_correction_report.json", report)
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, required=True)
    args = parser.parse_args()
    report = correct(args.config)
    print("CALIBRATION_F11_CORRECTION_PASS", report["corrected_f11_sha256"], flush=True)


if __name__ == "__main__":
    main()
