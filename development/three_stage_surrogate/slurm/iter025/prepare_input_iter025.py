#!/usr/bin/env python3
"""Iter025 EFC PPE2 preflight and bounded four-site source conversion.

Run only inside the locked Puma Slurm jobs. The original Iter001 loaders supply
parameter, spinup, surface, and raw forcing decoding; site axes are resolved here.
"""
from __future__ import annotations

import argparse
import gc
import hashlib
import json
import os
import pickle
import shutil
import sys
from pathlib import Path

import cftime
import numpy as np
from netCDF4 import Dataset

REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "development/three_stage_surrogate/tools"))
import model_ELM  # noqa: F401; register ELMcase for historical pickle loading
import prepare_surrogate_input_data as old
from model_ELM.three_stage_data import CLIMATOLOGY_HOURS

MONTHS = tuple(f"{y:04d}-{m:02d}.nc" for y in range(2018, 2025) for m in range(1, 13))
SITES = ("ABBY", "JERC", "OSBS", "SOAP")
FORCING = old.FORCING_VARS
SURFACE = old.SURFACE_VARS
PARAMS = ("NEON_ppe2_vertc_parmfile", "sobol18_1024_names.txt", "sobol18_1024.txt",
          "sobol18_1024_meta.json", "sobol18_1024_unit.txt", "SAMPLING.md")


def require(ok: bool, message: str) -> None:
    if not ok:
        raise RuntimeError(message)


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        require(hasattr(os, "posix_fadvise") and hasattr(os, "POSIX_FADV_DONTNEED"),
                "per-file cache release unavailable")
        offset = 0
        released = 0
        for chunk in iter(lambda: f.read(8 * 1024 * 1024), b""):
            h.update(chunk)
            offset += len(chunk)
            next_release = max(0, offset - 8 * 1024 * 1024)
            if next_release > released:
                os.posix_fadvise(f.fileno(), released, next_release - released,
                                 os.POSIX_FADV_DONTNEED)
                released = next_release
        os.posix_fadvise(f.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)
    return h.hexdigest()


