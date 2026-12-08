#!/usr/bin/env python3
"""Read-only final Iter015 artifact, budget and scientific-product integrity gate."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess

from model_ELM.mcmc_calibration_config import load_config
from model_ELM.mcmc_calibration_sampling import submitted_package_identity
from model_ELM.mcmc_three_stage_artifacts import sha256_file


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _require(value: bool, message: str) -> None:
    if not value:
        raise RuntimeError(message)


def _one(paths: list[Path], predicate, label: str) -> tuple[Path, dict]:
    accepted = [(path, row) for path in paths if (row := _read(path)) and predicate(row)]
    if len(accepted) != 1:
        raise RuntimeError(f"expected exactly one accepted {label}: {len(accepted)}")
    return accepted[0]


def _completed_proposals(directory: Path) -> int:
    count = 0
    with (directory / "proposal_ledger.jsonl").open(encoding="utf-8") as stream:
        for line in stream:
            if '"transition": "completed"' in line:
                count += 1
    return count


def validate(config_path: Path, source_manifest: Path) -> dict:
    config = load_config(config_path)
    _require(config["run_kind"] == "production", "final integrity requires production config")
    package = submitted_package_identity(config, source_manifest)
    root = Path(config["runtime_root"])
    config_hash = config["_validated_source_sha256"]
    _, regression = _one(sorted((root / "preflight" / "ppe1_regression").glob(
        "attempt_*/regression_report.json")),
        lambda row: row.get("result") == "pass"
        and row.get("surrogate_evaluations") == 64
        and row.get("proposals") == 0, "PPE1 regression")
    _require(regression.get("result") == "pass"
             and regression.get("surrogate_evaluations") == 64
             and regression.get("proposals") == 0,
             "independent PPE1 regression replay is missing")
    preflight_evals = init_evals = fixture_startups = post_evals = 0
    fixture_proposals = production_proposals = production_startups = 0
    figure_groups = set()
    export_sites = set()
    site_products = {}
    resource_gates = []
    for site in config["sites"]:
        _, preflight = _one(sorted((root / "preflight" / site).glob(
            "attempt_*/preflight_report.json")),
            lambda row: row.get("result") == "pass"
            and row.get("scientific_configuration_sha256") == config_hash
            and row.get("threads") == config["numerical_library_threads"]
            and row.get("member_chunk") == config["member_chunk"],
            f"{site} preflight")
        preflight_evals += preflight["nonproposal_surrogate_evaluations"]
        _, resource_gate = _one(sorted((root / "validation" / "resource_gate" / site)
                                       .glob("attempt_*/resource_gate.json")),
                                lambda row: row.get("result") == "pass"
                                and row.get("site") == site
                                and row.get("scientific_configuration_sha256") == config_hash
                                and row.get("resource_projection_policy_id")
                                    == "hdf5_chunk_allocation_bound_v1"
                                and row.get("planning_allowance_factor") == 1.30
                                and row.get("projected_production_leaf_hours", 25) <= 24
                                and row.get("projected_production_peak_rss_bytes", 20_000_000_001)
                                    <= 20_000_000_000,
                                f"{site} production resource gate")
        gate_source = Path(resource_gate["execution_checksum_manifest_path"])
        gate_package = Path(resource_gate["execution_package_manifest_path"])
        _require(gate_source.is_file() and gate_package.is_file()
                 and gate_source.is_relative_to(root / "submitted")
                 and gate_package == gate_source.with_name("package.sha256")
                 and sha256_file(gate_source)
                     == resource_gate["execution_checksum_manifest_sha256"]
                 and sha256_file(gate_package)
                     == resource_gate["execution_package_manifest_sha256"],
                 f"{site} resource-gate package identity mismatch")
        resource_gates.append(resource_gate)
        initialization = _read(root / "initialization" / site / "initialization.json")
        _require(initialization.get("sobol_count") == config["sobol_count"]
                 and initialization.get("run_kind") == "production"
                 and initialization.get("source_config_sha256") == config_hash
                 and len(initialization.get("populations", [])) == config["populations"],
                 f"{site} initialization identity mismatch")
        init_evals += initialization["surrogate_evaluations_this_attempt"]
        route = _read(root / "initialization" / site / "routing.json")
        _require(route.get("target_ids") in (["L1", "W8"], ["L0", "W8"]),
                 f"{site} actual target routing mismatch")
        for target in route["target_ids"]:
            _, fixture = _one(sorted((root / "validation" / "production_path"
                                      / site / target).glob("attempt_*/fixture_report.json")),
                              lambda row: row.get("run_kind") == "production_validation"
                              and row.get("site") == site
                              and row.get("target", {}).get("target_id") == target
                              and row.get("comparison", {}).get("steps") == 8
                              and len(row.get("identity_rejections", [])) == 8,
                              f"{site}/{target} restart")
            fixture_startups += fixture["nonproposal_startup_surrogate_evaluations"]
            for kind in ("uninterrupted", "restart"):
                path = root / "validation" / "production_path" / site / target \
                    / f"attempt_{fixture['attempt']:03d}" / kind
                fixture_proposals += _completed_proposals(path)
            for population in range(config["populations"]):
                directory = root / "runs" / site / target / f"population_{population}"
                attempts = sorted(directory.glob("attempt_*/sample_report.json"))
                _, sample = _one(attempts,
                                 lambda row: row.get("run_kind") == "production"
                                 and row.get("site") == site
                                 and row.get("target", {}).get("target_id") == target
                                 and row.get("population_id") == population
                                 and row.get("proposals") == config["walkers"] * config["steps"],
                                 f"{site}/{target}/{population} production")
                _require(sample.get("scientific_configuration_sha256") == config_hash,
                         "production sample scientific identity mismatch")
                for run in sorted(directory.glob("attempt_*")):
                    if (run / "proposal_ledger.jsonl").is_file():
                        production_proposals += _completed_proposals(run)
                    if (run / "active_backend.h5").is_file():
                        production_startups += config["walkers"]
        product = root / "products" / site
        manifest = _read(product / "product_manifest.json")
        _require(manifest.get("run_kind") == "production"
                 and manifest.get("scientific_configuration_sha256") == config_hash,
                 f"{site} product provenance mismatch")
        for relative, expected in manifest["files"].items():
            path = (product / relative).resolve()
            _require(path.is_relative_to(product.resolve()) and sha256_file(path) == expected,
                     f"{site} product payload changed: {relative}")
        report = _read(product / "postprocessing_report.json")
        _require(report.get("site") == site and report.get("run_kind") == "production"
                 and report.get("unique_candidates", 0) > 0
                 and report.get("development_domain_diagnostic_evaluations") == 32,
                 f"{site} post-processing report incomplete")
        post_evals += report["new_surrogate_evaluations"]
        site_products[site] = sha256_file(product / "product_manifest.json")
    _require(init_evals == len(config["sites"]) * config["sobol_count"],
             "fresh initialization evaluation count mismatch")
    _require(fixture_proposals <= config["maximum_fixture_proposals_planned"]
             + config["maximum_fixture_proposals_retry"],
             "fixture proposal cap exceeded")
    _require(production_proposals <= config["maximum_production_proposals_total"]
             and production_proposals >= config["maximum_production_proposals_planned"],
             "production proposal count outside contract")
    synthesis_candidates = sorted((root / "synthesis").glob("attempt_*/COMPLETE.json"))
    synthesis_path, synthesis = _one(synthesis_candidates,
        lambda row: row.get("run_kind") == "production"
        and row.get("scientific_configuration_sha256") == config_hash
        and row.get("site_count") == len(config["sites"]), "cross-site synthesis")
    synthesis_root = synthesis_path.parent
    _require(sha256_file(synthesis_root / "cross_site" / "scientific_hypotheses.json")
             == synthesis["scientific_hypotheses_sha256"],
             "eight-hypothesis assessment changed")
    hypotheses = _read(synthesis_root / "cross_site" / "scientific_hypotheses.json")
    _require([row["number"] for row in hypotheses["questions"]] == list(range(1, 9)),
             "eight scientific hypotheses incomplete")
    transfer = _read(synthesis_root / "cross_site" / "transferability.json")
    _require(transfer["evaluations"] <= 36, "cross-site transfer cap exceeded")
    plot = _read(synthesis_root / "figures" / "plotting_manifest.json")
    figure_groups = set(plot["figures"])
    _require(figure_groups == {f"F{number:02d}" for number in range(1, 12)},
             "F01-F11 figure inventory incomplete")
    for rows in plot["figures"].values():
        for row in rows:
            _require(sha256_file(Path(row["png"])) == row["png_sha256"]
                     and sha256_file(Path(row["svg"])) == row["svg_sha256"],
                     "published figure changed")
    synthesis_review_path = root / "reviews" / "synthesis_attempt_001.json"
    synthesis_review = _read(synthesis_review_path)
    expected_supplements = {
        f"cross_site/site_supplements/{site}/{name}.json"
        for site in config["sites"]
        for name in ("descriptive_outliers", "sobol_comparison")
    }
    reviewed_science = synthesis_review.get("additional_scientific_files", {})
    _require(sha256_file(synthesis_review_path)
             == "327856589afd6dbd047dc0f59651a1355c14e5c0a66beeb9d0052c0dc5021693"
             and synthesis_review.get("schema")
                 == "mcmc-iter015-independent-synthesis-review-v1"
             and synthesis_review.get("result") == "pass"
             and synthesis_review.get("role") == "independent_read_only"
             and synthesis_review.get("reviewer_agent") == "/root/wu1_audit"
             and synthesis_review.get("scientific_assessment")
                 == "pass_with_scientific_limits"
             and synthesis_review.get("scientific_configuration_sha256") == config_hash
             and synthesis_review.get("synthesis_complete_sha256")
                 == sha256_file(synthesis_path)
             and synthesis_review.get("hypotheses_sha256")
                 == sha256_file(synthesis_root / "cross_site"
                                / "scientific_hypotheses.json")
             and synthesis_review.get("plotting_manifest_sha256")
                 == sha256_file(synthesis_root / "figures" / "plotting_manifest.json")
             and synthesis_review.get("directed_transfer_evaluations")
                 == transfer["evaluations"]
             and synthesis_review.get("figure_pairs")
                 == sum(len(rows) for rows in plot["figures"].values())
             and set(reviewed_science)
                 == expected_supplements | {"cross_site/transferability.json"},
             "independent synthesis review or supplemental inventory mismatch")
    for relative, expected in reviewed_science.items():
        path = (synthesis_root / relative).resolve()
        _require(path.is_relative_to(synthesis_root.resolve())
                 and sha256_file(path) == expected,
                 f"reviewed synthesis supplement changed: {relative}")
    exports = sorted((root / "exports").glob("attempt_*/COMPLETE.json"))
    export_path, export = _one(exports,
        lambda row: row.get("run_kind") == "production"
        and row.get("site_count") == len(config["sites"])
        and row.get("scientific_configuration_sha256") == config_hash,
        "production parameter export")
    export_manifest = _read(export_path.parent / "manifest.json")
    export_review_path = root / "reviews" / "parameter_exports_attempt_001.json"
    export_review = _read(export_review_path)
    _require(sha256_file(export_review_path)
             == "cf3aa15cd2df78b0b052b216b852ec10273384397bf6e24937efcf91ff8f8ba9"
             and export_review.get("schema")
                 == "mcmc-iter015-independent-parameter-export-review-v1"
             and export_review.get("result") == "pass"
             and export_review.get("role") == "independent_read_only"
             and export_review.get("reviewer_agent") == "/root/wu1_audit"
             and export_review.get("scientific_assessment")
                 == "pass_with_scientific_limits"
             and export_review.get("scientific_configuration_sha256") == config_hash
             and export_review.get("retry_job_id") == "24992816"
             and export_review.get("terminal_accounting_sha256")
                 == sha256_file(root / "accounting"
                                / "export_retry_001_terminal.psv")
             and export_review.get("source_manifest_sha256")
                 == export.get("execution_checksum_manifest_sha256")
             and export_review.get("package_manifest_sha256")
                 == export.get("execution_package_manifest_sha256")
             and export_review.get("export_config_sha256")
                 == sha256_file(synthesis_root / "export_config.json")
             and export_review.get("export_complete_sha256")
                 == sha256_file(export_path)
             and export_review.get("export_manifest_sha256")
                 == sha256_file(export_path.parent / "manifest.json")
             and set(export_review.get("site_files", {})) == set(config["sites"]),
             "independent parameter-export review mismatch")
    for site in config["sites"]:
        item = export_manifest["sites"][site]
        site_dir = export_path.parent / site
        _require(sha256_file(site_dir / "export_manifest.json")
                 == item["export_manifest_sha256"]
                 and sha256_file(site_dir / "validation.json") == item["validation_sha256"],
                 f"{site} export report changed")
        site_report = _read(site_dir / "export_manifest.json")
        validation = _read(site_dir / "validation.json")
        _require(site_report["row_mapping"][0]["candidate_id"]
                 == _read(root / "products" / site / "selection.json")["site_balanced_winner"]
                 and validation["result"] == "pass"
                 and validation["unrelated_variables_and_elements_unchanged"] is True
                 and sha256_file(site_dir / "clm_params_opt.nc")
                 == site_report["netcdf"]["output_sha256"],
                 f"{site} exported parameter product mismatch")
        reviewed_site = export_review["site_files"][site]
        _require(reviewed_site.get("winner")
                 == site_report["row_mapping"][0]["candidate_id"]
                 and reviewed_site.get("export_manifest_sha256")
                     == sha256_file(site_dir / "export_manifest.json")
                 and reviewed_site.get("validation_sha256")
                     == sha256_file(site_dir / "validation.json"),
                 f"{site} independent export review changed")
        export_sites.add(site)
    projected_storage = (12 * sum(item["projected_production_chain_storage_bytes"]
                                  for item in resource_gates)
                         + 8 * max(item["projected_production_chain_storage_bytes"]
                                   for item in resource_gates)
                         + 10_737_418_240)
    _require(projected_storage <= config["storage_cap_bytes"],
             "approved production and retry storage projection exceeds cap")
    nonproposal = (64 + preflight_evals + init_evals + fixture_startups
                   + production_startups + post_evals
                   + transfer["evaluations"])
    budget_path = root / "accounting" / "execution_budget_ledger.json"
    budget = _read(budget_path)
    submissions = budget.get("submissions", [])
    if (budget.get("schema") != "mcmc-iter015-execution-budget-ledger-v1"
            or budget.get("scientific_configuration_sha256") != config_hash
            or not isinstance(submissions, list)
            or len(submissions) < config["planned_submissions"]
            or len(submissions) > config["maximum_submissions"]
            or sum(bool(row.get("shared_retry_slot")) for row in submissions)
               > config["shared_retry_submissions"]
            or len({str(row.get("job_id")) for row in submissions}) != len(submissions)
            or budget.get("production_leaf_repeats", 0)
               > config["maximum_production_leaf_retries"]
            or budget.get("new_ELM_simulations") != 0):
        raise RuntimeError("execution budget submission/retry identity mismatch")
    current_job = os.environ.get("SLURM_JOB_ID")
    _require(any(row.get("stage") == "final_integrity"
                 and str(row.get("job_id")) == current_job for row in submissions),
             "current final-integrity job missing from submission ledger")
    for row in submissions:
        if str(row["job_id"]) == current_job:
            continue
        accounting = Path(row["terminal_accounting_path"])
        _require(accounting.is_file()
                 and accounting.is_relative_to(root / "accounting")
                 and sha256_file(accounting) == row["terminal_accounting_sha256"],
                 f"prior job {row['job_id']} terminal accounting changed")
    charged_nonproposal = budget.get("nonproposal_evaluations_total", -1)
    charged_fixture = budget.get("fixture_proposals_total", -1)
    charged_production = budget.get("production_proposals_total", -1)
    _require(isinstance(charged_nonproposal, int) and nonproposal <= charged_nonproposal
             <= config["maximum_non_mcmc_total"],
             "all-attempt nonproposal evaluation ledger exceeds contract")
    _require(isinstance(charged_fixture, int) and fixture_proposals <= charged_fixture
             <= config["maximum_fixture_proposals_planned"]
                + config["maximum_fixture_proposals_retry"],
             "all-attempt fixture proposal ledger exceeds contract")
    _require(isinstance(charged_production, int) and production_proposals <= charged_production
             <= config["maximum_production_proposals_total"],
             "all-attempt production proposal ledger exceeds contract")
    apparent = int(subprocess.check_output(["du", "-sb", str(root)], text=True).split()[0])
    _require(apparent <= config["storage_cap_bytes"], "external root apparent-size cap exceeded")
    report = {
        "schema": "mcmc-iter015-final-integrity-v1", "result": "pass",
        "scientific_configuration_sha256": config_hash, **package,
        "sites": config["sites"], "preflight_evaluations": preflight_evals,
        "projected_production_and_retry_storage_bytes": projected_storage,
        "ppe1_regression_evaluations": 64,
        "fresh_initialization_evaluations": init_evals,
        "fixture_startup_evaluations": fixture_startups,
        "production_startup_evaluations_conservative": production_startups,
        "postprocessing_evaluations": post_evals,
        "cross_site_evaluations": transfer["evaluations"],
        "nonproposal_evaluations_total": nonproposal,
        "nonproposal_evaluations_all_attempts": charged_nonproposal,
        "fixture_proposals_total": fixture_proposals,
        "fixture_proposals_all_attempts": charged_fixture,
        "production_proposals_total": production_proposals,
        "production_proposals_all_attempts": charged_production,
        "submission_count": len(submissions),
        "shared_retry_submission_count": sum(bool(row["shared_retry_slot"])
                                             for row in submissions),
        "execution_budget_ledger_sha256": sha256_file(budget_path),
        "figure_groups": sorted(figure_groups), "export_sites": sorted(export_sites),
        "site_product_manifest_sha256": site_products,
        "independent_synthesis_review_sha256": sha256_file(synthesis_review_path),
        "independent_parameter_export_review_sha256": sha256_file(export_review_path),
        "external_root_apparent_size_bytes": apparent,
    }
    output = root / "validation" / "final_integrity"
    output.mkdir(parents=True, exist_ok=True)
    path = output / "final_integrity.json"
    if path.exists():
        raise FileExistsError(path)
    path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--source-manifest", required=True, type=Path)
    args = parser.parse_args()
    report = validate(args.config, args.source_manifest)
    print(f"ITER015_FINAL_INTEGRITY_PASS sites={len(report['sites'])} "
          f"production_proposals={report['production_proposals_total']}", flush=True)


if __name__ == "__main__":
    main()
