"""Uncertainty propagation, three conventions (PRD 10.3).

Expected values are written out by hand from the closed forms, never from engine code.
"""

import math

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from lablint.engine.expr import parse
from lablint.engine.propagation import Method, PropagationError, power_of, propagate

PENDULUM = parse("4*pi^2*L/T^2")
VALUES = {"L": 1.000, "T": 2.026}
UNCS = {"L": 0.002, "T": 0.011}
G = 4 * math.pi**2 * 1.000 / 2.026**2


def test_pendulum_quadrature_matches_prd_example() -> None:
    p = propagate(PENDULUM, VALUES, UNCS, "quadrature")
    rel = math.sqrt((0.002 / 1.000) ** 2 + (2 * 0.011 / 2.026) ** 2)
    assert p.value == pytest.approx(G, rel=1e-12)
    assert p.value == pytest.approx(9.618, abs=5e-4)
    assert rel == pytest.approx(0.01104, abs=5e-6)
    assert p.uncertainty == pytest.approx(G * rel, rel=1e-12)
    assert p.uncertainty == pytest.approx(0.106, abs=5e-4)
    assert p.contributions["L"] == pytest.approx(G * 0.002, rel=1e-12)
    assert p.contributions["T"] == pytest.approx(G * 2 * 0.011 / 2.026, rel=1e-12)


def test_pendulum_linear_sum_is_ib_fractional_rule() -> None:
    p = propagate(PENDULUM, VALUES, UNCS, "linear_sum")
    assert p.uncertainty == pytest.approx(G * (0.002 / 1.000 + 2 * 0.011 / 2.026), rel=1e-12)


def test_pendulum_max_min() -> None:
    p = propagate(PENDULUM, VALUES, UNCS, "max_min")
    g_max = 4 * math.pi**2 * 1.002 / 2.015**2
    g_min = 4 * math.pi**2 * 0.998 / 2.037**2
    assert p.uncertainty == pytest.approx((g_max - g_min) / 2, rel=1e-12)


@pytest.mark.parametrize(
    "method, expected",
    [
        ("quadrature", math.hypot(0.3, 0.4)),
        ("linear_sum", 0.7),
        ("max_min", 0.7),
    ],
)
def test_sum(method: Method, expected: float) -> None:
    p = propagate(parse("a + b"), {"a": 1.0, "b": 2.0}, {"a": 0.3, "b": 0.4}, method)
    assert p.value == pytest.approx(3.0)
    assert p.uncertainty == pytest.approx(expected, rel=1e-12)


def test_difference_uses_absolute_partials() -> None:
    p = propagate(parse("a - 3*b"), {"a": 5.0, "b": 1.0}, {"a": 0.1, "b": 0.1}, "linear_sum")
    assert p.uncertainty == pytest.approx(0.1 + 0.3, rel=1e-12)


def test_missing_uncertainty_is_exact_and_constants_ignored() -> None:
    p = propagate(parse("2*x*y"), {"x": 3.0, "y": 4.0}, {"x": 0.5}, "quadrature")
    assert p.uncertainty == pytest.approx(2 * 4.0 * 0.5)
    assert p.contributions == {"x": pytest.approx(4.0), "y": 0.0}


def test_max_min_limited_to_ten_inputs() -> None:
    names = [f"x{i}" for i in range(11)]
    expr = parse("+".join(names))
    values = dict.fromkeys(names, 1.0)
    uncs = dict.fromkeys(names, 0.1)
    with pytest.raises(PropagationError):
        propagate(expr, values, uncs, "max_min")
    ten = names[:10]
    assert propagate(parse("+".join(ten)), values, uncs, "max_min").uncertainty == pytest.approx(
        1.0
    )


def test_max_min_skips_exact_inputs() -> None:
    names = [f"x{i}" for i in range(12)]
    values = dict.fromkeys(names, 1.0)
    uncs = {"x0": 0.1}  # only one uncertain input, so the 10-input limit is not hit
    assert propagate(parse("+".join(names)), values, uncs, "max_min").uncertainty == pytest.approx(
        0.1
    )


@pytest.mark.parametrize(
    "text, name, expected",
    [
        ("4*pi^2*L/T^2", "T", -2),
        ("4*pi^2*L/T^2", "L", 1),
        ("sqrt(L)", "L", 0.5),
        ("x^2 + x", "x", None),
        ("sin(x)^2", "x", None),
        ("y", "x", None),
    ],
)
def test_power_of(text: str, name: str, expected: float | None) -> None:
    assert power_of(parse(text), name) == expected


_pos = st.floats(min_value=0.1, max_value=100, allow_nan=False)
_unc = st.floats(min_value=0.0, max_value=5, allow_nan=False)


@settings(max_examples=200, deadline=None)
@given(
    text=st.sampled_from(
        ["a*b", "a/b^2", "a + b - c", "sqrt(a)*b/c", "a^3/(b*c)", "ln(a) + b*c", "sin(a/100)*b"]
    ),
    a=_pos,
    b=_pos,
    c=_pos,
    ua=_unc,
    ub=_unc,
    uc=_unc,
)
def test_quadrature_never_exceeds_linear_sum(
    text: str, a: float, b: float, c: float, ua: float, ub: float, uc: float
) -> None:
    expr, values, uncs = parse(text), {"a": a, "b": b, "c": c}, {"a": ua, "b": ub, "c": uc}
    quad = propagate(expr, values, uncs, "quadrature").uncertainty
    linear = propagate(expr, values, uncs, "linear_sum").uncertainty
    assert quad <= linear * (1 + 1e-12) + 1e-300
