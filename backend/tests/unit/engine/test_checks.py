"""Checks A–H (PRD 10.2) with fingerprints (PRD 10.4).

Hand-computed reference numbers:
- pendulum: g = 4π²·1.000/2.026² = 9.6179 m/s², u_g (quadrature) = 0.1062, linear_sum = 0.1237
- T = [2.031, 2.024, 2.023]: mean 2.026, sd (n−1) 0.004359, se 0.002517, sd (n) 0.003559,
  half range 0.004
- density ρ = m/V with m = 50.0 ± 0.2 g, V = 20.0 ± 0.2 cm³: ρ = 2.5,
  u = 2.5·√(0.004² + 0.01²) = 0.02693
- Ohm: I = 0.1…0.5 A, V = [0.52, 0.98, 1.55, 2.03, 2.49]: slope 4.990 ± 0.105, r² = 0.99867,
  swapped axes slope 0.2001
"""

import time
from collections.abc import Callable

import pytest

from lablint.engine import ClaimGraph, Flag, Profile, run_checks
from lablint.engine.graph import Claim, Formula
from lablint.engine.profile import Compatibility, LabProfile
from tests.unit.engine.builders import (
    claim,
    column,
    const,
    formula,
    graph,
    pendulum,
    statement,
    summary,
)

T_COL = [2.031, 2.024, 2.023]


def flags_of(g: ClaimGraph, profile: Profile | None = None) -> list[Flag]:
    return run_checks(g, profile or Profile())


# --- PRD 10.3 pendulum: the headline example -------------------------------------------------


def test_pendulum_b01_with_m01_likely() -> None:
    flags = flags_of(
        pendulum(claim("g", "value", 9.62, 2, u=0.06, unit="m/s^2", text="g = 9,62 ± 0,06 m/s²"))
    )
    assert summary(flags) == [("B-01", "M-01")]
    flag = flags[0]
    assert flag.severity == "error"
    assert flag.quantity == "g"
    assert flag.reported is not None and flag.expected is not None and flag.fingerprint is not None
    assert flag.reported.uncertainty == 0.06
    assert flag.expected.uncertainty == 0.11
    assert flag.expected.value == 9.62
    assert flag.fingerprint.confidence == "likely"
    assert flag.fingerprint.reproduced == 0.06
    assert flag.explanation_key == "B-01.M-01"
    steps = {s["step"]: s for s in flag.trace}
    assert steps["combine"]["method"] == "quadrature"
    assert steps["combine"]["relative"] == pytest.approx(0.01104, abs=1e-5)
    assert steps["combine"]["absolute"] == pytest.approx(0.106, abs=5e-4)
    assert steps["round"]["result"] == "0.11"
    assert steps["fingerprint"]["var"] == "T"


def test_pendulum_correct_claim_has_no_flags() -> None:
    assert flags_of(pendulum(claim("g", "value", 9.62, 2, u=0.11, unit="m/s^2"))) == []


# --- A: numerical consistency ----------------------------------------------------------------


@pytest.mark.parametrize(
    "stat, value, decimals, expected",
    [
        ("mean", 2.031, 3, ("A-01", None)),
        # a plain value on a data column means its mean, unless it is one of the readings
        ("value", 2.029, 3, ("A-01", None)),
        ("sd", 0.0025, 4, ("A-01", "M-03")),  # wrote the standard error as SD
        ("se", 0.0044, 4, ("A-01", "M-03")),  # wrote the SD as standard error
        ("sd", 0.0036, 4, ("A-01", "M-04")),  # population SD (ddof = 0)
        ("sd", 0.0040, 4, ("A-01", "M-10")),  # half range as SD
        ("n", 4, 0, ("A-01", None)),
    ],
)
def test_a01_descriptive_statistics(
    stat: str, value: float, decimals: int, expected: tuple[str, str | None]
) -> None:
    flags = flags_of(graph(column("T", T_COL, "s"), claim("T", stat, value, decimals, unit="s")))
    assert summary(flags) == [expected]
    assert flags[0].fingerprint is not None
    assert flags[0].fingerprint.confidence == ("unclassified" if expected[1] is None else "likely")


@pytest.mark.parametrize(
    "stat, value, decimals",
    [
        ("mean", 2.026, 3),
        ("sd", 0.0044, 4),
        ("se", 0.0025, 4),
        ("n", 3, 0),
    ],
)
def test_a01_correct_statistics(stat: str, value: float, decimals: int) -> None:
    assert (
        flags_of(graph(column("T", T_COL, "s"), claim("T", stat, value, decimals, unit="s"))) == []
    )


def test_a01_a_count_in_a_table_is_not_the_count_of_its_rows() -> None:
    # The samples used for each point: a model may read every cell as an n.
    used = column("samples", [3, 3, 2, 3, 3])
    assert flags_of(graph(used, claim("samples", "n", 3, 0), claim("samples", "n", 2, 0))) == []


