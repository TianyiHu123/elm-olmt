"""Approved bounded preflight and independent Iter025 full-chain leaf."""
from __future__ import annotations

import argparse
import json
import os
import resource
import sys
import time
from pathlib import Path

REPO = Path("/xdisk/chopinsong/tianyihu/elm-olmt")
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

import numpy as np

from development.three_stage_surrogate.slurm.iter025.compact_iter025 import _depth, collect, metric, write_json
from development.three_stage_surrogate.slurm.iter025.manifest_iter025 import generate, sha
from model_ELM.three_stage_data import require, sha256_file
from model_ELM.three_stage_general import CampaignSnapshot, fit_direct_chain, load_general_release, validate_run_config

CANONICAL = REPO / "development/three_stage_surrogate/slurm/iter025/iter025_robustness_config.json"
CONTRACT = REPO / "development/three_stage_surrogate/slurm/iter025/kickoff_contract.md"
FINAL = Path("/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/three_stage_surrogate/iter022_ppe2_final_spinup_threading/products/final_configuration.json")
ROOT = Path("/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/three_stage_surrogate/iter025_ppe2_efc_l3s3_full_release")
MANIFEST = ROOT / "manifests/repeated_split_manifest.json"
MANIFEST_HASH = ROOT / "manifests/repeated_split_manifest.sha256"


def checked_config(path: Path) -> tuple[dict, CampaignSnapshot]:
    require(sha256_file(path) == sha256_file(CANONICAL), "submitted/canonical config mismatch")
    config = json.loads(path.read_text())
    require(config["schema"] == "three-stage-iter025-config-v1" and Path.cwd() == REPO,
            "Iter025 configuration/repository identity invalid")
    require(sha256_file(CONTRACT) == config["approval_record_sha256"] and
            sha256_file(REPO / "development/three_stage_surrogate/PLAN.md") == config["plan_sha256"] and
            sha256_file(FINAL) == config["final_configuration_sha256"], "approval/plan/final identity changed")
    require(config["output_root"] == str(ROOT), "output root changed")
    final = json.loads(FINAL.read_text())
    for name in ("spinup", "gpp", "sr"):
        require(config["run_template"][f"{name}_model_config"] == final[f"{name}_model_config"],
                f"frozen {name} configuration changed")
    require(config["run_template"]["design_authority"]["approval_record_sha256"] == config["approval_record_sha256"],
            "design authority mismatch")
    snapshot = CampaignSnapshot(config["snapshot_root"], verify_components=True)
    require(snapshot.snapshot_sha256 == config["snapshot_sha256"] and
            sha256_file(snapshot.split_path) == config["global_split_sha256"] and
            snapshot.sites == ("ABBY", "JERC", "OSBS", "SOAP"), "PPE2 snapshot changed")
    return config, snapshot


def checked_manifest(snapshot: CampaignSnapshot) -> tuple[dict, str]:
    require(MANIFEST.is_file() and MANIFEST_HASH.is_file(), "locked split manifest missing")
    digest = sha(MANIFEST)
    require(MANIFEST_HASH.read_text().strip() == digest, "split manifest hash changed")
    payload = json.loads(MANIFEST.read_text())
    require(payload == generate() and len(payload["splits"]) == 20, "split design changed")
    for index, split in enumerate(payload["splits"]):
        train, validation = split["train_member_ids"], split["validation_member_ids"]
        require(split["split_id"] == index and len(train) == 655 and len(validation) == 164 and
                set(train + validation) == snapshot.development_set and
                not set(train + validation).intersection(snapshot.fixed_test_set), "split invalid")
    return payload, digest


