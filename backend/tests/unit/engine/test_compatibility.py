"""Agreement with a reference value (PRD 10.6)."""

import math

import pytest

from lablint.engine.compatibility import assess, verdict, z_score
from lablint.engine.profile import Compatibility

Z = Compatibility()
OVERLAP = Compatibility(rule="range_overlap")


def test_z_score_pendulum() -> None:
    assert z_score(9.62, 0.06, 9.81, 0.0) == pytest.approx(0.19 / 0.06)
    assert z_score(9.618, 0.106, 9.81, 0.0) == pytest.approx(0.192 / 0.106)
    assert z_score(10.0, 0.3, 9.0, 0.4) == pytest.approx(1.0 / 0.5)


def test_z_score_zero_uncertainty() -> None:
    assert z_score(1.0, 0.0, 1.0, 0.0) == 0.0
    assert z_score(1.0, 0.0, 1.1, 0.0) == math.inf


@pytest.mark.parametrize(
    "x, ux, expected",
    [
        (10.0, 0.5, "compatible"),  # z = 2.0, boundary is compatible
        (10.25, 0.5, "tension"),  # z = 2.5
        (10.5, 0.5, "incompatible"),  # z = 3.0, boundary is incompatible
        (8.0, 0.5, "compatible"),  # z = 2.0 below the reference
    ],
)
def test_z_score_verdicts(x: float, ux: float, expected: str) -> None:
    assert verdict(x, ux, 9.0, 0.0, Z).result == expected


@pytest.mark.parametrize(
    "x, ux, uref, expected",
    [
        (10.0, 0.6, 0.4, "compatible"),  # |Δ| = 1.0 ≤ 1.0
        (10.0, 0.5, 0.4, "incompatible"),
        (8.5, 0.5, 0.0, "compatible"),
    ],
)
def test_range_overlap(x: float, ux: float, uref: float, expected: str) -> None:
    v = verdict(x, ux, 9.0, uref, OVERLAP)
    assert v.rule == "range_overlap"
    assert v.result == expected


def test_assess_computes_twice_and_reports_disagreement() -> None:
    # Student: 9.62 ± 0.06 against 9.81 → z = 3.2, incompatible.
    # Recomputed: 9.618 ± 0.106 → z = 1.8, compatible.
    a = assess(reported=(9.62, 0.06), recomputed=(9.618, 0.106), reference=(9.81, 0.0), rule=Z)
    assert a.with_reported.result == "incompatible"
    assert a.with_recomputed.result == "compatible"
    assert a.differ
    same = assess(reported=(9.62, 0.11), recomputed=(9.618, 0.106), reference=(9.81, 0.0), rule=Z)
    assert not same.differ