@pytest.mark.parametrize(
    "text",
    [
        "T = 2.026 s, with uncertainty taken as half the range, 0.004 s.",
        "Ketidakpastian T diambil dari setengah rentang data, yaitu 0,004 s.",
        "The largest deviation from the mean, 0.004 s, was used.",
        "Simpangan rata-rata T = 0,004 s",
    ],
)
def test_a01_another_estimate_of_the_spread_is_no_wrong_sd(text: str) -> None:
    g = graph(column("T", T_COL, "s"), claim("T", "se", 0.004, 3, unit="s", text=text))
    assert flags_of(g) == []


def test_a01_half_the_range_that_is_called_the_standard_error_is_found() -> None:
    text = "The readings have a range of 0.008 s and a standard error of 0.0040 s."
    g = graph(column("T", T_COL, "s"), claim("T", "se", 0.0040, 4, unit="s", text=text))
    assert summary(flags_of(g)) == [("A-01", "M-10")]


def test_a01_the_total_of_a_column_is_no_wrong_mean() -> None:
    # 8.6 + 41.3 + 84.9 = 134.8, and 134800 mg
    masses = column("m", [8.6, 41.3, 84.9], "g")
    assert flags_of(graph(masses, claim("m", "value", 134.8, 1, unit="g"))) == []
    assert flags_of(graph(masses, claim("m", "value", 134800, 0, unit="mg"))) == []
    # Called the mean, it was not divided by the number of readings.
    [flag] = flags_of(graph(masses, claim("m", "mean", 134.8, 1, unit="g")))
    assert flag.check == "A-01"


def test_a01_converts_claim_units() -> None:
    g = graph(column("T", T_COL, "s"), claim("T", "mean", 2026, 0, unit="ms"))
    assert flags_of(g) == []


def test_a01_prefix_slip_is_m05() -> None:
    flags = flags_of(graph(column("T", T_COL, "s"), claim("T", "mean", 20.26, 2, unit="s")))
    assert summary(flags) == [("A-01", "M-05")]


def test_a02_derived_value() -> None:
    flags = flags_of(pendulum(claim("g", "value", 9.71, 2, u=0.11, unit="m/s^2")))
    assert summary(flags) == [("A-02", None)]
    assert flags[0].expected is not None and flags[0].fingerprint is not None
    assert flags[0].expected.value == 9.62
    assert flags[0].fingerprint.confidence == "unclassified"


def test_a02_intermediate_rounding_is_info_m06() -> None:
    # Student rounded mean T to 2.03 s first: 4π²/2.03² = 9.580.
    flags = flags_of(
        pendulum(
            claim("T", "mean", 2.03, 2, unit="s"),
            claim("g", "value", 9.58, 2, u=0.11, unit="m/s^2"),
        )
    )
    assert summary(flags) == [("A-02", "M-06")]
    assert flags[0].severity == "info"


def test_a02_degrees_and_radians_m11() -> None:
    # 2·sin(30°) = 1.000; with the calculator in radians 2·sin(30) = −1.976.
    g = graph(
        const("theta", 30.0),
        const("l", 2.0),
        formula("y", "l*sin(theta)"),
        claim("y", "value", -1.98, 2),
    )
    assert summary(flags_of(g, Profile(angle_unit="deg"))) == [("A-02", "M-11")]
    ok = graph(
        const("theta", 30.0),
        const("l", 2.0),
        formula("y", "l*sin(theta)"),
        claim("y", "value", 1.0, 2),
    )
    assert flags_of(ok, Profile(angle_unit="deg")) == []


def test_a02_angles_with_units_need_no_profile() -> None:
    g = graph(
        const("theta", 30.0, "deg"),
        const("l", 2.0, "m"),
        formula("y", "l*sin(theta)"),
        claim("y", "value", 1.0, 2, unit="m"),
    )
    assert flags_of(g) == []


@pytest.mark.parametrize("m, flagged", [(0.2740, True), (0.2704, False)])
def test_a02_scientific_value_is_compared_where_its_mantissa_ends(m: float, flagged: bool) -> None:
    # 2,70 × 10^3 ends at the tens: 2704 rounds to it, 2740 does not. Its trailing zeros alone
    # would put the end at the hundreds, where 2740 passes too.
    g = graph(
        const("m", m, "kg"),
        const("V", 1e-4, "m^3"),
        formula("rho", "m/V"),
        claim("rho", "value", 2700.0, 0, unit="kg/m^3", text="rho = 2,70 × 10^3 kg/m^3"),
    )
    assert [f.check for f in flags_of(g)] == (["A-02"] if flagged else [])


# --- B: uncertainty propagation --------------------------------------------------------------


def _density(*extra: Claim) -> ClaimGraph:
    return graph(
        const("m", 50.0, "g", 0.2), const("V", 20.0, "cm^3", 0.2), formula("rho", "m/V"), *extra
    )


