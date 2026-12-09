"""Locked preflight, final fit, recovery and evaluation entry point for Iter025."""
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

from model_ELM.three_stage_data import require, sha256_file
from model_ELM.three_stage_general import CampaignSnapshot, fit_direct_chain, load_general_release, validate_run_config
from development.three_stage_surrogate.slurm.iter025.evaluate_iter025 import (
    SITES, _contour_thresholds, _heatmaps, _infer, _join_targets, _members, _metric_rows,
    evaluate, write_json,
)

CANONICAL = REPO / "development/three_stage_surrogate/slurm/iter025/iter025_final_config.json"
CONTRACT = REPO / "development/three_stage_surrogate/slurm/iter025/kickoff_contract.md"
FINAL = Path("/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/three_stage_surrogate/iter022_ppe2_final_spinup_threading/products/final_configuration.json")
UNCERTAINTY = Path("/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/three_stage_surrogate/iter025_ppe2_efc_l3s3_full_release")
ROOT = Path("/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/three_stage_surrogate/iter025_ppe2_efc_l3s3_full_release")


def checked_config(path: Path) -> tuple[dict, CampaignSnapshot]:
    require(path.is_file() and sha256_file(path) == sha256_file(CANONICAL), "submitted/canonical config mismatch")
    config = json.loads(path.read_text())
    require(config["schema"] == "three-stage-iter025-config-v1" and Path.cwd() == REPO,
            "Iter025 config/repository mismatch")
    require(config["repository_root"] == str(REPO) and config["output_root"] == str(ROOT),
            "Iter025 root mismatch")
    require(sha256_file(CONTRACT) == config["approval_record_sha256"] and
            sha256_file(REPO / "development/three_stage_surrogate/PLAN.md") == config["plan_sha256"] and
            sha256_file(FINAL) == config["final_configuration_sha256"],
            "approval/plan/final configuration changed")
    final = json.loads(FINAL.read_text())
    for stage in ("spinup", "gpp", "sr"):
        require(config["run_config"][f"{stage}_model_config"] == final[f"{stage}_model_config"],
                f"frozen {stage} settings changed")
    accepted_uncertainty = json.loads((ROOT / "manifests/accepted_uncertainty.json").read_text())
    require(accepted_uncertainty["schema"] == "three-stage-iter025-accepted-uncertainty-v1" and
            accepted_uncertainty["result"] == "pass", "accepted EFC uncertainty binding invalid")
    for filename, key in accepted_uncertainty["handoff_sha256"].items():
        require(filename in ("products_manifest.json", "uncertainty_handoff.json",
                             "final_validation_report.json") and
                sha256_file(UNCERTAINTY / "handoff" / filename) == key,
                f"Iter025 EFC handoff changed: {filename}")
    require(len(accepted_uncertainty["handoff_sha256"]) == 3,
            "incomplete accepted EFC uncertainty binding")
    snapshot = CampaignSnapshot(config["snapshot_root"], verify_components=True)
    require(snapshot.snapshot_sha256 == config["snapshot_sha256"] and
            sha256_file(snapshot.split_path) == config["global_split_sha256"] and
            snapshot.sites == SITES, "PPE2 snapshot identity changed")
    run = config["run_config"]
    require(run["fit_scope"] == "all_development" and run["train_count"] == 819 and
            run["validation_count"] == 0 and run["validation_member_ids"] == [] and
            run["train_member_ids"] == list(snapshot.development_ranked),
            "all-development population mismatch")
    require(run["design_authority"]["approval_record_sha256"] == config["approval_record_sha256"],
            "design approval binding mismatch")
    validate_run_config(run, snapshot)
    return config, snapshot


