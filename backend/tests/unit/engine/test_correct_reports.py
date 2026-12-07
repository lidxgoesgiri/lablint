"""Correct reports in everyday shapes are not flagged.

Hand-computed reference numbers:
- pendulum with a count: L = 50.0 ± 0.1 cm, t = [14.21, 14.18, 14.25] ± 0.02 s for n = 10 swings,
  T = t/n = 1.42133 s, g = 4π²·0.500/T² = 9.771 m/s², u_g = g·√(0.002² + (2·0.02/14.2133)²) = 0.034
  Without converting cm to m the same formula gives 977.1.
"""

from lablint.engine import ClaimGraph, Profile, run_checks
from lablint.engine.graph import Claim
from tests.unit.engine.builders import claim, column, const, formula, graph, summary

# --- inputs without a unit ---------------------------------------------------------------------


def _swings(*claims: Claim) -> ClaimGraph:
    return graph(
        const("L", 50.0, "cm", 0.1),
        column("t", [14.21, 14.18, 14.25], "s", 0.02),
        const("n", 10.0),  # a count: no unit is written
        formula("T", "t/n"),
        formula("g", "4*pi^2*L/T^2"),
        *claims,
    )


def test_a_count_without_a_unit_keeps_unit_conversion() -> None:
    report = _swings(
        claim("g", "value", 9.77, 2, u=0.03, unit="m/s^2", text="g = 9,77 ± 0,03 m/s^2")
    )
    assert run_checks(report) == []


def test_a_unit_slip_is_still_found_next_to_a_count() -> None:
    flags = run_checks(
        _swings(claim("g", "value", 977.0, 0, u=3.0, unit="m/s^2", text="g = 977 ± 3 m/s^2"))
    )
    assert summary(flags) == [("D-02", "M-05")]
    assert flags[0].expected is not None
    assert flags[0].expected.value == 9.77


def test_a_missing_unit_that_is_not_a_plain_number_is_used_as_written() -> None:
    # m has no unit in the graph although it is a mass: nothing can be converted or proven.
    report = graph(
        const("m", 50.0, None, 0.2),
        const("V", 20.0, "cm^3", 0.2),
        formula("rho", "m/V"),
        claim("rho", "value", 2.50, 2, u=0.03, unit="g/cm^3", text="rho = 2,50 ± 0,03 g/cm^3"),
    )
    assert run_checks(report) == []


def test_an_angle_without_a_unit_follows_the_profile() -> None:
    report = graph(
        const("theta", 30.0),
        const("l", 2.0, "m"),
        formula("y", "l*sin(theta)"),
        claim("y", "value", 1.0, 2, unit="m"),
    )
    assert run_checks(report, Profile(angle_unit="deg")) == []
