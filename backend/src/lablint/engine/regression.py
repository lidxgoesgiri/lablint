"""Linear fit y = slope·x + intercept (PRD 10.2, F-01)."""

from dataclasses import dataclass
from typing import Literal, Sequence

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


def fit(x: Sequence[float], y: Sequence[float], sigma: float | Sequence[float] | None = None) -> Fit:
    """Ordinary least squares, or weighted least squares when y has uncertainties ``sigma``."""
    x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    if x.shape != y.shape or x.size < 3 or np.ptp(x) == 0:
        raise ValueError("need at least three points with distinct x")
    ols = stats.linregress(x, y)
    r2 = float(ols.rvalue**2)
    if sigma is None:
        return Fit(float(ols.slope), float(ols.intercept), r2, float(ols.stderr), float(ols.intercept_stderr), "linregress")
    w = 1 / np.broadcast_to(np.asarray(sigma, dtype=float), x.shape)
    (slope, intercept), cov = np.polyfit(x, y, 1, w=w, cov="unscaled")
    u_slope, u_intercept = np.sqrt(np.diag(cov))
    return Fit(float(slope), float(intercept), r2, float(u_slope), float(u_intercept), "weighted")