def save(path: Path, obj: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name("." + path.name + ".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, sort_keys=True)
        f.write("\n")
    tmp.replace(path)


def identity(path: Path) -> dict:
    require(path.is_file(), f"missing source: {path}")
    return {"origin_path": str(path), "size_bytes": path.stat().st_size,
            "sha256": digest(path)}


def sources(config: dict, site: str) -> dict[str, Path]:
    root = Path(config["source_root"])
    met = Path(config["forcing_root"]) / site
    return {
        "transient": root / "pkfiles" / f"{site}_ppe2_vertc_efc_l3s3_I20TRCNPRDCTCBC.pkl",
        "spinup": root / "spinup_preprocessing" / site / f"{site}_spinup_preprocessing.nc",
        "terminal_members": root / "spinup_preprocessing" / site / "terminal_cn_members.jsonl",
        "surface": met / f"surfdata_1x1_NEON_{site}_hist_2000_c260408.nc",
        "forcing": met / f"1x1pt_{site}" / "CLM1PT_data",
        "config": root / site / "config" / f"{site}_ppe2_vertc_efc_l3s3.cfg",
    }


def check_config(config: dict) -> None:
    require(config["schema"] == "three-stage-iter025-config-v1", "wrong config schema")
    require(tuple(config["sites"]) == SITES, "site order changed")
    require((config["year_start"], config["year_end"]) == (2018, 2024), "forcing inventory changed")
    require(digest(REPO / "development/three_stage_surrogate/PLAN.md") == config["plan_sha256"], "plan hash drift")
    root = Path(config["source_root"])
    for filename in PARAMS:
        require((root / "params" / filename).is_file(), f"missing parameter source {filename}")
    for site in SITES:
        source = sources(config, site)
        for key in ("transient", "spinup", "terminal_members", "surface", "config"):
            require(source[key].is_file(), f"missing {site} {key}")
        cfg = source["config"].read_text()
        require("frequency = hourly" in cfg and "variables = GPP" in cfg and "SR" in cfg,
                f"{site} hourly GPP/SR postprocessing declaration missing")
        observed = sorted(p.name for p in source["forcing"].glob("*.nc") if p.is_file())
        require(observed == list(MONTHS), f"{site} forcing month inventory mismatch")
    require(not Path(config["dataset_root"]).exists(), "EFC dataset output exists")
    require(not Path(config["dataset_root"] + ".staging").exists(), "EFC snapshot staging exists")
    require(config["time_mode"] == "legacy-ppe2-shifted" and
            config["taxis_label_offset_hours"] == 1, "accepted EFC taxis convention changed")
    require(digest(root / "manifest/production_summary.json") ==
            config["production_summary_sha256"], "EFC production summary changed")
    postprocess = (REPO / "model_ELM/postprocess.py").read_text()
    manager = (REPO / "manage_postproc.py").read_text()
    history = (REPO / "model_ELM/set_histvars.py").read_text()
    require("factor = 24*3600" in postprocess and "units == 'gC/m^2/s'" in postprocess and
            "annualmean = False" in manager and "self.postproc_freq == 'hourly'" in history and
            "'-8760,-1'" in history, "OLMT hourly carbon flux unit provenance changed")


def parameters(config: dict) -> tuple[list[str], np.ndarray, dict]:
    root = Path(config["source_root"]) / "params"
    require(digest(root / "sobol18_1024.txt") == config["parameter_matrix_sha256"] and
            digest(root / "NEON_ppe2_vertc_parmfile") == config["parameter_list_sha256"],
            "original PPE2 parameter matrix/list identity changed")
    legacy_config = {"common_sources": {
        "parameter_names": str(root / "sobol18_1024_names.txt"),
        "parameter_values": str(root / "sobol18_1024.txt"),
        "parameter_metadata": str(root / "sobol18_1024_meta.json"),
        "parameter_list": str(root / "NEON_ppe2_vertc_parmfile")}}
    names, matrix, meta = old.load_parameters(legacy_config)
    i3, i4 = names.index("k_s3"), names.index("k_s4")
    require(np.all(matrix[:, i4] >= 8e-5) and
            np.all(matrix[:, i4] <= np.minimum(1e-3, matrix[:, i3])),
            "PPE2 conditional k_s4 support violated")
    require(meta["ks4_constraint"]["enabled"] is True, "PPE2 k_s4 metadata absent")
    require(meta["n_samples"] == 1024 and meta["n_parameters"] == 18, "PPE2 matrix metadata invalid")
    return names, matrix, meta


def flux_axis(case: object, site: str) -> tuple[np.ndarray, str, list[tuple[int, int, int, int]], tuple[int, int]]:
    taxis = np.ma.asarray(case.output.get("taxis", []), dtype=np.float64)
    require(not np.any(np.ma.getmaskarray(taxis)), f"{site} masked taxis")
    taxis = np.asarray(taxis, dtype=np.float64).reshape(-1)
    require(taxis.size >= CLIMATOLOGY_HOURS and np.all(np.isfinite(taxis)), f"{site} ELM coverage too short")
    year = int(np.floor(taxis[0]))
    first_hour = int(np.rint((taxis[0] - year) * 8760))
    require(2018 <= year <= 2024 and 0 <= first_hour < 8760, f"{site} flux origin invalid")
    expected = year + (first_hour + np.arange(taxis.size, dtype=np.float64)) / 8760.0
    require(np.allclose(taxis, expected, rtol=0, atol=5e-12), f"{site} ELM taxis gap or drift")
    origin_date = cftime.num2date(first_hour, f"hours since {year:04d}-01-01 00:00:00", calendar="noleap")
    origin = f"{origin_date.year:04d}-{origin_date.month:02d}-{origin_date.day:02d} {origin_date.hour:02d}:00:00"
    times = cftime.num2date(np.arange(taxis.size), f"hours since {origin}", calendar="noleap")
    keys = [(int(t.year), int(t.month), int(t.day), int(t.hour)) for t in times]
    start = 720 + ((-origin_date.hour - 720) % 24)
    end = taxis.size - ((origin_date.hour + taxis.size) % 24)
    require(origin == "2018-01-01 00:00:00" and taxis.size == 61320 and
            (start, end) == (720, 61320), f"{site} accepted legacy window changed")
    return taxis, origin, keys, (start, end)


def flux_array(case: object, site: str, name: str, hours: int) -> np.ndarray:
    require(name in case.output, f"{site} missing {name}")
    raw = np.ma.asarray(case.output[name])
    require(not np.any(np.ma.getmaskarray(raw)), f"{site} masked {name}")
    values = np.asarray(raw)
    require(values.shape in ((hours, 1024), (1024, hours)), f"{site} {name} shape {values.shape}")
    require(np.issubdtype(values.dtype, np.number) and np.all(np.isfinite(values)), f"{site} nonfinite {name}")
    return values


def forcing_values(directory: Path, expected: list[tuple[int, int, int, int]]) -> tuple[dict, dict]:
    records: dict[tuple[int, int, int, int], list[tuple]] = {}
    attrs: dict[str, dict] = {}
    previous: tuple | None = None
    for name in MONTHS:
        path = directory / name
        with Dataset(str(path), "r") as ds:
            _, times = old._time_vector(ds, path)
            vectors = {}
            for var in FORCING:
                values, metadata = old._forcing_vector(ds, var, len(times), path)
                require(var not in attrs or attrs[var] == metadata, f"forcing attributes drift: {path} {var}")
                attrs[var] = metadata
                vectors[var] = values
            for j, t in enumerate(times):
                full = (int(t.year), int(t.month), int(t.day), int(t.hour), int(t.minute), int(t.second))
                require(previous is None or full > previous, f"forcing timestamps not strictly increasing: {path}")
                previous = full
                if (full[1], full[2]) == (2, 29):
                    continue
                key = full[:4]
                records.setdefault(key, []).append(tuple(float(vectors[var][j]) for var in FORCING))
    full_keys = cftime.num2date(np.arange(7 * 365 * 24), "hours since 2018-01-01 00:00:00", calendar="noleap")
    required_full = {(int(t.year), int(t.month), int(t.day), int(t.hour)) for t in full_keys}
    require(set(records) == required_full, "complete 2018-2024 forcing history missing or extra")
    require(all(len(v) in (1, 2) for v in records.values()), "forcing has unsupported hourly record count")
    require(set(expected).issubset(records), "ELM axis extends outside forcing history")
    result = {var: np.asarray([np.mean([row[k] for row in records[key]])
                               for key in expected], dtype=np.float64)
              for k, var in enumerate(FORCING)}
    return result, attrs


def write_site(path: Path, site: str, case: object, matrix: np.ndarray, spinup: Path,
               surface: Path, forcing_dir: Path, names: list[str]) -> dict:
    require(list(getattr(case, "ensemble_parms", [])) == names, f"{site} pickle parameter order")
    samples = old.normalize_member_parameter_matrix(case, len(names))
    require(np.array_equal(samples, matrix), f"{site} pickle parameters differ from PPE2 matrix")
    require(not getattr(case, "site", "") or str(case.site) == site, f"{site} pickle site mismatch")
    require(str(getattr(case, "postproc_freq", "")).lower() == "hourly" and
            {"GPP", "SR"}.issubset(set(getattr(case, "postproc_vars", []))),
            f"{site} pickle hourly GPP/SR postprocess configuration mismatch")
    taxis, origin, keys, window = flux_axis(case, site)
    hours = len(taxis)
    flux = {name: flux_array(case, site, name, hours) for name in ("GPP", "SR")}
    forcing, attrs = forcing_values(forcing_dir, keys)
    cn = old.load_spinup(spinup)
    surface_values, surface_attrs = old.load_surface(surface)
    path.parent.mkdir(parents=True, exist_ok=True)
    with Dataset(str(path), "w", format="NETCDF4") as ds:
        ds.schema = "three-stage-surrogate-input-v2"
        ds.site = site
        ds.calendar_alignment = "ELM no-leap hourly axis, forcing matched by exact hourly timestamp; original forcing files retained"
        ds.time_mode = "legacy-ppe2-shifted"
        ds.taxis_label_offset_hours = 1
        ds.time_provenance = "06D-A enriched pickle values preserve native PPE2 order; taxis label is one hour after physical interval start"
        ds.member_mapping = "pickle output column ens_num-1 corresponds to g%05d; model_ELM/postprocess.py"
        ds.flux_unit_provenance = "OLMT hourly GPP/SR postprocess: gC/m^2/s multiplied by 86400 to gC/m^2/day; raw ELM history files not transferred"
        ds.createDimension("member", 1024)
        ds.createDimension("time", hours)
        mem = ds.createVariable("member", "i4", ("member",))
        mem[:] = np.arange(1, 1025, dtype=np.int32)
        tm = ds.createVariable("time", "i4", ("time",))
        tm[:] = np.arange(hours, dtype=np.int32)
        tm.units, tm.calendar = f"hours since {origin}", "noleap"
        for name in FORCING:
            var = ds.createVariable(name, "f8", ("time",), zlib=True, complevel=4, shuffle=True)
            var[:] = forcing[name]
            old._copy_attrs(var, attrs[name])
            var.temporal_aggregation = "arithmetic mean of one or two source records per hour"
        for name in SURFACE:
            var = ds.createVariable(name, "f8")
            var.assignValue(surface_values[name])
            old._copy_attrs(var, surface_attrs[name])
        for name, values, units in (("TOTSOMC", cn[0], "gC/m^2"), ("TOTSOMN", cn[1], "gN/m^2")):
            var = ds.createVariable(name, values.dtype, ("member",), zlib=True, complevel=4, shuffle=True)
            var[:] = values
            var.units = units
            var.target_definition = "soil1-soil4 full-profile integral over 10 active decomposition layers"
        for name in ("GPP", "SR"):
            raw = flux[name]
            var = ds.createVariable(name, raw.dtype, ("member", "time"), zlib=True,
                                    complevel=4, shuffle=True, chunksizes=(1, min(8760, hours)))
            for j in range(1024):
                var[j, :] = raw[:, j] if raw.shape[0] == hours else raw[j, :]
            var.units = "gC/m^2/day"
            var.target_definition = f"ELM hourly {name}"
            var.source_unit_contract = "OLMT postprocess carbon flux conversion from gC/m^2/s with factor 86400"
    return {"site": site, "origin": origin.replace(" ", "T"), "hour_count": hours,
            "model_window": list(window), "model_hours": window[1] - window[0],
            "member_count": 1024, "flux_shape": {k: list(v.shape) for k, v in flux.items()},
            "member_mapping": "postprocess.py output[:,ens_num-1] = values_out"}


def convert(config: dict, attempt: int) -> None:
    check_config(config)
    names, matrix, metadata = parameters(config)
    root = Path(config["source_root"])
    run = Path(config["run_root"])
    source = run / "runs" / "conversion" / f"attempt_{attempt}" / "source"
    require(not source.exists(), f"conversion source exists: {source}")
    source.mkdir(parents=True)
    common = {name: identity(root / "params" / name) for name in PARAMS}
    old.write_parameters(source / "common/parameters_v1.nc", names, matrix,
                         {k: v["sha256"] for k, v in common.items()})
    (source / "params").mkdir()
    shutil.copyfile(root / "params/sobol18_1024_names.txt", source / "params/names.txt")
    metadata["dataset_id"] = "NEON_ppe2_vertc_efc_l3s3"
    save(source / "manifests/sources/common_v1.json", {
        "schema": "three-stage-source-manifest-v2", "dataset_id": "NEON_ppe2_vertc_efc_l3s3",
        "efc_treatment": "fixed_LITR3_SOIL3_decomposition", "adjustment_years": 50,
        "equilibrium_claim": False,
        "fixture_only": False, "parameter_names": names, "sampling_metadata": metadata,
        "sources": common, "member_mapping": "sample row 0 = g00001; sample row 1023 = g01024"})
    prior = json.loads(Path(config["native_ppe2_split"]).read_text())
    require(digest(Path(config["native_ppe2_split"])) == config["native_ppe2_split_sha256"],
            "native PPE2 split identity changed")
    require(prior["development_count"] == 819 and prior["fixed_test_count"] == 205, "native PPE2 split count drift")
    require(set(prior["development_member_ids_ranked"] + prior["fixed_test_member_ids_ranked"]) ==
            {f"g{i:05d}" for i in range(1, 1025)}, "native PPE2 split membership drift")
    prior.update({"schema": "three-stage-surrogate-member-split-v2", "dataset_id": "NEON_ppe2_vertc_efc_l3s3",
                  "parameter_matrix_sha256": common["sobol18_1024.txt"]["sha256"],
                  "native_ppe2_assignment_sha256": config["native_ppe2_split_sha256"]})
    save(source / "splits/member_split.json", prior)
    windows = {}
    for site in SITES:
        paths = sources(config, site)
        site_sources = {k: identity(paths[k]) for k in ("transient", "spinup", "terminal_members", "surface", "config")}
        require(site_sources["transient"]["sha256"] == config["expected_pickle_sha256"][site],
                f"{site} transferred 06D-A pickle SHA mismatch")
        require(site_sources["spinup"]["sha256"] == config["expected_spinup_sha256"][site],
                f"{site} transferred 06D terminal C/N SHA mismatch")
        native_sources = json.loads(Path(config["native_site_source_manifests"][site]).read_text())
        require(site_sources["surface"]["sha256"] == native_sources["sources"]["surface"]["sha256"],
                f"{site} Puma surface identity changed")
        native_forcing = {Path(row["origin_path"]).name: row["sha256"]
                          for row in native_sources["raw_forcing_sources"]}
        require(set(native_forcing) == set(MONTHS), f"{site} native forcing inventory changed")
        raw_rel = [f"forcing_raw/{site}/{name}" for name in MONTHS]
        raw_records = []
        for name, rel in zip(MONTHS, raw_rel):
            original = paths["forcing"] / name
            record = identity(original)
            require(record["sha256"] == native_forcing[name], f"{site} Puma meteorology changed: {name}")
            raw_records.append(record)
            target = source / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(original, target)
            require(target.stat().st_size == record["size_bytes"] and digest(target) == record["sha256"],
                    f"raw forcing copy mismatch: {target}")
        with paths["transient"].open("rb") as stream:
            case = pickle.load(stream)
        result = write_site(source / "sites" / site / "input_data_v1.nc", site, case,
                            matrix, paths["spinup"], paths["surface"], paths["forcing"], names)
        windows[site] = result
        auxiliary = source / "auxiliary" / f"{site}_spinup_preprocessing.nc"
        auxiliary.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(paths["spinup"], auxiliary)
        require(digest(auxiliary) == site_sources["spinup"]["sha256"], f"{site} auxiliary copy mismatch")
        site_sources["spinup_preprocessing"] = {
            "path": f"auxiliary/{site}_spinup_preprocessing.nc",
            "origin_path": str(paths["spinup"]), "size_bytes": auxiliary.stat().st_size,
            "sha256": digest(auxiliary)}
        save(source / "manifests/sources" / f"{site}_v1.json", {
            "schema": "three-stage-source-manifest-v2", "site": site, "dataset_id": "NEON_ppe2_vertc_efc_l3s3",
            "efc_treatment": "fixed_LITR3_SOIL3_decomposition", "adjustment_years": 50,
            "equilibrium_claim": False,
            "sources": site_sources, "raw_forcing_files": raw_rel,
            "raw_forcing_sources": raw_records, "resolved_time": result,
            "time_mode": config["time_mode"],
            "taxis_label_offset_hours": config["taxis_label_offset_hours"],
            "pickle_reconstruction_commit": config["efc_source_commit"],
            "flux_unit_provenance": {
                "input_units": "gC/m^2/s", "stored_units": "gC/m^2/day", "factor": 86400,
                "postprocessing_frequency": "hourly",
                "repository_code": ["model_ELM/postprocess.py", "manage_postproc.py", "model_ELM/set_histvars.py"],
                "raw_history_files_transferred": False,
                "historical_contract": "Iter001 GPP/SR postprocessed units gC/m^2/day"}})
        save(run / "evidence" / f"{site}_conversion.json", result)
        del case
        gc.collect()
        require(sum(p.stat().st_size for p in source.rglob("*" ) if p.is_file()) <=
                config["conversion_scratch_cap_bytes"], "conversion scratch cap")
    save(run / "evidence" / "site_windows.json", {
        "schema": "three-stage-ppe2-windows-v1", "dataset_id": "NEON_ppe2_vertc_efc_l3s3",
        "time_mode": config["time_mode"], "taxis_label_offset_hours": config["taxis_label_offset_hours"],
        "sites": windows})
    save(run / "manifests" / "conversion_source.json", {
        "schema": "three-stage-ppe2-conversion-v1", "source_root": str(source),
        "parameter_matrix_sha256": common["sobol18_1024.txt"]["sha256"],
        "sites": windows, "source_bytes": sum(p.stat().st_size for p in source.rglob("*") if p.is_file())})
    print(f"ITER025_CONVERT_OK sites={','.join(SITES)} hours=" +
          ",".join(f"{s}:{windows[s]['hour_count']}" for s in SITES), flush=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("preflight", "convert"))
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--attempt", type=int, default=1)
    args = parser.parse_args()
    config = json.loads(args.config.read_text())
    require(1 <= args.attempt <= 3, "attempt outside approved cap")
    check_config(config)
    if args.mode == "preflight":
        names, matrix, metadata = parameters(config)
        require(len(names) == 18 and matrix.shape == (1024, 18) and metadata["n_samples"] == 1024,
                "preflight parameters invalid")
        save(Path(config["run_root"]) / "runs/preflight" / f"attempt_{args.attempt}" /
             "preflight_report.json", {
                 "schema": "three-stage-iter025-input-preflight-v1", "result": "pass",
                 "dataset_id": "NEON_ppe2_vertc_efc_l3s3", "sites": list(SITES),
                 "parameter_count": 18, "member_count": 1024,
                 "plan_sha256": config["plan_sha256"],
                 "production_summary_sha256": config["production_summary_sha256"],
                 "time_mode": config["time_mode"],
                 "taxis_label_offset_hours": config["taxis_label_offset_hours"],
                 "substantive_work_performed": False})
        print("ITER025_PREFLIGHT_OK sites=ABBY,JERC,OSBS,SOAP members=1024 qos=qual_qos_chopinsong", flush=True)
    else:
        convert(config, args.attempt)


if __name__ == "__main__":
    main()
