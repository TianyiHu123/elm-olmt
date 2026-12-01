"""Approved bounded Iter018 technical validation and synthetic resource benchmark."""
from __future__ import annotations

import argparse
import importlib.util
import json
import multiprocessing
import os
import resource
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
from netCDF4 import Dataset
from sklearn.neural_network import MLPRegressor
from sklearn.preprocessing import StandardScaler

REPO = Path("/xdisk/chopinsong/tianyihu/elm-olmt")
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from model_ELM.three_stage_data import CLIMATOLOGY_HOURS, require, sha256_file
from model_ELM.three_stage_general import (
    CampaignSnapshot, FORCING_UNITS, SURFACE_UNITS, _hourly_design,
    _validate_fit_binding, evaluate_chain, load_general_release, prepare_snapshot,
    stage_release_envelope, validate_run_config,
)

ROOT = REPO / "development/three_stage_surrogate/slurm/iter018"


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def previous_driver() -> Any:
    path = REPO / "development/three_stage_surrogate/slurm/iter017/run_iter017.py"
    specification = importlib.util.spec_from_file_location("iter017_read_only_driver", path)
    require(specification is not None and specification.loader is not None, "Iter017 driver unavailable")
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    return module


def checked_config(path: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    config = read_json(path)
    require(config["schema"] == "three-stage-iter018-config-v1", "Iter018 config schema invalid")
    require(sha256_file(path) == sha256_file(ROOT / "iter018_config.json"),
            "submitted/canonical Iter018 configuration mismatch")
    require(config["repository_root"] == str(REPO) and Path.cwd() == REPO, "repository root mismatch")
    require(sha256_file(REPO / "development/three_stage_surrogate/PLAN.md") ==
            config["plan_sha256"], "campaign plan identity mismatch")
    prior_path = Path(config["iter017_config"])
    require(sha256_file(prior_path) == config["iter017_config_sha256"], "Iter017 configuration identity mismatch")
    prior = read_json(prior_path)
    for name, digest in prior["dependencies"].items():
        require(sha256_file(Path(name)) == digest, f"locked dependency mismatch: {name}")
    require(all(config[key] is False for key in (
        "production_ppe2_ingestion", "production_training", "robustness_campaign",
        "release_publication", "mcmc_execution", "hyperparameter_tuning")),
        "prohibited runtime scope")
    return config, prior


def preflight(config: dict[str, Any], prior: dict[str, Any], output: Path) -> None:
    require(not output.exists(), "preflight output exists")
    output.mkdir(parents=True)
    snapshot = CampaignSnapshot(prior["ppe1_snapshot_root"], verify_components=True)
    require(snapshot.snapshot_sha256 == prior["ppe1_snapshot_sha256"], "PPE1 snapshot mismatch")
    require(sha256_file(snapshot.split_path) == prior["ppe1_split_sha256"], "PPE1 split mismatch")
    require(snapshot.sites == ("ABBY", "JERC") and snapshot.member_count == 1024,
            "PPE1 design mismatch")
    write_json(output / "preflight_report.json", {
        "schema": "three-stage-iter018-preflight-v1", "result": "pass",
        "snapshot_sha256": snapshot.snapshot_sha256,
        "split_sha256": sha256_file(snapshot.split_path),
        "training_performed": False, "production_ppe2_ingestion": False,
        "source_sha256": sha256_file(REPO / "model_ELM/three_stage_general.py")})


def fixture(config: dict[str, Any], prior: dict[str, Any], output: Path) -> None:
    driver = previous_driver()
    original_make = driver._make_fixture_source

    def source_with_contract(old_config: dict[str, Any], root: Path) -> dict[str, int]:
        hours = original_make(old_config, root)
        common = read_json(root / "manifests/sources/common_v1.json")
        common["fixture_only"] = True
        write_json(root / "manifests/sources/common_v1.json", common)
        for site in ("ABBY", "JERC", "OSBS", "SOAP"):
            with Dataset(str(root / f"sites/{site}/input_data_v1.nc"), "r+") as ds:
                for name, units in FORCING_UNITS.items():
                    ds.variables[name].units = units
                for name, units in SURFACE_UNITS.items():
                    ds.variables[name].units = units
                for name in ("GPP", "SR"):
                    ds.variables[name].target_definition = f"ELM hourly {name}"
        return hours

    driver._make_fixture_source = source_with_contract
    driver.fixture(prior, output)
    snapshot = CampaignSnapshot(output / "prepared", verify_components=True)
    scan = read_json(snapshot.root / "manifests/scientific_scan.json")
    require(scan["result"] == "pass" and scan["total_checked_values"] > 0,
            "fixture scientific scan missing")
    run1 = read_json(output / "fit_cli_config_repetition_1.json")["run_config"]
    run2 = read_json(output / "fit_cli_config_repetition_2.json")["run_config"]
    report1 = read_json(output / "fit/repetition_1/fit_report.json")
    report2 = read_json(output / "fit/repetition_2/fit_report.json")
    engine1 = load_general_release(
        snapshot.root, output / "fit/repetition_1/artifact_package",
        expected_snapshot_sha256=snapshot.snapshot_sha256,
        expected_split_sha256=sha256_file(snapshot.split_path),
        expected_manifest_sha256=report1["artifact_manifest_sha256"])
    engine2 = load_general_release(
        snapshot.root, output / "fit/repetition_2/artifact_package",
        expected_snapshot_sha256=snapshot.snapshot_sha256,
        expected_split_sha256=sha256_file(snapshot.split_path),
        expected_manifest_sha256=report2["artifact_manifest_sha256"])
    _validate_fit_binding(engine1, validate_run_config(run1, snapshot))
    _validate_fit_binding(engine2, validate_run_config(run2, snapshot))
    negative: list[str] = []

    def reject(label: str, action: Any) -> None:
        try:
            action()
        except (ValueError, KeyError):
            negative.append(label)
        else:
            raise RuntimeError(f"invalid case accepted: {label}")

    reject("cross_repetition_artifact", lambda: evaluate_chain(snapshot, engine1, run2))
    reject("wrong_release_identity", lambda: evaluate_chain(
        snapshot, engine1, {**run1, "release_name": "release_fixture_9999"}))
    bad_windows = {**run1["site_windows"], "ABBY": [CLIMATOLOGY_HOURS, CLIMATOLOGY_HOURS + 24]}
    reject("wrong_model_window", lambda: evaluate_chain(
        snapshot, engine1, {**run1, "site_windows": bad_windows}))
    reject("fixture_as_production", lambda: stage_release_envelope(
        snapshot, output / "fit/repetition_1/artifact_package",
        output / "forbidden_production_release", release_name=run1["release_name"],
        fixture_only=False, run_config=run1))
    reject("missing_release_configuration", lambda: stage_release_envelope(
        snapshot, output / "fit/repetition_1/artifact_package",
        output / "forbidden_unbound_release", release_name=run1["release_name"],
        fixture_only=True))
    reject("wrong_fit_scope", lambda: _validate_fit_binding(
        engine1, {**validate_run_config(run1, snapshot), "fit_scope": "all_development"}))
    for label, change in (
        ("masked_scientific_flux", "mask"), ("invalid_parameter_row", "parameter"),
        ("nonfinite_scientific_flux", "nonfinite"),
        ("nonpositive_cn_target", "cn"), ("wrong_flux_units", "units"),
        ("wrong_target_definition", "definition")):
        bad_source = output / f"negative_source_{label}"
        shutil.copytree(output / "source", bad_source)
        if change == "parameter":
            with Dataset(str(bad_source / "common/parameters_v1.nc"), "r+") as ds:
                ds.variables["k_l1"][0] = 1e100
        elif change in {"mask", "nonfinite", "units", "definition", "cn"}:
            with Dataset(str(bad_source / "sites/ABBY/input_data_v1.nc"), "r+") as ds:
                if change == "mask":
                    variable = ds.variables["GPP"]
                    variable.missing_value = np.float32(-9999.0)
                    variable[0, CLIMATOLOGY_HOURS] = -9999.0
                elif change == "nonfinite":
                    ds.variables["GPP"][0, CLIMATOLOGY_HOURS] = np.nan
                elif change == "cn":
                    ds.variables["TOTSOMN"][0] = 0.0
                elif change == "units":
                    ds.variables["GPP"].units = "invalid"
                else:
                    ds.variables["TOTSOMC"].target_definition = "invalid"
        failed_output = output / f"forbidden_snapshot_{label}"
        reject(label, lambda source=bad_source, target=failed_output: prepare_snapshot(
            source, target, sites=snapshot.sites,
            hour_count_by_site={site: snapshot.time_metadata[site]["hour_count"]
                                for site in snapshot.sites}))
        require(not failed_output.exists(), f"{label} published invalid snapshot")
        shutil.rmtree(bad_source)
    members = tuple(run1["validation_member_ids"])
    matrix = snapshot.parameters(members)
    comparisons = {}
    for site in snapshot.sites:
        start, end = run1["site_windows"][site]
        raw, axis = snapshot.forcing(site, end)
        direct = engine1.predict(matrix, site=site, forcing=raw, time=axis,
                                 start=start, end=end, member_chunk=16)
        arrays = [np.empty_like(direct.gpp) for _ in range(3)]
        cn = engine1.predict_to_arrays(matrix, site=site, forcing=raw, time=axis,
                                       start=start, end=end, member_chunk=16,
                                       gpp_raw_output=arrays[0], gpp_output=arrays[1],
                                       sr_output=arrays[2])
        for name, reference, actual in (
            ("totsomc", direct.totsomc, cn[:, 0]),
            ("totsomn", direct.totsomn, cn[:, 1]),
            ("gpp_raw", direct.gpp_raw, arrays[0]),
            ("gpp", direct.gpp, arrays[1]), ("sr", direct.sr, arrays[2])):
            require(np.allclose(reference, actual, rtol=1e-6, atol=1e-6),
                    f"{site} {name} array parity failed")
            comparisons[f"{site}/{name}"] = float(np.max(np.abs(reference - actual)))
    write_json(output / "iter018_fixture_extension.json", {
        "schema": "three-stage-iter018-fixture-extension-v1", "result": "pass",
        "scientific_scan": scan, "negative_cases": negative,
        "array_parity_max_abs": comparisons, "member_chunk": 16,
        "prior_negative_case_count": len(read_json(output / "fixture_report.json")["negative_cases"]),
        "production_ppe2_ingestion": False})


def parity(config: dict[str, Any], prior: dict[str, Any], output: Path) -> None:
    driver = previous_driver()
    driver.parity(prior, output)
    snapshot = CampaignSnapshot(prior["ppe1_snapshot_root"], verify_components=True)
    engine = load_general_release(
        snapshot.root, prior["ppe1_artifact_root"],
        expected_snapshot_sha256=prior["ppe1_snapshot_sha256"],
        expected_split_sha256=prior["ppe1_split_sha256"],
        expected_manifest_sha256=prior["ppe1_artifact_manifest_sha256"])
    members = snapshot.fixed_test_ranked[:16]
    matrix = snapshot.parameters(members, allow_fixed_test=True)
    raw, axis = snapshot.forcing("ABBY", 768)
    direct = engine.predict(matrix, site="ABBY", forcing=raw, time=axis,
                            start=720, end=768, member_chunk=16)
    arrays = [np.empty_like(direct.gpp) for _ in range(3)]
    cn = engine.predict_to_arrays(matrix, site="ABBY", forcing=raw, time=axis,
                                  start=720, end=768, member_chunk=16,
                                  gpp_raw_output=arrays[0], gpp_output=arrays[1],
                                  sr_output=arrays[2])
    comparisons = {}
    for name, expected, actual in (
        ("totsomc", direct.totsomc, cn[:, 0]),
        ("totsomn", direct.totsomn, cn[:, 1]),
        ("gpp_raw", direct.gpp_raw, arrays[0]),
        ("gpp", direct.gpp, arrays[1]), ("sr", direct.sr, arrays[2])):
        require(np.allclose(expected, actual, rtol=1e-6, atol=1e-6),
                f"PPE1 {name} MCMC-style parity failed")
        comparisons[name] = float(np.max(np.abs(expected - actual)))
    write_json(output / "iter018_parity_extension.json", {
        "schema": "three-stage-iter018-parity-extension-v1", "result": "pass",
        "member_count": 16, "member_chunk": 16, "window": [720, 768],
        "array_parity_max_abs": comparisons, "target_free": True,
        "gpp_gate_exact": bool(np.array_equal(arrays[1], np.maximum(arrays[0], 0.0)))})


def memory_kib(pid: int | None = None) -> int:
    for line in Path(f"/proc/{pid if pid is not None else 'self'}/status").read_text().splitlines():
        if line.startswith("VmRSS:"):
            return int(line.split()[1])
    raise RuntimeError("current RSS unavailable")


def sample_rss(pid: int, stop: Any, peak: Any) -> None:
    while not stop.is_set():
        try:
            value = memory_kib(pid)
        except FileNotFoundError:
            break
        with peak.get_lock():
            peak.value = max(peak.value, value)
        stop.wait(0.05)


def begin_phase() -> tuple[float, float, Any, Any, Any]:
    context = multiprocessing.get_context("fork")
    stop = context.Event()
    peak = context.Value("Q", memory_kib())
    observer = context.Process(target=sample_rss, args=(os.getpid(), stop, peak))
    observer.start()
    return time.monotonic(), time.process_time(), stop, peak, observer


def phase_measure(started: float, cpu_started: float, stop: Any,
                  peak: Any, observer: Any) -> dict[str, float | int]:
    stop.set()
    observer.join(timeout=5)
    require(not observer.is_alive() and observer.exitcode == 0,
            "phase memory observer failed")
    return {"wall_seconds": time.monotonic() - started,
            "cpu_seconds": time.process_time() - cpu_started,
            "rss_kib": memory_kib(),
            "phase_sampled_peak_rss_kib": int(peak.value),
            "process_maxrss_kib_cumulative": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}


def fixture_basis(config: dict[str, Any], prior: dict[str, Any],
                  stage: str) -> tuple[np.ndarray, np.ndarray, str]:
    fixture_root = Path(config["fixture_output"])
    fixture_report = fixture_root / "fixture_report.json"
    require(read_json(fixture_report)["result"] == "pass", "benchmark fixture not validated")
    snapshot = CampaignSnapshot(fixture_root / "prepared", verify_components=True)
    run = read_json(fixture_root / "fit_cli_config_repetition_1.json")["run_config"]
    fit = read_json(fixture_root / "fit/repetition_1/fit_report.json")
    engine = load_general_release(
        snapshot.root, fixture_root / "fit/repetition_1/artifact_package",
        expected_snapshot_sha256=snapshot.snapshot_sha256,
        expected_split_sha256=sha256_file(snapshot.split_path),
        expected_manifest_sha256=fit["artifact_manifest_sha256"])
    _validate_fit_binding(engine, validate_run_config(run, snapshot))
    members = tuple(run["train_member_ids"])
    matrix = snapshot.parameters(members)
    blocks = []
    targets = []
    for site in snapshot.sites:
        start, end = run["site_windows"][site]
        forcing, axis = snapshot.forcing(site, end)
        prediction = engine.predict(matrix, site=site, forcing=forcing, time=axis,
                                    start=start, end=end, member_chunk=4)
        cn = np.column_stack((prediction.totsomc, prediction.totsomn))
        design, _ = _hourly_design(snapshot, site, members, cn, start, end)
        flat = design.reshape(-1, 43)
        if stage == "sr":
            flat = np.column_stack((flat, prediction.gpp.reshape(-1))).astype(np.float32)
        blocks.append(flat)
        targets.append(snapshot.flux_targets(site, members, stage.upper(), start, end).reshape(-1))
    return (np.vstack(blocks).astype(np.float32),
            np.concatenate(targets).astype(np.float32),
            sha256_file(fixture_report))


def benchmark_worker(config: dict[str, Any], prior: dict[str, Any],
                     output: Path, *, stage: str, rows: int) -> None:
    require(stage in {"gpp", "sr"} and rows in config["benchmark_rows"],
            "benchmark worker scope invalid")
    require(not output.exists(), "benchmark worker result exists")
    base_x, base_y, fixture_sha = fixture_basis(config, prior, stage)
    columns = base_x.shape[1]
    require(columns == (43 if stage == "gpp" else 44), "fixture basis columns invalid")
    base = read_json(Path(prior["iter016_config_file"]))
    x_path = output.with_name(f"{stage}_{rows}_X.dat")
    y_path = output.with_name(f"{stage}_{rows}_y.dat")
    chunk = 250000
    scaler = StandardScaler()
    target_scaler = StandardScaler()
    started, cpu_started, stop, peak, observer = begin_phase()
    for first in range(0, rows, chunk):
        indices = np.arange(first, min(first + chunk, rows)) % base_x.shape[0]
        scaler.partial_fit(base_x[indices])
        target_scaler.partial_fit(base_y[indices].reshape(-1, 1))
    scaled = np.memmap(x_path, mode="w+", dtype=np.float32, shape=(rows, columns))
    targets = np.memmap(y_path, mode="w+", dtype=np.float32, shape=(rows,))
    for first in range(0, rows, chunk):
        indices = np.arange(first, min(first + chunk, rows)) % base_x.shape[0]
        size = indices.size
        scaled[first:first + size] = scaler.transform(base_x[indices]).astype(np.float32)
        targets[first:first + size] = target_scaler.transform(
            base_y[indices].reshape(-1, 1)).ravel().astype(np.float32)
    scaled.flush()
    targets.flush()
    scratch_bytes = x_path.stat().st_size + y_path.stat().st_size
    require(scratch_bytes <= 16 * 1024**3, "benchmark scratch cap exceeded")
    prepared = phase_measure(started, cpu_started, stop, peak, observer)
    fit_started, fit_cpu, stop, peak, observer = begin_phase()
    settings = dict(base[f"{stage}_model_config"])
    settings["hidden_layer_sizes"] = tuple(settings["hidden_layer_sizes"])
    settings["max_iter"] = 2
    model = MLPRegressor(**settings)
    model.fit(scaled, targets)
    fitted = phase_measure(fit_started, fit_cpu, stop, peak, observer)
    prediction_started, prediction_cpu, stop, peak, observer = begin_phase()
    sample = model.predict(scaled[:min(chunk, rows)])
    require(np.all(np.isfinite(sample)), "benchmark prediction nonfinite")
    predicted = phase_measure(prediction_started, prediction_cpu, stop, peak, observer)
    write_json(output, {
        "stage": stage, "rows": rows, "columns": columns, "max_iter": 2,
        "fixture_report_sha256": fixture_sha, "fixture_basis_rows": int(base_x.shape[0]),
        "scientific_fit": False, "prepare": prepared, "fit": fitted,
        "prediction": predicted, "scratch_bytes": scratch_bytes})
    del model, scaled, targets
    x_path.unlink()
    y_path.unlink()


def benchmark(config: dict[str, Any], prior: dict[str, Any], output: Path) -> None:
    require(not output.exists(), "benchmark output exists")
    output.mkdir(parents=True)
    require(config["benchmark_rows"] == [2000000, 16000000], "benchmark row cap changed")
    records = []
    for rows in config["benchmark_rows"]:
        for stage in ("gpp", "sr"):
            worker_output = output / f"worker_{stage}_{rows}.json"
            subprocess.run([
                sys.executable, str(ROOT / "run_iter018.py"), "_benchmark_worker",
                "--config", str(ROOT / "iter018_config.json"),
                "--output", str(worker_output), "--stage", stage, "--rows", str(rows),
            ], cwd=REPO, check=True)
            records.append(read_json(worker_output))
    write_json(output / "benchmark_report.json", {
        "schema": "three-stage-iter018-benchmark-v1", "result": "pass",
        "records": records, "peak_scratch_bytes": max(r["scratch_bytes"] for r in records),
        "production_training": False, "release_publication": False})


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("preflight", "fixture", "parity", "benchmark",
                                         "_benchmark_worker"))
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--stage", choices=("gpp", "sr"))
    parser.add_argument("--rows", type=int)
    args = parser.parse_args()
    config, prior = checked_config(args.config)
    if args.mode == "_benchmark_worker":
        require(args.stage is not None and args.rows is not None,
                "benchmark worker arguments missing")
        benchmark_worker(config, prior, args.output, stage=args.stage, rows=args.rows)
    else:
        {"preflight": preflight, "fixture": fixture, "parity": parity,
         "benchmark": benchmark}[args.mode](config, prior, args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