@pytest.mark.parametrize(
    "make, value, decimals, u, text, expected",
    [
        (
            pendulum,
            9.618,
            3,
            0.013,
            "g = 9.618 ± 0.013 m/s^2",
            ("B-01", "M-02"),
        ),  # Σ uᵢ = 0.002 + 0.011
        (
            pendulum,
            9.62,
            2,
            0.12,
            "g = 9.62 ± 0.12 m/s^2",
            ("B-01", "M-09"),
        ),  # linear_sum, not quadrature
        (
            pendulum,
            9.62,
            2,
            0.04,
            "g = 9.62 ± 0.04 m/s^2",
            ("B-01", "M-10"),
        ),  # half range of T → 0.0426
        (
            _density,
            2.5,
            3,
            0.011,
            "rho = 2.500 ± 0.011 g/cm^3",
            ("B-01", "M-07"),
        ),  # relative 0.0108 as absolute
        (
            _density,
            2.5,
            1,
            0.3,
            "rho = 2.5 ± 0.3 g/cm^3",
            ("B-01", "M-05"),
        ),  # 0.269, a factor of 10
    ],
)
def test_b01_fingerprints(
    make: Callable[[Claim], ClaimGraph],
    value: float,
    decimals: int,
    u: float,
    text: str,
    expected: tuple[str, str],
) -> None:
    target, unit = ("g", "m/s^2") if make is pendulum else ("rho", "g/cm^3")
    flags = flags_of(make(claim(target, "value", value, decimals, u=u, unit=unit, text=text)))
    assert summary(flags) == [expected]
    assert flags[0].fingerprint is not None
    assert flags[0].fingerprint.confidence == "likely"


def test_b01_several_matches_are_possible() -> None:
    # 1.1 is both 100 × relative (M-08, 1.104) and 10 × u_g (M-05, 1.062).
    flags = flags_of(pendulum(claim("g", "value", 9.6, 1, u=1.1, unit="m/s^2")))
    assert summary(flags) == [("B-01", "M-05")]
    assert flags[0].fingerprint is not None
    assert flags[0].fingerprint.confidence == "possible"
    assert [(a.code, a.confidence) for a in flags[0].alternatives] == [("M-08", "possible")]
    assert flags[0].explanation_key == "B-01"


def test_b01_profile_convention_is_respected() -> None:
    claims = claim("g", "value", 9.62, 2, u=0.12, unit="m/s^2")
    assert flags_of(pendulum(claims), Profile(propagation="linear_sum")) == []
    assert flags_of(pendulum(claims), Profile(propagation="max_min")) == []
    flags = flags_of(
        pendulum(claim("g", "value", 9.62, 2, u=0.11, unit="m/s^2")),
        Profile(propagation="linear_sum"),
    )
    assert summary(flags) == [("B-01", "M-09")]


def test_b01_skipped_when_an_input_uncertainty_is_unknown() -> None:
    g = pendulum(claim("g", "value", 9.62, 2, u=0.15, unit="m/s^2"), T=column("T", T_COL, "s"))
    assert flags_of(g) == []


def test_b02_missing_uncertainty() -> None:
    flags = flags_of(pendulum(claim("g", "value", 9.62, 2, unit="m/s^2")))
    assert summary(flags) == [("B-02", None)]
    assert flags[0].severity == "warning"
    assert flags[0].expected is not None
    assert flags[0].expected.uncertainty == 0.11


def test_chained_formulas_propagate_through_both() -> None:
    # T2 = T^2 and g = 4π²L/T2 must equal the single formula.
    g = graph(
        column("L", [1.000], "m", 0.002),
        column("T", T_COL, "s", 0.011),
        formula("T2", "T^2"),
        formula("g", "4*pi^2*L/T2"),
        claim("g", "value", 9.62, 2, u=0.06, unit="m/s^2"),
    )
    flags = flags_of(g)
    assert summary(flags) == [("B-01", "M-01")]
    assert flags[0].expected is not None
    assert flags[0].expected.uncertainty == 0.11


def test_formula_cycle_is_skipped() -> None:
    g = graph(
        const("a", 1.0), formula("b", "a + c"), formula("c", "b"), claim("b", "value", 5.0, 1)
    )
    assert flags_of(g) == []


def test_a_measured_column_is_not_computed_from_its_own_result() -> None:
    # T = 2π√(L/g) is where g = 4π²L/T² comes from. Without T there is no g to compute T with.
    swings = [1.60, 1.62, 1.61, 1.59, 1.61, 1.60, 1.62, 1.61]
    flags = flags_of(
        pendulum(
            formula("T", "2*pi*sqrt(L/g)"),
            claim("T", "sd", 0.0097, 4, unit="s"),  # population SD, n − 1 gives 0.0104
            claim("g", "value", 9.17, 2, u=0.04, unit="m/s^2"),  # T counted once, not twice
            L=const("L", 0.600, "m", 0.002),
            T=column("T", swings, "s", 0.004),
        )
    )
    assert summary(flags) == [("A-01", "M-04"), ("B-01", "M-01")]


def test_a_column_of_settings_keeps_its_formula() -> None:
    # Next to V = I·R the value of R may well be a slope: 4.88, while the mean of V/I is 6.3.
    g = graph(
        column("I", [0.1, 0.2, 0.3, 0.4, 0.5], "A", anchor="t-1"),
        column("V", [0.80, 1.28, 1.77, 2.26, 2.75], "V", anchor="t-1"),
        formula("V", "I*R"),
        formula("R", "V/I"),
        claim("R", "value", 4.88, 2, unit="ohm"),
    )
    assert flags_of(g) == []


# --- D: units and dimensions -----------------------------------------------------------------


