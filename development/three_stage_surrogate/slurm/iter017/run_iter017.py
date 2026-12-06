"""Bounded Iter017 preflight, PPE1 parity, and synthetic four-site fixture."""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Mapping

REPO_ROOT = Path("/xdisk/chopinsong/tianyihu/elm-olmt")
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import numpy as np
from netCDF4 import Dataset

from model_ELM.three_stage_data import CLIMATOLOGY_HOURS, require, sha256_file
from model_ELM.three_stage_general import (
    CampaignSnapshot, GPP_POLICY, OUTPUT_UNITS, SUPPORTED_PARAMETERS,
    _exact_int_array, _months, _origin, forcing_features,
    evaluate_chain, fit_direct_chain, load_general_release, plot_flux_diagnostics, prepare_snapshot,
    stage_release_envelope,
    validate_run_config,
)
from model_ELM.three_stage_spinup_release import MODEL_CONFIG as SPINUP_MODEL_CONFIG


def _json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _write(path: Path, payload: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(dict(payload), indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _general_cli(command: str, config_path: Path, output: Path) -> None:
    subprocess.run([sys.executable, "-m", "model_ELM.three_stage_general_cli", command,
                    "--config", str(config_path), "--output", str(output)], cwd=REPO_ROOT, check=True)


def _config(path: Path) -> dict[str, Any]:
    config = _json(path)
    require(config.get("schema") == "three-stage-iter017-config-v1", "Iter017 configuration schema invalid")
    require(config["repository_root"] == str(REPO_ROOT) and REPO_ROOT.resolve() == Path.cwd().resolve(), "execution repository identity invalid")
    require(sha256_file(REPO_ROOT / "development/three_stage_surrogate/PLAN.md") == config["plan_sha256"], "Iter017 plan identity mismatch")
    require(config["gpp_output_policy"] == GPP_POLICY, "Iter017 GPP gate mismatch")
    for key in ("fixed_test_fit_access", "production_ppe2_preparation", "production_refit", "robustness_campaign", "mcmc_run", "hyperparameter_search"):
        require(config[key] is False, f"prohibited Iter017 scope: {key}")
    for key, digest in config["dependencies"].items():
        source = Path(key)
        require(source.is_file() and sha256_file(source) == digest, f"Iter017 dependency missing/mismatch: {key}")
    return config


def preflight(config: Mapping[str, Any], output: Path) -> None:
    require(not output.exists(), "preflight output exists")
    output.mkdir(parents=True)
    snapshot = CampaignSnapshot(config["ppe1_snapshot_root"], verify_components=True)
    require(snapshot.snapshot_sha256 == config["ppe1_snapshot_sha256"], "PPE1 snapshot mismatch")
    require(sha256_file(snapshot.split_path) == config["ppe1_split_sha256"], "PPE1 split mismatch")
    require(snapshot.sites == ("ABBY", "JERC") and snapshot.member_count == 1024, "PPE1 population mismatch")
    require(snapshot.parameter_names == SUPPORTED_PARAMETERS, "PPE1 parameter order mismatch")
    ppe2 = _json(Path(config["ppe2_metadata_file"]))
    ppe2_names = tuple(Path(config["ppe2_names_file"]).read_text(encoding="utf-8").split())
    require(tuple(ppe2["parameter_names"]) == ppe2_names == SUPPORTED_PARAMETERS and int(ppe2["n_parameters"]) == 18, "PPE2 metadata/names mismatch")
    require(tuple(item["name"] for item in ppe2["transforms"]) == ppe2_names, "PPE2 transform order mismatch")
    parameter_rows = [line.split() for line in Path(config["ppe2_parmfile"]).read_text(encoding="utf-8").splitlines() if line.strip()]
    require(len(parameter_rows) == len(ppe2_names) and tuple(row[0] for row in parameter_rows) == ppe2_names, "PPE2 parameter file order/count mismatch")
    for row, transform in zip(parameter_rows, ppe2["transforms"]):
        require(len(row) == 4 and float(row[2]) == float(transform["lower"]) and float(row[3]) == float(transform["upper"]), "PPE2 parameter bounds mismatch")
    require(ppe2["transforms"][ppe2_names.index("k_s4")]["prior"] == "conditional_log_uniform_ks4", "PPE2 k_s4 support missing")
    report = {"schema": "three-stage-iter017-preflight-v1", "result": "pass", "training_performed": False,
              "production_ppe2_preparation": False, "snapshot_sha256": snapshot.snapshot_sha256,
              "global_split_sha256": sha256_file(snapshot.split_path),
              "sites": list(snapshot.sites), "member_count": snapshot.member_count,
              "parameter_names": list(snapshot.parameter_names), "feature_counts": {"spinup": 25, "gpp": 43, "sr": 44},
              "source_sha256": sha256_file(REPO_ROOT / "model_ELM/three_stage_general.py")}
    _write(output / "preflight_report.json", report)


def _comparison(reference: np.ndarray, candidate: np.ndarray) -> dict[str, Any]:
    a, b = np.asarray(reference, dtype=np.float64), np.asarray(candidate, dtype=np.float64)
    require(a.shape == b.shape and a.size > 0, "PPE1 comparison shape invalid")
    absolute = np.abs(a - b)
    valid = absolute <= 1e-6 + 1e-6 * np.abs(a)
    return {"count": int(a.size), "failed": int(np.count_nonzero(~valid)),
            "max_abs": float(absolute.max()),
            "max_rel_nonzero": float(np.max(absolute[np.abs(a) > 0] / np.abs(a[np.abs(a) > 0])) if np.any(a != 0) else 0.0)}


def parity(config: Mapping[str, Any], output: Path) -> None:
    require(not output.exists(), "parity output exists")
    output.mkdir(parents=True)
    snapshot = CampaignSnapshot(config["ppe1_snapshot_root"], verify_components=True)
    engine = load_general_release(
        snapshot.root, config["ppe1_artifact_root"],
        expected_snapshot_sha256=config["ppe1_snapshot_sha256"],
        expected_split_sha256=config["ppe1_split_sha256"],
        expected_manifest_sha256=config["ppe1_artifact_manifest_sha256"],
    )
    members = snapshot.fixed_test_ranked[:2]
    parameters = snapshot.parameters(members, allow_fixed_test=True)
    checks: dict[str, dict[str, Any]] = {}
    with Dataset(str(config["ppe1_fixed_test_predictions"]), "r") as stored:
        require(stored.schema == "three-stage-iter016-fixed-test-predictions-v1" and stored.partition == "fixed_test", "PPE1 oracle schema invalid")
        require(int(stored.contains_elm_targets) == 0 and int(stored.training_or_fitting) == 0, "PPE1 oracle scope invalid")
        require(tuple(str(value) for value in stored.variables["parameter_name"][:]) == snapshot.parameter_names, "PPE1 oracle parameter order invalid")
        require(tuple(str(value) for value in stored.variables["member_id"][:2]) == members, "PPE1 oracle member alignment invalid")
        require(np.array_equal(np.asarray(stored.variables["parameter"][:2], dtype=np.float64), parameters), "PPE1 oracle parameter values invalid")
        for site_index, site in enumerate(snapshot.sites):
            for start, end in ((0, 48), (720, 768)):
                raw, axis = snapshot.forcing(site, end)
                first = engine.predict(parameters, site=site, forcing=raw, time=axis, start=start, end=end, member_chunk=1)
                second = engine.predict(parameters, site=site, forcing=raw, time=axis, start=start, end=end, member_chunk=2)
                require(np.array_equal(first.gpp, np.maximum(first.gpp_raw, 0.0)), "PPE1 GPP gate parity failed")
                require(first.provenance["contains_elm_truth"] is False and first.provenance["training_or_fitting"] is False, "PPE1 target-free provenance failed")
                require(np.array_equal(first.time, np.arange(start, end)), "PPE1 time coordinate failed")
                for field, variable in (("totsomc", "TOTSOMC_predicted"), ("totsomn", "TOTSOMN_predicted"),
                                        ("gpp_raw", "GPP_raw"), ("gpp", "GPP_gated"), ("sr", "SR_predicted")):
                    expected = stored.variables[variable][site_index, :2] if field.startswith("totsom") else stored.variables[variable][site_index, :2, start:end]
                    require(str(stored.variables[variable].units) == OUTPUT_UNITS["GPP" if field in {"gpp_raw", "gpp"} else "SR" if field == "sr" else field.upper()], "PPE1 oracle units invalid")
                    label = f"{site}:{start}:{end}:{field}"
                    checks[label] = _comparison(expected, getattr(first, field))
                    checks[label + ":chunk"] = _comparison(getattr(first, field), getattr(second, field))
    require(all(row["failed"] == 0 for row in checks.values()), "PPE1 release prediction parity failed")
    parameters_path = output / "cli_parameters.json"
    _write(parameters_path, {"parameters": parameters.tolist()})
    raw, axis = snapshot.forcing("ABBY", 768)
    forcing_path = output / "cli_forcing.npz"
    np.savez_compressed(forcing_path, time=axis, **raw)
    cli_output = output / "cli_prediction.nc"
    subprocess.run([sys.executable, "-m", "model_ELM.three_stage_inference",
                    "--config", config["ppe1_prediction_profile"],
                    "--parameters-json", str(parameters_path), "--forcing-npz", str(forcing_path),
                    "--site", "ABBY", "--start", "720", "--end", "768",
                    "--member-chunk", "2", "--output", str(cli_output)], cwd=REPO_ROOT, check=True)
    with Dataset(str(cli_output), "r") as ds:
        require(ds.schema == "three-stage-coupled-prediction-output-v1" and int(ds.contains_elm_targets) == 0, "PPE1 production CLI scope invalid")
        with Dataset(str(config["ppe1_fixed_test_predictions"]), "r") as stored:
            for variable, reference in (("TOTSOMC", "TOTSOMC_predicted"), ("TOTSOMN", "TOTSOMN_predicted"),
                                        ("GPP_raw", "GPP_raw"), ("GPP", "GPP_gated"), ("SR", "SR_predicted")):
                expected = stored.variables[reference][0, :2] if variable.startswith("TOTSOM") else stored.variables[reference][0, :2, 720:768]
                checks[f"ABBY:720:768:{variable}:production_cli"] = _comparison(expected, ds.variables[variable][:])
    require(all(row["failed"] == 0 for row in checks.values()), "PPE1 production CLI parity failed")
    report = {"schema": "three-stage-iter017-ppe1-parity-v1", "result": "pass", "rtol": 1e-6, "atol": 1e-6,
              "snapshot_sha256": snapshot.snapshot_sha256, "split_sha256": sha256_file(snapshot.split_path),
              "artifact_manifest_sha256": config["ppe1_artifact_manifest_sha256"],
              "fixed_test_predictions_sha256": sha256_file(Path(config["ppe1_fixed_test_predictions"])),
              "members": list(members), "sites": list(snapshot.sites), "windows": [[0, 48], [720, 768]],
              "comparisons": checks, "production_cli_prediction_sha256": sha256_file(cli_output),
              "target_free": True, "gpp_gate_exact": True}
    _write(output / "parity_report.json", report)


def _parameter_rows(metadata: Mapping[str, Any]) -> np.ndarray:
    transforms = metadata["transforms"]
    lower = np.asarray([float(item["lower"]) for item in transforms])
    upper = np.asarray([float(item["upper"]) for item in transforms])
    fractions = np.linspace(0.25, 0.65, 8)
    rows = lower[None, :] + fractions[:, None] * (upper - lower)[None, :]
    rows[:, 16] = 20.0 + 8.0 * fractions
    rows[:, 17] = 44.0 + 4.0 * fractions
    require(np.all(rows[:, 6] <= rows[:, 5]) and np.all(rows[:, 17] >= rows[:, 16] + 0.5), "fixture parameter support invalid")
    return rows


def _make_fixture_source(config: Mapping[str, Any], root: Path) -> dict[str, int]:
    require(not root.exists(), "fixture source exists")
    root.mkdir(parents=True)
    metadata = _json(Path(config["ppe2_metadata_file"]))
    names = tuple(Path(config["ppe2_names_file"]).read_text(encoding="utf-8").split())
    require(names == SUPPORTED_PARAMETERS and tuple(metadata["parameter_names"]) == names, "fixture parameter metadata mismatch")
    parameter_rows = _parameter_rows(metadata)
    names_file = root / "params/names.txt"
    names_file.parent.mkdir(parents=True)
    shutil.copyfile(config["ppe2_names_file"], names_file)
    _write(root / "manifests/sources/common_v1.json", {"role": "common", "parameter_names": list(names), "sampling_metadata": metadata})
    members = [f"g{number:05d}" for number in range(1, 9)]
    _write(root / "splits/member_split.json", {
        "schema": "three-stage-surrogate-member-split-v2", "development_count": 6, "fixed_test_count": 2,
        "development_member_ids_ranked": members[:6], "fixed_test_member_ids_ranked": members[6:],
    })
    parameter_path = root / "common/parameters_v1.nc"
    parameter_path.parent.mkdir(parents=True)
    with Dataset(str(parameter_path), "w", format="NETCDF4") as ds:
        ds.parameter_order = ",".join(names)
        ds.createDimension("member", 8)
        ds.createVariable("member", "i4", ("member",))[:] = np.arange(1, 9, dtype=np.int32)
        for index, name in enumerate(names):
            ds.createVariable(name, "f8", ("member",))[:] = parameter_rows[:, index]
    sites = ("ABBY", "JERC", "OSBS", "SOAP")
    origins = ("2018-01-01", "2019-01-01", "2020-01-01", "2021-01-01")
    hours_by_site: dict[str, int] = {}
    for site_index, (site, origin) in enumerate(zip(sites, origins)):
        hours = CLIMATOLOGY_HOURS + (site_index + 2) * 24
        hours_by_site[site] = hours
        site_path = root / "sites" / site / "input_data_v1.nc"
        site_path.parent.mkdir(parents=True)
        axis = np.arange(hours, dtype=np.int64)
        hour = axis % 24
        year_phase = 2 * np.pi * (axis // 24 % 365) / 365
        forcing = {
            "PRECTmms": 0.0003 + 0.0001 * (1 + np.sin(year_phase + site_index)),
            "FSDS": 150 + 120 * np.maximum(np.sin(2 * np.pi * hour / 24), 0) + 15 * np.cos(year_phase),
            "FLDS": 280 + 12 * np.sin(year_phase),
            "TBOT": 280 + 7 * np.cos(year_phase) + 2 * np.sin(2 * np.pi * hour / 24),
            "RH": 55 + 15 * np.sin(year_phase),
            "WIND": 2.5 + 0.4 * np.cos(2 * np.pi * hour / 24),
            "PSRF": 94000 + 250 * np.sin(year_phase),
        }
        member = np.arange(8, dtype=np.float32)[:, None]
        gpp = 3.0 + 0.07 * member + 0.2 * site_index + 0.5 * np.sin(2 * np.pi * hour / 24)[None, :] + 0.2 * np.cos(year_phase)[None, :]
        sr = 1.5 + 0.03 * member + 0.1 * site_index + 0.15 * np.cos(2 * np.pi * hour / 24)[None, :]
        with Dataset(str(site_path), "w", format="NETCDF4") as ds:
            ds.site = site
            ds.createDimension("member", 8)
            ds.createDimension("time", hours)
            ds.createVariable("member", "i4", ("member",))[:] = np.arange(1, 9, dtype=np.int32)
            time_var = ds.createVariable("time", "i8", ("time",))
            time_var[:] = axis
            time_var.units = f"hours since {origin} 00:00:00"
            time_var.calendar = "noleap"
            for name, values in forcing.items():
                ds.createVariable(name, "f8", ("time",))[:] = values
            for name, value in (("PCT_SAND", 42.0 + site_index), ("PCT_CLAY", 21.0 + site_index), ("ORGANIC", 5.0 + 0.4 * site_index)):
                ds.createVariable(name, "f8")[...] = value
            for name, base, unit in (("TOTSOMC", 8000.0, "gC/m^2"), ("TOTSOMN", 600.0, "gN/m^2")):
                variable = ds.createVariable(name, "f8", ("member",))
                variable[:] = base + 20 * np.arange(8) + 15 * site_index
                variable.units = unit
                variable.target_definition = "soil1-soil4 full-profile integral over 10 active decomposition layers"
            for name, values in (("GPP", gpp), ("SR", sr)):
                variable = ds.createVariable(name, "f4", ("member", "time"), zlib=True, complevel=1)
                variable[:] = values.astype(np.float32)
                variable.units = "gC/m^2/day"
        aux = root / "auxiliary" / f"{site}_spinup_preprocessing.nc"
        aux.parent.mkdir(parents=True, exist_ok=True)
        with Dataset(str(aux), "w", format="NETCDF4") as ds:
            ds.createDimension("member", 8)
            ds.createVariable("member", "i4", ("member",))[:] = np.arange(1, 9, dtype=np.int32)
            ds.createVariable("TOTSOMC", "f8", ("member",))[:] = 8000 + 20 * np.arange(8) + 15 * site_index
            ds.createVariable("TOTSOMN", "f8", ("member",))[:] = 600 + 20 * np.arange(8) + 15 * site_index
        _write(root / "manifests/sources" / f"{site}_v1.json", {
            "role": "site", "site": site,
            "sources": {"spinup_preprocessing": {"path": f"auxiliary/{site}_spinup_preprocessing.nc",
                                                    "sha256": sha256_file(aux), "size_bytes": aux.stat().st_size}},
        })
    return hours_by_site


def _rejections(snapshot: CampaignSnapshot, engine: Any, config: Mapping[str, Any], scratch_root: Path) -> list[str]:
    passed = []
    valid = snapshot.parameters(snapshot.development_ranked[:1])
    def with_value(index: int, value: float) -> np.ndarray:
        altered = valid.copy()
        altered[0, index] = value
        return snapshot.validate_parameters(altered)
    cases = {
        "wrong_parameter_count": lambda: snapshot.validate_parameters(valid[:, :-1]),
        "invalid_cn_gap": lambda: snapshot.validate_parameters(np.where(np.arange(18)[None, :] == 16, 40.0,
            np.where(np.arange(18)[None, :] == 17, 40.0, valid))),
        "invalid_cn_livewood_cap": lambda: with_value(17, 50.0),
        "invalid_ks4_support": lambda: snapshot.validate_parameters(np.where(np.arange(18)[None, :] == 6, valid[:, 5:6] + 0.000001, valid)),
        "fractional_member_coordinate": lambda: _exact_int_array(np.asarray([1.5]), "test member"),
        "fractional_time_coordinate": lambda: _exact_int_array(np.asarray([0.0, 1.5]), "test time"),
        "fixed_test_fit_member": lambda: snapshot.member_ids(snapshot.fixed_test_ranked),
        "fixed_test_in_training_split": lambda: validate_run_config({**config["run_config"],
            "train_member_ids": [*snapshot.development_ranked[:3], snapshot.fixed_test_ranked[0]]}, snapshot),
        "unsupported_repetition_count": lambda: validate_run_config({**config["run_config"], "repetition_count": 20}, snapshot),
        "fractional_train_count": lambda: validate_run_config({**config["run_config"], "train_count": 4.5}, snapshot),
        "fractional_site_window": lambda: validate_run_config({**config["run_config"], "site_windows":
            {**config["run_config"]["site_windows"], "ABBY": [CLIMATOLOGY_HOURS + 0.5, CLIMATOLOGY_HOURS + 48]}}, snapshot),
        "unsafe_release_name": lambda: validate_run_config({**config["run_config"], "release_name": "release_../bad"}, snapshot),
        "mismatched_release_envelope": lambda: stage_release_envelope(snapshot, Path(config["artifact_directory"]),
            scratch_root.parent / "bad_release_name", release_name="release_fixture_9999", fixture_only=True),
        "wrong_snapshot_identity": lambda: load_general_release(snapshot.root, Path(config["artifact_directory"]), expected_snapshot_sha256="0" * 64,
                                                                  expected_split_sha256=sha256_file(snapshot.split_path), expected_manifest_sha256=config["artifact_manifest_sha256"]),
    }
    for label, call in cases.items():
        try:
            call()
        except (ValueError, KeyError):
            passed.append(label)
        else:
            raise RuntimeError(f"invalid input accepted: {label}")
    raw, axis = snapshot.forcing("ABBY", CLIMATOLOGY_HOURS + 48)
    for label, kwargs in (("unsupported_site", {"site": "YELL"}), ("invalid_time", {"time": axis[:-1]}),
                          ("fractional_inference_time", {"time": np.where(np.arange(axis.size) == 1, 1.5, axis)}),
                          ("invalid_chunk", {"member_chunk": 0})):
        options = dict(site="ABBY", forcing=raw, time=axis, start=CLIMATOLOGY_HOURS, end=CLIMATOLOGY_HOURS + 48, member_chunk=1)
        options.update(kwargs)
        try:
            engine.predict(valid, **options)
        except ValueError:
            passed.append(label)
        else:
            raise RuntimeError(f"invalid inference accepted: {label}")
    require(not scratch_root.exists(), "negative-case scratch exists")
    shutil.copytree(snapshot.root, scratch_root)
    try:
        names_path = scratch_root / "params/names.txt"
        original_names = names_path.read_text(encoding="utf-8")
        swapped = original_names.split()
        swapped[0], swapped[1] = swapped[1], swapped[0]
        names_path.write_text(" ".join(swapped) + "\n", encoding="utf-8")
        try:
            CampaignSnapshot(scratch_root, verify_components=False)
        except ValueError:
            passed.append("parameter_order_mismatch")
        else:
            raise RuntimeError("swapped parameter names accepted")
        names_path.write_text(original_names, encoding="utf-8")
        site_path = scratch_root / "sites/ABBY/input_data_v1.nc"
        with Dataset(str(site_path), "r+") as ds:
            ds.variables["member"][0] = 99
        try:
            CampaignSnapshot(scratch_root, verify_components=False)
        except ValueError:
            passed.append("site_member_mapping_mismatch")
        else:
            raise RuntimeError("site/member misalignment accepted")
        with Dataset(str(site_path), "r+") as ds:
            ds.variables["member"][0] = 1
            ds.variables["time"][1] = 3
        try:
            CampaignSnapshot(scratch_root, verify_components=False)
        except ValueError:
            passed.append("site_time_axis_mismatch")
        else:
            raise RuntimeError("site time discontinuity accepted")
        with Dataset(str(site_path), "r+") as ds:
            ds.variables["time"][1] = 1
        split_path = scratch_root / "splits/member_split.json"
        split = _json(split_path)
        split["fixed_test_member_ids_ranked"][0] = split["development_member_ids_ranked"][0]
        _write(split_path, split)
        try:
            CampaignSnapshot(scratch_root, verify_components=False)
        except ValueError:
            passed.append("development_fixed_test_overlap")
        else:
            raise RuntimeError("overlapping development/fixed-test split accepted")
    finally:
        shutil.rmtree(scratch_root)
    return passed


def _non_january_calendar_check() -> bool:
    origin, origin_day, origin_hour = _origin("hours since 2021-07-01 00:00:00")
    require(origin == "2021-07-01T00:00:00" and origin_day == 181 and origin_hour == 0, "non-January origin parse invalid")
    require(np.all(_months(origin_day, origin_hour, 24) == 7), "non-January climatology month invalid")
    raw = {name: np.ones(24, dtype=np.float64) for name in ("PRECTmms", "FSDS", "FLDS", "TBOT", "RH", "WIND", "PSRF")}
    features = forcing_features(raw, np.arange(24), origin_day=origin_day, origin_hour=origin_hour)
    require(np.isclose(features[0, 9], np.sin(2 * np.pi * 181 / 365)) and
            np.isclose(features[0, 10], np.cos(2 * np.pi * 181 / 365)), "non-January seasonal phase invalid")
    return True


def fixture(config: Mapping[str, Any], output: Path) -> None:
    require(not output.exists(), "fixture output exists")
    output.mkdir(parents=True)
    raw_root = output / "source"
    hours = _make_fixture_source(config, raw_root)
    prepare_config_path = output / "prepare_cli_config.json"
    _write(prepare_config_path, {"schema": "three-stage-general-cli-config-v1", "command": "prepare",
                                 "source_root": str(raw_root), "sites": ["ABBY", "JERC", "OSBS", "SOAP"],
                                 "hour_count_by_site": hours})
    _general_cli("prepare", prepare_config_path, output / "prepared")
    snapshot = CampaignSnapshot(output / "prepared", verify_components=True)
    non_january_calendar_phase_pass = _non_january_calendar_check()
    windows = {site: [CLIMATOLOGY_HOURS, hours[site]] for site in snapshot.sites}
    base = _json(Path(config["iter016_config_file"]))
    run_config = {
        "schema": "three-stage-general-run-config-v1", "mode": "fixture_only", "fixture_only": True,
        "snapshot_root": str(snapshot.root), "snapshot_sha256": snapshot.snapshot_sha256,
        "global_split_sha256": sha256_file(snapshot.split_path), "sites": list(snapshot.sites),
        "site_windows": windows, "train_count": 4, "validation_count": 2, "repetition_count": 2,
        "train_member_ids": list(snapshot.development_ranked[:4]),
        "validation_member_ids": list(snapshot.development_ranked[4:]),
        "release_name": "release_fixture_0001", "gpp_output_policy": GPP_POLICY,
        "upstream_prediction_mode": "direct_in_sample", "fixed_test_fit_access": False,
        "hyperparameter_search": False,
        "spinup_model_config": dict(SPINUP_MODEL_CONFIG),
        "gpp_model_config": base["gpp_model_config"], "sr_model_config": base["sr_model_config"],
    }
    repetition_splits = (
        (list(snapshot.development_ranked[:4]), list(snapshot.development_ranked[4:])),
        ([snapshot.development_ranked[i] for i in (0, 1, 4, 5)],
         [snapshot.development_ranked[i] for i in (2, 3)]),
    )
    require(len(repetition_splits) == run_config["repetition_count"], "fixture repetition inventory invalid")
    repetition_records = []
    engine = None
    fit_report = None
    for index, (training, validation) in enumerate(repetition_splits, start=1):
        repetition_config = {**run_config, "train_member_ids": training, "validation_member_ids": validation,
                             "release_name": f"release_fixture_{index:04d}"}
        resolved = validate_run_config(repetition_config, snapshot)
        _write(output / f"resolved_config_repetition_{index}.json", resolved)
        fit_path = output / "fit" / f"repetition_{index}"
        fit_cli_config = {"schema": "three-stage-general-cli-config-v1", "command": "fit",
                          "snapshot_root": str(snapshot.root), "run_config": repetition_config}
        fit_cli_path = output / f"fit_cli_config_repetition_{index}.json"
        _write(fit_cli_path, fit_cli_config)
        _general_cli("fit", fit_cli_path, fit_path)
        fitted_report = _json(fit_path / "fit_report.json")
        fitted = load_general_release(snapshot.root, fit_path / "artifact_package",
                                      expected_snapshot_sha256=snapshot.snapshot_sha256,
                                      expected_split_sha256=sha256_file(snapshot.split_path),
                                      expected_manifest_sha256=fitted_report["artifact_manifest_sha256"])
        evaluation_path = output / f"evaluation_repetition_{index}.json"
        evaluation_cli_path = output / f"evaluation_cli_config_repetition_{index}.json"
        _write(evaluation_cli_path, {**fit_cli_config, "command": "evaluate",
                                     "artifact_directory": str(fit_path / "artifact_package"),
                                     "artifact_manifest_sha256": fitted_report["artifact_manifest_sha256"]})
        _general_cli("evaluate", evaluation_cli_path, evaluation_path)
        require(_json(evaluation_path)["result"] == "pass", "fixture evaluation failed")
        repetition_records.append({"repetition": index, "train_member_ids": training, "validation_member_ids": validation,
                                   "fit_report_sha256": sha256_file(output / "fit" / f"repetition_{index}" / "fit_report.json"),
                                   "evaluation_report_sha256": sha256_file(evaluation_path),
                                   "artifact_manifest_sha256": fitted_report["artifact_manifest_sha256"]})
        if index == 1:
            engine, fit_report = fitted, fitted_report
    require(engine is not None and fit_report is not None, "fixture fit inventory incomplete")
    _write(output / "evaluation_report.json", {"schema": "three-stage-iter017-repeated-evaluation-v1",
            "result": "pass", "repetition_count": len(repetition_records), "repetitions": repetition_records})
    plot_cli_path = output / "plot_cli_config.json"
    _write(plot_cli_path, {**_json(output / "evaluation_cli_config_repetition_1.json"), "command": "plot"})
    _general_cli("plot", plot_cli_path, output / "fixture_flux_preview.png")
    parameters = snapshot.parameters(run_config["validation_member_ids"])
    first = None
    for site in snapshot.sites:
        raw, axis = snapshot.forcing(site, hours[site])
        start, end = windows[site]
        single = engine.predict(parameters, site=site, forcing=raw, time=axis, start=start, end=end, member_chunk=1)
        chunked = engine.predict(parameters, site=site, forcing=raw, time=axis, start=start, end=end, member_chunk=2)
        for name in ("totsomc", "totsomn", "gpp_raw", "gpp", "sr"):
            require(np.allclose(getattr(single, name), getattr(chunked, name), rtol=1e-6, atol=1e-6), f"{site} fixture chunk mismatch: {name}")
        require(np.array_equal(single.gpp, np.maximum(single.gpp_raw, 0.0)), f"{site} fixture GPP gate invalid")
        require(single.provenance["contains_elm_truth"] is False, f"{site} fixture inference includes targets")
        require(single.provenance["training_member_count"] == 4, f"{site} fixture training provenance invalid")
        if first is None:
            first = single
    require(first is not None, "fixture inference missing")
    archive = output / "inference_roundtrip.npz"
    np.savez_compressed(archive, parameters=first.parameters, time=first.time, totsomc=first.totsomc,
                        totsomn=first.totsomn, gpp_raw=first.gpp_raw, gpp=first.gpp, sr=first.sr)
    with np.load(archive, allow_pickle=False) as data:
        for key in data.files:
            require(np.array_equal(data[key], getattr(first, key)), f"fixture serialized {key} mismatch")
    _write(output / "inference_provenance.json", first.provenance)
    family = output / "fixture_release"
    release_cli_path = output / "release_cli_config.json"
    _write(release_cli_path, {**fit_cli_config, "command": "release",
                              "run_config": run_config,
                              "artifact_directory": str(output / "fit/repetition_1/artifact_package"),
                              "artifact_manifest_sha256": fit_report["artifact_manifest_sha256"]})
    _general_cli("release", release_cli_path, family)
    release_root = family / run_config["release_name"]
    cli_config = {
        "schema": "three-stage-coupled-prediction-config-v1", "release_name": run_config["release_name"],
        "snapshot_root": str(snapshot.root), "snapshot_sha256": snapshot.snapshot_sha256,
        "global_split_sha256": sha256_file(snapshot.split_path),
        "artifact_directory": str(release_root / "artifact/coupled_artifacts"),
        "artifact_manifest_sha256": sha256_file(release_root / "artifact/coupled_artifacts/artifact_manifest.json"),
        "release_manifest": str(release_root / "release_manifest.json"),
        "release_manifest_sha256": sha256_file(release_root / "release_manifest.json"),
        "catalog": str(family / "catalog.json"), "catalog_sha256": sha256_file(family / "catalog.json"),
    }
    cli_config_path = output / "cli_profile.json"
    _write(cli_config_path, cli_config)
    parameters_path = output / "cli_parameters.json"
    _write(parameters_path, {"parameters": parameters.tolist()})
    cli_raw, cli_axis = snapshot.forcing("ABBY", hours["ABBY"])
    forcing_path = output / "cli_forcing.npz"
    np.savez_compressed(forcing_path, time=cli_axis, **cli_raw)
    cli_output = output / "cli_prediction.nc"
    subprocess.run([sys.executable, "-m", "model_ELM.three_stage_inference", "--config", str(cli_config_path),
                    "--parameters-json", str(parameters_path), "--forcing-npz", str(forcing_path),
                    "--site", "ABBY", "--start", str(CLIMATOLOGY_HOURS), "--end", str(hours["ABBY"]),
                    "--member-chunk", "2", "--output", str(cli_output)], cwd=REPO_ROOT, check=True)
    with Dataset(str(cli_output), "r") as ds:
        require(ds.schema == "three-stage-coupled-prediction-output-v1" and int(ds.contains_elm_targets) == 0, "production CLI output scope invalid")
        for variable, expected in (("TOTSOMC", first.totsomc), ("TOTSOMN", first.totsomn),
                                   ("GPP_raw", first.gpp_raw), ("GPP", first.gpp), ("SR", first.sr)):
            require(np.allclose(np.asarray(ds.variables[variable][:]), expected, rtol=1e-6, atol=1e-6), f"production CLI {variable} mismatch")
    rejection_config = {"artifact_directory": str(output / "fit/repetition_1/artifact_package"),
                        "artifact_manifest_sha256": fit_report["artifact_manifest_sha256"],
                        "run_config": run_config}
    rejections = _rejections(snapshot, engine, rejection_config, output / "negative_case_scratch")
    report = {"schema": "three-stage-iter017-four-site-fixture-v1", "result": "pass",
              "sites": list(snapshot.sites), "hour_count_by_site": hours, "model_windows": windows,
              "member_count": snapshot.member_count, "development_count": len(snapshot.development_ranked),
              "fixed_test_count": len(snapshot.fixed_test_ranked), "train_count": 4, "validation_count": 2,
              "snapshot_sha256": snapshot.snapshot_sha256, "split_sha256": sha256_file(snapshot.split_path),
              "repetition_count": len(repetition_records), "repetitions": repetition_records,
              "fit_report_sha256": sha256_file(output / "fit/repetition_1/fit_report.json"),
              "evaluation_report_sha256": sha256_file(output / "evaluation_report.json"),
              "diagnostic_figure_sha256": sha256_file(output / "fixture_flux_preview.png"),
              "artifact_manifest_sha256": fit_report["artifact_manifest_sha256"],
              "inference_roundtrip_sha256": sha256_file(archive),
              "cli_prediction_sha256": sha256_file(cli_output),
              "fixture_release_manifest_sha256": cli_config["release_manifest_sha256"],
              "fixture_release_catalog_sha256": cli_config["catalog_sha256"],
              "negative_cases": rejections, "target_free": True, "gpp_gate_exact": True,
              "non_january_calendar_phase_pass": non_january_calendar_phase_pass,
              "production_ppe2_preparation": False, "fixed_test_fit_access": False}
    _write(output / "fixture_report.json", report)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("preflight", "parity", "fixture"))
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    config = _config(args.config)
    {"preflight": preflight, "parity": parity, "fixture": fixture}[args.mode](config, args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
