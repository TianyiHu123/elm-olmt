"""Configured three-stage data, direct fitting, and target-free coupled inference.

The v1 snapshot and coupled artifact readers remain authoritative for historical PPE1
artifacts. This module provides the active variable-site/time path and a v2 snapshot/
artifact contract without importing sampling or prior-density implementation.
"""
from __future__ import annotations

import hashlib
import json
import math
import pickle
import re
import shutil
import warnings
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np
from netCDF4 import Dataset
from sklearn.neural_network import MLPRegressor
from sklearn.preprocessing import StandardScaler
from sklearn.exceptions import ConvergenceWarning

from .three_stage_data import (
    CLIMATOLOGY_HOURS, FEATURE_NAMES_STATIC, MONTH_LENGTHS, LoadedRows,
    ThreeStageSnapshot, require, schema_sha256, sha256_file,
)
from .three_stage_gpp import (
    FORCING_FEATURE_NAMES, FORCING_NAMES, SURFACE_NAMES, UPSTREAM_NAMES,
    predict_artifact as predict_gpp_artifact,
)
from .three_stage_spinup import fit_compact_models, normalize_mlp_config, predict_compact_models
from .three_stage_spinup_release import MODEL_CONFIG as SPINUP_DEFAULT
from .three_stage_sr import predict_artifact as predict_sr_artifact


SUPPORTED_SITES = ("ABBY", "JERC", "OSBS", "SOAP", "RMNP", "TALL", "TEAK", "WREF", "YELL")
SUPPORTED_PARAMETERS = (
    "k_l1", "k_l2", "k_l3", "k_s1", "k_s2", "k_s3", "k_s4", "k_frag",
    "rf_l1s1", "rf_l2s2", "rf_l3s3", "rf_s1s2", "rf_s2s3", "rf_s3s4",
    "act25", "leaf_long", "leafcn", "frootcn",
)
TARGETS = ("TOTSOMC", "TOTSOMN")
OUTPUT_UNITS = {
    "TOTSOMC": "gC/m^2", "TOTSOMN": "gN/m^2",
    "GPP": "gC/m^2/day", "SR": "gC/m^2/day",
}
GPP_POLICY = "hard_zero_v1"
SNAPSHOT_V2 = "three-stage-surrogate-snapshot-v2"
CATALOG_V2 = "three-stage-surrogate-catalog-v2"
PACKAGE_V2 = "three-stage-coupled-artifact-package-v2"
STAGES = ("spinup", "gpp", "sr")
STAGE_FILENAMES = {stage: f"{stage}_coupled_release.pkl" for stage in STAGES}
GPP_DEFAULT = {"hidden_layer_sizes": [64, 32], "activation": "tanh", "solver": "adam", "alpha": 0.0001,
               "learning_rate": "adaptive", "learning_rate_init": 0.001, "max_iter": 500,
               "early_stopping": True, "validation_fraction": 0.1, "n_iter_no_change": 10,
               "tol": 0.0001, "batch_size": "auto", "shuffle": True, "random_state": 42}
SR_DEFAULT = {**GPP_DEFAULT, "hidden_layer_sizes": [96, 48], "alpha": 0.01}


def _validated_model_configs(config: Mapping[str, Any], mode: str) -> dict[str, dict[str, Any]]:
    spinup = normalize_mlp_config(config["spinup_model_config"])
    require(set(config["spinup_model_config"]) == set(SPINUP_DEFAULT), "spinup model keys invalid")
    normalized: dict[str, dict[str, Any]] = {"spinup_model_config": spinup}
    for stage in ("gpp", "sr"):
        name = f"{stage}_model_config"
        value = config[name]
        require(isinstance(value, Mapping) and set(value) == set(GPP_DEFAULT), f"{stage} model keys invalid")
        layers = value["hidden_layer_sizes"]
        require(isinstance(layers, (list, tuple)) and 1 <= len(layers) <= 2 and
                all(type(n) is int and 1 <= n <= 256 for n in layers), f"{stage} layers invalid")
        require(value["activation"] in {"tanh", "relu"} and value["solver"] == "adam" and
                value["learning_rate"] in {"constant", "invscaling", "adaptive"} and
                value["batch_size"] == "auto", f"{stage} categorical model setting invalid")
        require(all(type(value[key]) is bool for key in ("early_stopping", "shuffle")), f"{stage} boolean setting invalid")
        require(all(type(value[key]) is int and value[key] > 0 for key in ("max_iter", "n_iter_no_change")) and
                type(value["random_state"]) is int and value["random_state"] >= 0, f"{stage} integer setting invalid")
        for key in ("alpha", "learning_rate_init", "validation_fraction", "tol"):
            require(type(value[key]) in (int, float) and math.isfinite(value[key]), f"{stage} {key} invalid")
        require(value["alpha"] >= 0 and value["learning_rate_init"] > 0 and
                0 < value["validation_fraction"] < 1 and value["tol"] > 0, f"{stage} numeric setting invalid")
        normalized[name] = {**value, "hidden_layer_sizes": list(layers)}
    if mode in {"ppe1_default", "fixture_only"}:
        require(spinup == SPINUP_DEFAULT and normalized["gpp_model_config"] == GPP_DEFAULT and
                normalized["sr_model_config"] == SR_DEFAULT, "approved default model identity changed")
    return normalized


