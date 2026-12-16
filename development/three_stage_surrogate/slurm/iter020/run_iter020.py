"""Approved Iter020 preflight, one PPE2 development fit, and held-out evaluation."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REPO = Path("/xdisk/chopinsong/tianyihu/elm-olmt")
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

import numpy as np

from model_ELM.three_stage_data import require, sha256_file
from model_ELM.three_stage_general import (
    CampaignSnapshot, _validate_fit_binding, evaluate_chain, fit_direct_chain,
    load_general_release, validate_run_config,
)
from development.three_stage_surrogate.slurm.iter020.evaluate_iter020 import evaluate_to_files
from development.three_stage_surrogate.slurm.iter020.validate_iter020 import validate as validate_metrics

CANONICAL = REPO / "development/three_stage_surrogate/slurm/iter020/iter020_config.json"
RUN_ROOT = Path("/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/three_stage_surrogate/iter020_ppe2_four_site_baseline")


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def checked_config(path: Path) -> tuple[dict[str, Any], CampaignSnapshot]:
    config = read_json(path)
    require(config["schema"] == "three-stage-iter020-config-v1" and
            sha256_file(path) == sha256_file(CANONICAL), "canonical/submitted configuration mismatch")
    require(Path.cwd() == REPO and config["repository_root"] == str(REPO), "repository root mismatch")
    require(sha256_file(REPO / "development/three_stage_surrogate/PLAN.md") == config["plan_sha256"],
            "plan identity mismatch")
    require(sha256_file(REPO / "development/three_stage_surrogate/slurm/iter020/kickoff_contract.md") ==
            config["run_config"]["design_authority"]["approval_record_sha256"], "approval identity mismatch")
    for relative, digest in config["dependencies"].items():
        require(sha256_file(REPO / relative) == digest, f"source/configuration identity mismatch: {relative}")
    snapshot = CampaignSnapshot(config["snapshot_root"], verify_components=True)
    require(snapshot.snapshot_sha256 == config["snapshot_sha256"] and
            sha256_file(snapshot.split_path) == config["global_split_sha256"],
            "PPE2 snapshot/split mismatch")
    source = Path(config["iter015_split_manifest"])
    require(sha256_file(source) == config["iter015_split_manifest_sha256"], "split-0 source identity mismatch")
    split0 = read_json(source)["splits"][0]
    run = config["run_config"]
    require(split0["split_id"] == 0 and run["train_member_ids"] == split0["train_member_ids"] and
            run["validation_member_ids"] == split0["validation_member_ids"],
            "Iter015 split-0 assignment changed")
    require(len(run["train_member_ids"]) == 655 and len(run["validation_member_ids"]) == 164 and
            set(run["train_member_ids"] + run["validation_member_ids"]) == snapshot.development_set and
            not set(run["train_member_ids"] + run["validation_member_ids"]).intersection(snapshot.fixed_test_set),
            "PPE2 development split incompatible")
    require(run["release_name"] == "release_iter020_development_baseline_only" and
            run["mode"] == "configured" and run["fixture_only"] is False and
            run["fit_scope"] == "train_validation" and run["repetition_count"] == 1,
            "development baseline scope changed")
    require(run["site_windows"] == {site: [720, 61320] for site in ("ABBY", "JERC", "OSBS", "SOAP")},
            "Iter020 model windows changed")
    require(all(config[key] is False for key in ("fixed_test_performance_allowed",
            "hyperparameter_search_allowed", "robustness_allowed", "all_development_fit_allowed",
            "stable_release_allowed", "mcmc_integration_allowed")), "prohibited scope enabled")
    validate_run_config(run, snapshot)
    return config, snapshot


def _negative(callback: Any, label: str) -> None:
    try:
        callback()
    except (ValueError, AssertionError, KeyError, TypeError):
        return
    raise AssertionError(f"negative identity test did not reject: {label}")


def preflight(config: dict[str, Any], snapshot: CampaignSnapshot, output: Path) -> None:
    require(not output.exists(), "preflight output exists")
    output.mkdir(parents=True)
    fixture = Path(config["iter018_fixture_results"])
    prior = read_json(fixture / "fit_cli_config_repetition_1.json")["run_config"]
    fixture_snapshot = CampaignSnapshot(fixture / "prepared", verify_components=True)
    package1 = fixture / "fit/repetition_1/artifact_package"
    manifest1 = sha256_file(package1 / "artifact_manifest.json")
    engine = load_general_release(fixture_snapshot.root, package1,
                                  expected_snapshot_sha256=fixture_snapshot.snapshot_sha256,
                                  expected_split_sha256=sha256_file(fixture_snapshot.split_path),
                                  expected_manifest_sha256=manifest1)
    resolved = validate_run_config(prior, fixture_snapshot)
    _validate_fit_binding(engine, resolved, fixture_snapshot)
    _negative(lambda: _validate_fit_binding(engine, resolved, snapshot), "wrong engine/snapshot")
    changed_split = {**prior, "global_split_sha256": "0" * 64}
    _negative(lambda: validate_run_config(changed_split, fixture_snapshot), "wrong split")
    changed_alpha = {**prior, "gpp_model_config": {**prior["gpp_model_config"], "alpha": .25}}
    _negative(lambda: _validate_fit_binding(engine, validate_run_config(changed_alpha, fixture_snapshot), fixture_snapshot),
              "changed model configuration")
    package2 = fixture / "fit/repetition_2/artifact_package"
    engine2 = load_general_release(fixture_snapshot.root, package2,
                                   expected_snapshot_sha256=fixture_snapshot.snapshot_sha256,
                                   expected_split_sha256=sha256_file(fixture_snapshot.split_path),
                                   expected_manifest_sha256=sha256_file(package2 / "artifact_manifest.json"))
    _negative(lambda: _validate_fit_binding(engine2, resolved, fixture_snapshot), "wrong repetition")
    tiny_engine, tiny_fit = fit_direct_chain(fixture_snapshot, prior, output / "bounded_fit_fixture")
    require(tiny_fit["result"] == "pass" and all(
        stage in tiny_fit["stage_resources"] for stage in
        ("spinup", "gpp_fit", "gpp_training_prediction_and_gate", "sr_fit")),
        "bounded fit instrumentation invalid")
    old_report = evaluate_chain(fixture_snapshot, engine, prior)
    new_report = evaluate_to_files(fixture_snapshot, tiny_engine, prior, output / "bounded_evaluation_fixture")
    tiny_validation = validate_metrics(fixture_snapshot, tiny_engine, prior,
                                       output / "bounded_evaluation_fixture")
    require(old_report["result"] == new_report["result"] == "pass" and
            new_report["target_free_inference"] and new_report["gpp_gate_exact"] and
            new_report["fixed_test_access"] is False and
            tiny_validation["result"] == "pass", "evaluation fixture gate invalid")
    # Recompute a retained metric independently from persisted validation evidence.
    from netCDF4 import Dataset
    with Dataset(str(output / "bounded_evaluation_fixture/ABBY_validation_evidence.nc"), "r") as ds:
        observed = np.asarray(ds.variables["GPP_truth"][:], dtype=np.float64)
        estimated = np.asarray(ds.variables["GPP_gated"][:], dtype=np.float64)
    rmse = float(np.sqrt(np.mean((estimated - observed) ** 2)))
    import csv
    with (output / "bounded_evaluation_fixture/flux_metrics.csv").open(newline="", encoding="utf-8") as handle:
        match = next(row for row in csv.DictReader(handle)
                     if row["scope"] == "ABBY" and row["target"] == "GPP" and row["resolution"] == "hourly")
    require(np.isclose(rmse, float(match["rmse"]), rtol=1e-6, atol=1e-6),
            "persisted fixture metric replay mismatch")
    write_json(output / "preflight_report.json", {
        "schema": "three-stage-iter020-preflight-v1", "result": "pass",
        "production_fit_performed": False, "fixed_test_access": False,
        "snapshot_sha256": snapshot.snapshot_sha256,
        "split_sha256": sha256_file(snapshot.split_path),
        "negative_binding_tests": 4,
        "fixture_fit_report_sha256": sha256_file(output / "bounded_fit_fixture/fit_report.json"),
        "fixture_evaluation_report_sha256": sha256_file(output / "bounded_evaluation_fixture/evaluation_report.json"),
        "fixture_metric_validation_sha256": sha256_file(output / "bounded_evaluation_fixture/metric_validation.json"),
        "fixture_hourly_rows": new_report["hourly_rows"],
        "persisted_metric_replay": True})


def fit(config: dict[str, Any], snapshot: CampaignSnapshot, output: Path) -> None:
    engine, report = fit_direct_chain(snapshot, config["run_config"], output)
    require(report["result"] == "pass" and report["site_row_offsets"]["SOAP"]["end"] == 158772000,
            "production fit row count invalid")
    require(report["peak_scratch_logical_bytes_observed"] <= 100 * 1024 ** 3 and
            report["peak_scratch_allocated_bytes_observed"] <= 100 * 1024 ** 3,
            "production scratch cap exceeded")
    require(engine.manifest["fit_scope"] == "train_validation" and
            engine.manifest["fixture_only"] is False and
            engine.manifest["training_member_count"] == 655 and
            len(engine.manifest["validation_member_ids"]) == 164,
            "production artifact scope invalid")
    write_json(output / "resolved_config.json", report["resolved_config"])
    write_json(output / "fit_acceptance.json", {
        "schema": "three-stage-iter020-fit-acceptance-v1", "result": "pass",
        "fit_report_sha256": sha256_file(output / "fit_report.json"),
        "artifact_manifest_sha256": report["artifact_manifest_sha256"],
        "resolved_config_sha256": report["resolved_config_sha256"],
        "stage_resources": report["stage_resources"],
        "fixed_test_fit_access": False, "stable_release_published": False})


def evaluate(config: dict[str, Any], snapshot: CampaignSnapshot, output: Path, fit_root: Path,
             fit_report_sha256: str, artifact_manifest_sha256: str) -> None:
    require(fit_root.parent.parent == RUN_ROOT / "runs/fit" and
            fit_root.name == "results" and fit_root.parent.name.startswith("attempt_"),
            "evaluation fit root outside approved scope")
    fit_report = fit_root / "fit_report.json"
    require(sha256_file(fit_report) == fit_report_sha256, "locked fit report identity mismatch")
    require(read_json(fit_report)["artifact_manifest_sha256"] == artifact_manifest_sha256,
            "fit report/artifact identity mismatch")
    package = fit_root / "artifact_package"
    engine = load_general_release(snapshot.root, package,
                                  expected_snapshot_sha256=snapshot.snapshot_sha256,
                                  expected_split_sha256=sha256_file(snapshot.split_path),
                                  expected_manifest_sha256=artifact_manifest_sha256)
    report = evaluate_to_files(snapshot, engine, config["run_config"], output)
    replay = validate_metrics(snapshot, engine, config["run_config"], output)
    require(report["result"] == "pass" and report["hourly_rows"] == 39753600 and
            replay["result"] == "pass" and replay["compared_fields"] > 1000 and
            report["metric_rows"] == {"cn": 20, "cn_low_stock": 20, "flux": 20,
                                      "gpp_gate": 10, "negative_sr": 10, "joint": 10},
            "Iter020 evaluation inventory invalid")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("preflight", "fit", "evaluation"))
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--fit-report-sha256")
    parser.add_argument("--artifact-manifest-sha256")
    parser.add_argument("--fit-root", type=Path)
    args = parser.parse_args()
    config, snapshot = checked_config(args.config)
    if args.mode == "preflight":
        preflight(config, snapshot, args.output)
    elif args.mode == "fit":
        fit(config, snapshot, args.output)
    else:
        require(args.fit_root and args.fit_report_sha256 and args.artifact_manifest_sha256,
                "evaluation artifact identities required")
        evaluate(config, snapshot, args.output, args.fit_root,
                 args.fit_report_sha256, args.artifact_manifest_sha256)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
