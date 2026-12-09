#!/usr/bin/env python3
"""Independently validate Iter025 standardized values, then publish v2 snapshot."""
from __future__ import annotations

import argparse
import gc
import json
import os
import pickle
import sys
from pathlib import Path

import cftime
import numpy as np
from netCDF4 import Dataset

REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "development/three_stage_surrogate/slurm/iter025"))
import model_ELM  # noqa: F401; pickle class registration
from model_ELM.three_stage_general import CampaignSnapshot, prepare_snapshot
import prepare_input_iter025 as convert
from manifest_iter025 import write_manifest


def require(ok: bool, message: str) -> None:
    if not ok:
        raise RuntimeError(message)


def size(root: Path) -> int:
    return sum(path.stat().st_size for path in root.rglob("*") if path.is_file())


def verify_forcing(site: str, source: Path, original: Path, prepared: Dataset) -> dict:
    """Reconstruct each prepared hour from the retained raw timestamped records."""
    unit = str(prepared.variables["time"].units)
    hours = len(prepared.dimensions["time"])
    axis = cftime.num2date(np.arange(hours), unit, calendar="noleap")
    expected = [(int(t.year), int(t.month), int(t.day), int(t.hour)) for t in axis]
    sums = {name: np.zeros(hours, dtype=np.float64) for name in convert.FORCING}
    counts = np.zeros(hours, dtype=np.int8)
    position = {key: j for j, key in enumerate(expected)}
    retained_records = 0
    for filename in convert.MONTHS:
        rel = source / "forcing_raw" / site / filename
        origin = original / filename
        require(convert.digest(rel) == convert.digest(origin), f"{site} raw forcing hash mismatch {filename}")
        with Dataset(str(rel), "r") as ds:
            tvar = ds.variables["time"]
            times = cftime.num2date(tvar[:], tvar.units,
                                    calendar=getattr(tvar, "calendar", "standard"))
            values = {}
            for name in convert.FORCING:
                var = ds.variables[name]
                raw = np.ma.asarray(var[:], dtype=np.float64)
                require(not np.any(np.ma.getmaskarray(raw)), f"{site} raw forcing mask {filename} {name}")
                require(int(np.prod(raw.shape)) == len(times), f"{site} raw forcing shape {filename} {name}")
                values[name] = np.asarray(raw).reshape(-1)
            for j, t in enumerate(times):
                retained_records += 1
                key = (int(t.year), int(t.month), int(t.day), int(t.hour))
                if (key[1], key[2]) == (2, 29) or key not in position:
                    continue
                k = position[key]
                counts[k] += 1
                for name in convert.FORCING:
                    sums[name][k] += values[name][j]
    require(np.all((counts == 1) | (counts == 2)), f"{site} forcing hour missing/duplicate")
    for name in convert.FORCING:
        target = np.asarray(prepared.variables[name][:], dtype=np.float64)
        require(np.array_equal(target, sums[name] / counts), f"{site} forcing {name} source-to-prepared mismatch")
    return {"raw_records_checked": retained_records, "prepared_hours_checked": hours,
            "one_record_hours": int(np.count_nonzero(counts == 1)),
            "two_record_hours": int(np.count_nonzero(counts == 2))}


