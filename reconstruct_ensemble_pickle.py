#!/usr/bin/env python3
"""Rebuild a trusted OLMT historical aggregate from accepted member products.

This opt-in tool never launches ELM or extracts new per-variable files. The
caller supplies the completed metadata-only manager pickle and the accepted
ordered inventory. Outputs are fresh staged files, never canonical replacements.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import pickle
import re
import resource
import tempfile
import time
from pathlib import Path

import model_ELM  # noqa: F401 - register the trusted ELMcase class
import numpy as np
from cftime import DatetimeNoLeap
from netCDF4 import Dataset, date2num
from model_ELM.branch_ensemble import validate_hourly_product


MEMBER = re.compile(r"g[0-9]{5}$")
FLUX_UNITS = {"gC/m^2/s", "gN/m^2/s", "gP/m^2/s"}


def require(ok: bool, message: str) -> None:
    if not ok:
        raise ValueError(message)


def sha256(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def safe_file(path: Path) -> None:
    require(path.is_absolute() and path.is_file(), f"missing absolute source: {path}")
    require(not path.is_symlink() and path.resolve(strict=True) == path,
            f"symlink or noncanonical source: {path}")


def load_inventory(path: Path, case: object) -> list[dict]:
    safe_file(path)
    site = str(case.casename).split("_", 1)[0]
    selected = list(getattr(case, "selected_members", []))
    require(selected and len(set(selected)) == len(selected), "invalid case selection")
    require(all(type(n) is int and 1 <= n <= int(case.nsamples) for n in selected),
            "invalid selected member number")
    ids = [f"g{n:05d}" for n in selected]
    require(list(getattr(case, "output_member_ids", [])) == ids,
            "pickle output member labels differ from original selection")
    require(list(getattr(case, "output_sample_rows", [])) == selected,
            "pickle output sample rows differ from original selection")
    require(len(getattr(case, "samples", [])) == len(case.ensemble_parms),
            "sample parameter axis mismatch")
    require(np.shape(case.samples)[1] == int(case.nsamples), "sample member axis mismatch")
    vars_expected = list(case.postproc_vars)
    require(vars_expected and len(set(vars_expected)) == len(vars_expected) and
            all(re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", v) and "_pft" not in v for v in vars_expected),
            "only unique direct h1 variables are supported")
    records = {}
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            require(bool(line.strip()), "blank inventory line")
            row = json.loads(line)
            mid = row.get("member_id")
            require(isinstance(mid, str) and MEMBER.fullmatch(mid) and mid not in records,
                    "duplicate or malformed inventory member")
            require(row.get("accepted") is True and row.get("site") == site and
                    row.get("sample_row") == int(mid[1:]), f"inventory identity mismatch: {mid}")
            require(mid in ids, f"extra inventory member: {mid}")
            rundir = Path(case.runroot) / "UQ" / case.casename / mid
            require(Path(row.get("historical_run_dir", "")) == rundir and
                    rundir.is_dir() and not rundir.is_symlink() and
                    rundir.resolve(strict=True) == rundir,
                    f"run directory identity mismatch: {mid}")
            products = row.get("historical_products")
            require(isinstance(products, dict) and set(products) == set(vars_expected),
                    f"historical product keys mismatch: {mid}")
            for var in vars_expected:
                record = products[var]
                require(isinstance(record, dict) and
                        Path(record.get("path", "")) == rundir / f"{var}.nc",
                        f"historical path mismatch: {mid} {var}")
                safe_file(rundir / f"{var}.nc")
            records[mid] = row
    require(set(records) == set(ids), "incomplete inventory population")
    return [records[mid] for mid in ids]


def legacy_series(variable, name: str, time_slice=slice(None)):
    """Match legacy postprocess() selection, then native-dtype multiplication."""
    units = getattr(variable, "units", None)
    require(isinstance(units, str), f"missing units: {name}")
    factor = 24 * 3600 if units in FLUX_UNITS or units == "mm/s" else 1.0
    dims = tuple(variable.dimensions)
    require(dims and dims[0] == "time" and len(dims) in (2, 3, 4),
            f"unsupported direct variable axes: {name} {dims}")
    require(variable.shape[-1] == 1, f"ambiguous grid axis: {name} {dims}")
    if len(dims) == 4:
        require(variable.shape[1] > 0 and variable.shape[2] == 1,
                f"ambiguous 4D axes: {name} {dims}")
    elif len(dims) == 3:
        require(variable.shape[1] > 0, f"empty vertical axis: {name}")
    source = variable[(time_slice,) + (0,) * (len(dims) - 1)]
    require(not np.ma.getmaskarray(source).any(), f"selected fill/mask: {name}")
    require(np.isfinite(np.asarray(source)).all(), f"selected nonfinite input: {name}")
    # Legacy postprocess.py multiplies the native selected data before its
    # manager converts the result to float64. Keep factor's original type.
    native = source * factor
    require(not np.ma.getmaskarray(native).any(), f"selected masked output: {name}")
    values = np.asarray(native, dtype=float)
    require(values.ndim == 1 and np.isfinite(values).all(), f"invalid output: {name}")
    new_units = (units[:-1] + "day" if units in FLUX_UNITS else
                 "mm/day" if units == "mm/s" else units)
    return values, {"source_units": units, "aggregate_units": new_units,
                    "factor": factor, "source_dtype": str(variable.dtype),
                    "dimensions": dims, "shape": list(variable.shape),
                    "selected_indices_after_time": [0] * (len(dims) - 1)}


def legacy_early_member(row: dict, case: object):
    """Verify and read the native pre-window hour retained by the EFC run."""
    year = int(case.postproc_startyear)
    rundir = Path(row["historical_run_dir"])
    path = rundir / f"{case.casename}.elm.h1.{year:04d}-01-01-00000.nc"
    safe_file(path)
    values = {}
    info = {}
    bridge_native = {}
    with Dataset(path, "r") as nc:
        require(getattr(nc, "case", None) == case.casename,
                f"native first-hour case mismatch: {path}")
        require("time" in nc.variables and "time_bounds" in nc.variables,
                f"native first-hour clock missing: {path}")
        time = nc["time"]
        require(str(time.calendar).lower() in ("noleap", "365_day"),
                f"native first-hour calendar mismatch: {path}")
        units = str(time.units)
        kind = units.lower().split(" since ", 1)[0]
        require(kind in ("days", "hours", "seconds"),
                f"native first-hour CF units unsupported: {path}")
        hour = {"days": 1.0 / 24.0, "hours": 1.0, "seconds": 3600.0}[kind]
        origin = float(date2num(DatetimeNoLeap(year, 1, 1), units, calendar="noleap"))
        bounds = np.ma.filled(np.ma.asarray(nc["time_bounds"][:2], dtype=float), np.nan)
        stamps = np.ma.filled(np.ma.asarray(time[:2]), np.nan)
        expected = np.asarray([[origin-hour, origin], [origin, origin+hour]])
        atol = 1e-6 * 24 * hour
        require(bounds.shape == (2, 2) and np.isfinite(bounds).all() and
                stamps.shape == (2,) and np.isfinite(stamps).all() and
                np.all(np.abs(bounds-expected) <= atol) and
                np.array_equal(stamps, bounds[:, 1].astype(stamps.dtype)),
                f"native pre-window hour or bridge invalid: {path}")
        for name in case.postproc_vars:
            require(name in nc.variables, f"native first-hour variable missing: {path} {name}")
            series, meta = legacy_series(nc[name], name, slice(0, 2))
            require(len(series) == 2, f"native first-hour values incomplete: {path} {name}")
            values[name] = series
            info[name] = meta
            bridge_native[name] = np.asarray(
                nc[name][(1,) + (0,) * (nc[name].ndim - 1)]).item()
    stat = path.stat()
    return values, info, bridge_native, bounds[1], {
        "path": str(path), "bytes": stat.st_size, "mtime_ns": stat.st_mtime_ns}


def reconstruct(args) -> dict:
    started = time.monotonic()
    input_path = Path(args.input_pickle)
    inventory_path = Path(args.member_inventory)
    probe_ids = [x.strip() for x in getattr(args, "probe_members", "").split(",") if x.strip()]
    time_mode = getattr(args, "time_mode", "physical")
    require(time_mode in ("physical", "legacy-ppe2-shifted"), "unsupported time mode")
    output_path = Path(args.output_pickle) if args.output_pickle else None
    report_path = Path(args.report)
    safe_file(input_path)
    require(bool(probe_ids) != bool(output_path),
            "choose either probe members or a fresh output pickle")
    if output_path is not None:
        require(not output_path.exists() and not output_path.is_symlink(),
                "candidate already exists")
        require(output_path.parent.is_dir() and
                output_path.parent.resolve(strict=True) == output_path.parent,
                "fresh canonical candidate parent required")
    require(not report_path.exists() and not report_path.is_symlink(),
            "report already exists")
    require(report_path.parent.is_dir() and
            report_path.parent.resolve(strict=True) == report_path.parent,
            "fresh report parent required")
    require(args.unit_mode == "legacy-ppe2", "unsupported unit mode")
    baseline_hash = sha256(input_path)
    inventory_hash = sha256(inventory_path)
    if getattr(args, "input_sha256", None):
        require(baseline_hash == args.input_sha256.lower(), "input pickle authority hash mismatch")
    if getattr(args, "inventory_sha256", None):
        require(inventory_hash == args.inventory_sha256.lower(), "inventory authority hash mismatch")
    with input_path.open("rb") as stream:
        case = pickle.load(stream)  # trusted, explicit campaign-produced input only
    require(str(case.casename) + ".pkl" == input_path.name,
            "input pickle/case identity mismatch")
    require(not case.output, "input pickle already has aggregate output")
    require(case.postproc_freq == "hourly" and
            getattr(case, "strict_member_paths", False),
            "only strict hourly historical cases supported")
    require(int(case.postproc_startyear) == args.startyear and
            int(case.postproc_endyear) == args.endyear and
            args.endyear >= args.startyear,
            "CLI window differs from trusted pickle")
    rows = load_inventory(inventory_path, case)
    if probe_ids:
        require(len(set(probe_ids)) == len(probe_ids) and
                set(probe_ids).issubset({r["member_id"] for r in rows}),
                "probe members must be distinct original selected IDs")
        rows = [r for r in rows if r["member_id"] in set(probe_ids)]
    ntime = (args.endyear - args.startyear + 1) * 365 * 24
    variables = list(case.postproc_vars)
    result = {var: np.empty((ntime, len(rows)), dtype=np.float64) for var in variables}
    result["taxis"] = args.startyear + np.arange(ntime, dtype=np.float64) / 8760.0
    semantics = {}
    reference_bounds = None
    early_sources = []
    for column, row in enumerate(rows):
        if time_mode == "legacy-ppe2-shifted":
            early, early_info, bridge_native, bridge_bounds, early_source = legacy_early_member(row, case)
            early_sources.append({"member_id": row["member_id"], **early_source})
        for name in variables:
            product = row["historical_products"][name]
            require(product.get("physical_hours") == ntime,
                    f"inventory physical hour count: {row['member_id']} {name}")
            path = Path(product["path"])
            safe_file(path)
            with Dataset(path, "r") as nc:
                require(name in nc.variables and set(nc.variables).issuperset(
                    {"time", "time_bounds"}), f"missing product field: {path}")
                bounds = validate_hourly_product(nc, name, args.startyear, args.endyear)
                if reference_bounds is None:
                    reference_bounds = bounds
                else:
                    require(np.array_equal(bounds, reference_bounds),
                            f"different physical axis: {row['member_id']} {name}")
                variable = nc[name]
                require(list(variable.shape) == product.get("shape") and
                        getattr(variable, "units", None) == product.get("units"),
                        f"inventory field metadata mismatch: {row['member_id']} {name}")
                values, info = legacy_series(variable, name)
                if time_mode == "legacy-ppe2-shifted":
                    native_meta = early_info[name]
                    require(np.array_equal(bounds[0], bridge_bounds) and
                            info["source_units"] == native_meta["source_units"] and
                            info["source_dtype"] == native_meta["source_dtype"] and
                            info["dimensions"] == native_meta["dimensions"] and
                            info["shape"][1:] == native_meta["shape"][1:] and
                            info["factor"] == native_meta["factor"],
                            f"native/accepted first-hour bridge metadata mismatch: {row['member_id']} {name}")
                    first_native = variable[(0,) + (0,) * (variable.ndim - 1)]
                    require(not np.ma.is_masked(first_native) and
                            np.asarray(first_native).item() == bridge_native[name],
                            f"native/accepted first-hour bridge value mismatch: {row['member_id']} {name}")
                require(len(values) == ntime,
                        f"selected value count mismatch: {row['member_id']} {name}")
                if name in semantics:
                    require(semantics[name] == info,
                            f"inconsistent units or axes: {row['member_id']} {name}")
                else:
                    semantics[name] = info
                if time_mode == "legacy-ppe2-shifted":
                    result[name][0, column] = early[name][0]
                    result[name][1:, column] = values[:-1]
                else:
                    result[name][:, column] = values
    require(sha256(input_path) == baseline_hash and sha256(inventory_path) == inventory_hash,
            "input changed during reconstruction")
    if probe_ids:
        report = {"schema": "olmt-legacy-ppe2-probe-v1", "case": case.casename,
                  "time_mode": time_mode, "taxis_label_offset_hours":
                  1 if time_mode == "legacy-ppe2-shifted" else 0,
                  "early_sources": early_sources,
                  "input_pickle": str(input_path), "input_sha256": baseline_hash,
                  "inventory": str(inventory_path), "inventory_sha256": inventory_hash,
                  "members": len(rows), "member_ids": [r["member_id"] for r in rows],
                  "sample_rows": [r["sample_row"] for r in rows],
                  "hours": ntime, "variables": semantics,
                  "probes": {name: {r["member_id"]: [float(result[name][0, col]),
                             float(result[name][720, col]), float(result[name][-1, col])]
                             for col, r in enumerate(rows)} for name in variables},
                  "taxis_first_last": [float(result["taxis"][0]), float(result["taxis"][-1])],
                  "elapsed_seconds": time.monotonic() - started,
                  "maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
        with report_path.open("x", encoding="utf-8") as stream:
            json.dump(report, stream, indent=2, sort_keys=True, allow_nan=False)
            stream.write("\n")
        return report
    case.output = result
    temp_name = None
    try:
        with tempfile.NamedTemporaryFile(mode="wb", prefix=f".{output_path.name}.",
                                         dir=output_path.parent, delete=False) as stream:
            temp_name = stream.name
            pickle.dump(case, stream, protocol=4)
            stream.flush()
            os.fsync(stream.fileno())
        require(not output_path.exists(), "candidate appeared during serialization")
        os.link(temp_name, output_path)  # fail rather than overwrite a concurrent result
        os.unlink(temp_name)
        temp_name = None
        parent_fd = os.open(output_path.parent, os.O_DIRECTORY)
        try:
            os.fsync(parent_fd)
        finally:
            os.close(parent_fd)
    finally:
        if temp_name is not None:
            os.unlink(temp_name)
    report = {
        "schema": "olmt-legacy-ppe2-reconstruction-v1", "case": case.casename,
        "time_mode": time_mode, "taxis_label_offset_hours":
        1 if time_mode == "legacy-ppe2-shifted" else 0,
        "early_sources": early_sources,
        "input_pickle": str(input_path), "input_sha256": baseline_hash,
        "inventory": str(inventory_path), "inventory_sha256": inventory_hash,
        "candidate": str(output_path), "candidate_sha256": sha256(output_path),
        "pickle_protocol": 4,
        "candidate_bytes": output_path.stat().st_size,
        "members": len(rows), "member_ids": [r["member_id"] for r in rows],
        "sample_rows": [r["sample_row"] for r in rows],
        "hours": ntime, "variables": semantics, "taxis_first_last":
        [float(result["taxis"][0]), float(result["taxis"][-1])],
        "elapsed_seconds": time.monotonic() - started,
        "maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    }
    with report_path.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-pickle", required=True)
    parser.add_argument("--output-pickle")
    parser.add_argument("--probe-members", default="",
                        help="comma-separated original IDs; validate only these, write no pickle")
    parser.add_argument("--member-inventory", required=True)
    parser.add_argument("--input-sha256", help="expected trusted input pickle SHA-256")
    parser.add_argument("--inventory-sha256", help="expected accepted inventory SHA-256")
    parser.add_argument("--startyear", type=int, required=True)
    parser.add_argument("--endyear", type=int, required=True)
    parser.add_argument("--unit-mode", choices=("legacy-ppe2",), required=True)
    parser.add_argument("--time-mode", choices=("physical", "legacy-ppe2-shifted"),
                        default="physical", help="explicit source-hour ordering; legacy mode uses native pre-window hour and omits accepted last hour")
    parser.add_argument("--report", required=True)
    args = parser.parse_args()
    report = reconstruct(args)
    fields = ["case", "members", "hours", "elapsed_seconds", "maxrss_kib"]
    if "candidate_sha256" in report:
        fields.extend(["candidate_bytes", "candidate_sha256"])
    print(json.dumps({key: report[key] for key in fields}, sort_keys=True))


if __name__ == "__main__":
    main()
