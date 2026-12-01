"""Monte Carlo oracle (JCGM 101:2008) for quadrature propagation.

The oracle samples the inputs and evaluates each formula with plain numpy. It never touches
the symbolic derivative code, so a bug there shows up as a mismatch.
"""

from collections.abc import Callable

import numpy as np
import numpy.typing as npt
import pytest

from lablint.engine.expr import parse
from lablint.engine.propagation import propagate

N = 200_000
# Lambda parameters are called by keyword, so they keep the formula's symbol names (I, l).

CASES = [
    # text, numpy formula, values, standard uncertainties
    (
        "4*pi^2*L/T^2",
        lambda L, T: 4 * np.pi**2 * L / T**2,
        {"L": 1.000, "T": 2.026},
        {"L": 0.002, "T": 0.011},
    ),
    ("x*y", lambda x, y: x * y, {"x": 3.0, "y": 4.0}, {"x": 0.03, "y": 0.02}),
    ("a + 2*b", lambda a, b: a + 2 * b, {"a": 10.0, "b": 5.0}, {"a": 0.4, "b": 0.3}),
    (
        "4*m/(pi*d^2*h)",
        lambda m, d, h: 4 * m / (np.pi * d**2 * h),
        {"m": 50.0, "d": 2.0, "h": 6.0},
        {"m": 0.1, "d": 0.01, "h": 0.02},
    ),
    ("sqrt(x)", lambda x: np.sqrt(x), {"x": 16.0}, {"x": 0.08}),
    ("V/I", lambda V, I: V / I, {"V": 5.0, "I": 0.25}, {"V": 0.05, "I": 0.002}),  # noqa: E741
    (
        "sin(theta)*l",
        lambda theta, l: np.sin(theta) * l,  # noqa: E741
        {"theta": 0.5, "l": 2.0},
        {"theta": 0.005, "l": 0.01},
    ),
]


@pytest.mark.parametrize("text, fn, values, uncs", CASES, ids=[c[0] for c in CASES])
def test_quadrature_matches_monte_carlo(
    text: str,
    fn: Callable[..., npt.NDArray[np.float64]],
    values: dict[str, float],
    uncs: dict[str, float],
) -> None:
    rng = np.random.default_rng(20261129)
    samples = {name: rng.normal(values[name], uncs[name], N) for name in values}
    oracle = float(np.std(fn(**samples), ddof=1))
    engine = propagate(parse(text), values, uncs, "quadrature").uncertainty
    assert engine == pytest.approx(oracle, rel=0.02)