def load_fit(snapshot: CampaignSnapshot, fit_root: Path):
    package = fit_root / "artifact_package"
    manifest = package / "artifact_manifest.json"
    require(manifest.is_file(), "fit artifact manifest missing")
    engine = load_general_release(snapshot.root, package,
                                  expected_snapshot_sha256=snapshot.snapshot_sha256,
                                  expected_split_sha256=sha256_file(snapshot.split_path),
                                  expected_manifest_sha256=sha256_file(manifest))
    require(engine.manifest["fit_scope"] == "all_development" and
            engine.manifest["training_member_ids"] == list(snapshot.development_ranked) and
            engine.manifest["validation_member_ids"] == [] and
            engine.manifest["fixture_only"] is False,
            "loaded all-development artifact mismatch")
    return engine


def accepted_fit(snapshot: CampaignSnapshot, fit_root: Path,
                 recovery_report: Path | None = None) -> dict:
    """Require a verified fit acceptance or a reviewed validation-only recovery."""
    engine = load_fit(snapshot, fit_root)
    manifest_sha = engine.artifact_manifest_sha256
    acceptance_path = fit_root / "fit_acceptance.json"
    if recovery_report is None:
        require(acceptance_path.is_file(), "fit acceptance missing")
        report = json.loads(acceptance_path.read_text())
        require(report.get("schema") == "three-stage-iter025-fit-acceptance-v1" and
                report.get("result") == "pass" and
                report.get("artifact_manifest_sha256") == manifest_sha and
                report.get("fit_report_sha256") == sha256_file(fit_root / "fit_report.json") and
                report.get("fixed_test_access") is False and
                report.get("replay", {}).get("result") == "pass" and
                report["replay"]["gate_exact"] is True and
                report["replay"]["sites"] == list(SITES) and
                report["replay"]["witness_sha256"] == sha256_file(fit_root / "replay_witness.npz"),
                "fit acceptance/replay invalid")
    else:
        require(recovery_report.is_file(), "fit recovery report missing")
        report = json.loads(recovery_report.read_text())
        require(report.get("schema") == "three-stage-iter025-fit-recovery-v1" and
                report.get("result") == "pass" and
                report.get("artifact_manifest_sha256") == manifest_sha and
                report.get("original_fit_root") == str(fit_root) and
                report.get("additional_fitting") is False and
                report.get("fixed_test_access") is False and
                report.get("replay", {}).get("result") == "pass" and
                report["replay"]["gate_exact"] is True and
                report["replay"]["sites"] == list(SITES) and
                report["replay"]["witness_sha256"] == sha256_file(recovery_report.parent / "replay_witness.npz"),
                "fit recovery/replay invalid")
    return {"source": str(recovery_report or acceptance_path),
            "source_sha256": sha256_file(recovery_report or acceptance_path),
            "artifact_manifest_sha256": manifest_sha,
            "validation_only_recovery": recovery_report is not None}


def replay(snapshot: CampaignSnapshot, engine, output: Path, *, fixture: bool = False) -> dict:
    members = tuple(snapshot.development_ranked[:2])
    parameters = snapshot.parameters(members)
    witnesses = {}
    for site in snapshot.sites:
        start = int(engine.manifest["site_windows"][site][0])
        end = min(start + 48, int(engine.manifest["site_windows"][site][1]))
        forcing, axis = snapshot.forcing(site, end)
        one = engine.predict(parameters, site=site, forcing=forcing, time=axis,
                             start=start, end=end, member_chunk=1)
        two = engine.predict(parameters, site=site, forcing=forcing, time=axis,
                             start=start, end=end, member_chunk=2)
        for key in ("totsomc", "totsomn", "gpp_raw", "gpp", "sr"):
            a, b = getattr(one, key), getattr(two, key)
            require(np.allclose(a, b, rtol=1e-6, atol=1e-6), f"{site}/{key} reload replay mismatch")
            witnesses[f"{site}_{key}"] = np.asarray(a, dtype=np.float64)
        require(np.array_equal(one.gpp, np.maximum(one.gpp_raw, 0.0)), "replay gate mismatch")
    np.savez_compressed(output / "replay_witness.npz", **witnesses)
    return {"result": "pass", "sites": list(snapshot.sites), "members": list(members),
            "fixture_only": fixture, "direct_chunk_tolerance": {"rtol": 1e-6, "atol": 1e-6},
            "gate_exact": True, "witness_sha256": sha256_file(output / "replay_witness.npz")}