def _json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, value: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(dict(value), indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _digest_json(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _exact_int_array(values: Any, label: str) -> np.ndarray:
    source = np.ma.asarray(values)
    require(not np.any(np.ma.getmaskarray(source)), f"{label} contains masked values")
    numeric = np.asarray(source, dtype=np.float64)
    require(np.all(np.isfinite(numeric)) and np.all(np.abs(numeric) <= 2**53), f"{label} contains invalid numeric values")
    require(np.array_equal(numeric, np.rint(numeric)), f"{label} contains fractional values")
    return numeric.astype(np.int64)


def _config_integer(value: Any, label: str) -> int:
    require(type(value) is int and value >= 0, f"{label} must be a nonnegative integer")
    return value


def _origin(units: str) -> tuple[str, int, int]:
    prefix = "hours since "
    require(units.startswith(prefix), "time units must declare an hourly origin")
    value = datetime.strptime(units[len(prefix):], "%Y-%m-%d %H:%M:%S")
    require(not (value.month == 2 and value.day == 29), "no-leap origin cannot be February 29")
    require(value.minute == value.second == 0, "time origin must be on an hour")
    day_offset = sum(MONTH_LENGTHS[:value.month - 1]) + value.day - 1
    return value.strftime("%Y-%m-%dT%H:%M:%S"), day_offset, value.hour


def _months(origin_day: int, origin_hour: int, hours: int) -> np.ndarray:
    day = (origin_day + (origin_hour + np.arange(hours, dtype=np.int64)) // 24) % 365
    return np.searchsorted(np.cumsum(MONTH_LENGTHS), day, side="right") + 1


def _rolling(values: np.ndarray, window: int, *, total: bool) -> np.ndarray:
    source = np.asarray(values, dtype=np.float64).reshape(-1)
    csum = np.cumsum(np.insert(source, 0, 0.0))
    index = np.arange(source.size)
    start = np.maximum(0, index - window + 1)
    result = csum[index + 1] - csum[start]
    if not total:
        result = result / (index - start + 1)
    return result


def forcing_features(raw: Mapping[str, np.ndarray], time: np.ndarray, *, origin_day: int, origin_hour: int) -> np.ndarray:
    """The locked 20 columns, with calendar phase anchored to the site's real origin."""
    axis = _exact_int_array(time, "forcing input time").reshape(-1)
    require(axis.size > 0 and np.array_equal(axis, np.arange(axis.size)), "forcing time must be consecutive from origin")
    columns: list[np.ndarray] = []
    for name in FORCING_NAMES:
        require(name in raw, f"missing forcing {name}")
        values = np.asarray(raw[name], dtype=np.float64).reshape(-1)
        require(values.shape == axis.shape and np.all(np.isfinite(values)), f"forcing {name} invalid")
        columns.append(values)
    hour = (origin_hour + axis) % 24
    day = (origin_day + (origin_hour + axis) // 24) % 365
    columns.extend((
        np.sin(2 * np.pi * hour / 24), np.cos(2 * np.pi * hour / 24),
        np.sin(2 * np.pi * day / 365), np.cos(2 * np.pi * day / 365),
    ))
    for window in (24, 168, 720):
        columns.append(_rolling(columns[FORCING_NAMES.index("TBOT")], window, total=False))
    for window in (24, 168, 720):
        columns.append(_rolling(columns[FORCING_NAMES.index("PRECTmms")], window, total=True))
    for name in ("PRECTmms", "FSDS", "TBOT"):
        values = columns[FORCING_NAMES.index(name)]
        columns.append(values - _rolling(values, 720, total=False))
    result = np.column_stack(columns)
    require(result.shape == (axis.size, len(FORCING_FEATURE_NAMES)) and np.all(np.isfinite(result)), "forcing features invalid")
    return result


class CampaignSnapshot:
    """Hash-validated v1/v2 snapshot with explicit global members and per-site time."""

    def __init__(self, root: Path | str, *, verify_components: bool = True) -> None:
        self.root = Path(root).expanduser().resolve()
        catalog = _json(self.root / "catalog.json")
        require(catalog.get("schema") in {"three-stage-surrogate-catalog-v1", CATALOG_V2}, "snapshot catalog schema invalid")
        self.snapshot_path = self.root / str(catalog["current_snapshot"])
        self.snapshot_sha256 = sha256_file(self.snapshot_path)
        require(self.snapshot_sha256 == catalog["current_snapshot_sha256"], "snapshot catalog identity mismatch")
        self.snapshot = _json(self.snapshot_path)
        self.legacy = self.snapshot.get("schema") == "three-stage-surrogate-snapshot-v1"
        require(self.legacy or self.snapshot.get("schema") == SNAPSHOT_V2, "snapshot schema invalid")
        self.sites = tuple(str(site) for site in self.snapshot["sites"])
        require(bool(self.sites) and len(set(self.sites)) == len(self.sites) and all(site in SUPPORTED_SITES for site in self.sites), "unsupported snapshot sites")
        if self.legacy:
            require(self.sites == ("ABBY", "JERC") and self.snapshot.get("revision") == "r0001", "historical snapshot contract mismatch")
        self.member_count = int(self.snapshot["member_count"])
        require(self.member_count >= 3, "snapshot member count invalid")
        self.parameter_path = self.root / "common/parameters_v1.nc"
        self.common_path = self.root / "manifests/sources/common_v1.json"
        self.split_path = self.root / ("splits/member_split_1024_v1.json" if self.legacy else str(self.snapshot["split_path"]))
        self.common_manifest = _json(self.common_path)
        self.split = _json(self.split_path)
        self.parameter_names = tuple(str(name) for name in self.common_manifest["parameter_names"])
        require(self.parameter_names == SUPPORTED_PARAMETERS, "unsupported 18-parameter schema/order")
        sampling = self.common_manifest["sampling_metadata"]
        require(tuple(sampling["parameter_names"]) == self.parameter_names and int(sampling["n_parameters"]) == len(self.parameter_names), "parameter metadata order/count mismatch")
        self.transforms = tuple(sampling["transforms"])
        require(tuple(str(item["name"]) for item in self.transforms) == self.parameter_names, "transform order mismatch")
        names_path = self.root.parent / "params/sobol18_1024_names.txt" if self.legacy else self.root / str(self.snapshot["parameter_names_file"])
        require(names_path.is_file(), "parameter names file missing")
        require(tuple(names_path.read_text(encoding="utf-8").split()) == self.parameter_names, "names-file order mismatch")
        self.names_file = names_path
        self.parameter_metadata = {
            "physical_names": list(self.parameter_names),
            "ensemble_pmin": [float(item["lower"]) for item in self.transforms],
            "ensemble_pmax": [float(item["upper"]) for item in self.transforms],
            "cn_constraint": sampling["cn_constraint"],
            "ks4_constraint": sampling.get("ks4_constraint"),
            "names_file_sha256": sha256_file(names_path),
        }
        self.development_ranked = tuple(str(value) for value in self.split["development_member_ids_ranked"])
        self.fixed_test_ranked = tuple(str(value) for value in self.split["fixed_test_member_ids_ranked"])
        require(len(self.development_ranked) == int(self.split["development_count"]), "development count mismatch")
        require(len(self.fixed_test_ranked) == int(self.split["fixed_test_count"]), "fixed-test count mismatch")
        require(len(self.development_ranked) + len(self.fixed_test_ranked) == self.member_count, "global split population size mismatch")
        require(len(set(self.development_ranked)) == len(self.development_ranked), "duplicate development member")
        require(len(set(self.fixed_test_ranked)) == len(self.fixed_test_ranked), "duplicate fixed-test member")
        require(not set(self.development_ranked).intersection(self.fixed_test_ranked), "development/fixed-test overlap")
        require(len(set(self.development_ranked + self.fixed_test_ranked)) == self.member_count, "global member split invalid")
        self.development_set = frozenset(self.development_ranked)
        self.fixed_test_set = frozenset(self.fixed_test_ranked)
        self.feature_names = self.parameter_names + FEATURE_NAMES_STATIC
        require(len(self.feature_names) == 25, "spinup feature count mismatch")
        self.artifacts = self.snapshot["artifacts"]
        if verify_components:
            for relative, identity in sorted(self.artifacts.items()):
                path = self.root / relative
                require(path.is_file() and path.stat().st_size == int(identity["size_bytes"]), f"snapshot component missing/size mismatch: {relative}")
                require(sha256_file(path) == identity["sha256"], f"snapshot component hash mismatch: {relative}")
        with Dataset(str(self.parameter_path), "r") as ds:
            require(ds.getncattr("parameter_order").split(",") == list(self.parameter_names), "prepared parameter order mismatch")
            member_numbers = _exact_int_array(ds.variables["member"][:], "parameter member coordinate")
            require(member_numbers.shape == (self.member_count,) and len(set(member_numbers.tolist())) == self.member_count, "prepared parameter members invalid")
            self.member_position = {f"g{int(value):05d}": index for index, value in enumerate(member_numbers)}
            require(set(self.member_position) == set(self.development_ranked + self.fixed_test_ranked), "split/parameter member mapping mismatch")
            require(all(ds.variables[name].shape == (self.member_count,) for name in self.parameter_names), "prepared parameter dimensions invalid")
        self.member_numbers = member_numbers
        self.time_metadata: dict[str, dict[str, Any]] = {}
        for site in self.sites:
            with Dataset(str(self.site_path(site)), "r") as ds:
                require(str(ds.getncattr("site")) == site, "site input identity mismatch")
                require(np.array_equal(_exact_int_array(ds.variables["member"][:], "site member coordinate"), self.member_numbers), "site/parameter member alignment mismatch")
                variable = ds.variables["time"]
                require(str(getattr(variable, "calendar", "")) == "noleap", "site calendar mismatch")
                origin, origin_day, origin_hour = _origin(str(getattr(variable, "units", "")))
                axis = _exact_int_array(variable[:], "site time coordinate")
                require(axis.size >= CLIMATOLOGY_HOURS and np.array_equal(axis, np.arange(axis.size)), "site time axis/coverage invalid")
                require(int(self.snapshot["hour_count_by_site"][site]) == axis.size, "site hour count mismatch")
                self.time_metadata[site] = {"origin": origin, "calendar": "noleap", "hour_count": int(axis.size), "origin_day": origin_day, "origin_hour": origin_hour}

    def site_path(self, site: str) -> Path:
        require(site in self.sites, f"unsupported site: {site}")
        return self.root / "sites" / site / "input_data_v1.nc"

    def member_ids(self, members: Sequence[str], *, allow_fixed_test: bool = False) -> tuple[str, ...]:
        ordered = tuple(str(value) for value in members)
        require(bool(ordered) and len(set(ordered)) == len(ordered), "member selection empty/duplicate")
        allowed = set(self.member_position) if allow_fixed_test else self.development_set
        require(set(ordered).issubset(allowed), "member selection outside allowed global partition")
        return ordered

    def parameters(self, members: Sequence[str], *, allow_fixed_test: bool = False) -> np.ndarray:
        ordered = self.member_ids(members, allow_fixed_test=allow_fixed_test)
        indices = np.asarray([self.member_position[member] for member in ordered], dtype=np.int64)
        with Dataset(str(self.parameter_path), "r") as ds:
            values = np.column_stack([np.asarray(ds.variables[name][indices], dtype=np.float64) for name in self.parameter_names])
        self.validate_parameters(values)
        return values

    def validate_parameters(self, values: Sequence[float] | np.ndarray) -> np.ndarray:
        matrix = np.asarray(values, dtype=np.float64)
        if matrix.ndim == 1:
            matrix = matrix[None, :]
        require(matrix.ndim == 2 and matrix.shape[0] > 0 and matrix.shape[1] == len(self.parameter_names), "parameter matrix shape invalid")
        require(np.all(np.isfinite(matrix)), "parameters nonfinite")
        lower = np.asarray(self.parameter_metadata["ensemble_pmin"])
        upper = np.asarray(self.parameter_metadata["ensemble_pmax"])
        require(np.all(matrix >= lower) and np.all(matrix <= upper), "parameters violate declared bounds")
        indices = {name: index for index, name in enumerate(self.parameter_names)}
        cn = self.parameter_metadata["cn_constraint"]
        require(cn["enabled"] is True and self.parameter_names[int(cn["leafcn_index"])] == "leafcn" and self.parameter_names[int(cn["frootcn_index"])] == "frootcn", "C:N metadata invalid")
        require(np.all(matrix[:, indices["frootcn"]] >= matrix[:, indices["leafcn"]] + float(cn["gap"])), "C:N joint support violated")
        require(np.all(matrix[:, indices["frootcn"]] <= min(upper[indices["frootcn"]], float(cn["livewoodcn"]) - float(cn["gap"]))), "livewood C:N support violated")
        if self.transforms[indices["k_s4"]].get("prior") == "conditional_log_uniform_ks4":
            require(np.all(matrix[:, indices["k_s4"]] <= matrix[:, indices["k_s3"]]), "conditional k_s4 support violated")
        return matrix

    def site_context(self, site: str, *, include_targets: bool, members: Sequence[str]) -> tuple[np.ndarray, np.ndarray | None, np.ndarray]:
        ordered = self.member_ids(members, allow_fixed_test=True)
        info = self.time_metadata[site]
        with Dataset(str(self.site_path(site)), "r") as ds:
            forcing = {name: np.asarray(ds.variables[name][:CLIMATOLOGY_HOURS], dtype=np.float64) for name in ("PRECTmms", "FSDS", "TBOT", "RH")}
            require(all(values.shape == (CLIMATOLOGY_HOURS,) and np.all(np.isfinite(values)) for values in forcing.values()), "five-year climatology coverage invalid")
            months = _months(int(info["origin_day"]), int(info["origin_hour"]), CLIMATOLOGY_HOURS)
            rh_month = np.asarray([forcing["RH"][months == month].mean() for month in range(1, 13)])
            climate = [
                forcing["PRECTmms"].mean(), forcing["PRECTmms"].std(ddof=0),
                forcing["FSDS"].mean(), forcing["TBOT"].std(ddof=0),
                rh_month.max() - rh_month.min(),
            ]
            context = np.asarray([float(ds.variables["PCT_SAND"][:]), float(ds.variables["ORGANIC"][:]), *climate], dtype=np.float64)
            surface = np.asarray([float(ds.variables[name][:]) for name in SURFACE_NAMES], dtype=np.float64)
            targets = None
            if include_targets:
                positions = np.asarray([self.member_position[name] for name in ordered], dtype=np.int64)
                for name in TARGETS:
                    variable = ds.variables[name]
                    require(str(variable.units) == OUTPUT_UNITS[name], "C/N target units invalid")
                    require(str(getattr(variable, "target_definition", "")) == "soil1-soil4 full-profile integral over 10 active decomposition layers", "C/N target definition invalid")
                targets = np.column_stack([np.asarray(ds.variables[name][positions], dtype=np.float64) for name in TARGETS])
        require(context.shape == (7,) and surface.shape == (3,) and np.all(np.isfinite(context)) and np.all(np.isfinite(surface)), "site descriptors invalid")
        if targets is not None:
            require(targets.shape == (len(ordered), 2) and np.all(np.isfinite(targets)) and np.all(targets > 0), "C/N targets invalid")
        return context, targets, surface

    def load_rows(self, members: Sequence[str], *, include_targets: bool = True, sites: Sequence[str] | None = None) -> LoadedRows:
        ordered = self.member_ids(members, allow_fixed_test=not include_targets)
        chosen = tuple(self.sites if sites is None else sites)
        require(bool(chosen) and len(set(chosen)) == len(chosen) and set(chosen).issubset(self.sites), "site selection invalid")
        values = self.parameters(ordered, allow_fixed_test=not include_targets)
        x_blocks, y_blocks = [], []
        for site in chosen:
            context, targets, _ = self.site_context(site, include_targets=include_targets, members=ordered)
            x_blocks.append(np.column_stack((values, np.tile(context, (len(ordered), 1)))))
            if targets is not None:
                y_blocks.append(targets)
        return LoadedRows(
            X=np.vstack(x_blocks), y=np.vstack(y_blocks) if include_targets else None,
            site=np.repeat(np.asarray(chosen, dtype="U4"), len(ordered)),
            member_id=np.tile(np.asarray(ordered, dtype="U6"), len(chosen)),
            parameter_names=self.parameter_names, feature_names=self.feature_names,
        )

    def forcing(self, site: str, end: int) -> tuple[dict[str, np.ndarray], np.ndarray]:
        require(site in self.sites and 0 < end <= self.time_metadata[site]["hour_count"], "forcing window invalid")
        with Dataset(str(self.site_path(site)), "r") as ds:
            axis = _exact_int_array(ds.variables["time"][:end], "forcing time coordinate")
            raw = {name: np.asarray(ds.variables[name][:end], dtype=np.float64) for name in FORCING_NAMES}
        require(np.array_equal(axis, np.arange(end)) and all(values.shape == axis.shape and np.all(np.isfinite(values)) for values in raw.values()), "forcing/time alignment invalid")
        return raw, axis

    def flux_targets(self, site: str, members: Sequence[str], target: str, start: int, end: int) -> np.ndarray:
        require(target in {"GPP", "SR"} and 0 <= start < end <= self.time_metadata[site]["hour_count"], "flux target selection invalid")
        ordered = self.member_ids(members, allow_fixed_test=True)
        positions = np.asarray([self.member_position[name] for name in ordered], dtype=np.int64)
        with Dataset(str(self.site_path(site)), "r") as ds:
            variable = ds.variables[target]
            require(str(variable.units) == OUTPUT_UNITS[target], "flux target units invalid")
            values = np.asarray(variable[positions, start:end], dtype=np.float64)
        require(values.shape == (len(ordered), end - start) and np.all(np.isfinite(values)), "flux target coverage invalid")
        return values

    def auxiliary_preprocessing(self, site: str, *, override: Path | None = None) -> Path:
        """Resolve a hash-locked optional depth diagnostic without source-machine paths."""
        manifest = _json(self.root / "manifests/sources" / f"{site}_v1.json")
        record = manifest["sources"]["spinup_preprocessing"]
        declared = Path(str(record["path"]))
        if self.legacy:
            path = Path(override) if override is not None else declared
        else:
            require(not declared.is_absolute(), "v2 auxiliary path must be snapshot-relative")
            path = self.root / declared
            require(override is None, "v2 auxiliary source override is not permitted")
        require(path.is_file() and path.stat().st_size == int(record["size_bytes"]), "auxiliary preprocessing missing/size mismatch")
        require(sha256_file(path) == record["sha256"], "auxiliary preprocessing hash mismatch")
        return path

    @property
    def gpp_feature_names(self) -> tuple[str, ...]:
        names = (*FORCING_FEATURE_NAMES, *self.parameter_names, *SURFACE_NAMES, *UPSTREAM_NAMES)
        require(len(names) == 43, "GPP feature count invalid")
        return names

    @property
    def sr_feature_names(self) -> tuple[str, ...]:
        return (*self.gpp_feature_names, "GPP_predicted")


@dataclass(frozen=True)
class CoupledResult:
    site: str
    parameter_names: tuple[str, ...]
    parameters: np.ndarray
    time: np.ndarray
    totsomc: np.ndarray
    totsomn: np.ndarray
    gpp_raw: np.ndarray
    gpp: np.ndarray
    sr: np.ndarray
    provenance: dict[str, Any]


class GeneralCoupledInference:
    """Target-free coupled inference over a validated v1 or v2 snapshot."""

    def __init__(self, snapshot: CampaignSnapshot, artifacts: Mapping[str, Mapping[str, Any]],
                 manifest: Mapping[str, Any], *, artifact_manifest_sha256: str | None = None) -> None:
        self.snapshot = snapshot
        self.artifacts = {stage: dict(artifacts[stage]) for stage in STAGES}
        self.manifest = dict(manifest)
        self.artifact_manifest_sha256 = artifact_manifest_sha256
        require(self.manifest["snapshot_sha256"] == snapshot.snapshot_sha256, "coupled snapshot identity mismatch")
        require(self.manifest["global_split_sha256"] == sha256_file(snapshot.split_path), "coupled split identity mismatch")
        members = list(self.manifest["training_member_ids"])
        require(bool(members) and len(set(members)) == len(members) and set(members).issubset(snapshot.development_set), "coupled training membership mismatch")
        if self.manifest.get("schema") == "three-stage-coupled-artifact-package-v1":
            require(snapshot.legacy, "historical release requires PPE1 snapshot")
            require(members == list(snapshot.development_ranked), "historical coupled training membership mismatch")
        require(int(self.manifest["training_member_count"]) == len(members), "coupled training count mismatch")
        require(self.manifest["gpp_output_policy"] == GPP_POLICY, "coupled gate policy mismatch")
        require(self.manifest["fixed_test_fit_access"] is False, "coupled fixed-test fit access invalid")
        for stage, expected in (
            ("spinup", snapshot.feature_names),
            ("gpp", snapshot.gpp_feature_names),
            ("sr", snapshot.sr_feature_names),
        ):
            artifact = self.artifacts[stage]
            require(tuple(artifact["feature_names"]) == tuple(expected), f"{stage} feature order mismatch")
            require(artifact["snapshot_sha256"] == snapshot.snapshot_sha256, f"{stage} snapshot identity mismatch")
            require(artifact["global_split_sha256"] == sha256_file(snapshot.split_path), f"{stage} split identity mismatch")
            require(artifact["training_member_ids"] == members, f"{stage} training members mismatch")
            require(artifact["fixed_test_fit_access"] is False, f"{stage} fixed-test access invalid")
        require(self.artifacts["sr"]["gpp_output_policy"] == GPP_POLICY, "SR gate policy mismatch")
        self.release_name = str(self.manifest["release_name"])

    def validate_parameters(self, values: Sequence[float] | np.ndarray) -> np.ndarray:
        return self.snapshot.validate_parameters(values)

    def predict(
        self, parameter_matrix: Sequence[float] | np.ndarray, *, site: str,
        forcing: Mapping[str, np.ndarray], time: np.ndarray, start: int, end: int,
        member_chunk: int = 2,
    ) -> CoupledResult:
        matrix = self.validate_parameters(parameter_matrix)
        require(site in self.snapshot.sites, "unsupported inference site")
        require(type(member_chunk) is int and member_chunk > 0, "member_chunk must be positive")
        info = self.snapshot.time_metadata[site]
        axis = _exact_int_array(time, "inference input time").reshape(-1)
        require(0 <= start < end <= int(info["hour_count"]), "inference window outside selected site")
        require(start == 0 or start >= 720, "nonzero inference window requires 720 hours of history")
        require(axis.size == end and np.array_equal(axis, np.arange(end)), "inference time prefix invalid")
        engineered = forcing_features(forcing, axis, origin_day=int(info["origin_day"]), origin_hour=int(info["origin_hour"]))[start:end].astype(np.float32)
        context, _, surface = self.snapshot.site_context(site, include_targets=False, members=(self.snapshot.development_ranked[0],))
        spinup_x = np.column_stack((matrix, np.tile(context, (matrix.shape[0], 1))))
        cn = predict_compact_models(self.artifacts["spinup"], spinup_x)
        require(cn.shape == (matrix.shape[0], 2) and np.all(cn > 0), "spinup prediction invalid")
        hours = end - start
        raw_out = np.empty((matrix.shape[0], hours), dtype=np.float64)
        gated_out = np.empty_like(raw_out)
        sr_out = np.empty_like(raw_out)
        for first in range(0, matrix.shape[0], member_chunk):
            last = min(first + member_chunk, matrix.shape[0])
            count = last - first
            block = np.empty((count, hours, 43), dtype=np.float32)
            block[:, :, :len(FORCING_FEATURE_NAMES)] = engineered[None, :, :]
            static = np.column_stack((matrix[first:last], np.tile(surface, (count, 1)), cn[first:last]))
            block[:, :, len(FORCING_FEATURE_NAMES):] = static[:, None, :].astype(np.float32)
            raw = predict_gpp_artifact(self.artifacts["gpp"], block.reshape(-1, 43)).reshape(count, hours)
            gated = np.maximum(raw, 0.0)
            sr_features = np.empty((count, hours, 44), dtype=np.float32)
            sr_features[:, :, :-1] = block
            sr_features[:, :, -1] = gated.astype(np.float32)
            sr = predict_sr_artifact(self.artifacts["sr"], sr_features.reshape(-1, 44)).reshape(count, hours)
            require(np.all(np.isfinite(raw)) and np.all(np.isfinite(sr)), "flux prediction nonfinite")
            raw_out[first:last], gated_out[first:last], sr_out[first:last] = raw, gated, sr
        provenance = {
            "schema": "three-stage-general-coupled-inference-v1",
            "release_name": self.release_name,
            "artifact_manifest_sha256": self.artifact_manifest_sha256,
            "snapshot_sha256": self.snapshot.snapshot_sha256,
            "global_split_sha256": sha256_file(self.snapshot.split_path),
            "training_partition": "development",
            "training_member_count": int(self.manifest["training_member_count"]),
            "upstream_prediction_mode": "direct_in_sample",
            "gpp_output_policy": GPP_POLICY,
            "site": site, "site_time": dict(info),
            "start": start, "end": end,
            "parameter_names": list(self.snapshot.parameter_names),
            "output_units": dict(OUTPUT_UNITS),
            "contains_elm_truth": False, "training_or_fitting": False,
        }
        return CoupledResult(
            site=site, parameter_names=self.snapshot.parameter_names, parameters=matrix.copy(),
            time=axis[start:end].copy(), totsomc=cn[:, 0], totsomn=cn[:, 1],
            gpp_raw=raw_out, gpp=gated_out, sr=sr_out, provenance=provenance,
        )


def _stage_artifact(
    *, stage: str, snapshot: CampaignSnapshot, release_name: str,
    training_members: Sequence[str], payload: Mapping[str, Any], model_config: Mapping[str, Any],
) -> dict[str, Any]:
    names = {
        "spinup": snapshot.feature_names,
        "gpp": snapshot.gpp_feature_names,
        "sr": snapshot.sr_feature_names,
    }[stage]
    return {
        **dict(payload),
        "schema": f"three-stage-{stage}-coupled-release-v2",
        "release_name": release_name,
        "snapshot_sha256": snapshot.snapshot_sha256,
        "global_split_sha256": sha256_file(snapshot.split_path),
        "training_member_ids": list(training_members),
        "training_partition": "development",
        "fixed_test_fit_access": False,
        "upstream_prediction_mode": "direct_in_sample",
        "gpp_output_policy": GPP_POLICY,
        "feature_names": list(names),
        "feature_schema_sha256": schema_sha256(names),
        "model_config": dict(model_config),
        "parameter_metadata": snapshot.parameter_metadata,
        "time_metadata": snapshot.time_metadata,
        "output_units": OUTPUT_UNITS,
    }


def save_general_release(
    directory: Path, snapshot: CampaignSnapshot, artifacts: Mapping[str, Mapping[str, Any]],
    *, release_name: str, provenance: Mapping[str, Any],
) -> dict[str, Any]:
    require(not directory.exists(), "release output already exists")
    directory.mkdir(parents=True)
    records = []
    for stage in STAGES:
        path = directory / STAGE_FILENAMES[stage]
        with path.open("xb") as handle:
            pickle.dump(dict(artifacts[stage]), handle, protocol=pickle.HIGHEST_PROTOCOL)
        records.append({"stage": stage, "path": path.name, "size_bytes": path.stat().st_size, "sha256": sha256_file(path)})
    manifest = {
        "schema": PACKAGE_V2, "release_name": release_name,
        "snapshot_sha256": snapshot.snapshot_sha256,
        "global_split_sha256": sha256_file(snapshot.split_path),
        "training_member_ids": list(artifacts["spinup"]["training_member_ids"]),
        "training_member_count": len(artifacts["spinup"]["training_member_ids"]),
        "training_partition": "development", "fixed_test_fit_access": False,
        "upstream_prediction_mode": "direct_in_sample", "gpp_output_policy": GPP_POLICY,
        "sites": list(snapshot.sites),
        "feature_counts": {"spinup": 25, "gpp": 43, "sr": 44},
        "parameter_metadata": snapshot.parameter_metadata,
        "time_metadata": snapshot.time_metadata,
        "output_units": OUTPUT_UNITS, "provenance": dict(provenance), "files": records,
    }
    GeneralCoupledInference(snapshot, artifacts, manifest)
    _write_json(directory / "artifact_manifest.json", manifest)
    return manifest


def load_general_release(
    snapshot_root: Path | str, artifact_directory: Path | str, *,
    expected_snapshot_sha256: str, expected_split_sha256: str,
    expected_manifest_sha256: str,
) -> GeneralCoupledInference:
    snapshot = CampaignSnapshot(snapshot_root, verify_components=True)
    require(snapshot.snapshot_sha256 == expected_snapshot_sha256, "configured snapshot identity mismatch")
    require(sha256_file(snapshot.split_path) == expected_split_sha256, "configured split identity mismatch")
    directory = Path(artifact_directory)
    manifest_path = directory / "artifact_manifest.json"
    require(sha256_file(manifest_path) == expected_manifest_sha256, "configured release manifest identity mismatch")
    manifest = _json(manifest_path)
    if manifest.get("schema") == "three-stage-coupled-artifact-package-v1":
        require(snapshot.legacy, "historical release requires PPE1 snapshot")
        from .three_stage_coupled_release import load_artifacts
        old = ThreeStageSnapshot(snapshot.root, verify_component_hashes=True)
        spinup, gpp, sr, verified = load_artifacts(directory, old)
        require(verified == manifest, "historical release manifest changed")
        artifacts = {"spinup": spinup, "gpp": gpp, "sr": sr}
    else:
        require(manifest.get("schema") == PACKAGE_V2, "generalized release schema mismatch")
        require(manifest.get("sites") == list(snapshot.sites), "release site order mismatch")
        require(manifest.get("parameter_metadata") == snapshot.parameter_metadata, "release parameter metadata mismatch")
        require(manifest.get("time_metadata") == snapshot.time_metadata, "release time metadata mismatch")
        require(manifest.get("output_units") == OUTPUT_UNITS, "release output units mismatch")
        records = {record["stage"]: record for record in manifest["files"]}
        require(set(records) == set(STAGES), "release inventory mismatch")
        artifacts = {}
        for stage in STAGES:
            record = records[stage]
            path = directory / STAGE_FILENAMES[stage]
            require(record["path"] == path.name and path.stat().st_size == record["size_bytes"] and sha256_file(path) == record["sha256"], f"{stage} release payload mismatch")
            with path.open("rb") as handle:
                artifacts[stage] = pickle.load(handle)
            require(artifacts[stage]["schema"] == f"three-stage-{stage}-coupled-release-v2", f"{stage} release schema mismatch")
    return GeneralCoupledInference(snapshot, artifacts, manifest,
                                   artifact_manifest_sha256=expected_manifest_sha256)


def stage_release_envelope(snapshot: CampaignSnapshot, artifact_directory: Path,
                           family_root: Path, *, release_name: str, fixture_only: bool) -> dict[str, Any]:
    """Build a new hash-inventoried release and write its catalog last."""
    require(not family_root.exists(), "release family already exists")
    source_manifest = artifact_directory / "artifact_manifest.json"
    engine = load_general_release(snapshot.root, artifact_directory,
                                  expected_snapshot_sha256=snapshot.snapshot_sha256,
                                  expected_split_sha256=sha256_file(snapshot.split_path),
                                  expected_manifest_sha256=sha256_file(source_manifest))
    require(engine.release_name == release_name, "release envelope/package name mismatch")
    release_root = family_root / release_name
    payload_root = release_root / "artifact/coupled_artifacts"
    payload_root.parent.mkdir(parents=True)
    shutil.copytree(artifact_directory, payload_root)
    files = []
    for relative in ("artifact_manifest.json", *STAGE_FILENAMES.values()):
        path = payload_root / relative
        files.append({"path": str(path.relative_to(release_root)), "size_bytes": path.stat().st_size,
                      "sha256": sha256_file(path)})
    manifest = {
        "schema": "three-stage-coupled-release-manifest-v2", "release": release_name,
        "snapshot_sha256": snapshot.snapshot_sha256,
        "global_split_sha256": sha256_file(snapshot.split_path),
        "gpp_output_policy": GPP_POLICY,
        "sites": list(snapshot.sites), "time_metadata": snapshot.time_metadata,
        "parameter_metadata": snapshot.parameter_metadata, "output_units": OUTPUT_UNITS,
        "fixture_only": fixture_only, "files": files,
    }
    _write_json(release_root / "release_manifest.json", manifest)
    _write_json(family_root / "catalog.json", {
        "schema": "three-stage-coupled-release-catalog-v2", "current_release": release_name,
        "current_manifest": f"{release_name}/release_manifest.json",
        "current_manifest_sha256": sha256_file(release_root / "release_manifest.json"),
        "gpp_output_policy": GPP_POLICY, "fixture_only": fixture_only,
    })
    return manifest


def prepare_snapshot(source_root: Path, output_root: Path, *, sites: Sequence[str], hour_count_by_site: Mapping[str, int]) -> CampaignSnapshot:
    """Copy an explicit standardized source inventory into a hash-locked v2 snapshot.

    Source files, site/member mappings and time axes are validated after copying. Nothing is
    discovered by glob and the catalog is written only after all components pass validation.
    """
    chosen = tuple(sites)
    require(chosen and len(set(chosen)) == len(chosen) and all(site in SUPPORTED_SITES for site in chosen), "preparation site order invalid")
    require(set(hour_count_by_site) == set(chosen), "preparation site time inventory invalid")
    for site in chosen:
        require(_config_integer(hour_count_by_site[site], f"{site} hour count") >= CLIMATOLOGY_HOURS,
                f"{site} preparation coverage inadequate")
    require(not output_root.exists(), "prepared snapshot output exists")
    staging_root = output_root.with_name(output_root.name + ".staging")
    require(not staging_root.exists(), "prepared snapshot staging output exists")
    relative = [
        "common/parameters_v1.nc", "manifests/sources/common_v1.json",
        "splits/member_split.json", "params/names.txt",
        *(f"sites/{site}/input_data_v1.nc" for site in chosen),
        *(f"manifests/sources/{site}_v1.json" for site in chosen),
        *(f"auxiliary/{site}_spinup_preprocessing.nc" for site in chosen),
    ]
    staging_root.mkdir(parents=True)
    records: dict[str, dict[str, Any]] = {}
    for name in relative:
        src = source_root / name
        require(src.is_file(), f"declared preparation source missing: {name}")
        dest = staging_root / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dest)
        records[name] = {"path": name, "size_bytes": dest.stat().st_size, "sha256": sha256_file(dest)}
    with Dataset(str(staging_root / "common/parameters_v1.nc"), "r") as ds:
        member_count = len(ds.dimensions["member"])
    snapshot = {
        "schema": SNAPSHOT_V2, "revision": "r0001", "sites": list(chosen),
        "member_count": member_count,
        "hour_count_by_site": {site: int(hour_count_by_site[site]) for site in chosen},
        "split_path": "splits/member_split.json",
        "parameter_names_file": "params/names.txt",
        "artifacts": records,
        "preparation": {"source_root": str(source_root), "source_files_sha256": {name: record["sha256"] for name, record in records.items()}},
    }
    snapshot_path = staging_root / "manifests/dataset_snapshot_r0001.json"
    _write_json(snapshot_path, snapshot)
    _write_json(staging_root / "catalog.json", {
        "schema": CATALOG_V2, "current_snapshot": "manifests/dataset_snapshot_r0001.json",
        "current_snapshot_sha256": sha256_file(snapshot_path),
    })
    try:
        prepared = CampaignSnapshot(staging_root, verify_components=True)
        for site in chosen:
            prepared.auxiliary_preprocessing(site)
    except BaseException:
        shutil.rmtree(staging_root)
        raise
    staging_root.rename(output_root)
    return CampaignSnapshot(output_root, verify_components=True)


def validate_run_config(config: Mapping[str, Any], snapshot: CampaignSnapshot) -> dict[str, Any]:
    require(config.get("schema") == "three-stage-general-run-config-v1", "run configuration schema invalid")
    require(config.get("snapshot_sha256") == snapshot.snapshot_sha256, "run snapshot identity mismatch")
    require(config.get("global_split_sha256") == sha256_file(snapshot.split_path), "run split identity mismatch")
    require(tuple(config.get("sites", ())) == snapshot.sites, "run site order mismatch")
    require(config.get("gpp_output_policy") == GPP_POLICY, "run GPP policy mismatch")
    require(config.get("upstream_prediction_mode") == "direct_in_sample", "unsupported upstream prediction mode")
    fit_scope = config.get("fit_scope", "train_validation")
    require(fit_scope in {"train_validation", "all_development"}, "unsupported fit scope")
    mode = config.get("mode")
    require(mode in {"ppe1_default", "fixture_only", "configured"}, "unsupported run mode")
    for key in ("train_count", "validation_count", "repetition_count"):
        _config_integer(config[key], key)
    require(isinstance(config.get("site_windows"), Mapping), "site windows invalid")
    for site, pair in config["site_windows"].items():
        require(isinstance(pair, (list, tuple)) and len(pair) == 2, f"{site} time window invalid")
        for index, value in enumerate(pair):
            _config_integer(value, f"{site} time window {index}")
    model_configs = _validated_model_configs(config, mode)
    if mode == "ppe1_default":
        require(fit_scope == "train_validation", "PPE1 default is the 655/164 development experiment")
        require(snapshot.legacy, "PPE1 production mode requires historical snapshot")
        require((snapshot.member_count, len(snapshot.development_ranked), len(snapshot.fixed_test_ranked)) == (1024, 819, 205), "PPE1 population design changed")
        require((int(config["train_count"]), int(config["validation_count"]), int(config["repetition_count"])) == (655, 164, 20), "PPE1 experiment design changed")
    elif mode == "fixture_only":
        require(fit_scope == "train_validation", "fixture fit scope changed")
        require(not snapshot.legacy and config.get("fixture_only") is True, "fixture mode identity missing")
        require((snapshot.member_count, len(snapshot.development_ranked), len(snapshot.fixed_test_ranked)) == (8, 6, 2), "fixture population design changed")
        require((int(config["train_count"]), int(config["validation_count"]), int(config["repetition_count"])) == (4, 2, 2), "fixture split design changed")
    else:
        require(not snapshot.legacy and config.get("fixture_only") is False, "configured mode requires a generalized snapshot")
        design = config.get("design_authority", {})
        require(isinstance(design, dict) and isinstance(design.get("approved_iteration"), str) and design["approved_iteration"].startswith("iter"), "configured design approval identity missing")
        digest = design.get("approval_record_sha256")
        require(isinstance(digest, str) and len(digest) == 64 and all(char in "0123456789abcdef" for char in digest), "configured design approval hash invalid")
        for key, actual in (("member_count", snapshot.member_count),
                            ("development_count", len(snapshot.development_ranked)),
                            ("fixed_test_count", len(snapshot.fixed_test_ranked)),
                            ("train_count", int(config["train_count"])),
                            ("validation_count", int(config["validation_count"])),
                            ("repetition_count", int(config["repetition_count"]))):
            require(_config_integer(design.get(key), f"configured design {key}") == actual and
                    (actual > 0 or key == "validation_count" and fit_scope == "all_development"), f"configured design {key} mismatch")
    train = tuple(config["train_member_ids"])
    validation = tuple(config["validation_member_ids"])
    require(len(train) == int(config["train_count"]) and len(validation) == int(config["validation_count"]), "configured split counts invalid")
    require(len(train) + len(validation) == len(snapshot.development_ranked) and
            len(set(train + validation)) == len(snapshot.development_ranked) and
            set(train + validation) == snapshot.development_set, "configured split membership invalid")
    if fit_scope == "all_development":
        require(len(train) == len(snapshot.development_ranked) and not validation, "all-development fit scope invalid")
    windows = {site: tuple(int(v) for v in values) for site, values in config["site_windows"].items()}
    require(set(windows) == set(snapshot.sites), "configured time windows incomplete")
    for site, (start, end) in windows.items():
        require(start >= 720 and start < end <= snapshot.time_metadata[site]["hour_count"], f"{site} model window invalid")
        origin_hour = int(snapshot.time_metadata[site]["origin_hour"])
        require((origin_hour + start) % 24 == (origin_hour + end) % 24 == 0, f"{site} model days incomplete")
    require(type(config.get("release_name")) is str and
            re.fullmatch(r"release_[A-Za-z0-9_]+", config["release_name"]) is not None,
            "release name invalid")
    require(config.get("fixed_test_fit_access") is False and config.get("hyperparameter_search") is False, "prohibited run scope")
    effective_configs = {name: dict(value) for name, value in model_configs.items()}
    if mode == "fixture_only":
        for name in ("gpp_model_config", "sr_model_config"):
            effective_configs[name]["max_iter"] = 2
            effective_configs[name]["early_stopping"] = False
    return {**dict(config), **model_configs, "effective_model_configs": effective_configs,
            "site_windows": {site: list(windows[site]) for site in snapshot.sites}, "resolved_time_metadata": snapshot.time_metadata,
            "resolved_member_count": snapshot.member_count, "resolved_development_count": len(snapshot.development_ranked),
            "resolved_fixed_test_count": len(snapshot.fixed_test_ranked), "parameter_names": list(snapshot.parameter_names),
            "feature_counts": {"spinup": 25, "gpp": 43, "sr": 44}}


def _hourly_design(
    snapshot: CampaignSnapshot, site: str, members: Sequence[str], cn: np.ndarray,
    start: int, end: int,
) -> tuple[np.ndarray, np.ndarray]:
    raw, axis = snapshot.forcing(site, end)
    info = snapshot.time_metadata[site]
    engineered = forcing_features(raw, axis, origin_day=int(info["origin_day"]), origin_hour=int(info["origin_hour"]))[start:end].astype(np.float32)
    _, _, surface = snapshot.site_context(site, include_targets=False, members=members)
    parameters = snapshot.parameters(members)
    hours = end - start
    block = np.empty((len(members), hours, 43), dtype=np.float32)
    block[:, :, :len(FORCING_FEATURE_NAMES)] = engineered[None, :, :]
    static = np.column_stack((parameters, np.tile(surface, (len(members), 1)), cn))
    block[:, :, len(FORCING_FEATURE_NAMES):] = static[:, None, :].astype(np.float32)
    return block, axis


def _fit_hourly(
    X: np.ndarray, y: np.ndarray, *, model_config: Mapping[str, Any], fixture_only: bool,
) -> tuple[dict[str, Any], list[str]]:
    require(X.ndim == 2 and y.shape == (X.shape[0],) and np.all(np.isfinite(X)) and np.all(np.isfinite(y)), "hourly fit arrays invalid")
    x_scaler = StandardScaler().fit(X)
    y_scaler = StandardScaler().fit(y.reshape(-1, 1))
    settings = dict(model_config)
    if fixture_only:
        settings["max_iter"] = min(int(settings["max_iter"]), 2)
        settings["early_stopping"] = False
    settings["hidden_layer_sizes"] = tuple(settings["hidden_layer_sizes"])
    model = MLPRegressor(**settings)
    scaled_x = np.asarray(X, dtype=np.float32).copy()
    scaled_x -= np.asarray(x_scaler.mean_, dtype=np.float32)
    scaled_x /= np.asarray(x_scaler.scale_, dtype=np.float32)
    with warnings.catch_warnings(record=True) as observed:
        warnings.simplefilter("always", ConvergenceWarning)
        model.fit(scaled_x, y_scaler.transform(y.reshape(-1, 1)).ravel().astype(np.float32))
    payload = {"model": model, "x_mean": x_scaler.mean_, "x_scale": x_scaler.scale_,
               "y_mean": float(y_scaler.mean_[0]), "y_scale": float(y_scaler.scale_[0])}
    return payload, [str(item.message) for item in observed]


def fit_direct_chain(snapshot: CampaignSnapshot, config: Mapping[str, Any], output: Path) -> tuple[GeneralCoupledInference, dict[str, Any]]:
    """One bounded direct-sequential fit; no search and no fixed-test target access."""
    resolved = validate_run_config(config, snapshot)
    require(not output.exists(), "fit output exists")
    output.mkdir(parents=True)
    train = tuple(config["train_member_ids"])
    loaded = snapshot.load_rows(train, include_targets=True)
    spinup_fit = fit_compact_models(loaded, resolved["spinup_model_config"])
    cn_prediction = predict_compact_models(spinup_fit, loaded.X)
    gpp_blocks, gpp_targets, sr_targets = [], [], []
    rows_by_site: dict[str, dict[str, int]] = {}
    cursor = 0
    for site_index, site in enumerate(snapshot.sites):
        start, end = resolved["site_windows"][site]
        cn = cn_prediction[site_index * len(train):(site_index + 1) * len(train)]
        block, _ = _hourly_design(snapshot, site, train, cn, start, end)
        gpp_blocks.append(block.reshape(-1, 43))
        gpp_targets.append(snapshot.flux_targets(site, train, "GPP", start, end).reshape(-1))
        sr_targets.append(snapshot.flux_targets(site, train, "SR", start, end).reshape(-1))
        rows_by_site[site] = {"start": cursor, "end": cursor + block.shape[0] * block.shape[1], "hours": end - start}
        cursor = rows_by_site[site]["end"]
    X_gpp = np.vstack(gpp_blocks)
    y_gpp = np.concatenate(gpp_targets)
    gpp_payload, gpp_warnings = _fit_hourly(X_gpp, y_gpp, model_config=resolved["effective_model_configs"]["gpp_model_config"], fixture_only=False)
    gpp_temporary = {**gpp_payload, "feature_names": list(snapshot.gpp_feature_names)}
    gpp_raw = predict_gpp_artifact(gpp_temporary, X_gpp)
    gpp_gated = np.maximum(gpp_raw, 0.0)
    X_sr = np.column_stack((X_gpp, gpp_gated.astype(np.float32))).astype(np.float32)
    sr_payload, sr_warnings = _fit_hourly(X_sr, np.concatenate(sr_targets), model_config=resolved["effective_model_configs"]["sr_model_config"], fixture_only=False)
    release_name = str(config["release_name"])
    artifacts = {
        "spinup": _stage_artifact(stage="spinup", snapshot=snapshot, release_name=release_name, training_members=train, payload=spinup_fit, model_config=resolved["effective_model_configs"]["spinup_model_config"]),
        "gpp": _stage_artifact(stage="gpp", snapshot=snapshot, release_name=release_name, training_members=train, payload=gpp_payload, model_config=resolved["effective_model_configs"]["gpp_model_config"]),
        "sr": _stage_artifact(stage="sr", snapshot=snapshot, release_name=release_name, training_members=train, payload=sr_payload, model_config=resolved["effective_model_configs"]["sr_model_config"]),
    }
    package = output / "artifact_package"
    manifest = save_general_release(package, snapshot, artifacts, release_name=release_name,
                                    provenance={"fit_mode": "direct_in_sample", "fixture_only": config["mode"] == "fixture_only", "resolved_config_sha256": _digest_json(resolved)})
    reloaded = load_general_release(snapshot.root, package, expected_snapshot_sha256=snapshot.snapshot_sha256,
                                    expected_split_sha256=sha256_file(snapshot.split_path), expected_manifest_sha256=sha256_file(package / "artifact_manifest.json"))
    report = {
        "schema": "three-stage-general-fit-report-v1", "result": "pass", "fixture_only": config["mode"] == "fixture_only",
        "resolved_config": resolved, "resolved_config_sha256": _digest_json(resolved),
        "site_row_offsets": rows_by_site, "training_member_ids": list(train),
        "fixed_test_fit_access": False, "upstream_prediction_mode": "direct_in_sample",
        "gpp_output_policy": GPP_POLICY, "gpp_gate_exact": bool(np.array_equal(gpp_gated, np.maximum(gpp_raw, 0.0))),
        "artifact_manifest_sha256": sha256_file(package / "artifact_manifest.json"),
        "warnings": {"spinup": spinup_fit["convergence"], "gpp": gpp_warnings, "sr": sr_warnings},
    }
    _write_json(output / "fit_report.json", report)
    return reloaded, report


def _metrics(truth: np.ndarray, estimate: np.ndarray) -> dict[str, float | int]:
    observed = np.asarray(truth, dtype=np.float64).ravel()
    predicted = np.asarray(estimate, dtype=np.float64).ravel()
    require(observed.shape == predicted.shape and observed.size >= 2 and np.all(np.isfinite(observed)) and np.all(np.isfinite(predicted)), "metric arrays invalid")
    residual = predicted - observed
    denominator = float(np.sum((observed - observed.mean()) ** 2))
    require(denominator > 0, "R2 denominator invalid")
    return {"n": int(observed.size), "r2": float(1 - np.sum(residual ** 2) / denominator),
            "rmse": float(np.sqrt(np.mean(residual ** 2))), "mae": float(np.mean(np.abs(residual))),
            "bias": float(residual.mean()), "residual_std": float(residual.std(ddof=0))}


def evaluate_chain(snapshot: CampaignSnapshot, engine: GeneralCoupledInference, config: Mapping[str, Any]) -> dict[str, Any]:
    resolved = validate_run_config(config, snapshot)
    members = tuple(config["validation_member_ids"])
    parameters = snapshot.parameters(members)
    rows: list[dict[str, Any]] = []
    for site in snapshot.sites:
        start, end = resolved["site_windows"][site]
        forcing, time = snapshot.forcing(site, end)
        prediction = engine.predict(parameters, site=site, forcing=forcing, time=time, start=start, end=end, member_chunk=2)
        require(prediction.provenance["contains_elm_truth"] is False and prediction.provenance["training_or_fitting"] is False, "target-free inference violated")
        require(np.array_equal(prediction.gpp, np.maximum(prediction.gpp_raw, 0.0)), "GPP gate violated")
        context, cn_targets, _ = snapshot.site_context(site, include_targets=True, members=members)
        require(context.shape == (7,) and cn_targets is not None, "C/N evaluation target invalid")
        for target_index, target in enumerate(TARGETS):
            rows.append({"site": site, "target": target, "resolution": "member", "units": OUTPUT_UNITS[target],
                         **_metrics(cn_targets[:, target_index], getattr(prediction, target.lower()))})
        for target in ("GPP", "SR"):
            truth = snapshot.flux_targets(site, members, target, start, end)
            estimate = prediction.gpp if target == "GPP" else prediction.sr
            rows.append({"site": site, "target": target, "resolution": "hourly", "units": OUTPUT_UNITS[target],
                         **_metrics(truth, estimate)})
            require((snapshot.time_metadata[site]["origin_hour"] + start) % 24 == 0 and truth.shape[1] % 24 == 0, "daily aggregation requires complete aligned days")
            daily_truth = truth.reshape(len(members), -1, 24).mean(axis=2)
            daily_estimate = estimate.reshape(len(members), -1, 24).mean(axis=2)
            rows.append({"site": site, "target": target, "resolution": "daily", "units": OUTPUT_UNITS[target],
                         "daily_coverage_rule": "paired complete 24 hours; mean", **_metrics(daily_truth, daily_estimate)})
    return {"schema": "three-stage-general-evaluation-v1", "result": "pass", "partition": "validation",
            "member_ids": list(members), "snapshot_sha256": snapshot.snapshot_sha256,
            "release_name": engine.release_name, "metric_rows": rows, "row_count": len(rows),
            "site_windows": resolved["site_windows"], "target_free_inference": True, "gpp_gate_exact": True}


def plot_flux_diagnostics(snapshot: CampaignSnapshot, engine: GeneralCoupledInference,
                          config: Mapping[str, Any], output: Path) -> None:
    """Site-driven validation preview with the declared physical units and time origins."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    resolved = validate_run_config(config, snapshot)
    members = tuple(config["validation_member_ids"])
    first_parameter = snapshot.parameters(members[:1])
    fig, axes = plt.subplots(len(snapshot.sites), 2, figsize=(12, 2.6 * len(snapshot.sites)), squeeze=False)
    for row, site in enumerate(snapshot.sites):
        start, end = resolved["site_windows"][site]
        raw, axis = snapshot.forcing(site, end)
        estimate = engine.predict(first_parameter, site=site, forcing=raw, time=axis,
                                  start=start, end=end, member_chunk=1)
        for column, target in enumerate(("GPP", "SR")):
            truth = snapshot.flux_targets(site, members[:1], target, start, end)[0]
            predicted = estimate.gpp[0] if target == "GPP" else estimate.sr[0]
            axes[row, column].plot(estimate.time, truth, label="ELM target", lw=1)
            axes[row, column].plot(estimate.time, predicted, label="Surrogate", lw=1)
            axes[row, column].set_title(f"{site} {target} | {snapshot.time_metadata[site]['origin']}")
            axes[row, column].set_ylabel(OUTPUT_UNITS[target])
            axes[row, column].set_xlabel("Hours since site origin")
    axes[0, 0].legend(loc="best")
    fig.tight_layout()
    require(not output.exists(), "diagnostic figure exists")
    fig.savefig(output, dpi=150)
    plt.close(fig)