def test_d01_claim_unit_has_wrong_dimension() -> None:
    flags = flags_of(pendulum(claim("g", "value", 9.62, 2, u=0.11, unit="N")))
    assert summary(flags) == [("D-01", None)]
    steps = {s["step"]: s for s in flags[0].trace}
    assert steps["dimensions"]["formula"] == "[length] / [time] ** 2"
    assert steps["dimensions"]["claim"] == "[mass] * [length] / [time] ** 2"


def test_d01_formula_adds_different_dimensions() -> None:
    g = graph(
        const("L", 1.0, "m"),
        const("t", 2.0, "s"),
        formula("x", "L + t"),
        claim("x", "value", 3.0, 1, unit="m"),
    )
    assert summary(flags_of(g)) == [("D-01", None)]


def test_d02_column_in_cm_used_as_metres() -> None:
    # L = 100.0 cm used as if it were 100 m: 4π²·100/2.026² = 961.8, reported in m/s².
    flags = flags_of(
        pendulum(
            claim("g", "value", 962.0, 0, u=11.0, unit="m/s^2", text="g = 962 ± 11 m/s^2"),
            L=column("L", [100.0], "cm", 0.2),
        )
    )
    assert summary(flags) == [("D-02", "M-05")]
    assert flags[0].fingerprint is not None and flags[0].expected is not None
    assert flags[0].fingerprint.reproduced == 962.0
    assert flags[0].expected.value == 9.62


def test_units_are_converted_before_comparing() -> None:
    in_cm = column("L", [100.0], "cm", 0.2)
    assert flags_of(pendulum(claim("g", "value", 9.62, 2, u=0.11, unit="m/s^2"), L=in_cm)) == []
    assert (
        flags_of(
            pendulum(
                claim("g", "value", 962.0, 0, u=11.0, unit="cm/s^2", text="g = 962 ± 11 cm/s^2")
            )
        )
        == []
    )


def test_angle_mode_slip_classifies_as_m11_not_d02() -> None:
    # SI inputs with an angle in degrees: evaluating sin(2*35 rad) instead of sin(2*35 deg)
    # must raise A-02 / M-11 (degrees and radians swapped), not D-02 / M-05 (unit prefix).
    g = graph(
        const("v0", 12.40, "m/s", 0.10),
        const("theta", 35.0, "deg", 0.5),
        const("g", 9.81, "m/s^2"),
        formula("R", "v0^2*sin(2*theta)/g"),
        claim("R", "value", 12.1, 1, u=0.3, unit="m", text="R = 12.1 ± 0.3 m"),
    )
    assert summary(flags_of(g)) == [("A-02", "M-11")]


def test_degrees_left_unconverted_outside_trig_are_a_unit_slip() -> None:
    # Arc length s = r·θ needs θ in radians. 2.0 m × 60 = 120 is the written degrees used as a
    # number: a unit left unconverted (D-02 / M-05), not an angle-mode slip.
    g = graph(
        const("r", 2.0, "m", 0.01),
        const("theta", 60.0, "deg", 1.0),
        formula("s", "r*theta"),
        claim("s", "value", 120, 0, u=2, unit="m", text="s = 120 ± 2 m"),
    )
    assert summary(flags_of(g)) == [("D-02", "M-05")]


def test_angle_inside_trig_keeps_its_conversion_while_other_units_do_not() -> None:
    # v0 written in km/h and used as m/s, θ in degrees handled correctly inside sin: the slip is
    # the speed's unit (D-02 / M-05). 45² · sin(70°) / 9.81 = 193.97.
    g = graph(
        const("v0", 45.0, "km/h", 0.5),
        const("theta", 35.0, "deg", 0.5),
        const("g", 9.81, "m/s^2"),
        formula("R", "v0^2*sin(2*theta)/g"),
        claim("R", "value", 194.0, 1, u=4.6, unit="m", text="R = 194.0 ± 4.6 m"),
    )
    assert ("D-02", "M-05") in summary(flags_of(g))


# --- E: significant figures and rounding ------------------------------------------------------


def test_e01_too_many_significant_figures() -> None:
    flags = flags_of(graph(const("x", 9.62), claim("x", "value", 9.62, 2, u=0.0532)))
    assert summary(flags) == [("E-01", None)]
    assert flags[0].expected is not None
    assert flags[0].expected.uncertainty == 0.05


def test_e01_profile_two_sig_figs() -> None:
    flags = flags_of(
        graph(const("x", 9.62), claim("x", "value", 9.62, 2, u=0.06)),
        Profile(uncertainty_sig_figs="two"),
    )
    # 9,62 ± 0,06 under "two" should read 9,620 ± 0,060: both the uncertainty and the value change.
    assert summary(flags) == [("E-01", None), ("E-02", None)]
    assert flags[0].expected is not None
    assert flags[0].expected.uncertainty == 0.06
    assert {s["step"]: s for s in flags[0].trace}["round"]["result"] == "0.060"


