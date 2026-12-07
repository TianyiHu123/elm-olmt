"""Export validated physical calibration candidates to established OLMT inputs."""
from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path
from typing import Any

import netCDF4 as nc
import numpy as np

from .mcmc_prior import PARAMETER_NAMES


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def parameter_mapping(path: Path) -> list[tuple[str, int]]:
    """Read the OLMT parameter-list order and zero-based target indices."""
    rows: list[tuple[str, int]] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if line and not line.startswith("#"):
            fields = line.split()
            if len(fields) < 4:
                raise ValueError(f"invalid OLMT parameter row: {raw}")
            rows.append((fields[0], int(fields[1])))
    if tuple(name for name, _ in rows) != PARAMETER_NAMES:
        raise ValueError("OLMT parameter order differs from canonical 18")
    return rows


def target_index(variable: Any, pft_index: int, name: str) -> tuple[int, ...]:
    """Use the historical exporter convention: first dimension in 1-D, last in 2-D."""
    if variable.ndim == 0:
        if pft_index != 0:
            raise ValueError(f"scalar cannot hold PFT index {pft_index}: {name}")
        return ()
    if variable.ndim == 1:
        axis = 0
    elif variable.ndim == 2:
        axis = 1
        if variable.shape[0] != 1:
            raise ValueError(f"ambiguous first dimension for {name}: {variable.dimensions}")
    else:
        raise ValueError(f"unsupported parameter variable shape for {name}: {variable.shape}")
    if pft_index < 0 or pft_index >= variable.shape[axis]:
        raise ValueError(f"PFT index outside {name}: {pft_index}")
    if pft_index > 0 and "pft" not in variable.dimensions[axis].lower():
        raise ValueError(f"target axis is not identified as PFT for {name}: {variable.dimensions}")
    return (pft_index,) if variable.ndim == 1 else (0, pft_index)


def _raw(variable: Any) -> np.ndarray:
    variable.set_auto_maskandscale(False)
    return np.asarray(variable[...]).copy()


def _metadata(dataset: Any) -> dict[str, Any]:
    def attributes(object_: Any) -> dict[str, tuple[str, str]]:
        return {key: (type(object_.getncattr(key)).__name__, repr(object_.getncattr(key)))
                for key in object_.ncattrs()}
    return {
        "dimensions": {key: (len(value), value.isunlimited())
                       for key, value in dataset.dimensions.items()},
        "global_attributes": attributes(dataset),
        "variables": {key: (str(value.datatype), value.dimensions, attributes(value))
                      for key, value in dataset.variables.items()},
        "groups": tuple(dataset.groups),
    }


def export_netcdf(template: Path, destination: Path,
                  vector: np.ndarray, mapping: list[tuple[str, int]]) -> dict[str, Any]:
    if destination.exists():
        raise FileExistsError(destination)
    before_hash = sha256(template)
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(template, destination)
    targets: dict[str, tuple[tuple[int, ...], float]] = {}
    with nc.Dataset(destination, "r+") as output:
        if output.groups:
            raise ValueError("grouped control NetCDF requires reviewed mapping")
        for (name, pft), value in zip(mapping, vector, strict=True):
            if name not in output.variables:
                raise ValueError(f"control NetCDF missing required variable: {name}")
            variable = output.variables[name]
            variable.set_auto_maskandscale(False)
            index = target_index(variable, pft, name)
            if name in targets:
                raise ValueError(f"duplicate target variable: {name}")
            if not np.issubdtype(variable.dtype, np.floating):
                raise ValueError(f"non-floating target variable: {name}")
            representable = np.asarray(value, dtype=variable.dtype).item()
            if not np.isfinite(representable):
                raise ValueError(f"candidate value is not representable: {name}")
            variable[index] = representable
            targets[name] = (index, representable)
    if sha256(template) != before_hash:
        raise RuntimeError("source control NetCDF changed during export")
    with nc.Dataset(template, "r") as source, nc.Dataset(destination, "r") as output:
        if _metadata(source) != _metadata(output):
            raise RuntimeError("NetCDF dimensions, attributes, dtypes or structure changed")
        for name in source.variables:
            original = _raw(source.variables[name])
            actual = _raw(output.variables[name])
            if original.shape != actual.shape or original.dtype != actual.dtype:
                raise RuntimeError(f"variable shape/dtype changed: {name}")
            if name in targets:
                index, expected = targets[name]
                if actual[index] != expected:
                    raise RuntimeError(f"optimized value did not round-trip: {name}")
                original[index] = expected
            if original.tobytes() != actual.tobytes():
                raise RuntimeError(f"unrelated NetCDF value changed: {name}")
    return {"template_sha256": before_hash, "output_sha256": sha256(destination),
            "round_trip": {name: {"index": index, "representable_value": value}
                           for name, (index, value) in targets.items()},
            "unrelated_variables_and_elements_unchanged": True}


