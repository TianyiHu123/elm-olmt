"""Pure numerical likelihood kernels for the three-stage MCMC posterior."""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class FixedLikelihoodTarget:
    """A frozen, explicitly identified daily four-observable calibration target."""

    target_id: str = "L0"
    gpp_rho: float | None = None
    sr_rho: float | None = None

    def __post_init__(self) -> None:
        if self.target_id not in ("L0", "L1", "W4", "W8"):
            raise ValueError("unsupported likelihood target")
        if self.target_id != "L1" and (self.gpp_rho is not None or self.sr_rho is not None):
            raise ValueError("only L1 may contain fixed flux correlation")
        if self.target_id == "L1" and self.gpp_rho is None and self.sr_rho is None:
            raise ValueError("L1 requires at least one screened correlated flux group")
        for rho in (self.gpp_rho, self.sr_rho):
            if rho is not None and (not math.isfinite(float(rho)) or not 0.0 < float(rho) < 1.0):
                raise ValueError("fixed AR(1) correlation must be finite and in (0,1)")

    @property
    def cn_weight(self) -> int:
        return {"L0": 1, "L1": 1, "W4": 4, "W8": 8}[self.target_id]

    def identity(self) -> dict[str, object]:
        return {"target_id": self.target_id, "gpp_rho": self.gpp_rho,
                "sr_rho": self.sr_rho, "cn_weight": self.cn_weight,
                "calendar": "noleap", "correlation_policy": "fixed_gap_ar1_v1"}


def fixed_gap_ar1_gaussian_log_likelihood(
    observed: np.ndarray,
    predicted: np.ndarray,
    observation_sigma: np.ndarray,
    surrogate_rmse: float,
    calendar_days: np.ndarray,
    rho: float,
) -> float:
    """Normalized Gaussian likelihood with fixed marginal sigma and gap AR(1)."""

    obs = np.asarray(observed, dtype=np.float64)
    pred = np.asarray(predicted, dtype=np.float64)
    sigma_obs = np.asarray(observation_sigma, dtype=np.float64)
    days = np.asarray(calendar_days, dtype=np.int64)
    if (obs.ndim != 1 or obs.size == 0 or pred.shape != obs.shape
            or sigma_obs.shape != obs.shape or days.shape != obs.shape):
        raise ValueError("AR(1) inputs must be equal nonempty one-dimensional arrays")
    if (not np.all(np.isfinite(obs)) or not np.all(np.isfinite(pred))
            or not np.all(np.isfinite(sigma_obs)) or np.any(sigma_obs <= 0.0)):
        raise ValueError("AR(1) observations, predictions and uncertainty must be finite")
    rmse = float(surrogate_rmse)
    if not math.isfinite(rmse) or rmse <= 0.0:
        raise ValueError("AR(1) surrogate RMSE must be positive and finite")
    if not math.isfinite(float(rho)) or not 0.0 < float(rho) < 1.0:
        raise ValueError("AR(1) rho must be fixed in (0,1)")
    gaps = np.diff(days)
    if np.any(gaps <= 0):
        raise ValueError("AR(1) calendar dates must be strictly increasing")
    variance = np.square(sigma_obs) + rmse * rmse
    standardized = (obs - pred) / np.sqrt(variance)
    total = standardized[0] ** 2 + math.log(2.0 * math.pi * variance[0])
    if obs.size > 1:
        correlations = np.power(float(rho), gaps.astype(np.float64))
        innovation_variance = 1.0 - np.square(correlations)
        if np.any(innovation_variance <= 0.0):
            raise ValueError("AR(1) innovation covariance is not positive")
        innovations = standardized[1:] - correlations * standardized[:-1]
        total += float(np.sum(
            np.square(innovations) / innovation_variance
            + np.log(2.0 * math.pi * variance[1:] * innovation_variance),
            dtype=np.float64,
        ))
    return float(-0.5 * total)


def gaussian_log_likelihood(
    observed: np.ndarray,
    predicted: np.ndarray,
    observation_sigma: np.ndarray,
    surrogate_rmse: float,
) -> float:
    """Return a normalized independent Gaussian log likelihood."""

    obs = np.asarray(observed, dtype=np.float64)
    pred = np.asarray(predicted, dtype=np.float64)
    sigma = np.asarray(observation_sigma, dtype=np.float64)
    if obs.ndim != 1 or pred.shape != obs.shape or sigma.shape != obs.shape:
        raise ValueError("Gaussian inputs must be one-dimensional arrays with identical shape")
    if obs.size == 0:
        raise ValueError("Gaussian likelihood requires at least one observation")
    rmse = float(surrogate_rmse)
    if not np.all(np.isfinite(obs)) or not np.all(np.isfinite(pred)):
        raise ValueError("Gaussian observations and predictions must be finite")
    if not np.all(np.isfinite(sigma)) or np.any(sigma <= 0.0):
        raise ValueError("Gaussian observation sigma must be positive and finite")
    if not math.isfinite(rmse) or rmse <= 0.0:
        raise ValueError("Gaussian surrogate RMSE must be positive and finite")
    variance = np.square(sigma) + rmse * rmse
    residual = obs - pred
    terms = np.square(residual) / variance + np.log(2.0 * np.pi * variance)
    return float(-0.5 * np.sum(terms, dtype=np.float64))


def joint_cn_log_likelihood(
    observed_stocks: np.ndarray,
    predicted_full_profile_stocks: np.ndarray,
    depth_fraction: np.ndarray,
    total_bias_correction: np.ndarray,
    total_covariance: np.ndarray,
) -> float:
    """Return the normalized joint C/N log likelihood using stable solves."""

    observed = np.asarray(observed_stocks, dtype=np.float64)
    predicted = np.asarray(predicted_full_profile_stocks, dtype=np.float64)
    fraction = np.asarray(depth_fraction, dtype=np.float64)
    bias = np.asarray(total_bias_correction, dtype=np.float64)
    covariance = np.asarray(total_covariance, dtype=np.float64)
    for value, label in (
        (observed, "observed stocks"),
        (predicted, "predicted stocks"),
        (fraction, "depth fraction"),
        (bias, "bias correction"),
    ):
        if value.shape != (2,) or not np.all(np.isfinite(value)):
            raise ValueError(f"C/N {label} must be a finite length-two vector")
    if np.any(observed <= 0.0) or np.any(predicted <= 0.0) or np.any(fraction <= 0.0):
        raise ValueError("C/N observed, predicted, and depth-fraction values must be positive")
    if covariance.shape != (2, 2) or not np.all(np.isfinite(covariance)):
        raise ValueError("C/N covariance must be a finite 2x2 matrix")
    if not np.array_equal(covariance, covariance.T):
        raise ValueError("C/N covariance must be exactly symmetric")
    depth_prediction = fraction * predicted
    if not np.all(np.isfinite(depth_prediction)) or np.any(depth_prediction <= 0.0):
        raise ValueError("depth-adjusted C/N predictions must be positive and finite")
    try:
        cholesky = np.linalg.cholesky(covariance)
    except np.linalg.LinAlgError as exc:
        raise ValueError("C/N covariance must be positive definite") from exc
    residual = np.log(observed) - np.log(depth_prediction) + bias
    solved = np.linalg.solve(cholesky, residual)
    quadratic = float(np.dot(solved, solved))
    log_determinant = float(2.0 * np.sum(np.log(np.diag(cholesky))))
    return float(-0.5 * (quadratic + log_determinant + 2.0 * math.log(2.0 * math.pi)))