@pytest.mark.parametrize(
    "value, decimals, u, text, expected_value",
    [
        (9.6184, 4, 0.11, "x = 9,6184 ± 0,11", 9.62),
        (9.6, 1, 0.11, "x = 9,6 ± 0,11", 9.6),
        (9.6, 1, 0.1, "x = 9,6 ± 0,10", 9.6),  # 0,10 has two decimals, so 9,6 needs 9,60
        (0.002, 4, 1e-4, "I = 2,0 × 10^-3 A ± 1,0 × 10^-4 A", 0.002),  # 0,00200 ± 0,00010
        (2700.0, 0, 5.0, "R = 2,7 × 10^3 ± 5", 2700.0),  # ends at the hundreds: 2700 ± 5
    ],
)
def test_e02_value_decimals_follow_uncertainty(
    value: float, decimals: int, u: float, text: str, expected_value: float
) -> None:
    flags = flags_of(graph(const("x", value), claim("x", "value", value, decimals, u=u, text=text)))
    assert summary(flags) == [("E-02", None)]
    assert flags[0].expected is not None
    assert flags[0].expected.value == expected_value


@pytest.mark.parametrize(
    "value, decimals, u, text",
    [
        (9.62, 2, 0.11, "x = 9,62 ± 0,11"),
        (9.60, 2, 0.10, "x = 9,60 ± 0,10"),
        (9.6, 1, 0.1, "x = 9,6 ± 0,1"),
        (962.0, 0, 11.0, "x = 962 ± 11"),
        (0.002, 5, 2e-4, "I = 2,00 × 10^-3 A ± 0,20 × 10^-3 A"),
        (2700.0, 0, 50.0, "rho = 2,70 × 10^3 ± 0,05 × 10^3"),
        (2684.0, 0, 20.0, "R = 2,684 × 10^3 ± 20"),  # finer than its uncertainty, as 2684 ± 20
    ],
)
def test_e_rules_accept_correct_rounding(value: float, decimals: int, u: float, text: str) -> None:
    assert (
        flags_of(graph(const("x", value), claim("x", "value", value, decimals, u=u, text=text)))
        == []
    )


# --- F: linear regression --------------------------------------------------------------------

I_COL = [0.1, 0.2, 0.3, 0.4, 0.5]
V_COL = [0.52, 0.98, 1.55, 2.03, 2.49]


def _ohm(*claims: Claim) -> ClaimGraph:
    return graph(column("I", I_COL, "A"), column("V", V_COL, "V"), *claims)


@pytest.mark.parametrize(
    "stat, value, decimals, u, unit",
    [
        ("slope", 4.99, 2, 0.11, "ohm"),
        ("intercept", 0.02, 2, 0.03, "V"),
        ("r2", 0.9987, 4, None, None),
    ],
)
def test_f01_correct_fit(
    stat: str, value: float, decimals: int, u: float | None, unit: str | None
) -> None:
    assert flags_of(_ohm(claim("R", stat, value, decimals, u=u, unit=unit, x="I", y="V"))) == []


def test_f01_wrong_slope() -> None:
    flags = flags_of(_ohm(claim("R", "slope", 4.12, 2, u=0.11, unit="ohm", x="I", y="V")))
    assert summary(flags) == [("F-01", None)]
    assert flags[0].expected is not None
    assert flags[0].expected.value == 4.99
    assert flags[0].expected.uncertainty == 0.11


def test_f01_wrong_slope_uncertainty() -> None:
    flags = flags_of(
        _ohm(
            claim("R", "slope", 4.99, 2, u=0.15, unit="ohm", x="I", y="V", text="R = 4,99 ± 0,15 Ω")
        )
    )
    assert summary(flags) == [("F-01", None)]
    assert flags[0].explanation == (
        "The slope of V against I is right, but its uncertainty is not:"
        " the fit gives 0.11 and you wrote 0.15."
    )


def test_f01_swapped_axes_m12() -> None:
    flags = flags_of(_ohm(claim("R", "slope", 0.200, 3, x="I", y="V")))
    assert summary(flags) == [("F-01", "M-12")]


def test_f01_wrong_r2() -> None:
    assert summary(flags_of(_ohm(claim("R", "r2", 0.987, 3, x="I", y="V")))) == [("F-01", None)]


def test_f01_unit_conversion() -> None:
    g = graph(
        column("I", [100.0, 200.0, 300.0, 400.0, 500.0], "mA"),
        column("V", V_COL, "V"),
        claim("R", "slope", 4.99, 2, unit="ohm", x="I", y="V"),
    )
    assert flags_of(g) == []


def test_f01_weighted_fit_when_y_has_uncertainty() -> None:
    # Constant σ_y = 0.05 V: slope uncertainty = σ/√Sxx = 0.05/√0.1 = 0.158.
    g = graph(
        column("I", I_COL, "A"),
        column("V", V_COL, "V", 0.05),
        claim("R", "slope", 4.99, 2, u=0.16, unit="ohm", x="I", y="V"),
    )
    assert flags_of(g) == []