def export(config_path: Path) -> dict[str, Any]:
    config = json.loads(config_path.read_text(encoding="utf-8"))
    schema = config.get("schema")
    fixture = schema == "mcmc-parameter-export-v2"
    if schema not in ("mcmc-parameter-export-v1", "mcmc-parameter-export-v2"):
        raise ValueError("unsupported parameter export configuration")
    if fixture:
        from .mcmc_calibration_config import load_config
        if (set(config) != {"schema", "run_kind", "scientific_configuration",
                            "scientific_configuration_sha256", "parameter_file",
                            "parameter_file_sha256", "output_root", "sites"}
                or config["run_kind"] != "integration_validation_fixture"):
            raise ValueError("PPE2 fixture export has unsupported fields or run kind")
        scientific_path = Path(config["scientific_configuration"])
        if sha256(scientific_path) != config["scientific_configuration_sha256"]:
            raise ValueError("fixture scientific configuration file identity mismatch")
        scientific = load_config(scientific_path)
        if (scientific.get("run_kind") != "integration_validation_fixture"
                or scientific["_validated_source_sha256"]
                != config["scientific_configuration_sha256"]
                or set(config["sites"]) != set(scientific["sites"])):
            raise ValueError("fixture export sites or scientific configuration differ")
    parameter_file = Path(config["parameter_file"])
    if sha256(parameter_file) != config["parameter_file_sha256"]:
        raise ValueError("OLMT parameter mapping identity mismatch")
    if fixture and parameter_file.resolve() != (
            Path(scientific["prior"]["design_root"]) / "NEON_ppe2_vertc_parmfile").resolve():
        raise ValueError("fixture export does not use authoritative PPE2 parameter list")
    mapping = parameter_mapping(parameter_file)
    output_root = Path(config["output_root"])
    if fixture and (not output_root.is_absolute() or output_root.exists()
                    or not output_root.resolve().is_relative_to(
                        Path(scientific["runtime_root"]).resolve())
                    or output_root.parent != Path(scientific["runtime_root"]) / "products" / "fixture_parameter_exports"
                    or not output_root.name.startswith("attempt_")):
        raise ValueError("fixture export output must be a new approved run-root descendant")
    result: dict[str, Any] = {"schema": "mcmc-parameter-export-manifest-v1", "sites": {}}
    if fixture:
        result.update({"run_kind": "integration_validation_fixture",
                       "scientific_configuration_sha256":
                       config["scientific_configuration_sha256"],
                       "usage": "validation_fixture_only_no_optimized_parameter_claim"})
    for site, item in config["sites"].items():
        if fixture and set(item) != {"candidate_inventory", "candidate_inventory_sha256",
                                    "candidate_ids", "control_file", "control_file_sha256",
                                    "selection_rationale"}:
            raise ValueError(f"fixture export site fields are unsupported: {site}")
        inventory_path = Path(item["candidate_inventory"])
        template = Path(item["control_file"])
        if fixture and (not template.resolve().is_relative_to(
                            Path(scientific["prior"]["design_root"]).resolve())
                        or template.parent.name != site):
            raise ValueError(f"fixture control template is not site-specific: {site}")
        if sha256(inventory_path) != item["candidate_inventory_sha256"]:
            raise ValueError(f"candidate inventory identity mismatch: {site}")
        if sha256(template) != item["control_file_sha256"]:
            raise ValueError(f"control file identity mismatch: {site}")
        inventory = json.loads(inventory_path.read_text(encoding="utf-8"))
        if inventory.get("site") != site:
            raise ValueError(f"candidate inventory site mismatch: {site}")
        if fixture and (inventory.get("run_kind") != "integration_validation_fixture"
                        or inventory.get("scientific_configuration_sha256")
                        != config["scientific_configuration_sha256"]):
            raise ValueError(f"fixture candidate inventory identity mismatch: {site}")
        by_id = {row["candidate_id"]: row for row in inventory["candidates"]}
        candidate_ids = item["candidate_ids"]
        if len(candidate_ids) != 3 or len(set(candidate_ids)) != 3:
            raise ValueError(f"site must specify exactly three distinct IDs: {site}")
        vectors = np.asarray([by_id[key]["physical"] for key in candidate_ids], dtype=np.float64)
        if vectors.shape != (3, 18) or not np.all(np.isfinite(vectors)):
            raise ValueError(f"invalid physical vectors: {site}")
        site_root = output_root / site
        site_root.mkdir(parents=True, exist_ok=False)
        table = site_root / ("validation_fixture_parameters.txt" if fixture
                             else "selected_parameters.txt")
        np.savetxt(table, vectors, fmt="%.18e", delimiter=" ")
        if not np.array_equal(np.loadtxt(table, dtype=np.float64), vectors):
            raise RuntimeError(f"OLMT text round-trip mismatch: {site}")
        netcdf = export_netcdf(
            template, site_root / ("clm_params_fixture.nc" if fixture else "clm_params_opt.nc"),
            vectors[0], mapping)
        site_manifest = {
            "schema": "mcmc-parameter-export-site-v1", "site": site,
            "source": ("PPE2_Iter014_integration_validation_fixture"
                       if fixture else "PPE1_Iter012_explored_calibration_candidates"),
            "candidate_inventory": str(inventory_path),
            "candidate_inventory_sha256": item["candidate_inventory_sha256"],
            "parameter_order": list(PARAMETER_NAMES),
            "pft_indices": [index for _, index in mapping],
            "row_mapping": [{"row": row_index + 1, "candidate_id": candidate_id,
                             "common_errors": by_id[candidate_id]["common_errors"],
                             "origin_indices": by_id[candidate_id]["origin_indices"]}
                            for row_index, candidate_id in enumerate(candidate_ids)],
            "selection_rationale": item["selection_rationale"],
            "table_sha256": sha256(table), "netcdf": netcdf,
        }
        if fixture:
            site_manifest.update({"run_kind": "integration_validation_fixture",
                                  "scientific_configuration_sha256":
                                  config["scientific_configuration_sha256"],
                                  "usage": "validation_fixture_only_no_optimized_parameter_claim"})
        (site_root / "export_manifest.json").write_text(
            json.dumps(site_manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        (site_root / "validation.json").write_text(
            json.dumps({"result": "pass", "text_round_trip": True,
                        **({"run_kind": "integration_validation_fixture",
                            "usage": "validation_fixture_only"} if fixture else {}),
                        **netcdf},
                       indent=2, sort_keys=True) + "\n", encoding="utf-8")
        result["sites"][site] = {"export_manifest_sha256": sha256(site_root / "export_manifest.json"),
                                 "validation_sha256": sha256(site_root / "validation.json")}
    (output_root / "manifest.json").write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if fixture:
        completion = {
            "schema": "mcmc-parameter-export-fixture-completion-v1",
            "run_kind": "integration_validation_fixture",
            "scientific_configuration_sha256": config["scientific_configuration_sha256"],
            "site_count": len(config["sites"]),
            "manifest_sha256": sha256(output_root / "manifest.json"),
            "source_configuration_sha256": sha256(config_path),
        }
        with (output_root / "COMPLETE.json").open("x", encoding="utf-8") as stream:
            json.dump(completion, stream, indent=2, sort_keys=True)
            stream.write("\n")
    return result
