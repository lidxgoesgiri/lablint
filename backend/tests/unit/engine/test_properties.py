"""Property: correctly computed and correctly rounded claims are never flagged (PRD 17.3).

The "student" below computes every number with closed forms and the statistics module, and
rounds with its own Decimal code. None of it comes from the engine.
"""

import math
import statistics
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from hypothesis import assume, given, settings
from hypothesis import strategies as st

from lablint.engine import run_checks
from lablint.engine.graph import Claim
from tests.unit.engine.builders import claim, column, formula, graph


def _half_up(x: float, quantum: Decimal) -> Decimal:
    return Decimal(repr(x)).quantize(quantum, rounding=ROUND_HALF_UP)


def student_uncertainty(u: float) -> Decimal:
    """One significant figure, two when the leading digit is 1."""
    d = Decimal(repr(u))
    sig = 2 if str(d.normalize()).lstrip("0.")[0] == "1" else 1
    return _half_up(u, Decimal(1).scaleb(d.adjusted() - sig + 1))


def student_claim(name: str, value: float, u: float, unit: str, **extra: Any) -> Claim:
    u_dec = student_uncertainty(u)
    decimals = max(0, -int(u_dec.as_tuple().exponent))
    v_dec = _half_up(value, Decimal(1).scaleb(-decimals))
    return claim(
        name,
        extra.pop("stat", "value"),
        float(v_dec),
        decimals,
        u=float(u_dec),
        unit=unit,
        text=f"{name} = {v_dec} ± {u_dec} {unit}",
        **extra,
    )


def _round(lo: float, hi: float, places: int) -> st.SearchStrategy[float]:
    return st.floats(min_value=lo, max_value=hi, allow_nan=False).map(lambda x: round(x, places))


@settings(max_examples=150, deadline=None)
@given(
    L=_round(0.2, 2.0, 3),
    T=_round(0.8, 3.0, 3),
    uL=_round(0.0005, 0.005, 4),
    uT=_round(0.001, 0.05, 3),
)
def test_correct_pendulum_is_never_flagged(L: float, T: float, uL: float, uT: float) -> None:
    g = 4 * math.pi**2 * L / T**2
    u = g * math.sqrt((uL / L) ** 2 + (2 * uT / T) ** 2)
    report = graph(
        column("L", [L], "m", uL),
        column("T", [T], "s", uT),
        formula("g", "4*pi^2*L/T^2"),
        student_claim("g", g, u, "m/s^2"),
    )
    assert run_checks(report) == []


@settings(max_examples=150, deadline=None)
@given(
    values=st.lists(_round(1.0, 3.0, 3), min_size=3, max_size=8),
    decimals=st.integers(min_value=3, max_value=5),
)
def test_correct_statistics_are_never_flagged(values: list[float], decimals: int) -> None:
    sd = statistics.stdev(values)
    stats = {"mean": statistics.fmean(values), "sd": sd, "se": sd / math.sqrt(len(values))}
    q = Decimal(1).scaleb(-decimals)
    claims = [
        claim("T", stat, float(_half_up(v, q)), decimals, unit="s") for stat, v in stats.items()
    ]
    claims.append(claim("T", "n", len(values), 0))
    assert run_checks(graph(column("T", values, "s"), *claims)) == []


@settings(max_examples=100, deadline=None)
@given(
    slope=_round(0.5, 20.0, 2),
    intercept=_round(-1.0, 1.0, 2),
    noise=st.lists(_round(-0.05, 0.05, 3), min_size=6, max_size=6),
)
def test_correct_regression_is_never_flagged(
    slope: float, intercept: float, noise: list[float]
) -> None:
    x = [0.1, 0.2, 0.3, 0.4, 0.5, 0.6]
    y = [round(slope * a + intercept + e, 3) for a, e in zip(x, noise, strict=True)]
    n = len(x)
    mx, my = sum(x) / n, sum(y) / n
    sxx = sum((a - mx) ** 2 for a in x)
    b = sum((a - mx) * (c - my) for a, c in zip(x, y, strict=True)) / sxx
    sse = sum((c - (my - b * mx) - b * a) ** 2 for a, c in zip(x, y, strict=True))
    u = math.sqrt(sse / (n - 2) / sxx)
    assume(u > 1e-4)  # noise-free data give u ≈ 1e-16, which no report would write
    report = graph(
        column("I", x, "A"),
        column("V", y, "V"),
        student_claim("R", b, u, "ohm", stat="slope", x="I", y="V"),
    )
    assert run_checks(report) == []
