"""Linear regression (PRD 10.2, F-01). Oracles are the textbook closed forms in plain Python."""

import math

import pytest

from lablint.engine.regression import fit

X = [1.0, 2.0, 3.0, 4.0, 5.0]
Y = [2.1, 3.9, 6.2, 7.8, 10.1]


def _ols(x: list[float], y: list[float]) -> tuple[float, float, float, float, float, float]:
    n = len(x)
    mx, my = sum(x) / n, sum(y) / n
    sxx = sum((a - mx) ** 2 for a in x)
    syy = sum((b - my) ** 2 for b in y)
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y, strict=True))
    slope = sxy / sxx
    intercept = my - slope * mx
    sse = sum((b - intercept - slope * a) ** 2 for a, b in zip(x, y, strict=True))
    s = math.sqrt(sse / (n - 2))
    return (
        slope,
        intercept,
        sxy**2 / (sxx * syy),
        s / math.sqrt(sxx),
        s * math.sqrt(1 / n + mx**2 / sxx),
        sxx,
    )


def test_ordinary_least_squares() -> None:
    slope, intercept, r2, u_slope, u_intercept, _ = _ols(X, Y)
    f = fit(X, Y)
    assert f.method == "linregress"
    assert (f.slope, f.intercept, f.r2) == pytest.approx((slope, intercept, r2), rel=1e-12)
    assert (f.slope_u, f.intercept_u) == pytest.approx((u_slope, u_intercept), rel=1e-12)


def test_weighted_constant_sigma_uses_unscaled_covariance() -> None:
    slope, intercept, r2, _, _, sxx = _ols(X, Y)
    sigma = 0.2
    f = fit(X, Y, sigma)
    assert f.method == "weighted"
    assert (f.slope, f.intercept) == pytest.approx((slope, intercept), rel=1e-12)
    assert f.slope_u == pytest.approx(sigma / math.sqrt(sxx), rel=1e-12)
    assert f.intercept_u == pytest.approx(
        sigma * math.sqrt(sum(a * a for a in X) / (len(X) * sxx)), rel=1e-12
    )
    assert f.r2 == pytest.approx(r2, rel=1e-12)


def test_weighted_per_point_sigma() -> None:
    sigma = [0.1, 0.1, 0.2, 0.2, 0.4]
    w = [1 / s**2 for s in sigma]
    W = sum(w)
    Wx = sum(wi * a for wi, a in zip(w, X, strict=True))
    Wy = sum(wi * b for wi, b in zip(w, Y, strict=True))
    Wxx = sum(wi * a * a for wi, a in zip(w, X, strict=True))
    Wxy = sum(wi * a * b for wi, a, b in zip(w, X, Y, strict=True))
    delta = W * Wxx - Wx**2
    f = fit(X, Y, sigma)
    assert f.slope == pytest.approx((W * Wxy - Wx * Wy) / delta, rel=1e-12)
    assert f.intercept == pytest.approx((Wxx * Wy - Wx * Wxy) / delta, rel=1e-12)
    assert f.slope_u == pytest.approx(math.sqrt(W / delta), rel=1e-12)
    assert f.intercept_u == pytest.approx(math.sqrt(Wxx / delta), rel=1e-12)


def test_needs_three_distinct_points() -> None:
    with pytest.raises(ValueError):
        fit([1.0, 2.0], [1.0, 2.0])
    with pytest.raises(ValueError):
        fit([1.0, 1.0, 1.0], [1.0, 2.0, 3.0])
    with pytest.raises(ValueError):
        fit([1.0, 2.0, 3.0], [1.0, 2.0])


@pytest.mark.parametrize("y", [[2.0, 2.0, 2.0], [0.1, 0.1, 0.1]])
@pytest.mark.parametrize("sigma", [None, 0.1])
def test_a_flat_line_is_not_fitted(y: list[float], sigma: float | None) -> None:
    # r is 0/0 when y does not vary. For r and both standard errors scipy returns nan with
    # y = 2.0 and rounding noise (r = 0, errors of 1.7e-17) with y = 0.1.
    with pytest.raises(ValueError):
        fit([1.0, 2.0, 3.0], y, sigma)


def test_a_fit_outside_the_float_range_is_refused() -> None:
    # the squared residuals overflow: both standard errors come out infinite
    with pytest.raises(ValueError):
        fit([1.0, 2.0, 3.0], [1e200, 2e200, 3e200])