@pytest.mark.parametrize("sigma", [None, 0.1])
@pytest.mark.parametrize(
    "stat, value, decimals, u",
    [
        ("slope", 5.0, 1, None),
        ("slope", 0.0, 1, 0.1),
        ("intercept", 3.0, 1, None),
        ("r2", 0.99, 2, None),
    ],
)
def test_f01_does_not_judge_a_flat_line(
    stat: str, value: float, decimals: int, u: float | None, sigma: float | None
) -> None:
    # every y equal: r is 0/0 and there is no scatter to take an uncertainty from
    g = graph(
        column("x", [1.0, 2.0, 3.0], "s"),
        column("y", [2.0, 2.0, 2.0], "m", sigma),
        claim("k", stat, value, decimals, u=u, x="x", y="y"),
    )
    assert flags_of(g) == []


def test_f01_is_skipped_when_the_fit_leaves_the_float_range() -> None:
    g = graph(
        column("x", [1.0, 2.0, 3.0], "s"),
        column("y", [1e200, 2e200, 3e200], "m"),
        claim("k", "slope", 5.0, 1, x="x", y="y"),
    )
    assert flags_of(g) == []


def test_f01_a_line_through_another_column_accuses_nobody() -> None:
    # The report fits the weight, and its table only holds the mass: 48.7 g/cm is no 47.8 N/m.
    g = graph(
        column("x", [2.05, 4.10, 6.15, 8.21], "cm"),
        column("m", [100.0, 200.0, 300.0, 400.0], "g"),
        claim("k", "slope", 47.8, 1, u=0.7, unit="N/m", x="x", y="m"),
        claim("k", "intercept", 0.67, 2, unit="N", x="x", y="m"),
    )
    assert flags_of(g) == []


@pytest.mark.parametrize(
    "line",
    [
        # The slope of V² against I, in the unit of V over I.
        [("slope", 15.02, "ohm")],
        # The slope is right for V against I. The intercept is that of ln V against ln I, and r²
        # that of V² against I.
        [("slope", 4.99, None), ("intercept", 1.60, None)],
        [("slope", 4.99, None), ("r2", 0.9705, None)],
    ],
)
def test_f01_other_axes_explain_a_whole_line_or_nothing(
    line: list[tuple[str, float, str | None]],
) -> None:
    claims = [
        claim("R", stat, value, 4 if stat == "r2" else 2, unit=unit, x="I", y="V")
        for stat, value, unit in line
    ]
    assert summary(flags_of(_ohm(*claims))) == [("F-01", None)]


def test_f01_a_wrong_slope_is_found_when_the_reading_swaps_the_axes() -> None:
    # 4.23 s²/m can only be T² over L, and the points give 4.03.
    g = graph(
        column("L", [40.0, 50.0, 60.0, 70.0, 80.0, 90.0], "cm"),
        column("T2", [1.618, 2.014, 2.427, 2.819, 3.236, 3.629], "s^2"),
        claim("k", "slope", 4.23, 2, unit="s^2/m", x="T2", y="L"),
    )
    [flag] = flags_of(g)
    assert flag.expected and flag.expected.value == pytest.approx(4.03, abs=0.005)


def test_f01_the_axes_stay_when_the_unit_fits_both_ways() -> None:
    g = graph(
        column("V_in", [1.0, 2.0, 3.0, 4.0], "V"),
        column("V_out", [2.1, 4.0, 6.1, 8.0], "V"),
        claim("gain", "slope", 1.98, 2, unit="V/V", x="V_in", y="V_out"),
    )
    assert flags_of(g) == []


# --- G: conclusions --------------------------------------------------------------------------


def _with_ref(ref: float, kind: str, u: float = 0.11) -> ClaimGraph:
    return pendulum(
        const("g_ref", ref, "m/s^2", 0.0),
        claim("g", "value", 9.62, 2, u=u, unit="m/s^2"),
        statement(kind, "g", "g_ref"),
    )


def test_g01_agrees_but_data_disagree() -> None:
    flags = flags_of(_with_ref(9.95, "agrees"))  # z = 0.33/0.106 = 3.1
    assert summary(flags) == [("G-01", None)]


def test_g02_disagrees_but_data_agree() -> None:
    flags = flags_of(_with_ref(9.70, "disagrees"))  # z = 0.08/0.106 = 0.8
    assert summary(flags) == [("G-02", None)]
    assert flags[0].severity == "info"


def test_g02_a_difference_outside_the_ranges_may_be_called_a_disagreement() -> None:
    # 204 ± 3 against 200 is 1.3 times the uncertainty, and 200 lies outside 201 to 207.
    g = graph(
        const("E_ref", 200.0, "GPa"),
        claim("E", "value", 204.0, 0, u=3.0, unit="GPa", text="E = 204 ± 3 GPa"),
        statement("disagrees", "E", "E_ref"),
    )
    assert flags_of(g) == []


def test_g_statements_that_match_the_data() -> None:
    assert flags_of(_with_ref(9.70, "agrees")) == []
    assert flags_of(_with_ref(9.95, "disagrees")) == []
    assert flags_of(_with_ref(9.88, "agrees")) == []  # z = 2.5, tension is not flagged


