"""Assemble, validate and publish a generalized four-site PPE2 release."""
from __future__ import annotations

import argparse
import csv
import json
import os
import shutil
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

REPO = Path("/xdisk/chopinsong/tianyihu/elm-olmt")
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

import numpy as np

from model_ELM.three_stage_data import require, sha256_file
from model_ELM.three_stage_general import CampaignSnapshot, GeneralCoupledInference, OUTPUT_UNITS, load_general_release, validate_run_config
from model_ELM.three_stage_gpp import FORCING_NAMES

ROOT = Path("/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/three_stage_surrogate/iter025_ppe2_efc_l3s3_full_release")
UNCERTAINTY = Path("/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/three_stage_surrogate/iter025_ppe2_efc_l3s3_full_release")
SITES = ("ABBY", "JERC", "OSBS", "SOAP")
LABELS = ("surrogate_C", "surrogate_N", "depth_C", "depth_N")
HISTORICAL_PPE1 = (
    ("/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/NEON_ppe_vertc/surrogate_products/spinup_abby_jerc/release_0001/release_manifest.json", "69f840f7972d640e91b1693c2fcf71b984dae2e20fee9a07f05434af0591f2dc"),
    ("/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/NEON_ppe_vertc/surrogate_products/spinup_abby_jerc/catalog.json", "93f080dea3e8f0d00241b9ecd696f78ab451bb81bae318d47bac5aaabdd510be"),
    ("/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/NEON_ppe_vertc/surrogate_products/gpp_abby_jerc/release_0001/release_manifest.json", "57cc18b063ab46a4cd07a3bd4e03ab1bfd05fb81894b097277d3c667135370d1"),
    ("/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/NEON_ppe_vertc/surrogate_products/gpp_abby_jerc/catalog.json", "ad48809596e416276483d1a9d223d813cc59708cb3b045036723e255663e2665"),
    ("/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/NEON_ppe_vertc/surrogate_products/sr_abby_jerc/release_0001/release_manifest.json", "3a3d3faf8ffd1aba5af1c842732e26a25470cfa320742e0b38ff7daf5f1aed4c"),
    ("/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/NEON_ppe_vertc/surrogate_products/sr_abby_jerc/catalog.json", "3b12ec2006143ef4b6cfa84a65d72101ee3d7179eeba5e80b92d56a24c2ba056"),
    ("/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/NEON_ppe_vertc/surrogate_products/three_stage_abby_jerc/release_0001/release_manifest.json", "4bdc91e2eed6ad8b8228bbc814767fe739a649599c197fade4bf9256ceab543a"),
    ("/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/NEON_ppe_vertc/surrogate_products/three_stage_abby_jerc/catalog.json", "89a636b98b3866d6721e663c5b7ee3a9a7698248c8355dde0d9d4fe1fd4285da"),
)


def check_historical() -> None:
    for name, expected in HISTORICAL_PPE1:
        path = Path(name)
        require(path.is_file() and sha256_file(path) == expected,
                f"historical PPE1 release/catalog changed: {path}")
    native = Path("/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/NEON_ppe2_vertc/surrogate_products/three_stage_abby_jerc_osbs_soap")
    require(sha256_file(native / "release_0001/release_manifest.json") ==
            "be9950efeb8644e2226df23be3c3fecb656880e40bafc3a11deac63628acc3ff" and
            sha256_file(native / "catalog.json") ==
            "fb46b29747343fc96044edb384a0361656ea8ac2d1cb5000d9973d12211103d3",
            "historical native PPE2 release/catalog changed")


