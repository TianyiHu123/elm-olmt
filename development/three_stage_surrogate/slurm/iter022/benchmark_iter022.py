"""Bounded two-epoch GPP/SR numerical-library thread benchmark for Iter022."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import resource
import subprocess
import sys
import time
from pathlib import Path

REPO = Path("/xdisk/chopinsong/tianyihu/elm-olmt")
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

import numpy as np
from netCDF4 import Dataset
from sklearn.neural_network import MLPRegressor
from threadpoolctl import threadpool_info

from model_ELM.three_stage_data import require, sha256_file
from model_ELM.three_stage_general import (
    CampaignSnapshot, _science_values, forcing_features, load_general_release,
)
from model_ELM.three_stage_gpp import FORCING_FEATURE_NAMES, predict_artifact as predict_gpp
from model_ELM.three_stage_spinup import predict_compact_models

CANONICAL = REPO / "development/three_stage_surrogate/slurm/iter022"
SITES = ("ABBY", "JERC", "OSBS", "SOAP")
THREADS = (1, 2, 4, 8)
REPEATS = (0, 1, 2)


def write_json(path: Path, value: object) -> None:
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n")
    os.replace(temporary, path)


def hash_json(value: object) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def check_config(path: Path) -> dict:
    config = json.loads(path.read_text())
    require(config["schema"] == "three-stage-iter022-config-v1" and
            sha256_file(path) == sha256_file(CANONICAL / "iter022_config.json") and
            sha256_file(REPO / "development/three_stage_surrogate/PLAN.md") == config["plan_sha256"] and
            sha256_file(CANONICAL / "kickoff_contract.md") == config["approval_record_sha256"],
            "benchmark configuration/contract mismatch")
    return config


def prepare(config: dict, output: Path) -> dict:
    snapshot = CampaignSnapshot(config["snapshot_root"], verify_components=True)
    require(snapshot.snapshot_sha256 == config["snapshot_sha256"] and
            sha256_file(snapshot.split_path) == config["global_split_sha256"], "snapshot mismatch")
    artifact_dir = Path(config["iter020_artifact_manifest"]).parent
    engine = load_general_release(
        snapshot.root, artifact_dir, expected_snapshot_sha256=config["snapshot_sha256"],
        expected_split_sha256=config["global_split_sha256"],
        expected_manifest_sha256=config["iter020_artifact_manifest_sha256"])
    train = tuple(config["baseline_run_config"]["train_member_ids"])
    require(len(train) == 655 and engine.manifest["training_member_ids"] == list(train) and
            engine.manifest["validation_member_ids"] == config["baseline_run_config"]["validation_member_ids"],
            "Iter020 training identity mismatch")
    loaded = snapshot.load_rows(train, include_targets=False)
    cn = predict_compact_models(engine.artifacts["spinup"], loaded.X)
    require(cn.shape == (4 * 655, 2) and np.all(np.isfinite(cn)) and np.all(cn > 0), "C/N prediction invalid")
    parameters = snapshot.parameters(train)
    sample_hours = np.asarray([720 + (k * 60600 + 30300) // 100 for k in range(100)], dtype=np.int64)
    require(sample_hours.shape == (100,) and sample_hours[0] >= 720 and sample_hours[-1] < 61320 and
            np.all(np.diff(sample_hours) > 0), "sample hours invalid")
    x_gpp = np.empty((262000, 43), dtype=np.float32)
    x_sr = np.empty((262000, 44), dtype=np.float32)
    y_gpp = np.empty(262000, dtype=np.float32)
    y_sr = np.empty(262000, dtype=np.float32)
    cursor = 0
    for site_index, site in enumerate(SITES):
        raw, axis = snapshot.forcing(site, 61320)
        info = snapshot.time_metadata[site]
        forcing = forcing_features(raw, axis, origin_day=int(info["origin_day"]),
                                   origin_hour=int(info["origin_hour"]))[sample_hours].astype(np.float32)
        _, _, surface = snapshot.site_context(site, include_targets=False, members=train[:1])
        with Dataset(str(snapshot.site_path(site)), "r") as ds:
            for member_index, member in enumerate(train):
                block = np.empty((100, 43), dtype=np.float32)
                block[:, :len(FORCING_FEATURE_NAMES)] = forcing
                static = np.concatenate((parameters[member_index], surface,
                                         cn[site_index * 655 + member_index])).astype(np.float32)
                block[:, len(FORCING_FEATURE_NAMES):] = static
                gpp = predict_gpp(engine.artifacts["gpp"], block)
                stop = cursor + 100
                x_gpp[cursor:stop] = block
                x_sr[cursor:stop, :43] = block
                x_sr[cursor:stop, 43] = np.maximum(gpp, 0.0)
                position = snapshot.member_position[member]
                for stage, target in (("GPP", y_gpp), ("SR", y_sr)):
                    variable = ds.variables[stage]
                    values = _science_values(variable[position, sample_hours], variable,
                                             f"{site} {member} {stage}")
                    require(values.shape == (100,), "benchmark target shape invalid")
                    target[cursor:stop] = values.astype(np.float32)
                cursor = stop
    require(cursor == 262000 and np.all(np.isfinite(x_gpp)) and np.all(np.isfinite(x_sr)) and
            np.all(np.isfinite(y_gpp)) and np.all(np.isfinite(y_sr)), "sample arrays invalid")
    arrays = {}
    for stage, x, y in (("gpp", x_gpp, y_gpp), ("sr", x_sr, y_sr)):
        artifact = engine.artifacts[stage]
        require(artifact["model_config"] == config["baseline_run_config"][f"{stage}_model_config"],
                "frozen hourly model configuration mismatch")
        require(len(artifact["x_mean"]) == x.shape[1] and float(artifact["y_scale"]) > 0,
                "frozen scaler invalid")
        x -= np.asarray(artifact["x_mean"], dtype=np.float32)
        x /= np.asarray(artifact["x_scale"], dtype=np.float32)
        y -= np.float32(artifact["y_mean"])
        y /= np.float32(artifact["y_scale"])
        require(np.all(np.isfinite(x)) and np.all(np.isfinite(y)), "scaled sample invalid")
        x_path, y_path = output / f"{stage}_X.npy", output / f"{stage}_y.npy"
        np.save(x_path, x)
        np.save(y_path, y)
        arrays[stage] = {"x": str(x_path), "x_sha256": sha256_file(x_path),
                         "y": str(y_path), "y_sha256": sha256_file(y_path),
                         "model_config": artifact["model_config"], "rows": 262000,
                         "features": int(x.shape[1])}
    manifest = {"schema": "three-stage-iter022-benchmark-input-v1", "result": "pass",
                "partition": "Iter020_split0_development_training_sample",
                "snapshot_sha256": snapshot.snapshot_sha256,
                "artifact_manifest_sha256": config["iter020_artifact_manifest_sha256"],
                "train_members_sha256": hash_json(train), "sample_hours": sample_hours.tolist(),
                "row_order": "site,ordered_training_member,ascending_sample_hour",
                "sample_hours_sha256": hash_json(sample_hours.tolist()), "arrays": arrays,
                "production_training_performed": False, "fixed_test_access": False}
    write_json(output / "input_manifest.json", manifest)
    return manifest


def trial(input_manifest: Path, stage: str, threads: int, repeat: int, output: Path) -> None:
    manifest = json.loads(input_manifest.read_text())
    require(manifest["schema"] == "three-stage-iter022-benchmark-input-v1" and
            stage in ("gpp", "sr") and threads in THREADS and repeat in REPEATS,
            "trial identity invalid")
    spec = manifest["arrays"][stage]
    x_path, y_path = Path(spec["x"]), Path(spec["y"])
    require(sha256_file(x_path) == spec["x_sha256"] and sha256_file(y_path) == spec["y_sha256"],
            "benchmark input hash mismatch")
    x = np.load(x_path, mmap_mode="r")
    y = np.load(y_path, mmap_mode="r")
    require(x.shape == (262000, spec["features"]) and y.shape == (262000,), "trial shape invalid")
    effective = threadpool_info()
    require(bool(effective) and all(int(item["num_threads"]) == threads for item in effective),
            "effective numerical-library threads mismatch")
    settings = dict(spec["model_config"])
    settings["hidden_layer_sizes"] = tuple(settings["hidden_layer_sizes"])
    settings["max_iter"] = 2
    require(settings["random_state"] == 42 and settings["solver"] == "adam" and
            settings["batch_size"] == "auto" and settings["early_stopping"] is True,
            "frozen estimator setting mismatch")
    model = MLPRegressor(**settings)
    started, cpu_started = time.perf_counter(), time.process_time()
    model.fit(x, y)
    elapsed = time.perf_counter() - started
    cpu = time.process_time() - cpu_started
    effective_after = threadpool_info()
    require(bool(effective_after) and
            all(int(item["num_threads"]) == threads for item in effective_after),
            "effective post-fit numerical-library threads mismatch")
    prediction = model.predict(x[:1024])
    require(int(model.n_iter_) == 2 and np.all(np.isfinite(prediction)) and
            math.isfinite(float(model.loss_)), "two-epoch trial invalid")
    report = {"schema": "three-stage-iter022-benchmark-trial-v1", "stage": stage,
              "threads_requested": threads, "repeat": repeat,
              "effective_threadpools_before": effective,
              "effective_threadpools_after": effective_after,
              "input_manifest_sha256": sha256_file(input_manifest),
              "model_config": settings, "max_iter_override": 2,
              "elapsed_seconds": elapsed, "process_cpu_seconds": cpu,
              "process_maxrss_kib": int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss),
              "optimizer_iterations": int(model.n_iter_), "loss": float(model.loss_),
              "fixed_slice_scaled_predictions": prediction.astype(float).tolist()}
    write_json(output, report)


def decide(trials: list[dict]) -> dict:
    choices = {}
    for stage in ("gpp", "sr"):
        rows = {(row["threads_requested"], row["repeat"]): row for row in trials if row["stage"] == stage}
        require(len(rows) == 12, "stage trial count invalid")
        base = [rows[(1, repeat)] for repeat in REPEATS]
        require(all(row["elapsed_seconds"] <= 300 and row["process_maxrss_kib"] <= 8 * 1024 * 1024
                    for row in base), "one-thread reference technical failure")
        med_base = float(np.median([row["elapsed_seconds"] for row in base]))
        rss_base = float(np.median([row["process_maxrss_kib"] for row in base]))
        eligible = []
        diagnostics = []
        for threads in THREADS:
            selected = [rows[(threads, repeat)] for repeat in REPEATS]
            elapsed = float(np.median([row["elapsed_seconds"] for row in selected]))
            rss = float(np.median([row["process_maxrss_kib"] for row in selected]))
            paired = sum(row["elapsed_seconds"] <= .85 * ref["elapsed_seconds"]
                         for row, ref in zip(selected, base))
            numerical = all(
                abs(row["loss"] - ref["loss"]) / max(abs(ref["loss"]), 1e-12) <= 1e-4 and
                np.max(np.abs(np.asarray(row["fixed_slice_scaled_predictions"]) -
                              np.asarray(ref["fixed_slice_scaled_predictions"]))) <= 1e-3
                for row, ref in zip(selected, base))
            qualifies = (
                threads > 1 and elapsed <= .80 * med_base and paired >= 2 and
                rss <= 1.25 * rss_base and
                all(row["process_maxrss_kib"] <= 8 * 1024 * 1024 and
                    row["elapsed_seconds"] <= 300 for row in selected) and numerical
            )
            diagnostics.append({"threads": threads, "median_elapsed_seconds": elapsed,
                                "median_rss_kib": rss, "paired_speedup_passes": paired,
                                "numerical_consistency_pass": bool(numerical), "qualifies": bool(qualifies)})
            if qualifies:
                eligible.append((threads, elapsed))
        if eligible:
            fastest = min(value for _, value in eligible)
            chosen = min(thread for thread, value in eligible if value <= 1.02 * fastest)
        else:
            chosen = 1
        choices[stage] = {"selected_threads": chosen, "one_thread_median_seconds": med_base,
                          "diagnostics": diagnostics}
    return choices


def run(config: dict, output: Path) -> None:
    require(not output.exists(), "benchmark output already exists")
    output.mkdir(parents=True)
    manifest = prepare(config, output)
    manifest_path = output / "input_manifest.json"
    trials = []
    started = time.perf_counter()
    for stage in ("gpp", "sr"):
        for repeat in REPEATS:
            for threads in THREADS:
                require(time.perf_counter() - started <= 10800, "benchmark cumulative trial limit exceeded")
                trial_path = output / f"trial_{stage}_{repeat}_{threads}.json"
                env = os.environ.copy()
                for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
                    env[key] = str(threads)
                command = [sys.executable, str(Path(__file__).resolve()), "trial",
                           "--config", str(CANONICAL / "iter022_config.json"),
                           "--input-manifest", str(manifest_path), "--stage", stage,
                           "--threads", str(threads), "--repeat", str(repeat), "--output", str(trial_path)]
                completed = subprocess.run(command, env=env, timeout=300, capture_output=True, text=True)
                require(completed.returncode == 0 and trial_path.is_file(),
                        f"trial failed: {stage}/{repeat}/{threads}: {completed.stderr[-1000:]}")
                trial_result = json.loads(trial_path.read_text())
                require(trial_result["elapsed_seconds"] <= 300 and
                        trial_result["process_maxrss_kib"] <= 8 * 1024 * 1024,
                        "trial duration/RSS cap exceeded")
                trials.append(trial_result)
    require(len(trials) == 24 and time.perf_counter() - started <= 10800,
            "benchmark trial inventory/duration invalid")
    choices = decide(trials)
    write_json(output / "benchmark_report.json", {
        "schema": "three-stage-iter022-benchmark-report-v1", "result": "pass",
        "input_manifest_sha256": sha256_file(manifest_path), "trial_count": len(trials),
        "trials": [{"stage": item["stage"], "repeat": item["repeat"],
                    "threads": item["threads_requested"],
                    "sha256": sha256_file(output / f'trial_{item["stage"]}_{item["repeat"]}_{item["threads_requested"]}.json')}
                   for item in trials],
        "selection": choices, "production_training_performed": False,
        "fixed_test_access": False})


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("run", "trial"))
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--input-manifest", type=Path)
    parser.add_argument("--stage", choices=("gpp", "sr"))
    parser.add_argument("--threads", type=int)
    parser.add_argument("--repeat", type=int)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    config = check_config(args.config)
    if args.mode == "run":
        run(config, args.output)
    else:
        require(args.input_manifest is not None and args.stage is not None and
                args.threads is not None and args.repeat is not None, "trial arguments incomplete")
        trial(args.input_manifest, args.stage, args.threads, args.repeat, args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
