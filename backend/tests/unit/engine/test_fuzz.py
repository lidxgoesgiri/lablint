"""run_checks never raises on any well-formed claim graph, however odd its numbers or formulas."""

from typing import Literal

from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from lablint.engine import Profile, run_checks
from lablint.engine.graph import Claim, ClaimGraph, Formula, Quantity, Statement
from tests.unit.engine.builders import claim, column, const, formula, graph, statement

NAMES = ["a", "b", "c"]
UNITS = [None, "m", "s", "kg", "cm", "deg", "%", "m/s^2", "furlong"]
EXPRS = [
    "a*b",
    "a/b",
    "a + b",
    "a - b*c",
    "a^2/b",
    "sqrt(a)",
    "sin(a)*b",
    "asin(a)",
    "ln(a) - log10(b)",
    "exp(a)",
    "abs(a - b)",
    "a/(b - b)",
    "a^c",
    "atan(a/b)",
    "(a + b)^0.5",
    "a + zz",
    "4*pi^2*a/b^2",
]
numbers = st.floats(min_value=-1e6, max_value=1e6, allow_nan=False)
small = st.floats(min_value=0, max_value=1e3, allow_nan=False)


@st.composite
def graphs(draw: st.DrawFn) -> ClaimGraph:
    items: list[Quantity | Formula | Claim | Statement] = []
    for name in NAMES:
        unit, u = draw(st.sampled_from(UNITS)), draw(st.none() | small)
        if draw(st.booleans()):
            items.append(column(name, draw(st.lists(numbers, min_size=1, max_size=6)), unit, u))
        else:
            items.append(const(name, draw(numbers), unit, u))
    items.append(formula("y", draw(st.sampled_from(EXPRS))))
    stat = draw(
        st.sampled_from(
            ["value", "mean", "sd", "se", "n", "slope", "intercept", "r2", "percent_error"]
        )
    )
    target = draw(st.sampled_from(["y", "a", "b"]))
    items.append(
        claim(
            target,
            stat,
            draw(numbers),
            draw(st.integers(0, 6)),
            u=draw(st.none() | small),
            unit=draw(st.sampled_from(UNITS)),
            x="a",
            y="b",
        )
    )
    items.append(
        statement(draw(st.sampled_from(["agrees", "disagrees", "percent_error_only"])), target, "c")
    )
    return graph(*items)


@settings(max_examples=300, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(
    g=graphs(),
    propagation=st.sampled_from(["quadrature", "linear_sum", "max_min"]),
    angle=st.sampled_from(["rad", "deg"]),
    locale=st.sampled_from(["en", "id"]),
)
def test_run_checks_never_raises(
    g: ClaimGraph,
    propagation: Literal["quadrature", "linear_sum", "max_min"],
    angle: Literal["rad", "deg"],
    locale: Literal["en", "id"],
) -> None:
    flags = run_checks(g, Profile(propagation=propagation, angle_unit=angle, locale=locale))
    for flag in flags:
        flag.model_dump_json()
        assert flag.explanation
