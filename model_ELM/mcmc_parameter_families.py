"""Reusable descriptive family assignment and multi-observable candidate filters."""
from __future__ import annotations

import numpy as np


def nearest_prior_unit_family(unit: np.ndarray, centers: np.ndarray) -> np.ndarray:
    """Assign only to already justified descriptive centers; infer no mode mass."""
    values = np.asarray(unit, dtype=np.float64)
    references = np.asarray(centers, dtype=np.float64)
    if (values.ndim != 2 or references.ndim != 2 or values.shape[1] != references.shape[1]
            or references.shape[0] == 0 or not np.all(np.isfinite(values))
            or not np.all(np.isfinite(references))):
        raise ValueError("invalid prior-unit family geometry")
    return np.argmin(np.sum((values[:, None, :] - references[None, :, :])**2, axis=2), axis=1)


def nondominated_error_indices(errors: np.ndarray) -> np.ndarray:
    """Minimize GPP, SR, absolute C, absolute N errors without scalar weights."""
    values = np.asarray(errors, dtype=np.float64)
    if values.ndim != 2 or values.shape[1] != 4 or not np.all(np.isfinite(values)):
        raise ValueError("four finite candidate errors are required")
    keep = np.ones(len(values), dtype=bool)
    for index, row in enumerate(values):
        if np.any(np.all(values <= row, axis=1) & np.any(values < row, axis=1)):
            keep[index] = False
    return np.flatnonzero(keep)
