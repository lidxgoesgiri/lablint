"""Linear fit y = slope·x + intercept (PRD 10.2, F-01)."""

import warnings
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

import numpy as np
from scipy import stats


@dataclass(frozen=True)
class Fit:
    slope: float
    intercept: float
    r2: float
    slope_u: float
    intercept_u: float
    method: Literal["linregress", "weighted"]


def fit(
    x: Sequence[float], y: Sequence[float], sigma: float | Sequence[float] | None = None
) -> Fit:
    """Ordinary least squares, or weighted least squares when y has uncertainties ``sigma``."""
    xa, ya = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    if xa.shape != ya.shape or xa.size < 3 or np.ptp(xa) == 0:
        raise ValueError("need at least three points with distinct x")
    ols = stats.linregress(xa, ya)
    r2 = float(ols.rvalue**2)
    if sigma is None:
        return Fit(
            float(ols.slope),
            float(ols.intercept),
            r2,
            float(ols.stderr),
            float(ols.intercept_stderr),
            "linregress",
        )
    w = 1 / np.broadcast_to(np.asarray(sigma, dtype=float), xa.shape)
    with np.errstate(all="ignore"), warnings.catch_warnings():
        warnings.simplefilter("ignore", np.exceptions.RankWarning)
        (slope, intercept), cov = np.polyfit(xa, ya, 1, w=w, cov="unscaled")
        u_slope, u_intercept = np.sqrt(np.diag(cov))
    result = Fit(float(slope), float(intercept), r2, float(u_slope), float(u_intercept), "weighted")
    if not all(np.isfinite([result.slope, result.intercept, result.slope_u, result.intercept_u])):
        raise ValueError("weighted fit is numerically unstable")
    return result
