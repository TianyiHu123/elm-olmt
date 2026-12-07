"""PPE2 conditional prior-unit/logit coordinates with explicit endpoint rejection.

The finite-precision policy is intentionally independent of the historical
PPE1 ULP repair policy. A rounded unit or physical endpoint is a classified
failure; no sampler state or physical parameter is clipped or resampled.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from .mcmc_prior import LOG_PARAMETERS, PARAMETER_NAMES, PPE2, Prior18
from .mcmc_three_stage_sampler_geometry import (
    BoundaryMapResult, CoordinateSaturation, PhysicalMappingError, _matrix, _sigmoid,
)


COORDINATE_SYSTEM_ID = "ppe2_prior_unit_logit_boundary_v1"
POLICY_PATH = Path(__file__).resolve().parents[1] / "development/mcmc_optimization/slurm/iter014/ppe2_numerical_policy.json"
NUMERICAL_POLICY_SHA256 = "eed030f78d57c6ee35def17c7e9d117a226cb529f90a2c33bd67f29c9dbd8d88"
POLICY_KEYS = frozenset({
    "schema", "coordinate_system_id", "prior_id", "unit_endpoint", "physical_endpoint",
    "out_of_support", "physical_repair", "jacobian", "conditional_ks4",
    "conditional_frootcn",
})


@dataclass(frozen=True)
class PPE2PriorUnitLogitBoundaryGeometry:
    prior: Prior18
    numerical_policy_sha256: str

    def __post_init__(self) -> None:
        if self.prior.prior_id != PPE2 or self.prior.names != PARAMETER_NAMES:
            raise ValueError("PPE2 boundary geometry requires the canonical 18-parameter PPE2 prior")
        raw = POLICY_PATH.read_bytes()
        if (self.numerical_policy_sha256 != NUMERICAL_POLICY_SHA256
                or hashlib.sha256(raw).hexdigest() != NUMERICAL_POLICY_SHA256):
            raise ValueError("PPE2 coordinate numerical-policy identity mismatch")
        policy = json.loads(raw)
        if (frozenset(policy) != POLICY_KEYS
                or policy.get("schema") != "mcmc-ppe2-boundary-numerical-policy-v1"
                or policy.get("coordinate_system_id") != COORDINATE_SYSTEM_ID
                or policy.get("prior_id") != PPE2
                or policy.get("physical_repair") != "none"
                or policy.get("unit_endpoint") != "reject_with_unit_saturation_event"
                or policy.get("physical_endpoint") != "reject_with_physical_mapping_event"
                or policy.get("out_of_support") != "reject_with_physical_mapping_event"
                or policy.get("jacobian") != "analytic_at_original_finite_logit"
                or policy.get("conditional_ks4") != "log_uniform_8e-5_to_min_1e-3_ks3"
                or policy.get("conditional_frootcn") != "uniform_valid_interval"):
            raise ValueError("unsupported PPE2 coordinate numerical policy")

    @property
    def coordinate_system_id(self) -> str:
        return COORDINATE_SYSTEM_ID

    @property
    def supports_boundary_events(self) -> bool:
        return True

    @property
    def reject_physical_mapping_errors(self) -> bool:
        return True

    def sampler_to_unit(self, sampler: np.ndarray) -> np.ndarray:
        z, scalar = _matrix(sampler, name="sampler coordinates")
        unit = _sigmoid(z)
        invalid = np.argwhere((unit <= 0.0) | (unit >= 1.0))
        if invalid.size:
            row, index = (int(value) for value in invalid[0])
            error = CoordinateSaturation("finite PPE2 logit saturated a unit endpoint")
            error.details = {
                "kind": "unit_saturation", "row": row, "index": index,
                "z": float(z[row, index]), "unit": float(unit[row, index]),
                "policy_sha256": self.numerical_policy_sha256,
            }
            raise error
        return unit[0] if scalar else unit

    def _interval(self, index: int, physical: np.ndarray) -> tuple[float, float]:
        if index == 6:
            low, high = self.prior.ks4_bounds(float(physical[5]))
            return float(low), float(high)
        if index == 17:
            low, high = self.prior.cn_bounds(float(physical[16]))
            return float(low), float(high)
        return float(self.prior.lower[index]), float(self.prior.upper[index])

    def map_with_jacobian(self, sampler: np.ndarray) -> BoundaryMapResult:
        z, scalar = _matrix(sampler, name="sampler coordinates")
        if not scalar:
            raise ValueError("map_with_jacobian requires one 18-parameter vector")
        row = z[0]
        unit = np.asarray(self.sampler_to_unit(row), dtype=np.float64)
        physical = np.empty(18, dtype=np.float64)
        log_dphysical_dunit = 0.0
        for index, name in enumerate(self.prior.names):
            low, high = self._interval(index, physical)
            if not (math.isfinite(low) and math.isfinite(high) and low < high
                    and (name not in LOG_PARAMETERS or low > 0.0)):
                raise PhysicalMappingError("invalid PPE2 physical interval", {
                    "kind": "invalid_conditional_interval", "index": index,
                    "lower": low, "upper": high,
                })
            u = float(unit[index])
            if name in LOG_PARAMETERS:
                log_ratio = math.log(high / low)
                value = (low * math.exp(u * log_ratio) if u <= 0.5
                         else high * math.exp((u - 1.0) * log_ratio))
                term = math.log(value) + math.log(log_ratio)
            else:
                value = (low + u * (high - low) if u <= 0.5
                         else high - (1.0 - u) * (high - low))
                term = math.log(high - low)
            if not (math.isfinite(value) and low < value < high):
                raise PhysicalMappingError("PPE2 mapping reached a physical endpoint", {
                    "kind": "physical_endpoint" if math.isfinite(value) else "nonfinite_physical",
                    "index": index, "parameter": name, "z": float(row[index]),
                    "unit": u, "physical": value, "lower": low, "upper": high,
                    "policy_sha256": self.numerical_policy_sha256,
                })
            physical[index] = value
            log_dphysical_dunit += term
        if not bool(self.prior.support_mask(physical)):
            raise PhysicalMappingError("PPE2 mapping escaped physical support", {
                "kind": "out_of_support", "physical": physical.tolist(),
                "policy_sha256": self.numerical_policy_sha256,
            })
        log_dunit_dsampler = -np.logaddexp(0.0, -row) - np.logaddexp(0.0, row)
        jacobian = float(log_dphysical_dunit + np.sum(log_dunit_dsampler))
        if not math.isfinite(jacobian):
            raise PhysicalMappingError("nonfinite PPE2 analytic Jacobian", {
                "kind": "nonfinite_jacobian", "z": row.tolist(),
            })
        return BoundaryMapResult(physical, unit, jacobian, ())

    def sampler_to_physical(self, sampler: np.ndarray) -> np.ndarray:
        z, scalar = _matrix(sampler, name="sampler coordinates")
        physical = np.asarray([self.map_with_jacobian(row).physical for row in z], dtype=np.float64)
        return physical[0] if scalar else physical

    def physical_to_unit(self, physical: np.ndarray) -> np.ndarray:
        theta, scalar = _matrix(physical, name="physical parameters")
        if not np.all(np.asarray(self.prior.support_mask(theta), dtype=bool)):
            raise ValueError("physical parameters are outside PPE2 support")
        unit = np.empty_like(theta)
        for row_index, row in enumerate(theta):
            for index, name in enumerate(self.prior.names):
                low, high = self._interval(index, row)
                value = float(row[index])
                if name in LOG_PARAMETERS:
                    unit[row_index, index] = math.log(value / low) / math.log(high / low)
                else:
                    unit[row_index, index] = (value - low) / (high - low)
        invalid = np.argwhere((unit <= 0.0) | (unit >= 1.0))
        if invalid.size:
            row_index, index = (int(value) for value in invalid[0])
            error = CoordinateSaturation("PPE2 physical parameter maps to a unit endpoint")
            error.details = {
                "kind": "inverse_unit_saturation", "row": row_index, "index": index,
                "physical": float(theta[row_index, index]),
                "unit": float(unit[row_index, index]),
                "policy_sha256": self.numerical_policy_sha256,
            }
            raise error
        replay = self.sampler_to_physical(np.log(unit) - np.log1p(-unit))
        if not np.allclose(replay, theta, rtol=1.0e-12, atol=0.0):
            raise PhysicalMappingError("PPE2 physical/unit inverse replay failed", {
                "kind": "inverse_replay", "maximum_absolute_difference": float(np.max(np.abs(replay - theta))),
            })
        return unit[0] if scalar else unit

    def physical_to_sampler(self, physical: np.ndarray) -> np.ndarray:
        unit = self.physical_to_unit(physical)
        return np.log(unit) - np.log1p(-unit)

    def log_abs_det_dphysical_dsampler(self, sampler: np.ndarray) -> np.ndarray | float:
        z, scalar = _matrix(sampler, name="sampler coordinates")
        values = np.asarray([self.map_with_jacobian(row).log_abs_det_jacobian for row in z])
        return float(values[0]) if scalar else values