def preflight(config: dict, snapshot: CampaignSnapshot, output: Path) -> None:
    require(not output.exists(), "preflight output already exists")
    output.mkdir(parents=True)
    manifest, digest = checked_manifest(snapshot)
    # Bounded deterministic checks of metric, paired daily and compact member-stat semantics.
    a = np.asarray([[1., 2., 3., 4.]])
    b = np.asarray([[1.5, 2.5, 2.5, 4.5]])
    sample = metric(a, b)
    require(sample["expected_count"] == 4 and np.isclose(sample["bias"], .25) and
            np.isclose(sample["rmse"], np.sqrt(.25)), "compact metric fixture failed")
    require(np.isclose(np.mean((b - a).reshape(1, 1, 4).mean(axis=2)), .25),
            "paired aggregation fixture failed")
    fixture_root = Path("/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/three_stage_surrogate/iter018_hardening_resources/runs/fixture/attempt_1/results")
    fixture_snapshot = CampaignSnapshot(fixture_root / "prepared", verify_components=True)
    fixture_config = json.loads((fixture_root / "fit_cli_config_repetition_1.json").read_text())["run_config"]
    fixture_package = fixture_root / "fit/repetition_1/artifact_package"
    fixture_engine = load_general_release(fixture_snapshot.root, fixture_package,
                                          expected_snapshot_sha256=fixture_snapshot.snapshot_sha256,
                                          expected_split_sha256=sha256_file(fixture_snapshot.split_path),
                                          expected_manifest_sha256=sha256_file(fixture_package / "artifact_manifest.json"))
    fixture_compact = collect(fixture_snapshot, fixture_engine, fixture_config, output / "bounded_compact_fixture", 0)
    require(fixture_compact["result"] == "pass" and fixture_compact["metric_rows"] == 80 and
            fixture_compact["cn_member_rows"] == 8 and fixture_compact["temporary_hourly_archives_removed"],
            "compact evaluator fixture invalid")
    for site in snapshot.sites:
        members = list(snapshot.development_ranked[:2])
        _, truth, _ = snapshot.site_context(site, include_targets=True, members=members)
        require(truth is not None, "PPE2 depth preflight truth missing")
        depth_values, depth_hash = _depth(snapshot, site, members, truth)
        require(depth_values.shape == (2, 2) and np.all(np.isfinite(depth_values)) and
                len(depth_hash) == 64, "PPE2 paired depth reader fixture failed")
    from development.three_stage_surrogate.slurm.iter025.aggregate_iter025 import _covariance, stat
    sample_rows = [{"TOTSOMC_log_error": "0.1", "TOTSOMN_log_error": "0.2"},
                   {"TOTSOMC_log_error": "0.3", "TOTSOMN_log_error": "0.4"}]
    covariance = _covariance(sample_rows, prefix="log_error", site="ABBY", split_id=0)
    require(len(covariance) == 4 and np.isclose(covariance[0]["log_error_covariance"], .01) and
            np.isclose(stat([1., 3.])["mean"], 2.), "uncertainty estimator fixture failed")
    report = {"schema": "three-stage-iter025-preflight-v1", "result": "pass",
              "snapshot_sha256": snapshot.snapshot_sha256, "global_split_sha256": sha256_file(snapshot.split_path),
              "repeated_split_manifest_sha256": digest, "splits": len(manifest["splits"]),
              "sites": list(snapshot.sites), "production_fit_performed": False,
              "fixed_test_access": False, "metric_fixture": sample,
              "compact_fixture_report_sha256": sha256_file(output / "bounded_compact_fixture/compact_report.json"),
              "PPE2_depth_reader_sites": list(snapshot.sites),
              "covariance_fixture_entries": len(covariance),
              "maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    write_json(output / "preflight_report.json", report)


def leaf(config: dict, snapshot: CampaignSnapshot, output: Path, split_id: int) -> None:
    manifest, manifest_digest = checked_manifest(snapshot)
    require(0 <= split_id < 20 and not output.exists(), "leaf identity/output invalid")
    split = manifest["splits"][split_id]
    run = json.loads(json.dumps(config["run_template"]))
    run["train_member_ids"] = split["train_member_ids"]
    run["validation_member_ids"] = split["validation_member_ids"]
    run["release_name"] = f"release_iter025_repetition_{split_id:02d}"
    validate_run_config(run, snapshot)
    started = time.perf_counter()
    engine, fit_report = fit_direct_chain(snapshot, run, output)
    attempt = int(os.environ.get("ITER025_ATTEMPT", "1"))
    require(1 <= attempt <= 3, "robustness training attempt limit exceeded")
    scratch_cap = (50 if attempt == 1 else 70) * 1024 ** 3
    require(fit_report["result"] == "pass" and
            fit_report["peak_scratch_allocated_bytes_observed"] <= scratch_cap and
            fit_report["peak_scratch_logical_bytes_observed"] <= scratch_cap,
            "fit result/scratch cap invalid")
    artifact_sha = fit_report["artifact_manifest_sha256"]
    reloaded = load_general_release(snapshot.root, output / "artifact_package",
                                    expected_snapshot_sha256=snapshot.snapshot_sha256,
                                    expected_split_sha256=sha256_file(snapshot.split_path),
                                    expected_manifest_sha256=artifact_sha)
    require(reloaded.manifest["training_member_ids"] == split["train_member_ids"] and
            reloaded.manifest["validation_member_ids"] == split["validation_member_ids"],
            "artifact split identity invalid")
    compact = collect(snapshot, reloaded, run, output / "compact", split_id)
    size = sum(path.stat().st_size for path in output.rglob("*") if path.is_file())
    require(size <= 5 * 1024 ** 3, "leaf retention exceeds successful product target")
    report = {"schema": "three-stage-iter025-leaf-v1", "result": "pass", "split_id": split_id,
              "snapshot_sha256": snapshot.snapshot_sha256,
              "global_split_sha256": sha256_file(snapshot.split_path),
              "repeated_split_manifest_sha256": manifest_digest,
              "source_config_sha256": sha256_file(CANONICAL),
              "fit_report_sha256": sha256_file(output / "fit_report.json"),
              "artifact_manifest_sha256": artifact_sha,
              "compact_report_sha256": sha256_file(output / "compact/compact_report.json"),
              "training_member_ids": split["train_member_ids"],
              "validation_member_ids": split["validation_member_ids"],
              "fixed_test_access": False, "target_free_inference": True,
              "gpp_gate_exact": compact["gpp_gate_exact"],
              "elapsed_seconds": time.perf_counter() - started,
              "maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              "retained_bytes": size,
              "peak_scratch_allocated_bytes_observed": fit_report["peak_scratch_allocated_bytes_observed"],
              "scratch_cap_bytes": scratch_cap,
              "warnings": fit_report["warnings"]}
    write_json(output / "leaf_report.json", report)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("preflight", "leaf"))
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--split-id", type=int)
    args = parser.parse_args()
    require(os.environ.get("OMP_NUM_THREADS") == os.environ.get("OPENBLAS_NUM_THREADS") ==
            os.environ.get("MKL_NUM_THREADS") == os.environ.get("NUMEXPR_NUM_THREADS") == "1",
            "one-thread library contract changed")
    config, snapshot = checked_config(args.config)
    if args.mode == "preflight":
        preflight(config, snapshot, args.output)
    else:
        require(args.split_id is not None, "leaf split ID required")
        leaf(config, snapshot, args.output, args.split_id)


if __name__ == "__main__":
    main()