def expected_handoff() -> dict[str, str]:
    accepted = read_json(ROOT / "manifests/accepted_uncertainty.json")
    hashes = accepted["handoff_sha256"]
    require(accepted["schema"] == "three-stage-iter025-accepted-uncertainty-v1" and
            accepted["result"] == "pass" and
            set(hashes) == {"products_manifest.json", "uncertainty_handoff.json",
                            "final_validation_report.json"},
            "accepted EFC uncertainty mapping invalid")
    return hashes


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, rows: list[dict]) -> None:
    require(bool(rows), f"empty CSV: {path}")
    with path.open("x", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader(); writer.writerows(rows)


def inventory(root: Path) -> list[dict]:
    return [{"path": str(path.relative_to(root)), "size_bytes": path.stat().st_size,
             "sha256": sha256_file(path)}
            for path in sorted(root.rglob("*")) if path.is_file() and path.name != "release_manifest.json"]


def verify_inventory(root: Path, manifest: dict) -> None:
    actual = inventory(root)
    require(actual == manifest["files"], "release payload inventory/hash changed")


def tree_identity(left: Path, right: Path) -> None:
    left_files = {str(path.relative_to(left)): path for path in left.rglob("*") if path.is_file()}
    right_files = {str(path.relative_to(right)): path for path in right.rglob("*") if path.is_file()}
    require(set(left_files) == set(right_files), "release tree inventory differs")
    for name, original in left_files.items():
        copy = right_files[name]
        require(original.stat().st_size == copy.stat().st_size and
                sha256_file(original) == sha256_file(copy), f"release tree payload differs: {name}")


def catalog_payload(manifest_sha256: str, *, fixture: bool = False) -> dict:
    return {"schema": "three-stage-coupled-release-catalog-v2",
            "current_release": "release_0001",
            "current_manifest": "release_0001/release_manifest.json",
            "current_manifest_sha256": manifest_sha256,
            "gpp_output_policy": "hard_zero_v1", "fixture_only": fixture,
            "release_basis": "bounded_fixture" if fixture else "iter025_efc_l3s3_four_site_all_development_refit_fixed_test",
            "training_partition": "development_4" if fixture else "development_819",
            "evaluation_partition": "fixed_test_2" if fixture else "fixed_test_205",
            "uncertainty_source": "iter025_development_only",
            "performance_threshold_applied": False}


def validate_uncertainty_source() -> dict:
    for name, expected in expected_handoff().items():
        require(sha256_file(UNCERTAINTY / "handoff" / name) == expected,
                f"Iter025 handoff changed: {name}")
    manifest = read_json(UNCERTAINTY / "handoff/products_manifest.json")
    handoff = read_json(UNCERTAINTY / "handoff/uncertainty_handoff.json")
    require(manifest["schema"] == "three-stage-ppe2-iter025-products-manifest-v1" and
            handoff["schema"] == "three-stage-ppe2-iter025-uncertainty-handoff-v1" and
            manifest["fixed_test_access"] is False and len(manifest["files"]) == 36,
            "Iter025 provenance/inventory changed")
    for name, record in manifest["files"].items():
        source = UNCERTAINTY / "products" / name
        require(source.is_file() and source.stat().st_size == int(record["size_bytes"]) and
                sha256_file(source) == record["sha256"], f"Iter025 product changed: {name}")
    return manifest


def _matrix(rows: list[dict], *, balanced: bool) -> np.ndarray:
    if not balanced:
        return np.asarray([[float(row[f"{label}_log_error"]) for label in LABELS] for row in rows])
    grouped: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        grouped[row["member_id"]].append(row)
    require(len(grouped) == 819, "member-balanced depth population invalid")
    return np.asarray([[np.mean([float(row[f"{label}_log_error"]) for row in group])
                        for label in LABELS] for _, group in sorted(grouped.items())])


def _correct_rows(source: list[dict], evidence: list[dict], *, balanced: bool) -> list[dict]:
    grouped: dict[tuple, list[dict]] = defaultdict(list)
    for row in evidence:
        key = (row["site"],) if balanced else (row["site"], row["split_id"])
        grouped[key].append(row)
    corrected = []
    for key, rows in sorted(grouped.items()):
        matrix = _matrix(rows, balanced=balanced)
        require(matrix.shape == ((819 if balanced else 164), 4), "depth evidence dimensions changed")
        original_cov = np.cov(matrix, rowvar=False, ddof=0)
        original_corr = np.corrcoef(matrix, rowvar=False)
        corrected_matrix = matrix.copy()
        corrected_matrix[:, 2:] *= -1  # additive site/target mean fraction has no covariance effect
        fixed_cov = np.cov(corrected_matrix, rowvar=False, ddof=0)
        fixed_corr = np.corrcoef(corrected_matrix, rowvar=False)
        selected = [row for row in source if row["site"] == key[0] and
                    (balanced or row["split_id"] == key[1])]
        require(len(selected) == 16, "stored depth matrix inventory invalid")
        for row in selected:
            i, j = LABELS.index(row["row"]), LABELS.index(row["column"])
            require(abs(float(row["covariance"]) - original_cov[i, j]) <= 1e-10 and
                    abs(float(row["correlation"]) - original_corr[i, j]) <= 1e-10,
                    "stored depth matrix does not replay from compact evidence")
            cross = (i < 2) != (j < 2)
            expected_cov = -float(row["covariance"]) if cross else float(row["covariance"])
            expected_corr = -float(row["correlation"]) if cross else float(row["correlation"])
            require(abs(fixed_cov[i, j] - expected_cov) <= 1e-10 and
                    abs(fixed_corr[i, j] - expected_corr) <= 1e-10,
                    "depth correction algebra mismatch")
            updated = dict(row)
            updated["covariance"] = float(fixed_cov[i, j])
            updated["correlation"] = float(fixed_corr[i, j])
            updated["depth_error_convention"] = "log_mean_fraction_minus_log_member_fraction"
            corrected.append(updated)
    require(len(corrected) == (64 if balanced else 1280), "depth correction row count invalid")
    return corrected


def write_depth_supplement(output: Path) -> dict:
    evidence = read_csv(UNCERTAINTY / "products/cn_depth_member_errors.csv")
    require(len(evidence) == 13120, "retained paired depth evidence incomplete")
    per_split = _correct_rows(read_csv(UNCERTAINTY / "products/depth_error_distribution.csv"),
                              evidence, balanced=False)
    balanced = _correct_rows(read_csv(UNCERTAINTY / "products/depth_member_balanced_covariance.csv"),
                             evidence, balanced=True)
    output.mkdir(parents=True, exist_ok=True)
    write_csv(output / "depth_prediction_error_covariance_by_split.csv", per_split)
    write_csv(output / "depth_prediction_error_covariance_member_balanced.csv", balanced)
    report = {"schema": "three-stage-iter025-depth-correction-v1", "result": "pass",
              "source": "Iter025 retained compact cn_depth_member_errors.csv",
              "source_sha256": sha256_file(UNCERTAINTY / "products/cn_depth_member_errors.csv"),
              "stored_depth_quantity": "log_member_depth_fraction",
              "intended_error": "log_mean_depth_fraction_minus_log_member_depth_fraction",
              "cross_source_sign_reversed": True, "depth_only_block_preserved": True,
              "surrogate_only_block_preserved": True, "per_split_rows": len(per_split),
              "member_balanced_rows": len(balanced), "tolerance_absolute": 1e-10,
              "final_depth_operator_estimated": False,
              "files": inventory(output)}
    write_json(output / "supplement_manifest.json", report)
    return report


def _interface(snapshot: CampaignSnapshot, engine: GeneralCoupledInference,
               release: Path, config: dict) -> None:
    run = config["run_config"]
    write_json(release / "interface/feature_schema.json", {
        "schema": "three-stage-coupled-feature-schema-v2", "sites": list(snapshot.sites),
        "counts": {"spinup": 25, "gpp": 43, "sr": 44},
        "names": {"spinup": list(snapshot.feature_names),
                  "gpp": list(snapshot.gpp_feature_names), "sr": list(snapshot.sr_feature_names)}})
    write_json(release / "interface/parameter_support.json", {
        "schema": "three-stage-ppe2-parameter-support-v1",
        "parameter_order": list(snapshot.parameter_names),
        "sampling_metadata": snapshot.common_manifest["sampling_metadata"],
        "parameter_metadata": snapshot.parameter_metadata})
    write_json(release / "interface/inference_contract.json", {
        "schema": "three-stage-coupled-inference-contract-v2",
        "dataset_id": "NEON_ppe2_vertc_efc_l3s3",
        "time_mode": "legacy-ppe2-shifted", "taxis_label_offset_hours": 1,
        "entry_point": "model_ELM.three_stage_general.load_general_release",
        "engine": "model_ELM.three_stage_general.GeneralCoupledInference",
        "artifact_directory": "artifact/coupled_artifacts",
        "sites": list(snapshot.sites), "site_windows": run["site_windows"],
        "full_antecedent_forcing_required": True, "minimum_antecedent_hours": 720,
        "forcing_variables": list(FORCING_NAMES), "calendar": "noleap",
        "target_free": True, "outputs": ["TOTSOMC", "TOTSOMN", "GPP_raw", "GPP_gated", "SR"],
        "output_units": OUTPUT_UNITS, "gpp_output_policy": "hard_zero_v1",
        "array_writing_interface": "GeneralCoupledInference.predict_to_arrays",
        "artifact_manifest_sha256": engine.artifact_manifest_sha256})
    write_json(release / "interface/mcmc_compatibility.json", {
        "schema": "three-stage-ppe2-mcmc-handoff-v1", "release": "release_0001",
        "dataset_id": "NEON_ppe2_vertc_efc_l3s3",
        "efc_treatment": "fixed_LITR3_SOIL3_decomposition", "adjustment_years": 50,
        "equilibrium_claim": False,
        "uncertainty_source_iteration": "iter025", "uncertainty_partition": "development_only",
        "uncertainty_root": "uncertainty/products", "uncertainty_handoff": "uncertainty/handoff/uncertainty_handoff.json",
        "member_balancing": "819 members per site, mean over four or five held-out occurrences, covariance ddof=0",
        "ordered_cn_targets": ["TOTSOMC", "TOTSOMN"],
        "supplemental_depth_diagnostic": "uncertainty/supplemental_depth",
        "surrogate_uncertainty_changed": True,
        "mcmc_integration_or_depth_operator_performed": False})


def assemble(config: dict, snapshot: CampaignSnapshot, fit_root: Path,
             evaluation_root: Path, output: Path,
             recovery_report: Path | None = None, *, fixture: bool = False) -> dict:
    require(not output.exists(), "candidate release exists")
    check_historical()
    run = config["run_config"]
    resolved = validate_run_config(run, snapshot)
    require(fixture or (resolved["fit_scope"] == "all_development" and
                        not run["validation_member_ids"]),
            "release requires all-development fit")
    if fixture:
        fit_acceptance = read_json(fit_root / "fit_acceptance.json")
        require(fit_acceptance["result"] == "pass" and fit_acceptance["fixture_only"] is True,
                "fixture fit acceptance invalid")
    else:
        from development.three_stage_surrogate.slurm.iter025.run_final_iter025 import accepted_fit
        fit_acceptance = accepted_fit(snapshot, fit_root, recovery_report)
    evaluation = read_json(evaluation_root / "evaluation_report.json")
    package = fit_root / "artifact_package"
    engine = load_general_release(snapshot.root, package,
                                  expected_snapshot_sha256=snapshot.snapshot_sha256,
                                  expected_split_sha256=sha256_file(snapshot.split_path),
                                  expected_manifest_sha256=sha256_file(package / "artifact_manifest.json"))
    require(evaluation["result"] == "pass" and
            (fixture or fit_acceptance == evaluation.get("fit_acceptance")) and
            fit_acceptance["artifact_manifest_sha256"] == engine.artifact_manifest_sha256 ==
            evaluation["artifact_manifest_sha256"] and
            (fixture or engine.manifest["fit_scope"] == "all_development") and
            (fixture or engine.manifest["training_member_ids"] == list(snapshot.development_ranked)) and
            (fixture or engine.manifest["validation_member_ids"] == []) and
            evaluation["partitions"] == ({"training": 6, "fixed_test": 2} if fixture else
                                         {"training": 819, "fixed_test": 205}) and
            evaluation["target_free_inference"] and not evaluation["configuration_selection"],
            "fit/evaluation release binding invalid")
    for record in evaluation["files"]:
        path = evaluation_root / record["path"]
        require(path.is_file() and path.stat().st_size == record["size_bytes"] and
                sha256_file(path) == record["sha256"], "evaluation payload changed")
    source_manifest = validate_uncertainty_source()
    release = output / "release_0001"
    release.mkdir(parents=True)
    shutil.copytree(package, release / "artifact/coupled_artifacts")
    shutil.copytree(evaluation_root, release / "evaluation")
    shutil.copytree(UNCERTAINTY / "products", release / "uncertainty/products")
    (release / "uncertainty/handoff").mkdir(parents=True)
    for name in expected_handoff():
        shutil.copy2(UNCERTAINTY / "handoff" / name, release / "uncertainty/handoff" / name)
    depth = write_depth_supplement(release / "uncertainty/supplemental_depth")
    require(depth["result"] == "pass" and len(source_manifest["files"]) == 36,
            "uncertainty supplement failed")
    _interface(snapshot, engine, release, config)
    (release / "provenance").mkdir()
    if fixture:
        write_json(release / "provenance/iter025_config.json", config)
    else:
        shutil.copy2(REPO / "development/three_stage_surrogate/slurm/iter025/iter025_final_config.json",
                     release / "provenance/iter025_config.json")
    shutil.copy2(fit_root / "fit_acceptance.json" if fixture else fit_acceptance["source"],
                 release / "provenance/fit_acceptance.json")
    shutil.copy2(fit_root / "fit_report.json", release / "provenance/fit_report.json")
    write_json(release / "provenance/evaluation_identity.json", {
        "dataset_id": "NEON_ppe2_vertc_efc_l3s3",
        "time_mode": "legacy-ppe2-shifted", "taxis_label_offset_hours": 1,
        "training_member_ids": list(engine.manifest["training_member_ids"]),
        "fixed_test_member_ids": list(snapshot.fixed_test_ranked),
        "fixed_test_reused_for_ABBY_JERC": not fixture,
        "evaluation_report_sha256": sha256_file(evaluation_root / "evaluation_report.json"),
        "fit_report_sha256": sha256_file(fit_root / "fit_report.json"),
        "fit_acceptance_source_sha256": sha256_file(fit_root / "fit_acceptance.json") if fixture else fit_acceptance["source_sha256"],
        "snapshot_sha256": snapshot.snapshot_sha256,
        "global_split_sha256": sha256_file(snapshot.split_path)})
    manifest = {"schema": "three-stage-coupled-release-manifest-v2", "result": "assembled",
                "release": "release_0001", "sites": list(snapshot.sites),
                "dataset_id": "NEON_ppe2_vertc_efc_l3s3",
                "efc_treatment": "fixed_LITR3_SOIL3_decomposition",
                "adjustment_years": 50, "equilibrium_claim": False,
                "time_mode": "legacy-ppe2-shifted", "taxis_label_offset_hours": 1,
                "snapshot_sha256": snapshot.snapshot_sha256,
                "global_split_sha256": sha256_file(snapshot.split_path),
                "fit_scope": engine.manifest["fit_scope"],
                "training_member_count": len(engine.manifest["training_member_ids"]),
                "fixed_test_evaluation_count": len(snapshot.fixed_test_ranked),
                "fixture_only": fixture, "gpp_output_policy": "hard_zero_v1",
                "uncertainty_iteration": "iter025", "uncertainty_newly_estimated_for_efc": True,
                "uncertainty_primary_unchanged_during_packaging": True,
                "performance_threshold_applied": False, "files": inventory(release)}
    require(sum(item["size_bytes"] for item in manifest["files"]) <= 10 * 1024 ** 3,
            "release retained hard cap exceeded")
    write_json(release / "release_manifest.json", manifest)
    verify_inventory(release, manifest)
    report = {"schema": "three-stage-iter025-assembly-v1", "result": "pass",
              "candidate": str(release), "release_manifest_sha256": sha256_file(release / "release_manifest.json"),
              "payload_count": len(manifest["files"]), "stable_published": False}
    write_json(output / "assembly_report.json", report)
    return report


def _replay(release: Path, snapshot: CampaignSnapshot, *, fixture: bool = False) -> None:
    package = release / "artifact/coupled_artifacts"
    engine = load_general_release(snapshot.root, package,
                                  expected_snapshot_sha256=snapshot.snapshot_sha256,
                                  expected_split_sha256=sha256_file(snapshot.split_path),
                                  expected_manifest_sha256=sha256_file(package / "artifact_manifest.json"))
    require((fixture or engine.manifest["fit_scope"] == "all_development") and
            (fixture or engine.manifest["training_member_ids"] == list(snapshot.development_ranked)),
            "release replay population changed")
    parameters = snapshot.parameters(snapshot.development_ranked[:2])
    for site in SITES:
        start, model_end = engine.manifest["site_windows"][site]
        end = min(start + 48, model_end)
        forcing, axis = snapshot.forcing(site, end)
        one = engine.predict(parameters, site=site, forcing=forcing, time=axis,
                             start=start, end=end, member_chunk=1)
        two = engine.predict(parameters, site=site, forcing=forcing, time=axis,
                             start=start, end=end, member_chunk=2)
        for name in ("totsomc", "totsomn", "gpp_raw", "gpp", "sr"):
            require(np.allclose(getattr(one, name), getattr(two, name), rtol=1e-6, atol=1e-6),
                    f"release replay changed: {site}/{name}")
        require(np.array_equal(one.gpp, np.maximum(one.gpp_raw, 0)), "release gate changed")


def validate_candidate(config: dict, snapshot: CampaignSnapshot, candidate: Path,
                       validated: Path, output: Path, *, fixture: bool = False,
                       evaluation_scratch: Path | None = None) -> dict:
    require(not validated.exists() and not output.exists(), "validation output exists")
    check_historical()
    manifest = read_json(candidate / "release_manifest.json")
    require(manifest["schema"] == "three-stage-coupled-release-manifest-v2" and
            manifest["result"] == "assembled" and
            manifest["fit_scope"] == ("train_validation" if fixture else "all_development") and
            manifest["training_member_count"] == (4 if fixture else 819) and
            manifest["fixed_test_evaluation_count"] == (2 if fixture else 205) and
            manifest["fixture_only"] is fixture,
            "candidate release scope invalid")
    verify_inventory(candidate, manifest)
    require(sum(item["size_bytes"] for item in manifest["files"]) <= 10 * 1024 ** 3,
            "candidate retained hard cap exceeded")
    fit_report = read_json(candidate / "provenance/fit_report.json")
    identity = read_json(candidate / "provenance/evaluation_identity.json")
    require(fit_report["schema"] == "three-stage-general-fit-report-v1" and
            fit_report["result"] == "pass" and
            fit_report["fit_scope"] == ("train_validation" if fixture else "all_development") and
            len(fit_report["training_member_ids"]) == (4 if fixture else 819) and
            fit_report["resolved_config"].get("fit_scope", "train_validation") == fit_report["fit_scope"] and
            (fixture or "fit_scope" in fit_report["resolved_config"]) and
            set(fit_report["stage_resources"]) >= {"spinup", "gpp_fit", "sr_fit"} and
            sha256_file(candidate / "provenance/fit_report.json") == identity["fit_report_sha256"],
            "resolved configuration/convergence/resource handoff invalid")
    require(sha256_file(candidate / "provenance/fit_acceptance.json") ==
            identity["fit_acceptance_source_sha256"], "fit acceptance provenance changed")
    source_manifest = validate_uncertainty_source()
    for name, record in source_manifest["files"].items():
        copied = candidate / "uncertainty/products" / name
        require(sha256_file(copied) == record["sha256"], "MCMC uncertainty payload changed")
    for name, expected in expected_handoff().items():
        require(sha256_file(candidate / "uncertainty/handoff" / name) == expected,
                "uncertainty handoff changed")
    supplement = candidate / "uncertainty/supplemental_depth"
    temp = output.parent / "independent_depth_replay"
    require(not temp.exists(), "depth replay output exists")
    replay_report = write_depth_supplement(temp)
    for name in ("depth_prediction_error_covariance_by_split.csv",
                 "depth_prediction_error_covariance_member_balanced.csv", "supplement_manifest.json"):
        require(sha256_file(supplement / name) == sha256_file(temp / name),
                "supplemental depth correction changed")
    if not fixture:
        require(evaluation_scratch is not None, "independent evaluation scratch missing")
        from development.three_stage_surrogate.slurm.iter025.validate_release_iter025 import verify_evaluation, verify_uncertainty_selectors
        verify_evaluation(candidate / "evaluation", evaluation_scratch)
        verify_uncertainty_selectors(candidate / "uncertainty/products")
    _replay(candidate, snapshot, fixture=fixture)
    shutil.copytree(candidate, validated)
    tree_identity(candidate, validated)
    verify_inventory(validated, manifest)
    _replay(validated, snapshot, fixture=fixture)
    preview_catalog = validated.parent / "catalog.json"
    require(not preview_catalog.exists(), "validation catalog preview exists")
    write_json(preview_catalog, catalog_payload(sha256_file(validated / "release_manifest.json"),
                                                fixture=fixture))
    output.mkdir(parents=True)
    report = {"schema": "three-stage-iter025-validation-v1", "result": "pass",
              "candidate_manifest_sha256": sha256_file(candidate / "release_manifest.json"),
              "validated_manifest_sha256": sha256_file(validated / "release_manifest.json"),
              "candidate_validated_byte_identical": True, "artifact_reload_replay": True,
              "catalog_preview_sha256": sha256_file(preview_catalog),
              "uncertainty_extraction": True, "independent_evaluation_replay": not fixture,
              "uncertainty_payload_count": len(source_manifest["files"]),
              "depth_replay": replay_report["result"], "payload_count": len(manifest["files"]),
              "stable_published": False}
    write_json(output / "validation_report.json", report)
    return report


def publish(config: dict, snapshot: CampaignSnapshot, validated: Path,
            validation_report: Path, output: Path, *, fixture: bool = False) -> dict:
    require(not output.exists(), "publication output exists")
    check_historical()
    validation = read_json(validation_report)
    manifest = read_json(validated / "release_manifest.json")
    require(validation["result"] == "pass" and validation["stable_published"] is False and
            validation["validated_manifest_sha256"] == sha256_file(validated / "release_manifest.json"),
            "validated release identity mismatch")
    verify_inventory(validated, manifest)
    _replay(validated, snapshot, fixture=fixture)
    family = Path(config["stable_family_root"])
    stable = family / "release_0001"
    catalog = family / "catalog.json"
    output.mkdir(parents=True)
    family.mkdir(parents=True, exist_ok=True)
    temp = family / f".release_0001_{os.environ.get('SLURM_JOB_ID', 'fixture')}"
    require(not temp.exists(), "stable temporary tree exists")
    if stable.exists():
        tree_identity(validated, stable)
    else:
        shutil.copytree(validated, temp)
        tree_identity(validated, temp)
        os.replace(temp, stable)
    tree_identity(validated, stable)
    verify_inventory(stable, manifest)
    _replay(stable, snapshot, fixture=fixture)
    catalog_data = catalog_payload(sha256_file(stable / "release_manifest.json"), fixture=fixture)
    preview_catalog = validated.parent / "catalog.json"
    require(preview_catalog.is_file() and read_json(preview_catalog) == catalog_data and
            sha256_file(preview_catalog) == validation["catalog_preview_sha256"],
            "validated catalog preview changed")
    temporary_catalog = family / f".catalog_{os.environ.get('SLURM_JOB_ID', 'fixture')}.json"
    require(not temporary_catalog.exists(), "catalog temporary file exists")
    if catalog.exists():
        require(read_json(catalog) == catalog_data, "existing catalog differs from validated release")
    else:
        write_json(temporary_catalog, catalog_data)
        os.replace(temporary_catalog, catalog)  # catalog is the last release write
    require(read_json(catalog) == catalog_data, "published catalog changed")
    tree_identity(validated, stable)
    check_historical()
    report = {"schema": "three-stage-iter025-publication-v1", "result": "pass",
              "release_manifest_sha256": sha256_file(stable / "release_manifest.json"),
              "catalog_sha256": sha256_file(catalog),
              "staging_stable_byte_identical": True, "catalog_written_last": True,
              "historical_ppe1_modified": False, "payload_count": len(manifest["files"]),
              "restart_safe_validated_tree_reuse": True}
    write_json(output / "publication_report.json", report)
    return report


def preflight_release(snapshot: CampaignSnapshot, engine: GeneralCoupledInference,
                      run: dict, package: Path, output: Path) -> dict:
    """Bounded release/interface and uncertainty checks; no production publication."""
    require(engine.manifest["fixture_only"] is True and run["mode"] == "fixture_only",
            "release fixture invalid")
    check_historical()
    fit_root = package.parent
    write_json(fit_root / "fit_acceptance.json", {
        "schema": "three-stage-iter025-fixture-fit-acceptance-v1", "result": "pass",
        "fixture_only": True, "artifact_manifest_sha256": engine.artifact_manifest_sha256})
    evaluation_root = output / "fixture_evaluation"
    evaluation_root.mkdir()
    write_json(evaluation_root / "fixture_marker.json", {"partition_join_fixture": True,
                                                       "target_free_inference": True})
    write_json(evaluation_root / "evaluation_report.json", {
        "schema": "three-stage-iter025-fixture-evaluation-v1", "result": "pass",
        "partitions": {"training": 6, "fixed_test": 2},
        "target_free_inference": True, "configuration_selection": False,
        "artifact_manifest_sha256": engine.artifact_manifest_sha256,
        "files": [{"path": "fixture_marker.json",
                   "size_bytes": (evaluation_root / "fixture_marker.json").stat().st_size,
                   "sha256": sha256_file(evaluation_root / "fixture_marker.json")}]})
    fixture_config = {"run_config": run, "stable_family_root": str(output / "fixture_stable_family")}
    candidate_root = output / "fixture_candidate"
    assembled = assemble(fixture_config, snapshot, fit_root, evaluation_root, candidate_root,
                         fixture=True)
    candidate = candidate_root / "release_0001"
    validated = output / "fixture_validated/release_0001"
    validation_report = output / "fixture_validation_report"
    validation = validate_candidate(fixture_config, snapshot, candidate, validated,
                                    validation_report, fixture=True)
    publication = publish(fixture_config, snapshot, validated,
                          validation_report / "validation_report.json",
                          output / "fixture_publication_report", fixture=True)
    require(assembled["result"] == validation["result"] == publication["result"] == "pass",
            "bounded release lifecycle fixture failed")
    return {"result": "pass", "generalized_artifact_reload": True,
            "uncertainty_payloads": 36, "supplemental_depth": "pass",
            "actual_assemble_validate_publish": True,
            "fixture_catalog_sha256": publication["catalog_sha256"]}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("stage", "validate", "publish"))
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--fit-root", type=Path)
    parser.add_argument("--recovery-report", type=Path)
    parser.add_argument("--evaluation-root", type=Path)
    parser.add_argument("--candidate", type=Path)
    parser.add_argument("--validated", type=Path)
    parser.add_argument("--validation-report", type=Path)
    parser.add_argument("--evaluation-scratch", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    from development.three_stage_surrogate.slurm.iter025.run_final_iter025 import checked_config
    config, snapshot = checked_config(args.config)
    if args.mode == "stage":
        require(args.fit_root and args.evaluation_root, "staging dependencies missing")
        result = assemble(config, snapshot, args.fit_root, args.evaluation_root,
                          args.output, args.recovery_report)
    elif args.mode == "validate":
        require(args.candidate and args.validated, "validation paths missing")
        result = validate_candidate(config, snapshot, args.candidate, args.validated,
                                    args.output, evaluation_scratch=args.evaluation_scratch)
    else:
        require(args.validated and args.validation_report, "publication dependencies missing")
        result = publish(config, snapshot, args.validated, args.validation_report, args.output)
    print(f"ITER025_{args.mode.upper()}_{result['result'].upper()}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