def verify_site(config: dict, source: Path, site: str, matrix: np.ndarray) -> dict:
    paths = convert.sources(config, site)
    manifest = json.loads((source / "manifests/sources" / f"{site}_v1.json").read_text())
    require(manifest["dataset_id"] == "NEON_ppe2_vertc_efc_l3s3", f"{site} dataset identity")
    for key, origin in (("transient", paths["transient"]), ("spinup", paths["spinup"]),
                        ("terminal_members", paths["terminal_members"]),
                        ("surface", paths["surface"]), ("config", paths["config"])):
        require(manifest["sources"][key]["sha256"] == convert.digest(origin), f"{site} {key} source hash")
    require(manifest["sources"]["transient"]["sha256"] == config["expected_pickle_sha256"][site] and
            manifest["sources"]["spinup"]["sha256"] == config["expected_spinup_sha256"][site],
            f"{site} EFC transfer identity mismatch")
    require(manifest["time_mode"] == "legacy-ppe2-shifted" and
            manifest["taxis_label_offset_hours"] == 1, f"{site} EFC time convention changed")
    with paths["transient"].open("rb") as f:
        case = pickle.load(f)
        require(hasattr(os, "posix_fadvise") and hasattr(os, "POSIX_FADV_DONTNEED"),
                "per-pickle cache release unavailable")
        os.posix_fadvise(f.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)
    require(np.array_equal(convert.old.normalize_member_parameter_matrix(case, 18), matrix),
            f"{site} pickle member-parameter mapping")
    require(str(getattr(case, "postproc_freq", "")).lower() == "hourly" and
            {"GPP", "SR"}.issubset(set(getattr(case, "postproc_vars", []))),
            f"{site} pickle hourly flux postprocessing declaration")
    provenance = manifest["flux_unit_provenance"]
    require(provenance["input_units"] == "gC/m^2/s" and provenance["stored_units"] == "gC/m^2/day"
            and provenance["factor"] == 86400 and provenance["postprocessing_frequency"] == "hourly",
            f"{site} flux unit provenance mismatch")
    path = source / "sites" / site / "input_data_v1.nc"
    with Dataset(str(path), "r") as prepared, Dataset(str(paths["spinup"]), "r") as aux:
        require(prepared.getncattr("time_mode") == "legacy-ppe2-shifted" and
                prepared.getncattr("taxis_label_offset_hours") == 1,
                f"{site} prepared EFC time convention changed")
        members = np.arange(1, 1025, dtype=np.int32)
        require(np.array_equal(prepared.variables["member"][:], members), f"{site} prepared member coordinate")
        require(np.array_equal(aux.variables["member"][:], members), f"{site} auxiliary member coordinate")
        require(np.array_equal(prepared.variables["time"][:], np.arange(len(prepared.dimensions["time"]))),
                f"{site} prepared time coordinate")
        hour_count = len(prepared.dimensions["time"])
        taxis = np.ma.asarray(case.output["taxis"], dtype=np.float64)
        require(not np.any(np.ma.getmaskarray(taxis)), f"{site} ELM taxis masked")
        taxis = np.asarray(taxis).reshape(-1)
        require(taxis.size == hour_count and np.all(np.isfinite(taxis)), f"{site} ELM/prepared hour count")
        year = int(np.floor(taxis[0]))
        first_hour = int(np.rint((taxis[0] - year) * 8760))
        require(2018 <= year <= 2024 and 0 <= first_hour < 8760, f"{site} ELM origin invalid")
        expected_taxis = year + (first_hour + np.arange(hour_count, dtype=np.float64)) / 8760.0
        require(np.allclose(taxis, expected_taxis, rtol=0, atol=5e-12), f"{site} ELM taxis gap/drift")
        origin_date = cftime.num2date(first_hour, f"hours since {year:04d}-01-01 00:00:00",
                                      calendar="noleap")
        origin = f"{origin_date.year:04d}-{origin_date.month:02d}-{origin_date.day:02d} {origin_date.hour:02d}:00:00"
        require(prepared.variables["time"].units == f"hours since {origin}" and
                prepared.variables["time"].calendar == "noleap", f"{site} prepared origin mismatch")
        start = 720 + ((-origin_date.hour - 720) % 24)
        end = hour_count - ((origin_date.hour + hour_count) % 24)
        require(origin == "2018-01-01 00:00:00" and hour_count == 61320 and
                (start, end) == (720, 61320), f"{site} accepted complete-day window invalid")
        declared = manifest["resolved_time"]
        require(declared["origin"] == origin.replace(" ", "T") and
                declared["hour_count"] == hour_count and
                declared["model_window"] == [start, end] and
                declared["model_hours"] == end - start, f"{site} declared window mismatch")
        names = list(case.ensemble_parms)
        require(names == list(convert.old.load_parameters({"common_sources": {
            "parameter_names": str(Path(config["source_root"]) / "params/sobol18_1024_names.txt"),
            "parameter_values": str(Path(config["source_root"]) / "params/sobol18_1024.txt"),
            "parameter_metadata": str(Path(config["source_root"]) / "params/sobol18_1024_meta.json"),
            "parameter_list": str(Path(config["source_root"]) / "params/NEON_ppe2_vertc_parmfile")}})[0]),
            f"{site} parameter names")
        checked_flux = {}
        for name in ("GPP", "SR"):
            raw = np.ma.asarray(case.output[name])
            require(not np.any(np.ma.getmaskarray(raw)), f"{site} {name} masked source")
            require(raw.shape in ((hour_count, 1024), (1024, hour_count)), f"{site} {name} source shape")
            prepared_var = prepared.variables[name]
            require(prepared_var.units == "gC/m^2/day" and
                    prepared_var.source_unit_contract ==
                    "OLMT postprocess carbon flux conversion from gC/m^2/s with factor 86400",
                    f"{site} {name} prepared flux units")
            for member in range(1024):
                observed = np.asarray(prepared_var[member, :])
                expected = np.asarray(raw[:, member] if raw.shape[0] == hour_count else raw[member, :])
                require(np.array_equal(observed, expected), f"{site} {name} member {member+1} source mismatch")
            checked_flux[name] = 1024 * hour_count
        for name in ("TOTSOMC", "TOTSOMN"):
            observed = np.asarray(prepared.variables[name][:])
            expected = np.asarray(aux.variables[name][:])
            require(np.array_equal(observed, expected) and np.all(np.isfinite(expected)) and np.all(expected > 0),
                    f"{site} {name} auxiliary alignment/value")
            profile = np.asarray(aux.variables[f"{name}_vr"][:, :10])
            dz = np.asarray(aux.variables["DZSOI"][:10])
            reconstruction = np.sum(profile * dz[None, :], axis=1)
            require(np.allclose(reconstruction, expected, rtol=0.05, atol=1e-10),
                    f"{site} {name} full-profile reconstruction")
        terminal_rows = [json.loads(line) for line in paths["terminal_members"].read_text().splitlines()]
        require(len(terminal_rows) == 1024, f"{site} terminal restart inventory count")
        for i, row in enumerate(terminal_rows):
            # Each member has its own restart file, whose single ELM column is zero.
            require(row["member"] == i + 1 and row["column"] == 0 and
                    f"/g{i+1:05d}/" in row["restart_path"] and
                    ".elm.r.0251-01-01-00000.nc" in row["restart_path"],
                    f"{site} terminal restart member identity {i+1}")
            for name, field in (("TOTSOMC", "totsomc"), ("TOTSOMN", "totsomn")):
                require(np.isclose(float(row[field]), float(aux.variables[name][i]),
                                   rtol=1e-12, atol=0),
                        f"{site} terminal restart C/N value {name} member {i+1}")
        recon_c = np.asarray(aux.variables["TOTSOMC_RESTART"][:])
        stock_c = np.asarray(aux.variables["TOTSOMC"][:])
        residual = np.abs(recon_c - stock_c) / stock_c
        require(np.all(np.isfinite(residual)) and np.all(residual <= 0.05), f"{site} restart C reconstruction")
        low = np.argsort(stock_c)[:5].astype(int)
        low_cases = [{"member": f"g{j+1:05d}", "TOTSOMC": float(stock_c[j]),
                      "TOTSOMN": float(aux.variables["TOTSOMN"][j]),
                      "k_s4": float(matrix[j, 6]), "restart_relative_residual": float(residual[j])}
                     for j in low]
        forcing = verify_forcing(site, source, paths["forcing"], prepared)
        surface, _ = convert.old.load_surface(paths["surface"])
        for name in convert.SURFACE:
            require(float(prepared.variables[name].getValue()) == surface[name], f"{site} surface {name}")
        result = {"site": site, "hour_count": hour_count, "origin": origin,
                  "model_window": [start, end], "flux_values_checked": checked_flux,
                  "auxiliary_members_checked": 1024, "low_stock_simulation_checks": low_cases,
                  "max_restart_C_relative_residual": float(np.max(residual)), "forcing": forcing,
                  "per_pickle_cache_released": True}
    del case
    gc.collect()
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--conversion-attempt", type=int, required=True)
    args = parser.parse_args()
    config = json.loads(args.config.read_text())
    convert.check_config(config)
    source = Path(config["run_root"]) / "runs/conversion" / f"attempt_{args.conversion_attempt}" / "source"
    require(source.is_dir(), "standardized conversion source missing")
    report_path = Path(config["run_root"]) / "evidence/scientific_validation.json"
    names, matrix, metadata = convert.parameters(config)
    with Dataset(str(source / "common/parameters_v1.nc"), "r") as prepared:
        require(prepared.getncattr("parameter_order").split(",") == names, "prepared parameter order")
        require(np.array_equal(prepared.variables["member"][:], np.arange(1, 1025)), "parameter member coordinate")
        for k, name in enumerate(names):
            require(np.array_equal(prepared.variables[name][:], matrix[:, k]), f"parameter {name} source values")
    source_split = json.loads(Path(config["native_ppe2_split"]).read_text())
    require(convert.digest(Path(config["native_ppe2_split"])) == config["native_ppe2_split_sha256"],
            "native PPE2 split identity changed")
    split = json.loads((source / "splits/member_split.json").read_text())
    for key in ("development_member_ids_ranked", "fixed_test_member_ids_ranked"):
        require(split[key] == source_split[key], "native PPE2/EFC member assignment mismatch")
    require(split["dataset_id"] == "NEON_ppe2_vertc_efc_l3s3" and
            split["parameter_matrix_sha256"] == convert.digest(Path(config["source_root"]) / "params/sobol18_1024.txt"),
            "PPE2 split design identity")
    windows = json.loads((Path(config["run_root"]) / "evidence/site_windows.json").read_text())["sites"]
    sites = [verify_site(config, source, site, matrix) for site in convert.SITES]
    for result in sites:
        site = result["site"]
        require(windows[site]["origin"] == result["origin"].replace(" ", "T") and
                windows[site]["hour_count"] == result["hour_count"] and
                windows[site]["model_window"] == result["model_window"],
                f"{site} windows evidence mismatch")
    H = sum(int(windows[site]["model_hours"]) for site in convert.SITES)
    rows = {"training_655": 655 * H, "validation_164": 164 * H,
            "all_development_819": 819 * H, "fixed_test_205": 205 * H}
    report = {"schema": "three-stage-ppe2-scientific-validation-v1", "result": "source_checks_pass",
              "dataset_id": "NEON_ppe2_vertc_efc_l3s3", "parameter_count": 18,
              "development_count": 819, "fixed_test_count": 205,
              "sites": sites, "windows": windows, "site_hour_sum": H, "rows": rows,
              "no_training": True, "fixed_test_use": "structural only",
              "time_mode": config["time_mode"],
              "taxis_label_offset_hours": config["taxis_label_offset_hours"]}
    convert.save(report_path, report)
    source_bytes = size(source)
    require(source_bytes <= config["published_snapshot_cap_bytes"], "snapshot source exceeds cap")
    scratch_upper_bound = 2 * source_bytes + 1024**3
    require(scratch_upper_bound <= config["validation_scratch_cap_bytes"],
            "validation source plus staging exceeds scratch cap")
    report["validation_scratch_upper_bound_bytes"] = scratch_upper_bound
    convert.save(report_path, report)
    repeated = Path(config["run_root"]) / "manifests/repeated_split_manifest.json"
    repeated_sha = write_manifest(repeated, source / "splits/member_split.json")
    (repeated.parent / "repeated_split_manifest.sha256").write_text(repeated_sha + "\n")
    report["repeated_split_manifest_sha256"] = repeated_sha
    convert.save(report_path, report)
    output = Path(config["dataset_root"])
    try:
        snapshot = prepare_snapshot(source, output, sites=convert.SITES,
                                    hour_count_by_site={s: windows[s]["hour_count"] for s in convert.SITES})
    except BaseException as exc:
        convert.save(Path(config["run_root"]) / "evidence/publication_failure.json",
                     {"result": "failed", "error_type": type(exc).__name__, "error": str(exc),
                      "source_root": str(source)})
        raise
    require(size(output) <= config["published_snapshot_cap_bytes"], "published snapshot cap exceeded")
    reopened = CampaignSnapshot(output, verify_components=True)
    require(reopened.snapshot_sha256 == snapshot.snapshot_sha256 and
            reopened.sites == convert.SITES and reopened.member_count == 1024,
            "published snapshot reload identity")
    for site in convert.SITES:
        require(reopened.time_metadata[site]["hour_count"] == windows[site]["hour_count"],
                f"{site} reload hour count")
        reopened.auxiliary_preprocessing(site)
    report.update({"result": "pass", "snapshot_sha256": reopened.snapshot_sha256,
                   "split_sha256": convert.digest(reopened.split_path),
                   "published_bytes": size(output)})
    convert.save(report_path, report)
    print(f"ITER025_VALIDATE_PUBLISH_OK sites={','.join(convert.SITES)} H={H} snapshot={reopened.snapshot_sha256}", flush=True)


if __name__ == "__main__":
    main()
