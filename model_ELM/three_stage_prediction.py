"""Production CLI for a validated released coupled three-stage surrogate."""
from __future__ import annotations

import argparse
import json
from dataclasses import replace
from pathlib import Path
from typing import Any

import numpy as np
from netCDF4 import Dataset

from .three_stage_data import require, sha256_file
from .three_stage_general import OUTPUT_UNITS, load_general_release
from .three_stage_gpp import FORCING_NAMES


def _load_config(path: Path) -> dict[str, Any]:
    config = json.loads(path.read_text(encoding="utf-8"))
    require(config.get("schema") == "three-stage-coupled-prediction-config-v1", "prediction config schema mismatch")
    for name, hash_name in (("release_manifest", "release_manifest_sha256"),
                            ("catalog", "catalog_sha256")):
        source = Path(config[name])
        require(source.is_file() and sha256_file(source) == config[hash_name], f"prediction {name} identity mismatch")
    release_manifest = json.loads(Path(config["release_manifest"]).read_text(encoding="utf-8"))
    catalog = json.loads(Path(config["catalog"]).read_text(encoding="utf-8"))
    require(release_manifest["release"] == config["release_name"] == catalog["current_release"], "prediction release identity mismatch")
    release_path = Path(config["release_manifest"]).resolve()
    artifact_path = Path(config["artifact_directory"]).resolve() / "artifact_manifest.json"
    require(release_path == Path(config["catalog"]).resolve().parent / catalog["current_manifest"], "catalog release path mismatch")
    require(catalog["current_manifest_sha256"] == config["release_manifest_sha256"], "catalog release hash mismatch")
    records = {item["path"]: item for item in release_manifest["files"]}
    record = records.get("artifact/coupled_artifacts/artifact_manifest.json")
    require(record is not None and record["sha256"] == config["artifact_manifest_sha256"], "outer/artifact manifest identity mismatch")
    require(artifact_path == release_path.parent / "artifact/coupled_artifacts/artifact_manifest.json", "artifact release path mismatch")
    require(release_manifest["snapshot_sha256"] == config["snapshot_sha256"], "prediction snapshot identity mismatch")
    require(release_manifest["global_split_sha256"] == config["global_split_sha256"], "prediction split identity mismatch")
    require(release_manifest["gpp_output_policy"] == "hard_zero_v1", "prediction gate policy mismatch")
    return config


def _write_result(path: Path, result: Any) -> None:
    require(not path.exists(), "prediction output already exists")
    path.parent.mkdir(parents=True, exist_ok=True)
    with Dataset(str(path), "w", format="NETCDF4") as ds:
        ds.schema = "three-stage-coupled-prediction-output-v1"
        ds.site = result.site
        ds.contains_elm_targets = 0
        ds.training_or_fitting = 0
        ds.provenance_json = json.dumps(result.provenance, sort_keys=True)
        ds.createDimension("sample", result.parameters.shape[0])
        ds.createDimension("parameter", result.parameters.shape[1])
        ds.createDimension("time", result.time.size)
        ds.createVariable("parameter_name", str, ("parameter",))[:] = np.asarray(result.parameter_names, dtype=object)
        ds.createVariable("parameters", "f8", ("sample", "parameter"))[:] = result.parameters
        time = ds.createVariable("time", "i8", ("time",))
        time[:] = result.time
        time.units = "hours since " + result.provenance["site_time"]["origin"].replace("T", " ")
        time.calendar = "noleap"
        for name, value, unit in (
            ("TOTSOMC", result.totsomc, OUTPUT_UNITS["TOTSOMC"]),
            ("TOTSOMN", result.totsomn, OUTPUT_UNITS["TOTSOMN"]),
            ("GPP_raw", result.gpp_raw, OUTPUT_UNITS["GPP"]),
            ("GPP", result.gpp, OUTPUT_UNITS["GPP"]),
            ("SR", result.sr, OUTPUT_UNITS["SR"]),
        ):
            dimensions = ("sample",) if np.asarray(value).ndim == 1 else ("sample", "time")
            variable = ds.createVariable(name, "f8", dimensions)
            variable[:] = value
            variable.units = unit


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--parameters-json", type=Path, required=True)
    parser.add_argument("--forcing-npz", type=Path, required=True)
    parser.add_argument("--site", required=True)
    parser.add_argument("--start", type=int, required=True)
    parser.add_argument("--end", type=int, required=True)
    parser.add_argument("--member-chunk", type=int, default=2)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    config = _load_config(args.config)
    engine = load_general_release(
        config["snapshot_root"], config["artifact_directory"],
        expected_snapshot_sha256=config["snapshot_sha256"],
        expected_split_sha256=config["global_split_sha256"],
        expected_manifest_sha256=config["artifact_manifest_sha256"],
    )
    require(engine.release_name == config["release_name"], "prediction profile/package release mismatch")
    require(args.site in engine.snapshot.sites, "prediction site unsupported")
    parameters = np.asarray(json.loads(args.parameters_json.read_text(encoding="utf-8"))["parameters"], dtype=np.float64)
    with np.load(args.forcing_npz, allow_pickle=False) as data:
        forcing = {name: np.asarray(data[name]) for name in FORCING_NAMES}
        time = np.asarray(data["time"])
    result = engine.predict(parameters, site=args.site, forcing=forcing, time=time,
                            start=args.start, end=args.end, member_chunk=args.member_chunk)
    result = replace(result, provenance={**result.provenance,
        "release_manifest_sha256": config["release_manifest_sha256"],
        "catalog_sha256": config["catalog_sha256"],
    })
    _write_result(args.output, result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
