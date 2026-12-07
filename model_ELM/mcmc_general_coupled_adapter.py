"""Validated, target-free adapter for generalized coupled surrogate packages.

Scientific release paths and fingerprints are caller configuration. The
registered algorithm binds the selected inference source implementation.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import time
from typing import Any, Mapping

import numpy as np

from .mcmc_prior import PARAMETER_NAMES, PPE2, Prior18
from .mcmc_three_stage_artifacts import sha256_file


SCHEMA = "mcmc-general-coupled-adapter-config-v1"
IMPLEMENTATION_ID = "general-coupled-predict-to-arrays-v1"
STABLE_IMPLEMENTATION_ID = "general-coupled-canonical-member-batch-v1"
REGISTERED_IMPLEMENTATIONS = frozenset({IMPLEMENTATION_ID, STABLE_IMPLEMENTATION_ID})
SELECTED_IMPLEMENTATION_HASHES = {
    "three_stage_general.py": "62e2449d2c99edb4c474927caf6b72ddaceeffbc7830fe3dbd24104712cb1a02",
    "three_stage_data.py": "9a48353ea33cdd7dceb020e792e8f5745178a81ef2e6e517374873574b7941c5",
    "three_stage_gpp.py": "e2c22e556a2b23901dc6ca38feadcac9b8c7a7d96032c8de07f37d486bc3a818",
    "three_stage_spinup.py": "f16b4699dde22310b0ad32d86d3ddad342c4021fc38fee53d451df60d2caf72c",
    "three_stage_spinup_release.py": "7a1009b189f3be3cadd8a7977a64794f1466374c874248e2744536b586b3a303",
    "three_stage_sr.py": "b1db611c3fa3592623f7fdddf515b67331a42fb210001461a11bee511fb38710",
}
INTERFACE_FILES = (
    "interface/inference_contract.json", "interface/parameter_support.json",
    "interface/feature_schema.json", "interface/mcmc_compatibility.json",
)


def _json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"expected JSON object: {path}")
    return value


def _require_hash(path: Path, expected: str, label: str) -> None:
    if not path.is_file() or sha256_file(path) != expected:
        raise ValueError(f"{label} missing or SHA-256 mismatch: {path}")


@dataclass(frozen=True)
class GeneralCoupledReleaseConfig:
    schema: str
    implementation_id: str
    prior_id: str
    release_id: str
    release_root: Path
    snapshot_root: Path
    uncertainty_root: Path
    release_manifest_sha256: str
    catalog_sha256: str
    snapshot_sha256: str
    split_sha256: str
    artifact_manifest_sha256: str
    interface_hashes: Mapping[str, str]
    implementation_hashes: Mapping[str, str]
    uncertainty_handoff_sha256: str
    uncertainty_manifest_sha256: str
    uncertainty_validation_sha256: str
    sites: tuple[str, ...]
    site_windows: Mapping[str, tuple[int, int]]

    def validate(self, prior: Prior18) -> dict[str, Any]:
        if self.schema != SCHEMA or self.implementation_id not in REGISTERED_IMPLEMENTATIONS:
            raise ValueError("unregistered generalized inference adapter")
        if self.prior_id != PPE2 or prior.prior_id != self.prior_id:
            raise ValueError("generalized adapter prior mismatch")
        if not self.release_id or Path(self.release_id).name != self.release_id:
            raise ValueError("invalid configured surrogate release ID")
        root = Path(self.release_root).resolve()
        snapshot_root = Path(self.snapshot_root).resolve()
        if not root.is_dir() or not snapshot_root.is_dir() or root.name != self.release_id:
            raise ValueError("configured surrogate or snapshot root missing")
        if (dict(self.implementation_hashes) != SELECTED_IMPLEMENTATION_HASHES
                or set(self.interface_hashes) != set(INTERFACE_FILES)):
            raise ValueError("unregistered implementation or incomplete interface hashes")
        if set(self.site_windows) != set(self.sites) or any(
            len(window) != 2 or type(window[0]) is not int or type(window[1]) is not int
            or window[0] < 720 or window[0] >= window[1]
            for window in self.site_windows.values()
        ):
            raise ValueError("invalid configured surrogate site windows")
        module_root = Path(__file__).resolve().parent
        for name, expected in SELECTED_IMPLEMENTATION_HASHES.items():
            _require_hash(module_root / name, expected, f"inference source {name}")
        manifest_path = root / "release_manifest.json"
        _require_hash(manifest_path, self.release_manifest_sha256, "surrogate release manifest")
        _require_hash(root.parent / "catalog.json", self.catalog_sha256, "surrogate catalog")
        manifest = _json(manifest_path)
        catalog = _json(root.parent / "catalog.json")
        if (manifest.get("schema") != "three-stage-coupled-release-manifest-v2"
                or manifest.get("release") != self.release_id
                or manifest.get("snapshot_sha256") != self.snapshot_sha256
                or manifest.get("global_split_sha256") != self.split_sha256
                or manifest.get("gpp_output_policy") != "hard_zero_v1"
                or manifest.get("fixture_only") is not False
                or manifest.get("training_member_count") != 819
                or manifest.get("fixed_test_evaluation_count") != 205
                or tuple(manifest.get("sites", ())) != self.sites):
            raise ValueError("configured surrogate manifest scientific identity mismatch")
        if (catalog.get("current_release") != self.release_id
                or catalog.get("current_manifest_sha256") != self.release_manifest_sha256):
            raise ValueError("surrogate catalog selection mismatch")
        uncertainty_root = Path(self.uncertainty_root).resolve()
        if not uncertainty_root.is_relative_to(root):
            raise ValueError("uncertainty handoff lies outside configured surrogate release")
        for name, expected in (
            ("uncertainty_handoff.json", self.uncertainty_handoff_sha256),
            ("products_manifest.json", self.uncertainty_manifest_sha256),
            ("final_validation_report.json", self.uncertainty_validation_sha256),
        ):
            _require_hash(uncertainty_root / name, expected, f"surrogate uncertainty {name}")
        records = manifest.get("files")
        if not isinstance(records, list) or not records:
            raise ValueError("surrogate release payload inventory missing")
        seen: set[str] = set()
        for record in records:
            relative = record["path"]
            path = (root / relative).resolve()
            if relative in seen or not path.is_relative_to(root) or not path.is_file():
                raise ValueError("duplicate, escaping, or missing surrogate payload")
            seen.add(relative)
            if path.stat().st_size != int(record["size_bytes"]):
                raise ValueError(f"surrogate payload size mismatch: {relative}")
            _require_hash(path, record["sha256"], f"surrogate payload {relative}")
        artifact_relative = "artifact/coupled_artifacts/artifact_manifest.json"
        if artifact_relative not in seen:
            raise ValueError("inner artifact manifest omitted from surrogate release")
        _require_hash(root / artifact_relative, self.artifact_manifest_sha256, "inner artifact manifest")
        for relative, expected in self.interface_hashes.items():
            if relative not in seen:
                raise ValueError(f"interface absent from release manifest: {relative}")
            _require_hash(root / relative, expected, f"surrogate interface {relative}")
        contract = _json(root / "interface/inference_contract.json")
        support = _json(root / "interface/parameter_support.json")
        features = _json(root / "interface/feature_schema.json")
        compatibility = _json(root / "interface/mcmc_compatibility.json")
        if (contract.get("schema") != "three-stage-coupled-inference-contract-v2"
                or contract.get("entry_point") != "model_ELM.three_stage_general.load_general_release"
                or contract.get("array_writing_interface") != "GeneralCoupledInference.predict_to_arrays"
                or contract.get("target_free") is not True
                or contract.get("calendar") != "noleap"
                or contract.get("minimum_antecedent_hours") != 720
                or contract.get("gpp_output_policy") != "hard_zero_v1"
                or contract.get("artifact_manifest_sha256") != self.artifact_manifest_sha256
                or tuple(contract.get("sites", ())) != self.sites):
            raise ValueError("inference contract mismatch")
        if (support.get("schema") != "three-stage-ppe2-parameter-support-v1"
                or tuple(support.get("parameter_order", ())) != PARAMETER_NAMES
                or tuple(support.get("parameter_metadata", {}).get("physical_names", ())) != PARAMETER_NAMES
                or not np.array_equal(np.asarray(support["parameter_metadata"]["ensemble_pmin"]), prior.lower)
                or not np.array_equal(np.asarray(support["parameter_metadata"]["ensemble_pmax"]), prior.upper)):
            raise ValueError("surrogate and authoritative prior support mismatch")
        authoritative = _json(prior.metadata_file)
        for constraint in ("ks4_constraint", "cn_constraint"):
            if support["parameter_metadata"].get(constraint) != authoritative.get(constraint):
                raise ValueError(f"surrogate and authoritative prior {constraint} mismatch")
        if (features.get("schema") != "three-stage-coupled-feature-schema-v2"
                or features.get("counts") != {"spinup": 25, "gpp": 43, "sr": 44}
                or tuple(features.get("sites", ())) != self.sites
                or tuple(features.get("names", {}).get("spinup", ())[:18]) != PARAMETER_NAMES):
            raise ValueError("surrogate feature schema mismatch")
        if (compatibility.get("schema") != "three-stage-ppe2-mcmc-handoff-v1"
                or compatibility.get("uncertainty_partition") != "development_only"
                or compatibility.get("mcmc_integration_or_depth_operator_performed") is not False):
            raise ValueError("surrogate MCMC handoff mismatch")
        for site in self.sites:
            if contract.get("site_windows", {}).get(site) != list(self.site_windows[site]):
                raise ValueError(f"surrogate site window mismatch: {site}")
        return contract


class GeneralPredictEngine:
    def __init__(self, engine: Any, *, config: GeneralCoupledReleaseConfig):
        self.engine = engine
        self.config = config

    def _predict_canonical_member_batch(
        self, values: np.ndarray, *, site: str, forcing: Mapping[str, np.ndarray],
        time: np.ndarray, start: int, end: int, member_chunk: int,
        raw: np.ndarray, gated: np.ndarray, sr: np.ndarray,
    ) -> np.ndarray:
        """Keep outer member chunks while fixing each flux model's row shape.

        The selected release uses float32 MLP inference. Its matrix-product
        rounding changes with the number of members passed to one model call.
        One physical member per model call reproduces the selected released
        chunk-1 path for the same complete parameter matrix. The requested
        member_chunk still bounds feature construction and working memory.
        """
        from .three_stage_general import forcing_features
        from .three_stage_gpp import FORCING_FEATURE_NAMES, predict_artifact as predict_gpp
        from .three_stage_spinup import predict_compact_models
        from .three_stage_sr import predict_artifact as predict_sr

        matrix = self.engine.validate_parameters(values)
        if site not in self.engine.snapshot.sites or type(member_chunk) is not int or member_chunk < 1:
            raise ValueError("unsupported site or member chunk")
        info = self.engine.snapshot.time_metadata[site]
        axis = np.asarray(time)
        if (axis.ndim != 1 or not np.issubdtype(axis.dtype, np.integer)
                or axis.size != end or not np.array_equal(axis, np.arange(end))
                or not 0 <= start < end <= int(info["hour_count"])
                or (start != 0 and start < 720)):
            raise ValueError("canonical inference time or history mismatch")
        model_start, model_end = self.engine.manifest["site_windows"][site]
        if not model_start <= start < end <= model_end:
            raise ValueError("canonical inference outside released site window")
        engineered = forcing_features(
            forcing, axis, origin_day=int(info["origin_day"]),
            origin_hour=int(info["origin_hour"]),
        )[start:end].astype(np.float32)
        context, _, surface = self.engine.snapshot.site_context(
            site, include_targets=False,
            members=(self.engine.snapshot.development_ranked[0],),
        )
        spinup_x = np.column_stack((matrix, np.tile(context, (len(matrix), 1))))
        cn = predict_compact_models(self.engine.artifacts["spinup"], spinup_x)
        if cn.shape != (len(matrix), 2) or not np.all(cn > 0):
            raise ValueError("canonical spinup predictions invalid")
        hours = end - start
        for first in range(0, len(matrix), member_chunk):
            last = min(first + member_chunk, len(matrix))
            count = last - first
            block = np.empty((count, hours, 43), dtype=np.float32)
            block[:, :, :len(FORCING_FEATURE_NAMES)] = engineered[None, :, :]
            static = np.column_stack((matrix[first:last],
                                      np.tile(surface, (count, 1)), cn[first:last]))
            block[:, :, len(FORCING_FEATURE_NAMES):] = static[:, None, :].astype(np.float32)
            for local in range(count):
                index = first + local
                raw_member = predict_gpp(self.engine.artifacts["gpp"], block[local])
                gated_member = np.maximum(raw_member, 0.0)
                sr_features = np.empty((hours, 44), dtype=np.float32)
                sr_features[:, :-1] = block[local]
                sr_features[:, -1] = gated_member.astype(np.float32)
                sr_member = predict_sr(self.engine.artifacts["sr"], sr_features)
                if not np.all(np.isfinite(raw_member)) or not np.all(np.isfinite(sr_member)):
                    raise ValueError("canonical flux predictions nonfinite")
                raw[index] = raw_member
                gated[index] = gated_member
                sr[index] = sr_member
        return cn

    def predict(self, parameter_matrix: np.ndarray, *, site: str,
                forcing: Mapping[str, np.ndarray], time: np.ndarray,
                start: int, end: int, member_chunk: int):
        from .three_stage_general import CoupledResult
        values = np.asarray(parameter_matrix, dtype=np.float64)
        if values.ndim != 2 or values.shape[1] != 18 or values.shape[0] == 0:
            raise ValueError("generalized inference requires a nonempty (n,18) batch")
        shape = (values.shape[0], end - start)
        raw = np.empty(shape, dtype=np.float64)
        gated = np.empty(shape, dtype=np.float64)
        sr = np.empty(shape, dtype=np.float64)
        if self.config.implementation_id == STABLE_IMPLEMENTATION_ID:
            cn = self._predict_canonical_member_batch(
                values, site=site, forcing=forcing, time=time, start=start,
                end=end, member_chunk=member_chunk, raw=raw, gated=gated, sr=sr,
            )
        else:
            cn = self.engine.predict_to_arrays(
                values, site=site, forcing=forcing, time=time, start=start, end=end,
                gpp_raw_output=raw, gpp_output=gated, sr_output=sr,
                member_chunk=member_chunk,
            )
        if (cn.shape != (values.shape[0], 2)
                or not np.array_equal(gated, np.maximum(raw, 0.0))
                or not np.all(np.isfinite(sr))):
            raise ValueError("generalized inference output contract mismatch")
        return CoupledResult(
            site=site, parameter_names=PARAMETER_NAMES, parameters=values,
            time=np.asarray(time[start:end], dtype=np.int64),
            totsomc=np.asarray(cn[:, 0]), totsomn=np.asarray(cn[:, 1]),
            gpp_raw=raw, gpp=gated, sr=sr,
            provenance={
                "schema": "three-stage-general-coupled-inference-v1",
                "entry_point": ("GeneralCoupledInference.predict_to_arrays"
                                if self.config.implementation_id == IMPLEMENTATION_ID
                                else "registered_canonical_member_batch_adapter"),
                "release_name": self.config.release_id,
                "release_manifest_sha256": self.config.release_manifest_sha256,
                "catalog_sha256": self.config.catalog_sha256,
                "artifact_manifest_sha256": self.config.artifact_manifest_sha256,
                "snapshot_sha256": self.config.snapshot_sha256,
                "global_split_sha256": self.config.split_sha256,
                "implementation_id": self.config.implementation_id,
                "implementation_hashes": dict(self.config.implementation_hashes),
                "training_partition": "development",
                "training_member_count": int(self.engine.manifest["training_member_count"]),
                "upstream_prediction_mode": "direct_in_sample",
                "gpp_output_policy": "hard_zero_v1",
                "site": site,
                "site_time": dict(self.engine.snapshot.time_metadata[site]),
                "start": start, "end": end,
                "parameter_names": list(PARAMETER_NAMES),
                "output_units": dict(self.engine.manifest["output_units"]),
                "contains_elm_truth": False, "training_or_fitting": False,
            },
        )


@dataclass(frozen=True)
class LoadedGeneralCoupledRelease:
    engine: GeneralPredictEngine
    config: GeneralCoupledReleaseConfig
    compatibility_layer: str
    loading_seconds: dict[str, float]


def load_general_coupled_release(*, prior: Prior18,
                                 config: GeneralCoupledReleaseConfig) -> LoadedGeneralCoupledRelease:
    started = time.perf_counter()
    config.validate(prior)
    from .three_stage_general import load_general_release
    engine = load_general_release(
        config.snapshot_root, Path(config.release_root) / "artifact/coupled_artifacts",
        expected_snapshot_sha256=config.snapshot_sha256,
        expected_split_sha256=config.split_sha256,
        expected_manifest_sha256=config.artifact_manifest_sha256,
    )
    if (tuple(engine.snapshot.sites) != config.sites
            or engine.release_name != config.release_id
            or tuple(engine.snapshot.parameter_names) != PARAMETER_NAMES
            or engine.snapshot.parameter_metadata != _json(
                Path(config.release_root) / "interface/parameter_support.json"
            )["parameter_metadata"]
            or engine.manifest.get("site_windows") != {
                site: list(config.site_windows[site]) for site in config.sites
            }
            or engine.manifest.get("fit_scope") != "all_development"
            or engine.manifest.get("training_member_count") != 819
            or engine.manifest.get("fixed_test_fit_access") is not False):
        raise ValueError("loaded generalized release conflicts with configured identity")
    return LoadedGeneralCoupledRelease(
        engine=GeneralPredictEngine(engine, config=config),
        config=config,
        compatibility_layer=("GeneralCoupledInference.predict_to_arrays"
                             if config.implementation_id == IMPLEMENTATION_ID
                             else "registered_canonical_member_batch_adapter"),
        loading_seconds={"total_seconds": time.perf_counter() - started},
    )