def test_g_computed_twice_with_reported_and_recomputed_uncertainty() -> None:
    # Student: 9.62 ± 0.06 vs 9.81 → z = 3.2, so they concluded "disagrees".
    # With the recomputed 0.106 the data agree (z = 1.8).
    flags = flags_of(_with_ref(9.81, "disagrees", u=0.06))
    assert summary(flags) == [("B-01", "M-01"), ("G-02", None)]
    steps = {s["step"]: s for s in flags[1].trace}
    assert steps["with_reported"]["result"] == "incompatible"
    assert steps["with_recomputed"]["result"] == "compatible"
    assert steps["with_recomputed"]["statistic"] == pytest.approx(1.81, abs=0.01)


def test_g_range_overlap_rule() -> None:
    profile = Profile(compatibility=Compatibility(rule="range_overlap"))
    assert summary(flags_of(_with_ref(9.70, "disagrees"), profile)) == [("G-02", None)]
    assert flags_of(_with_ref(9.70, "agrees"), profile) == []


def test_g03_percent_error_only() -> None:
    g = graph(const("g", 9.62, u=0.05), statement("percent_error_only", "g"))
    assert summary(flags_of(g)) == [("G-03", None)]
    assert flags_of(g, Profile(require_uncertainty_with_percent_error=False)) == []


@pytest.mark.parametrize(
    "value, decimals, expected",
    [
        (1.9, 1, []),
        (1.2, 1, [("G-04", None)]),
        (0.019, 3, [("G-04", "M-08")]),  # fraction instead of percent
    ],
)
def test_g04_percent_error(
    value: float, decimals: int, expected: list[tuple[str, str | None]]
) -> None:
    # |9.62 − 9.81| / 9.81 × 100 = 1.937 %
    g = graph(
        const("g", 9.62, "m/s^2"),
        const("g_ref", 9.81, "m/s^2"),
        claim("g", "value", 9.62, 2, unit="m/s^2"),
        claim("g", "percent_error", value, decimals, unit="%"),
        statement("agrees", "g", "g_ref"),
    )
    flags = [f for f in flags_of(g) if f.check == "G-04"]
    assert summary(flags) == expected


@pytest.mark.parametrize(
    "spread",
    [
        claim("E", "value", 204.0, 0, u=3.0, unit="GPa"),
        claim("E", "sd", 3.0, 0, unit="GPa"),
        claim("E", "se", 3000.0, 0, unit="MPa"),
    ],
)
def test_g04_a_relative_uncertainty_is_no_percent_error(spread: Claim) -> None:
    # 3/204 is 1.5 %; the percent error of 204 against 200 is 2.0 %.
    g = graph(
        const("E_ref", 200.0, "GPa"),
        spread,
        claim("E", "value", 204.0, 0, unit="GPa"),
        claim("E", "percent_error", 1.5, 1, unit="%"),
    )
    assert [f.check for f in flags_of(g) if f.check == "G-04"] == []


@pytest.mark.parametrize("kind", ["agrees", "disagrees"])
def test_g_does_not_compare_quantities_of_two_kinds(kind: str) -> None:
    # A mass per length neither agrees with a mass nor has a percent error against it.
    g = graph(
        const("m", 0.82, "g"),
        claim("mu", "value", 0.000328, 6, u=0.000002, unit="kg/m"),
        claim("mu", "percent_error", 7.9, 1, unit="%"),
        statement(kind, "mu", "m"),
    )
    assert flags_of(g) == []


# --- H: data quality -------------------------------------------------------------------------


def test_h01_precision_beyond_resolution() -> None:
    profile = Profile(lab=LabProfile(resolution={"T": 0.01}))
    flags = flags_of(graph(column("T", [2.0312, 2.024], "s")), profile)
    assert summary(flags) == [("H-01", None)]
    assert flags[0].severity == "warning"
    assert flags_of(graph(column("T", [2.03, 2.02], "s")), profile) == []


def test_h02_duplicate_rows() -> None:
    flags = flags_of(
        graph(
            column("L", [0.5, 0.5, 0.6], "m", anchor="t1"),
            column("T", [1.42, 1.42, 1.55], "s", anchor="t1"),
        )
    )
    assert summary(flags) == [("H-02", None)]
    assert flags[0].severity == "info"
    single = graph(column("T", [1.42, 1.42, 1.55], "s", anchor="t1"))  # repeated trials are normal
    assert flags_of(single) == []


def test_h02_equal_results_are_no_copied_rows() -> None:
    # Two trials with the same rise in temperature have the same heat and the same enthalpy.
    g = graph(
        column("q", [2801.0, 2801.0, 2842.0], "J", anchor="t1"),
        column("dH", [-56.0, -56.0, -56.8], "kJ/mol", anchor="t1"),
        const("n", 0.05, "mol"),
        formula("dH", "-q/n"),
    )
    assert flags_of(g) == []


def test_h03_grim_impossible_mean() -> None:
    # Three integer counts can only average to x.00, x.33 or x.67.
    flags = flags_of(graph(column("N", [3, 4, 4]), claim("N", "mean", 3.65, 2)))
    assert ("H-03", None) in summary(flags)
    assert flags_of(graph(column("N", [3, 4, 4]), claim("N", "mean", 3.67, 2))) == []


# --- robustness ------------------------------------------------------------------------------