def preflight(config: dict, snapshot: CampaignSnapshot, output: Path) -> dict:
    require(not output.exists(), "preflight output exists")
    output.mkdir(parents=True)
    fixture_root = Path("/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/three_stage_surrogate/iter018_hardening_resources/runs/fixture/attempt_1/results")
    fixture_snapshot = CampaignSnapshot(fixture_root / "prepared", verify_components=True)
    fixture_config = json.loads((fixture_root / "fit_cli_config_repetition_1.json").read_text())["run_config"]
    require(fixture_snapshot.sites == SITES and fixture_config["mode"] == "fixture_only", "bounded fixture changed")
    fit_output = output / "fixture_fit"
    _, fit_report = fit_direct_chain(fixture_snapshot, fixture_config, fit_output)
    require(fit_report["result"] == "pass" and fit_report["fixture_only"], "bounded fixture fit failed")
    fixture_engine = load_general_release(fixture_snapshot.root, fit_output / "artifact_package",
                                          expected_snapshot_sha256=fixture_snapshot.snapshot_sha256,
                                          expected_split_sha256=sha256_file(fixture_snapshot.split_path),
                                          expected_manifest_sha256=sha256_file(fit_output / "artifact_package/artifact_manifest.json"))
    witness = replay(fixture_snapshot, fixture_engine, output, fixture=True)
    for partition in ("training", "fixed_test"):
        members = _members(fixture_snapshot, partition, fixture=True)
        require(len(members) == (6 if partition == "training" else 2), "fixture partition invalid")
        for site in SITES:
            start, end = fixture_config["site_windows"][site]
            prediction = _infer(fixture_snapshot, fixture_engine, members[:2], site, start, end,
                                partition=partition)
            paired = _join_targets(fixture_snapshot, members[:2], site, start, end, prediction)
            require(paired["GPP_truth"].shape == paired["GPP_gated"].shape,
                    "fixture target join mismatch")
    # Figure/metric fixtures use deterministic, bounded arrays with enough distinct bins.
    rng = np.random.default_rng(24)
    small = {}
    for site in SITES:
        gpp = rng.gamma(3, 1, (100, 1008)).astype(np.float32)
        sr = (.3 * gpp + rng.normal(.5, .3, gpp.shape)).astype(np.float32)
        raw = (gpp + rng.normal(0, .15, gpp.shape)).astype(np.float32)
        small[site] = {"TOTSOMC_truth": rng.uniform(100, 1000, 40),
                       "TOTSOMN_truth": rng.uniform(10, 100, 40),
                       "GPP_truth": gpp, "SR_truth": sr,
                       "GPP_raw": raw, "GPP_gated": np.maximum(raw, 0),
                       "SR_predicted": sr + .1,
                       "TOTSOMC_predicted": rng.uniform(100, 1000, 40),
                       "TOTSOMN_predicted": rng.uniform(10, 100, 40)}
    thresholds = {site: {target: float(np.quantile(small[site][f"{target}_truth"], .05))
                         for target in ("TOTSOMC", "TOTSOMN")} for site in SITES}
    metric_rows = _metric_rows("training", small, thresholds)[0]
    require(len(metric_rows) == 40, "bounded metric fixture invalid")
    from development.three_stage_surrogate.slurm.iter025.evaluate_iter025 import _joint_figure
    joint = _joint_figure(small, output)
    for site in SITES:
        for key in small[site]:
            if key.endswith("_predicted") and key.startswith("TOTSOM"):
                small[site][key] *= 1.01
    test_rows = _metric_rows("fixed_test", small, thresholds)[0]
    heatmaps = _heatmaps(metric_rows + test_rows, output)
    require(len(heatmaps) == 8 and len(joint["panels"]) == 10, "bounded figure fixture invalid")
    from development.three_stage_surrogate.slurm.iter025.release_iter025 import preflight_release
    release_result = preflight_release(fixture_snapshot, fixture_engine,
                                       fixture_config, fit_output / "artifact_package", output)
    report = {"schema": "three-stage-iter025-preflight-v1", "result": "pass",
              "snapshot_sha256": snapshot.snapshot_sha256,
              "global_split_sha256": sha256_file(snapshot.split_path),
              "fit_fixture": True, "fixture_replay": witness,
              "partition_join_fixture": True, "metric_rows": len(metric_rows) + len(test_rows),
              "joint_panels": len(joint["panels"]), "heatmaps": len(heatmaps),
              "release_fixture": release_result,
              "production_fit_performed": False, "production_fixed_test_access": False,
              "maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    write_json(output / "preflight_report.json", report)
    return report


def fit(config: dict, snapshot: CampaignSnapshot, output: Path) -> dict:
    require(not output.exists(), "fit output exists")
    attempt = int(os.environ.get("ITER025_ATTEMPT", "1"))
    require(1 <= attempt <= 3, "final training attempt limit exceeded")
    scratch_cap = (70 if attempt == 1 else 90) * 1024 ** 3
    started = time.perf_counter()
    engine, fit_report = fit_direct_chain(snapshot, config["run_config"], output)
    require(fit_report["result"] == "pass" and
            fit_report["peak_scratch_allocated_bytes_observed"] <= scratch_cap,
            "fit technical/scratch gate invalid")
    reloaded = load_fit(snapshot, output)
    witness = replay(snapshot, reloaded, output)
    result = {"schema": "three-stage-iter025-fit-acceptance-v1", "result": "pass",
              "fit_report_sha256": sha256_file(output / "fit_report.json"),
              "artifact_manifest_sha256": sha256_file(output / "artifact_package/artifact_manifest.json"),
              "replay": witness, "elapsed_seconds": time.perf_counter() - started,
              "scratch_cap_bytes": scratch_cap,
              "additional_fitting": False, "fixed_test_access": False}
    write_json(output / "fit_acceptance.json", result)
    return result


def recover(config: dict, snapshot: CampaignSnapshot, fit_root: Path, output: Path) -> dict:
    require(not output.exists(), "recovery output exists")
    output.mkdir(parents=True)
    engine = load_fit(snapshot, fit_root)
    witness = replay(snapshot, engine, output)
    result = {"schema": "three-stage-iter025-fit-recovery-v1", "result": "pass",
              "artifact_manifest_sha256": engine.artifact_manifest_sha256,
              "original_fit_root": str(fit_root), "replay": witness,
              "additional_fitting": False, "fixed_test_access": False}
    write_json(output / "recovery_report.json", result)
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("preflight", "fit", "recover", "evaluate"))
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--fit-root", type=Path)
    parser.add_argument("--recovery-report", type=Path)
    args = parser.parse_args()
    config, snapshot = checked_config(args.config)
    if args.mode == "preflight":
        result = preflight(config, snapshot, args.output)
    elif args.mode == "fit":
        result = fit(config, snapshot, args.output)
    else:
        require(args.fit_root is not None, "fit root required")
        if args.mode == "recover":
            result = recover(config, snapshot, args.fit_root, args.output)
        else:
            acceptance = accepted_fit(snapshot, args.fit_root, args.recovery_report)
            engine = load_fit(snapshot, args.fit_root)
            result = evaluate(snapshot, engine, config["run_config"], args.output,
                              scratch=args.output.parent / "scratch")
            result["fit_acceptance"] = acceptance
            write_json(args.output / "evaluation_report.json", result)
    print(f"ITER025_{args.mode.upper()}_{result['result'].upper()}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
