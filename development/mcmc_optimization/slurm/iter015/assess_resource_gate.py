#!/usr/bin/env python3
"""Conservative, measured WU4 gate for fixed four-thread Iter015 production."""
from __future__ import annotations

import argparse
import h5py
import json
import math
from pathlib import Path

from model_ELM.mcmc_calibration_config import load_config
from model_ELM.mcmc_calibration_initialization import write_json_exclusive
from model_ELM.mcmc_calibration_sampling import submitted_package_identity
from model_ELM.mcmc_three_stage_artifacts import sha256_file


PROJECTION_POLICY_ID = "hdf5_chunk_allocation_bound_v1"


def _backend_model(path: Path, walkers: int, steps: int) -> dict:
    """Bound HDF5 growth from its measured chunk layout and file overhead."""
    with h5py.File(path, "r") as handle:
        group = handle["mcmc"]
        chain = group["chain"]
        log_prob = group["log_prob"]
        blobs = group["blobs"]
        if (chain.shape != (steps, walkers, 18)
                or log_prob.shape != (steps, walkers)
                or blobs.shape != (steps, walkers)
                or chain.chunks != (128, 8, 5)
                or log_prob.chunks != (128, 16)
                or blobs.chunks != (1, walkers)
                or any(item.compression is not None
                       for item in (chain, log_prob, blobs))):
            raise RuntimeError("fixture HDF5 layout differs from measured projection")
        def chunk_bytes(dataset: h5py.Dataset) -> int:
            return (math.prod(dataset.chunks) * dataset.dtype.itemsize
                    * math.prod(math.ceil(dataset.shape[index]
                                          / dataset.chunks[index])
                                for index in range(1, len(dataset.shape))))
        chunk128 = chunk_bytes(chain) + chunk_bytes(log_prob)
        blob_step = chunk_bytes(blobs)
        payload = math.ceil(steps / 128) * chunk128 + steps * blob_step
        size = path.stat().st_size
        if size < payload:
            raise RuntimeError("fixture HDF5 file smaller than expected chunk payload")
        return {"path": str(path), "sha256": sha256_file(path), "steps": steps,
                "file_bytes": size, "chunk128_bytes": chunk128,
                "blob_step_bytes": blob_step,
                "overhead_bytes_per_step": math.ceil((size - payload) / steps)}


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def assess(config_path: Path, site: str, source_manifest: Path, attempt: int) -> dict:
    config = load_config(config_path)
    if config["run_kind"] != "production" or site not in config["sites"]:
        raise ValueError("resource gate is outside production site scope")
    package = submitted_package_identity(config, source_manifest)
    root = Path(config["runtime_root"])
    initialization = _read(root / "initialization" / site / "initialization.json")
    origin_source = Path(initialization["source_manifest_path"])
    origin_package = Path(initialization["package_manifest_path"])
    if (not origin_source.is_file() or not origin_package.is_file()
            or origin_package != origin_source.with_name("package.sha256")
            or sha256_file(origin_source) != initialization["source_manifest_sha256"]
            or sha256_file(origin_package) != initialization["package_manifest_sha256"]
            or initialization["source_config_sha256"]
               != config["_validated_source_sha256"]):
        raise RuntimeError("initialization source/package identity differs")
    target_ids = _read(root / "initialization" / site / "routing.json")["target_ids"]
    reports = []
    for target in target_ids:
        candidates = sorted((root / "validation" / "production_path" / site / target)
                            .glob("attempt_*/fixture_report.json"))
        accepted = [path for path in candidates if (
            (row := _read(path)).get("site") == site
            and row.get("target", {}).get("target_id") == target
            and row.get("scientific_configuration_sha256")
               == config["_validated_source_sha256"]
            and row.get("source_manifest_sha256")
               == initialization["source_manifest_sha256"]
            and row.get("execution_package_manifest_sha256")
               == initialization["package_manifest_sha256"]
            and row.get("comparison", {}).get("steps") == 8
            and row.get("fixture_proposals") == 2 * config["walkers"] * 8
            and row.get("nonproposal_startup_surrogate_evaluations")
               == 2 * config["walkers"]
            and len(row.get("identity_rejections", [])) == 8)]
        if len(accepted) != 1:
            raise RuntimeError(f"{site}/{target} needs exactly one accepted WU4 fixture")
        reports.append((accepted[0], _read(accepted[0])))
    preflight_paths = sorted((root / "preflight" / site).glob("attempt_*/preflight_report.json"))
    preflight = [(path, _read(path)) for path in preflight_paths]
    preflight = [(path, row) for path, row in preflight
                 if row.get("result") == "pass"
                 and row.get("scientific_configuration_sha256")
                    == config["_validated_source_sha256"]
                 and row.get("execution_checksum_manifest_sha256")
                    == initialization["source_manifest_sha256"]]
    if len(preflight) != 1:
        raise RuntimeError(f"{site} needs exactly one accepted numerical preflight")
    worst_uninterrupted = max(row["uninterrupted_seconds"] for _, row in reports)
    worst_restart_overhead = max(
        0.0, *(row["restart_seconds"] - row["uninterrupted_seconds"]
               for _, row in reports))
    worst_rss = max(row["peak_rss_kib"] for _, row in reports)
    preflight_seconds = preflight[0][1]["elapsed_seconds"]
    preflight_rss = preflight[0][1]["peak_rss_kib"]
    full_artifacts = [row["uninterrupted_artifact_bytes"] for _, row in reports]
    split_artifacts = [row["restart_artifact_bytes"] for _, row in reports]
    maximum = {name: max(item[name] for item in full_artifacts + split_artifacts)
               for name in ("total", "ledger", "backend", "checkpoints")}
    fixed_other = max(item["total"] - item["ledger"] - item["backend"]
                      - item["checkpoints"] for item in full_artifacts + split_artifacts)
    step_ratio = config["steps"] / 8
    checkpoint_extra = 0
    backend_models = []
    for report_path, row in reports:
        for kind in ("uninterrupted", "restart"):
            run = report_path.parent / kind
            active = _backend_model(run / "active_backend.h5", config["walkers"], 8)
            first = _backend_model(run / "checkpoints/step_0004/backend.h5",
                                   config["walkers"], 4)
            second = _backend_model(run / "checkpoints/step_0008/backend.h5",
                                    config["walkers"], 8)
            completed = _read(run / "COMPLETED.json")
            if completed.get("backend_sha256") != active["sha256"]:
                raise RuntimeError("fixture active backend differs from completion manifest")
            for step, model in ((4, first), (8, second)):
                manifest = _read(run / f"checkpoints/step_{step:04d}/manifest.json")
                if (manifest.get("step") != step
                        or manifest.get("backend_path") != model["path"]
                        or manifest.get("backend_sha256") != model["sha256"]
                        or manifest.get("backend_size_bytes") != model["file_bytes"]):
                    raise RuntimeError("fixture checkpoint differs from immutable manifest")
            backend_models.extend((active, first, second))
            measured_extra = (row[f"{kind}_artifact_bytes"]["checkpoints"]
                              - first["file_bytes"] - second["file_bytes"])
            if measured_extra < 0:
                raise RuntimeError("fixture checkpoint accounting is incomplete")
            checkpoint_extra = max(checkpoint_extra, measured_extra)
    layouts = {(item["chunk128_bytes"], item["blob_step_bytes"])
               for item in backend_models}
    if len(layouts) != 1:
        raise RuntimeError("fixture backend chunk layouts differ")
    chunk128, blob_step = next(iter(layouts))
    overhead_per_step = max(item["overhead_bytes_per_step"]
                            for item in backend_models)
    def backend_bound(steps: int) -> int:
        return (math.ceil(steps / 128) * chunk128
                + steps * (blob_step + overhead_per_step))
    projected_chain_bytes = math.ceil(1.30 * (
        maximum["ledger"] * step_ratio
        + backend_bound(config["steps"])
        + sum(backend_bound(step) for step in config["checkpoints"])
        + checkpoint_extra * len(config["checkpoints"]) / 2
        + max(0, fixed_other) * 4))
    projected_hours = (1.30 * (worst_uninterrupted * step_ratio
                       + len(config["checkpoints"]) * worst_restart_overhead)
                       / 3600.0)
    projected_rss_bytes = math.ceil(1.30 * worst_rss * 1024)
    projected_preflight_hours = 1.30 * preflight_seconds / 3600.0
    projected_preflight_rss_bytes = math.ceil(1.30 * preflight_rss * 1024)
    if (projected_hours > 24.0 or projected_rss_bytes > 20_000_000_000
            or projected_preflight_hours > 2.0
            or projected_preflight_rss_bytes > 20_000_000_000):
        raise RuntimeError("measured 30-percent runtime or RSS projection exceeds contract")
    report = {
        "schema": "mcmc-iter015-resource-gate-v1", "result": "pass",
        "resource_projection_policy_id": PROJECTION_POLICY_ID,
        "site": site, "scientific_configuration_sha256": config["_validated_source_sha256"],
        **package, "attempt": attempt,
        "fixture_report_sha256": {row["target"]["target_id"]: sha256_file(path)
                                  for path, row in reports},
        "preflight_report_sha256": sha256_file(preflight[0][0]),
        "planning_allowance_factor": 1.30,
        "measured_worst_eight_step_seconds": max(
            max(row["uninterrupted_seconds"], row["restart_seconds"])
            for _, row in reports),
        "measured_worst_uninterrupted_seconds": worst_uninterrupted,
        "measured_worst_restart_overhead_seconds": worst_restart_overhead,
        "projected_production_leaf_hours": projected_hours,
        "projected_production_peak_rss_bytes": projected_rss_bytes,
        "projected_preflight_hours": projected_preflight_hours,
        "projected_preflight_peak_rss_bytes": projected_preflight_rss_bytes,
        "measured_maximum_fixture_artifact_bytes": maximum,
        "hdf5_backend_models": backend_models,
        "hdf5_chunk128_bytes": chunk128,
        "hdf5_blob_bytes_per_step": blob_step,
        "hdf5_nondataset_overhead_bytes_per_step": overhead_per_step,
        "fixture_checkpoint_nonbackend_bytes": checkpoint_extra,
        "projected_active_backend_bytes": backend_bound(config["steps"]),
        "projected_checkpoint_backend_bytes": [
            backend_bound(step) for step in config["checkpoints"]],
        "projected_production_chain_storage_bytes": projected_chain_bytes,
        "storage_projection_rule":
            "1.30*(max_ledger*2048/8+asserted_uncompressed_HDF5_chunk_bound_at_active_and_four_checkpoints+2*fixture_checkpoint_extra+4*fixed_other);aggregate_48_leaves_8_retries_plus_10GiB_other",
    }
    output = root / "validation" / "resource_gate" / site / f"attempt_{attempt:03d}"
    output.mkdir(parents=True, exist_ok=False)
    write_json_exclusive(output / "resource_gate.json", report)
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--site", required=True)
    parser.add_argument("--source-manifest", required=True, type=Path)
    parser.add_argument("--attempt", type=int, default=1)
    args = parser.parse_args()
    report = assess(args.config, args.site, args.source_manifest, args.attempt)
    print(f"ITER015_RESOURCE_GATE_PASS site={args.site} "
          f"projected_leaf_hours={report['projected_production_leaf_hours']:.3f}", flush=True)


if __name__ == "__main__":
    main()
