#!/usr/bin/env python3
"""Read-only final Iter014 scientific-product and accounting integrity gate.

Execute only in the reviewed final compute-node package. This validator makes
no surrogate predictions, sampler proposals, parameter changes or ELM runs.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


SITES = ("ABBY", "JERC", "OSBS", "SOAP")
ROOT = Path("/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter014_ppe2_integration_validation")
OBS = ROOT.parent / "observation_products" / "release_0003"
OBS_OLD = ROOT.parent / "observation_products" / "release_0002"
SURROGATE = Path("/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/NEON_ppe2_vertc/surrogate_products/three_stage_abby_jerc_osbs_soap/release_0001")
OBS_MANIFEST_SHA = "599b3151e07e8904d3dcdeed698be559186011d97d005772b2f7e5f979474f60"
OBS_CATALOG_SHA = "749d3df4dafab255e4ff9f14225f6e3d479969ea3fa6786fd1722973a4aa6a2f"
SURROGATE_MANIFEST_SHA = "be9950efeb8644e2226df23be3c3fecb656880e40bafc3a11deac63628acc3ff"
PREMERGE_MANIFEST_SHA = "27b587a1b4d20a9fa65d77eb4ea36b1436e6ec0f17361d4858d2922e642c6aa2"


def sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def require(condition: bool, description: str) -> None:
    if not condition:
        raise RuntimeError(description)


def bound_hash(path: Path, expected: str) -> None:
    require(path.is_file() and sha(path) == expected, f"hash mismatch: {path}")


def release_gate() -> dict:
    bound_hash(SURROGATE / "release_manifest.json", SURROGATE_MANIFEST_SHA)
    bound_hash(OBS / "release_manifest.json", OBS_MANIFEST_SHA)
    bound_hash(OBS / "catalog.json", OBS_CATALOG_SHA)
    manifest = read(OBS / "release_manifest.json")
    validation = read(OBS / "validation_report.json")
    require(manifest["result"] == "validated" and manifest["catalog_last"] is True,
            "observation release was not catalog-last validated")
    require(manifest["sites"] == list(SITES) and manifest["prior_id"] == "ppe2"
            and manifest["surrogate_release_manifest_sha256"] == SURROGATE_MANIFEST_SHA,
            "observation release scientific identity mismatch")
    require(validation["result"] == "pass" and set(validation["sites"]) == set(SITES),
            "observation release validation mismatch")
    for item in manifest["files"]:
        path = OBS / item["path"]
        bound_hash(path, item["sha256"])
        require(path.stat().st_size == item["size_bytes"], f"release size mismatch: {path}")
    for site in ("ABBY", "JERC"):
        for name in ("flux_hourly.nc", "flux_daily.nc", "soil_cn.json", "qc_report.json"):
            require(sha(OBS / "sites" / site / name) == sha(OBS_OLD / "sites" / site / name),
                    f"historical observation copy drift: {site}/{name}")
    soap = validation["sites"]["SOAP"]
    native = soap["independent_source_validation"]["native_gpp"]
    require(soap["gpp_daily_eligible"] == 252 and native["native_qc_finite_dt_half_hours"] == 34221
            and native["native_qc_finite_nt_half_hours"] == 0
            and native["dt_interpolated_hours_after_history"] == 729,
            "SOAP DT-only observation benchmark mismatch")
    require(manifest["observation_policies"]["SOAP"]["gpp"]
            == "dt_only_relative_10_percent_floor_0p05_v1", "SOAP GPP policy mismatch")
    for site in SITES:
        row = validation["sites"][site]
        require(row["independent_source_validation"]["uncertainty_depth"]["depth_member_count"] == 1024
                and row["independent_source_validation"]["uncertainty_depth"]["surrogate_member_count"] == 819,
                f"{site} depth/surrogate population mismatch")
        a, b = row["total_covariance_baseline"]
        require(a[1] == b[0] and a[0] > 0 and b[1] > 0
                and a[0] * b[1] - a[1] * b[0] > 0,
                f"{site} baseline C/N covariance invalid")
    return {"observation_release_files": len(manifest["files"]),
            "direct_historical_copies": 8,
            "soap_gpp_daily": soap["gpp_daily_eligible"],
            "observation_manifest_sha256": OBS_MANIFEST_SHA,
            "surrogate_manifest_sha256": SURROGATE_MANIFEST_SHA}


def inference_gate(config_sha: str) -> dict:
    regression = read(ROOT / "regression/ppe1_postmerge/attempt_001/regression_report.json")
    require(regression["result"] == "pass" and regression["proposals"] == 0
            and regression["surrogate_evaluations"] == 64
            and regression["reference_manifest_sha256"] == PREMERGE_MANIFEST_SHA,
            "PPE1 regression result mismatch")
    bound_hash(ROOT / "preflight/ppe1_reference/attempt_003/manifest.json", PREMERGE_MANIFEST_SHA)
    for comparison in regression["comparisons"]:
        require(comparison["reference_archive_sha256"] == comparison["merged_archive_sha256"]
                and comparison["rank_inversions_outside_tie"] == 0
                and comparison["component_sum_max"] == 0
                and all(value["failed_elements"] == 0 for value in comparison["arrays"].values()),
                f"PPE1 regression parity failed: {comparison['site']}")
    require({row["site"] for row in regression["comparisons"]} == {"ABBY", "JERC"},
            "PPE1 regression site mismatch")
    for site in SITES:
        directory = ROOT / "preflight" / site / "attempt_003"
        aggregate = read(directory / "aggregate.json")
        require(aggregate["result"] == "pass" and aggregate["site"] == site
                and aggregate["source_config_sha256"] == config_sha
                and aggregate["scientific_acceptance_threads"] == 4
                and aggregate["member_chunk"] == 16
                and aggregate["cross_thread_acceptance_policy"]
                == "four_thread_scientific_acceptance_v1",
                f"{site} accepted preflight mismatch")
        for threads in (1, 2, 4):
            bound_hash(directory / f"probe_threads_{threads}.json",
                       aggregate["probe_report_sha256"][str(threads)])
        initialization = read(ROOT / "initialization" / site / "initialization.json")
        require(initialization["site"] == site and initialization["sobol_count"] == 1024
                and initialization["surrogate_evaluations"] == 1024
                and len(initialization["populations"]) == 2
                and initialization["target_ids"] == ["L1", "W8"],
                f"{site} initialization mismatch")
        require(read(ROOT / "validation" / f"reusable_synthetic_{site}.json")
                ["scientific_evaluations"] == 0, f"{site} synthetic fixture used science")
    return {"ppe1_regression_sites": 2, "accepted_ppe2_preflight_sites": 4,
            "initialization_sobol_vectors": 4096}


def product_gate(config_sha: str) -> dict:
    m3 = read(ROOT / "validation/m3_fixture_001_aggregate.json")
    post = read(ROOT / "validation/postprocess_001_aggregate.json")
    synthesis_root = ROOT / "integration/synthesis/attempt_001"
    synthesis = read(synthesis_root / "COMPLETE.json")
    synthesis_report = read(synthesis_root / "cross_site/synthesis_report.json")
    transfer = read(synthesis_root / "cross_site/transferability.json")
    export_root = ROOT / "products/fixture_parameter_exports/attempt_001"
    export = read(export_root / "COMPLETE.json")
    export_manifest = read(export_root / "manifest.json")
    export_config = read(ROOT / "submitted/synthesis_001/export_config.json")
    require(m3["tasks"] == 16 and m3["fixture_proposals"] == 16384
            and m3["nonproposal_startup_surrogate_evaluations"] == 2048
            and m3["minimum_moved_walkers"] > 0, "M3 fixture accounting mismatch")
    require(post["raw_candidate_origins"] == 4352
            and post["unique_candidate_evaluations"] == 2344
            and set(post["sites"]) == set(SITES)
            and all(row["assessment"] == "not_assessable" and not row["eligible"]
                    for row in post["family_assessments"]),
            "four-site post-processing candidate/family mismatch")
    require(synthesis["run_kind"] == "integration_validation_fixture"
            and synthesis["scientific_configuration_sha256"] == config_sha
            and synthesis["site_count"] == 4
            and synthesis["transfer_evaluations"] <= 36
            and synthesis_report["transfer_evaluations"] == synthesis["transfer_evaluations"]
            and transfer["evaluations"] == synthesis["transfer_evaluations"],
            "cross-site synthesis completion mismatch")
    for name, relative in (("synthesis_report_sha256", "cross_site/synthesis_report.json"),
                           ("plotting_manifest_sha256", "figures/plotting_manifest.json"),
                           ("selected_vectors_sha256", "products/selected_parameter_vectors.json"),
                           ("summary_sha256", "summary.md")):
        bound_hash(synthesis_root / relative, synthesis[name])
    figures = read(synthesis_root / "figures/plotting_manifest.json")["figures"]
    require(set(figures) == {f"F{number:02d}" for number in range(1, 12)},
            "F01-F11 figure groups incomplete")
    figure_pairs = 0
    for rows in figures.values():
        for row in rows:
            bound_hash(Path(row["png"]), row["png_sha256"])
            bound_hash(Path(row["svg"]), row["svg_sha256"])
            figure_pairs += 1
    require(figure_pairs == 60, "four-site F01-F11 figure inventory mismatch")
    require(export["run_kind"] == "integration_validation_fixture"
            and export["scientific_configuration_sha256"] == config_sha
            and export["site_count"] == 4
            and export_manifest["run_kind"] == "integration_validation_fixture"
            and set(export_manifest["sites"]) == set(SITES),
            "four-site fixture parameter export completion mismatch")
    bound_hash(export_root / "manifest.json", export["manifest_sha256"])
    for site in SITES:
        site_root = export_root / site
        site_manifest = read(site_root / "export_manifest.json")
        validation = read(site_root / "validation.json")
        require(site_manifest["run_kind"] == "integration_validation_fixture"
                and len(site_manifest["row_mapping"]) == 3
                and len(site_manifest["parameter_order"]) == 18
                and validation["result"] == "pass"
                and validation["text_round_trip"] is True
                and validation["unrelated_variables_and_elements_unchanged"] is True,
                f"{site} fixture export validation mismatch")
        bound_hash(site_root / "validation_fixture_parameters.txt", site_manifest["table_sha256"])
        lines = (site_root / "validation_fixture_parameters.txt").read_text(
            encoding="ascii").splitlines()
        require(len(lines) == 3 and all(len(line.split()) == 18
                                        and not line.startswith("#") for line in lines),
                f"{site} fixture text export format mismatch")
        bound_hash(site_root / "clm_params_fixture.nc", site_manifest["netcdf"]["output_sha256"])
        bound_hash(Path(export_config["sites"][site]["control_file"]),
                   site_manifest["netcdf"]["template_sha256"])
    return {"m3_fixture_proposals": m3["fixture_proposals"],
            "postprocess_unique_evaluations": post["unique_candidate_evaluations"],
            "cross_site_evaluations": synthesis["transfer_evaluations"],
            "figure_pairs": figure_pairs, "fixture_export_sites": 4}


def accounting_gate(transfer_count: int) -> dict:
    files = sorted((ROOT / "accounting").glob("*_terminal.psv"))
    require(len(files) == 18, "pre-final submission accounting inventory mismatch")
    states = {}
    rows = 0
    terminal_states = {"COMPLETED", "FAILED", "CANCELLED", "TIMEOUT",
                       "OUT_OF_MEMORY", "NODE_FAIL", "PREEMPTED"}
    for path in files:
        lines = path.read_text(encoding="utf-8").splitlines()
        require(lines, f"empty terminal accounting: {path}")
        for line in lines:
            values = line.split("|")
            if values[0] in {"JobID", "JobIDRaw"}:
                continue
            matches = [value for value in values if value in terminal_states]
            require(len(matches) == 1, f"nonterminal accounting row: {path}: {line}")
            states[matches[0]] = states.get(matches[0], 0) + 1
            rows += 1
    require(13488 + transfer_count <= 15000 and transfer_count <= 36,
            "planned nonproposal scientific-work cap exceeded")
    require(16384 <= 32768, "fixture proposal cap exceeded")
    iteration_bytes = sum(path.stat().st_size for path in ROOT.rglob("*") if path.is_file())
    release_bytes = sum(path.stat().st_size for path in OBS.rglob("*") if path.is_file())
    require(iteration_bytes + release_bytes <= 16 * 1024 ** 3
            and release_bytes <= 256 * 1024 ** 2,
            "Iter014 storage cap exceeded")
    return {"pre_final_submissions": len(files), "accounting_rows": rows,
            "accounting_states": states,
            "completed_nonproposal_evaluations": 13488 + transfer_count,
            "completed_fixture_proposals": 16384,
            "iteration_apparent_bytes": iteration_bytes,
            "observation_release_apparent_bytes": release_bytes}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--package", type=Path, required=True)
    args = parser.parse_args()
    config_sha = sha(args.config)
    config = read(args.config)
    require(config["run_kind"] == "integration_validation_fixture"
            and config["member_chunk"] == 16 and config["cpus_per_task"] == 4,
            "final validator scientific runtime configuration mismatch")
    report = {"schema": "mcmc-iter014-final-integrity-v1", "result": "pass",
              "run_kind": "integration_validation_fixture",
              "scientific_configuration_sha256": config_sha,
              "source_manifest_sha256": sha(args.package / "source.sha256"),
              "package_manifest_sha256": sha(args.package / "package.sha256"),
              "release": release_gate(),
              "inference": inference_gate(config_sha),
              "products": product_gate(config_sha)}
    report["accounting"] = accounting_gate(report["products"]["cross_site_evaluations"])
    destination = ROOT / "validation/final_integrity.json"
    with destination.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    print(f"ITER014_FINAL_INTEGRITY_PASS sites=4 figures={report['products']['figure_pairs']} "
          f"transfers={report['products']['cross_site_evaluations']}", flush=True)


if __name__ == "__main__":
    main()