def test_unknown_quantities_and_bad_formulas_are_skipped() -> None:
    g = graph(
        const("a", 1.0),
        formula("b", "a + zz"),
        formula("c", "a**2"),
        claim("b", "value", 1.0, 1),
        claim("c", "value", 1.0, 1),
        claim("nope", "mean", 1.0, 1),
    )
    assert flags_of(g) == []


@pytest.mark.parametrize(
    "formulas",
    [
        [formula("g", "4*pi^2*L/T^2 + exp(-exp(300000))")],
        [formula("c", "exp(700)"), formula("g", "4*pi^2*L/T^2 + exp(-exp(exp(c)))")],
    ],
)
def test_a_formula_with_a_constant_outside_the_float_range_is_skipped_at_once(
    formulas: list[Formula],
) -> None:
    g = graph(
        const("L", 1.000, "m", 0.001),
        column("T", [2.03, 2.02, 2.03], "s", 0.01),
        *formulas,
        claim("g", "value", 9.62, 2, unit="m/s^2"),
    )
    start = time.perf_counter()
    assert flags_of(g) == []
    assert time.perf_counter() - start < 1.0  # it took several seconds, or never came back


def _chain(body: str, links: int, value: float, decimals: int = 2) -> ClaimGraph:
    """a1 to an, each written from the one before it: ``body`` with {p} for the previous name."""
    return graph(
        const("a0", 0.5),
        *(formula(f"a{k}", body.format(p=f"a{k - 1}")) for k in range(1, links + 1)),
        claim(f"a{links}", "value", value, decimals),
    )


@pytest.mark.parametrize("body", ["{p} + sin({p})", "{p} * (1 + cos({p}))"])
def test_formulas_that_double_at_every_link_are_cut_off(body: str) -> None:
    # Written out in full the last formula has 2^16 terms: 26 s for sixteen short formulas.
    start = time.perf_counter()
    assert flags_of(_chain(body, 16, 1.0)) == []
    assert time.perf_counter() - start < 1.0


def test_a_short_chain_that_doubles_is_still_checked() -> None:
    # a1 = 0.5 + sin(0.5) = 0.979, a2 = 1.809, a3 = 2.781, a4 = 3.134
    assert summary(flags_of(_chain("{p} + sin({p})", 4, 3.13))) == []
    assert summary(flags_of(_chain("{p} + sin({p})", 4, 3.31))) == [("A-02", None)]


def test_a_long_chain_of_formulas_is_followed_without_recursion() -> None:
    assert flags_of(_chain("{p} + 1", 1500, 1500.5, 1)) == []
    assert summary(flags_of(_chain("{p} + 1", 1500, 1400.5, 1))) == [("A-02", None)]


def test_formulas_that_share_inputs_are_expanded_once() -> None:
    # a_k = a_(k-1) - a_(k-2) repeats every six steps: 1, 3, 2, -1, -3, -2. Followed by
    # recursion it takes as many steps as a Fibonacci number.
    g = graph(
        const("a0", 1.0),
        const("a1", 3.0),
        *(formula(f"a{k}", f"a{k - 1} - a{k - 2}") for k in range(2, 31)),
        claim("a30", "value", 1.0, 1),
    )
    start = time.perf_counter()
    assert flags_of(g) == []
    assert time.perf_counter() - start < 1.0


def test_flags_are_deterministic_with_stable_ids() -> None:
    g = _with_ref(9.81, "disagrees", u=0.06)
    first, second = flags_of(g), flags_of(g)
    assert [f.model_dump() for f in first] == [f.model_dump() for f in second]
    assert len({f.id for f in first}) == len(first)
    assert all(f.id.startswith("flg_") for f in first)


def test_d01_column_statistic_in_wrong_dimension() -> None:
    assert summary(
        flags_of(graph(column("T", T_COL, "s"), claim("T", "mean", 2.026, 3, unit="m")))
    ) == [("D-01", None)]


@pytest.mark.parametrize(
    "other",
    [
        # the standard error of the slope of T against L, with and without its unit
        claim("T", "se", 0.0021, 4, unit="s/m", x="L", y="T"),
        claim("T", "se", 0.0021, 4, x="L", y="T"),
        # the sum of the squared deviations
        claim("T", "value", 0.063, 4, unit="s^2"),
    ],
)
def test_a_number_that_is_no_statistic_of_the_column_accuses_nobody(other: Claim) -> None:
    assert flags_of(graph(column("T", T_COL, "s"), other)) == []


@pytest.mark.parametrize(
    "value, decimals, unit, wrong",
    [
        (2.70, 2, "g/cm^2", True),  # 27.0 g in 10.0 mL is 2.70 g/cm^3: only the unit is wrong
        (2700.0, 0, "kg/m^2", True),
        (5.31, 2, "g/cm^2", False),  # another result that was given the name rho
    ],
)
def test_d01_needs_the_number_that_the_formula_gives(
    value: float, decimals: int, unit: str, wrong: bool
) -> None:
    g = graph(
        const("m", 27.0, "g"),
        const("V", 10.0, "mL"),
        formula("rho", "m/V"),
        claim("rho", "value", value, decimals, unit=unit),
    )
    assert summary(flags_of(g)) == ([("D-01", None)] if wrong else [])
