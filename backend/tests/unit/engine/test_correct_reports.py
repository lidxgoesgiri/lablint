"""Correct reports in everyday shapes are not flagged.

Hand-computed reference numbers:
- pendulum with a count: L = 50.0 ± 0.1 cm, t = [14.21, 14.18, 14.25] ± 0.02 s for n = 10 swings,
  T = t/n = 1.42133 s, g = 4π²·0.500/T² = 9.771 m/s², u_g = g·√(0.002² + (2·0.02/14.2133)²) = 0.034
  Without converting cm to m the same formula gives 977.1.
- cylinder: m = 134.4 ± 0.1 g, d = 2.520 ± 0.01 cm, h = 10.040 ± 0.01 cm, ρ = 4m/(πd²h)
  = 537.6/200.300 = 2.68397 g/cm³ = 2684.0 kg/m³,
  u_ρ = ρ·√((0.1/134.4)² + (2·0.01/2.52)² + (0.01/10.04)²) = ρ·0.008033 = 21.6 kg/m³
- resistor: V = 9.42 ± 0.05 V, I = 2.00 ± 0.02 mA, R = V/I = 4710 Ω,
  u_R = R·√((0.05/9.42)² + (0.02/2.00)²) = R·0.011321 = 53.3 Ω
- PRD 10.3 pendulum: g = 4π²·1.000/2.026² = 9.6178 m/s², written 9,62 ± 0,11. Percent error
  against 9.81: |9.6178 − 9.81|/9.81 = 1.959 % before rounding, |9.62 − 9.81|/9.81 = 1.937 % after
- resistor fit: I = 1…6 mA, V = [0.48, 0.93, 1.42, 1.86, 2.37, 2.80] V, Sxx = 17.5, Sxy = 8.18,
  slope = 0.46743 V/mA = 467.4 Ω. The residuals leave s = √(1.3676e-3/4) = 0.01849 V, so the
  standard error from the scatter is s/√Sxx = 4.42 Ω; from σ_V = 0.01 V alone it is
  0.01/√17.5 = 2.39 Ω
"""

import pytest

from lablint.engine import ClaimGraph, Profile, run_checks
from lablint.engine.graph import Claim, Formula, Quantity, Statement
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


# --- results rounded to the tens or hundreds ---------------------------------------------------


def _cylinder(*claims: Claim) -> ClaimGraph:
    return graph(
        const("m", 134.4, "g", 0.1),
        const("d", 2.520, "cm", 0.01),
        const("h", 10.040, "cm", 0.01),
        formula("rho", "4*m/(pi*d^2*h)"),
        *claims,
    )


def _density(value: float, u: float) -> Claim:
    text = f"rho = {value:.0f} ± {u:.0f} kg/m^3"
    return claim("rho", "value", value, 0, u=u, unit="kg/m^3", text=text)


def test_a_result_rounded_to_the_tens_is_not_flagged() -> None:
    assert run_checks(_cylinder(_density(2680.0, 20.0))) == []


def test_an_uncertainty_rounded_to_the_tens_is_not_flagged() -> None:
    report = graph(
        const("V", 9.42, "V", 0.05),
        const("I", 2.00, "mA", 0.02),
        formula("R", "V/I"),
        claim("R", "value", 4710.0, 0, u=50.0, unit="ohm", text="R = 4710 ± 50 ohm"),
    )
    assert run_checks(report) == []


def test_a_value_written_to_the_units_next_to_tens_of_uncertainty_is_not_flagged() -> None:
    assert run_checks(_cylinder(_density(2684.0, 20.0))) == []


def test_a_wrong_value_in_the_tens_is_still_found() -> None:
    flags = run_checks(_cylinder(_density(2710.0, 20.0)))
    assert summary(flags) == [("A-02", None)]
    assert flags[0].expected is not None
    assert (flags[0].expected.value, flags[0].expected.uncertainty) == (2680.0, 20.0)


def test_a_wrong_uncertainty_in_the_tens_is_still_found() -> None:
    flags = run_checks(_cylinder(_density(2680.0, 50.0)))
    assert summary(flags) == [("B-01", None)]
    assert flags[0].expected is not None
    assert (flags[0].expected.value, flags[0].expected.uncertainty) == (2680.0, 20.0)


def test_a_result_rounded_to_three_figures_without_an_uncertainty_is_not_flagged() -> None:
    report = graph(
        const("m", 134.4, "g"),
        const("d", 2.520, "cm"),
        const("h", 10.040, "cm"),
        formula("rho", "4*m/(pi*d^2*h)"),
        claim("rho", "value", 2680.0, 0, unit="kg/m^3", text="rho = 2680 kg/m^3"),
    )
    assert run_checks(report) == []


# --- reports without uncertainties -------------------------------------------------------------


def _single_shot(*items: Claim | Quantity | Statement) -> ClaimGraph:
    """m and V measured once, with no ± written on them: ρ = 50.0/20.0 = 2.5 g/cm³ exactly."""
    return graph(const("m", 50.0, "g"), const("V", 20.0, "cm^3"), formula("rho", "m/V"), *items)


def test_agreement_is_not_judged_without_any_uncertainty() -> None:
    report = graph(
        const("g", 9.80, "m/s^2"),
        const("g_ref", 9.81, "m/s^2"),
        claim("g", "value", 9.80, 2, unit="m/s^2", text="g = 9,80 m/s^2"),
        statement("agrees", "g", "g_ref"),
    )
    assert run_checks(report) == []


def test_an_uncertainty_is_not_checked_when_no_input_has_one() -> None:
    stated = claim("rho", "value", 2.50, 2, u=0.05, unit="g/cm^3", text="rho = 2,50 ± 0,05 g/cm^3")
    assert run_checks(_single_shot(stated)) == []


def test_agreement_uses_the_stated_uncertainty_when_none_can_be_propagated() -> None:
    # z = |2.50 − 2.52| / 0.05 = 0.4 with the uncertainty the report states
    report = _single_shot(
        const("rho_ref", 2.52, "g/cm^3"),
        claim("rho", "value", 2.50, 2, u=0.05, unit="g/cm^3", text="rho = 2,50 ± 0,05 g/cm^3"),
        statement("agrees", "rho", "rho_ref"),
    )
    assert run_checks(report) == []


def test_a_wrong_value_from_exact_inputs_keeps_its_decimals() -> None:
    wrong = claim("rho", "value", 2.61, 2, u=0.05, unit="g/cm^3", text="rho = 2,61 ± 0,05 g/cm^3")
    flags = run_checks(_single_shot(wrong))
    assert summary(flags) == [("A-02", None)]
    assert flags[0].expected is not None
    assert (flags[0].expected.value, flags[0].expected.uncertainty) == (2.5, None)


# --- percent -----------------------------------------------------------------------------------


def _efficiency(expr: str, value: float, decimals: int, text: str) -> ClaimGraph:
    """42.5 W out of 50.0 W: η = 0.85 = 85 %."""
    return graph(
        const("P_out", 42.5, "W"),
        const("P_in", 50.0, "W"),
        formula("eta", expr),
        claim("eta", "value", value, decimals, unit="%", text=text),
    )


@pytest.mark.parametrize("expr", ["P_out/P_in*100", "100*P_out/P_in", "P_out/P_in"])
def test_a_percent_result_is_accepted_with_or_without_the_factor_100(expr: str) -> None:
    assert run_checks(_efficiency(expr, 85.0, 1, "eta = 85,0 %")) == []


@pytest.mark.parametrize("expr", ["P_out/P_in*100", "P_out/P_in"])
def test_a_fraction_written_as_percent_is_still_found(expr: str) -> None:
    flags = run_checks(_efficiency(expr, 0.85, 2, "eta = 0,85 %"))
    assert [f.severity for f in flags] == ["error"]
    assert flags[0].expected is not None
    assert flags[0].expected.value == 85.0


@pytest.mark.parametrize("unit", ["m/s^2", None])
@pytest.mark.parametrize("expr", ["u_g/g*100", "u_g/g"])
def test_a_relative_uncertainty_in_percent_is_accepted(expr: str, unit: str | None) -> None:
    # 0.11/9.62 = 0.01143 = 1.1 %
    report = graph(
        const("g", 9.62, unit),
        const("u_g", 0.11, unit),
        formula("KR", expr),
        claim("KR", "value", 1.1, 1, unit="%", text="KR = 1,1 %"),
    )
    assert run_checks(report) == []


def _percent_error(value: float, decimals: int) -> ClaimGraph:
    return pendulum(
        const("g_ref", 9.81, "m/s^2"),
        claim("g", "value", 9.62, 2, u=0.11, unit="m/s^2", text="g = 9,62 ± 0,11 m/s^2"),
        claim("g", "percent_error", value, decimals, unit="%", text=f"{value} %"),
        statement("agrees", "g", "g_ref"),
    )


@pytest.mark.parametrize("value, decimals", [(1.96, 2), (2.0, 1), (1.94, 2), (1.9, 1)])
def test_a_percent_error_is_accepted_from_the_value_before_or_after_rounding(
    value: float, decimals: int
) -> None:
    assert run_checks(_percent_error(value, decimals)) == []


def test_a_wrong_percent_error_is_still_found() -> None:
    assert summary(run_checks(_percent_error(2.5, 1))) == [("G-04", None)]


def test_a_percent_error_is_accepted_from_a_mean_before_rounding() -> None:
    # mean T = 2.026 s, written 2,03 s: |2.026 − 2.007|/2.007 = 0.947 %; from 2.03 it is 1.146 %
    report = graph(
        column("T", [2.031, 2.024, 2.023], "s"),
        const("T_ref", 2.007, "s"),
        claim("T", "mean", 2.03, 2, unit="s", text="T = 2,03 s"),
        claim("T", "percent_error", 0.95, 2, unit="%", text="0,95 %"),
        statement("agrees", "T", "T_ref"),
    )
    assert run_checks(report) == []


# --- fits and means ----------------------------------------------------------------------------


def _resistor_fit(u: float) -> ClaimGraph:
    return graph(
        column("I", [1.0, 2.0, 3.0, 4.0, 5.0, 6.0], "mA"),
        column("V", [0.48, 0.93, 1.42, 1.86, 2.37, 2.80], "V", 0.01),
        claim("R", "slope", 467.0, 0, u=u, unit="ohm", x="I", y="V", text=f"R = 467 ± {u:.0f} ohm"),
    )


@pytest.mark.parametrize("u", [4.0, 2.0])
def test_a_slope_uncertainty_from_the_scatter_or_from_the_column_is_accepted(u: float) -> None:
    assert run_checks(_resistor_fit(u)) == []


def test_a_wrong_slope_uncertainty_is_still_found_next_to_a_column_uncertainty() -> None:
    flags = run_checks(_resistor_fit(9.0))
    assert summary(flags) == [("F-01", None)]
    assert flags[0].expected is not None
    assert (flags[0].expected.value, flags[0].expected.uncertainty) == (467.0, 2.0)


def test_a_mean_in_another_unit_is_not_held_to_the_whole_numbers_of_its_column() -> None:
    # 10, 20, 30 and 40 mA average to 25 mA = 0.025 A; no four whole numbers average to 0.025
    report = graph(
        column("I", [10.0, 20.0, 30.0, 40.0], "mA"),
        claim("I", "mean", 0.025, 3, unit="A", text="I = 0,025 A"),
    )
    assert run_checks(report) == []


def test_an_impossible_mean_in_the_unit_of_its_column_is_still_found() -> None:
    # three whole numbers average to x.00, x.33 or x.67
    report = graph(column("t", [3.0, 4.0, 4.0], "s"), claim("t", "mean", 3.65, 2, unit="s"))
    assert "H-03" in [flag.check for flag in run_checks(report)]


# --- tables where every row is another setting ---------------------------------------------------
#
# Pendulum at six lengths, ten swings timed and divided by ten: g = 4π²L/T² per row is
# 9.760, 9.803, 9.758, 9.803, 9.759, 9.791, mean 9.779. The means of L and T together would give
# 9.957, a number that belongs to no pendulum.
# Lens: f = 1/(1/u + 1/v) per row is 10.01, 10.00, 10.00, 10.04, mean 10.01; from the means 10.16.

LENGTHS = [0.40, 0.50, 0.60, 0.70, 0.80, 0.90]
PERIODS = [1.272, 1.419, 1.558, 1.679, 1.799, 1.905]
G_ROWS = [9.76, 9.80, 9.76, 9.80, 9.76, 9.79]


def _six_lengths(*items: Claim | Quantity | Statement, stated: bool = False) -> ClaimGraph:
    """``stated``: the report gives an uncertainty for L and for T."""
    return graph(
        column("L", LENGTHS, "m", 0.001 if stated else None, anchor="t-1"),
        column("T", PERIODS, "s", 0.003 if stated else None, anchor="t-1"),
        formula("g", "4*pi^2*L/T^2"),
        *items,
    )


def test_an_average_over_different_settings_is_taken_row_by_row() -> None:
    assert run_checks(_six_lengths(claim("g", "value", 9.78, 2, unit="m/s^2"))) == []


def test_the_average_of_a_computed_column_is_not_flagged() -> None:
    report = graph(
        column("u", [25.0, 30.0, 35.0, 40.0], "cm", anchor="t-1"),
        column("v", [16.7, 15.0, 14.0, 13.4], "cm", anchor="t-1"),
        column("f", [10.0, 10.0, 10.0, 10.0], "cm", anchor="t-1"),
        formula("f", "1/(1/u + 1/v)"),
        claim("f", "mean", 10.0, 1, unit="cm"),
    )
    assert run_checks(report) == []


def test_a_result_quoted_from_one_row_is_not_flagged() -> None:
    # the second row gives 9.803, which rounds to neither the average nor the value at the means
    assert run_checks(_six_lengths(claim("g", "value", 9.80, 2, unit="m/s^2"))) == []


def test_the_scatter_of_the_rows_is_accepted_as_uncertainty() -> None:
    result = claim("g", "value", 9.78, 2, u=0.01, unit="m/s^2", text="g = 9.78 ± 0.01 m/s^2")
    assert run_checks(_six_lengths(result, stated=True)) == []


def test_agreement_uses_the_report_when_rows_are_different_settings() -> None:
    report = _six_lengths(
        const("g_ref", 9.81, "m/s^2"),
        claim("g", "value", 9.78, 2, u=0.02, unit="m/s^2", text="g = 9.78 ± 0.02 m/s^2"),
        statement("agrees", "g", "g_ref"),
        stated=True,
    )
    assert run_checks(report) == []


def test_a_wrong_average_over_different_settings_is_still_found() -> None:
    flags = run_checks(_six_lengths(claim("g", "value", 9.31, 2, unit="m/s^2")))
    assert summary(flags) == [("A-02", None)]
    assert flags[0].expected is not None and flags[0].expected.value == 9.78
    assert flags[0].explanation is not None and "each of the 6 rows" in flags[0].explanation


def test_settings_centred_on_zero_do_not_stop_the_run() -> None:
    # the mean of x is 0, where 1/x has no value; the last row gives 0.5
    report = graph(
        column("x", [-2.0, -1.0, 1.0, 2.0], "m", anchor="t-1"),
        formula("y", "1/x"),
        claim("y", "value", 0.5, 1, unit="1/m"),
    )
    assert run_checks(report) == []


# --- cells of a computed column ------------------------------------------------------------------


def test_a_wrong_cell_in_a_computed_column_is_found() -> None:
    # 1.905² = 3.629, written 3.269
    squares = [1.618, 2.014, 2.427, 2.819, 3.236, 3.269]
    report = graph(
        column("T", PERIODS, "s", anchor="t-1"),
        column("T2", squares, "s^2", anchor="t-1"),
        formula("T2", "T^2"),
    )
    flags = run_checks(report)
    assert [(f.check, f.anchor.id, f.explanation_key) for f in flags] == [
        ("A-02", "t-1", "A-02.row")
    ]
    assert flags[0].reported is not None and flags[0].reported.value == 3.269
    assert flags[0].expected is not None and flags[0].expected.value == 3.629
    assert flags[0].explanation is not None and "row 6" in flags[0].explanation


def test_a_correct_computed_column_is_not_flagged() -> None:
    assert run_checks(_six_lengths(column("g", G_ROWS, "m/s^2", anchor="t-1"))) == []


def test_cells_computed_from_unrounded_inputs_are_not_flagged() -> None:
    # x was measured as 1.64, 3.16 and 4.86 cm and printed with one decimal: k = F/x differs by
    # up to 3 % from what the printed numbers give.
    report = graph(
        column("F", [0.49, 0.98, 1.47], "N", anchor="t-1"),
        column("x", [1.6, 3.2, 4.9], "cm", anchor="t-1"),
        column("k", [29.9, 31.0, 30.2], "N/m", anchor="t-1"),
        formula("k", "F/x"),
    )
    assert run_checks(report) == []


@pytest.mark.parametrize(
    "name, cells, unit, expr, right",
    [
        ("F", [0.49, 0.98, 1.74, 1.96], "N", "m/1000*9.8", 1.47),
        ("F", [0.49, 0.98, 1.74, 1.96], "N", "m*9.8", 1.47),
        ("n", [5.0, 10.0, 51.0, 20.0], None, "m/10", 15.0),
    ],
    ids=["converted in the formula", "converted beside it", "no unit"],
)
def test_a_wrong_cell_is_found_by_a_formula_with_numbers_in_it(
    name: str, cells: list[float], unit: str | None, expr: str, right: float
) -> None:
    report = graph(
        column("m", [50.0, 100.0, 150.0, 200.0], "g", anchor="t-1"),
        column(name, cells, unit, anchor="t-1"),
        formula(name, expr),
    )
    [flag] = run_checks(report)
    assert flag.explanation_key == "A-02.row"
    assert flag.expected is not None and flag.expected.value == right


def test_rows_that_share_one_factor_were_taken_at_another_setting() -> None:
    # The screen stood at 100 cm for three orders and at 75 cm for the others. The reading has
    # the first distance only.
    x = [19.50, 41.25, 69.40, 14.40, 30.90, 52.15]
    tangents = [0.1950, 0.4125, 0.6940, 0.1920, 0.4120, 0.6953]
    distance, tangent = const("L", 100.0, "cm"), formula("t", "x/L")
    screen: list[Quantity | Formula] = [distance, tangent, column("x", x, "cm", anchor="t-1")]
    assert run_checks(graph(*screen, column("t", tangents, anchor="t-1"))) == []

    # A slip of the unit is still one, also when it was made in more than one row.
    slips = [0.1950, 0.4125, 0.6940, 0.1440, 3.090, 5.215]
    flags = run_checks(graph(*screen, column("t", slips, anchor="t-1")))
    assert [f.reported.value for f in flags if f.reported] == [3.090, 5.215]


def test_a_formula_that_fits_no_row_accuses_no_cell() -> None:
    # The formula was read wrong: it says nothing about the student's numbers.
    report = graph(
        column("T", PERIODS, "s", anchor="t-1"),
        column("T2", [1.618, 2.014, 2.427, 2.819, 3.236, 3.629], "s^2", anchor="t-1"),
        formula("T2", "2*T^2"),
    )
    assert run_checks(report) == []


# --- accepted ways of writing a result -----------------------------------------------------------


def test_a_percent_error_may_carry_its_sign() -> None:
    # (9.62 − 9.81)/9.81 = −1.94 %
    report = graph(
        const("g", 9.62, "m/s^2"),
        const("g_ref", 9.81, "m/s^2"),
        claim("g", "value", 9.62, 2, unit="m/s^2"),
        claim("g", "percent_error", -1.9, 1, unit="%"),
    )
    assert run_checks(report) == []


def test_a_wrong_percent_error_with_a_sign_is_still_found() -> None:
    report = graph(
        const("g", 9.62, "m/s^2"),
        const("g_ref", 9.81, "m/s^2"),
        claim("g", "value", 9.62, 2, unit="m/s^2"),
        claim("g", "percent_error", -3.9, 1, unit="%"),
    )
    assert summary(run_checks(report)) == [("G-04", None)]


def test_a_line_through_the_origin_is_an_accepted_fit() -> None:
    # Σxy/Σx² = 7.58/0.30 = 25.27; with an intercept the slope is 25.1
    report = graph(
        column("x", [0.1, 0.2, 0.3, 0.4], "m", anchor="t-1"),
        column("F", [2.6, 5.0, 7.6, 10.1], "N", anchor="t-1"),
        claim("k", "slope", 25.3, 1, unit="N/m", x="x", y="F"),
    )
    assert run_checks(report) == []


def test_pi_taken_as_3_14_is_not_flagged() -> None:
    # 4·3.14²·1.000/2.026² = 9.608; with π it is 9.618
    report = graph(
        const("L", 1.000, "m"),
        const("T", 2.026, "s"),
        formula("g", "4*pi^2*L/T^2"),
        claim("g", "value", 9.61, 2, unit="m/s^2"),
    )
    assert run_checks(report) == []


@pytest.mark.parametrize("value, flagged", [(9.65, []), (9.71, ["A-02"])])
def test_a_difference_that_rounding_on_the_way_explains_accuses_nobody(
    value: float, flagged: list[str]
) -> None:
    # 9.6178 is recomputed: 9.65 is 0.3 % away, as from L and T rounded before they are used
    result = claim("g", "value", value, 2, unit="m/s^2")
    report = graph(const("L", 1.000, "m"), const("T", 2.026, "s"), formula("g", "4*pi^2*L/T^2"))
    report = report.model_copy(update={"claims": [result]})
    assert [f.check for f in run_checks(report)] == flagged


def test_a_period_from_ten_swings_may_have_one_more_decimal() -> None:
    lab = Profile.model_validate({"lab": {"resolution": {"T": 0.01}}})
    swings = column("t10", [12.72, 14.19, 15.58, 16.79, 17.99, 19.05], "s", anchor="t-1")
    period = column("T", PERIODS, "s", anchor="t-1")
    assert run_checks(graph(swings, period), lab) == []
    assert summary(run_checks(graph(period), lab)) == [("H-01", None)]


def test_another_propagation_convention_is_a_note_not_an_error() -> None:
    # Uncertainties added instead of combined in quadrature: 0.1237 (test_checks.py)
    flags = run_checks(
        pendulum(claim("g", "value", 9.62, 2, u=0.12, unit="m/s^2", text="g = 9,62 ± 0,12 m/s²"))
    )
    assert [(f.check, f.severity) for f in flags] == [("B-01", "info")]


@pytest.mark.parametrize("u, flagged", [(50.0, []), (60.0, []), (40.0, ["B-01"]), (70.0, ["B-01"])])
def test_an_uncertainty_may_be_rounded_up(u: float, flagged: list[str]) -> None:
    # 53.3 ohm: some courses round an uncertainty up, never down
    report = graph(
        const("V", 9.42, "V", 0.05),
        const("I", 2.00, "mA", 0.02),
        formula("R", "V/I"),
        claim("R", "value", 4710.0, 0, u=u, unit="ohm", text=f"R = 4710 ± {u:.0f} ohm"),
    )
    assert [f.check for f in run_checks(report)] == flagged


def test_a_step_on_the_way_to_a_result_needs_no_uncertainty() -> None:
    # t = √(2h/g) = 0.4946 s only leads to v = x/t, which carries the uncertainty.
    report = graph(
        const("h", 1.20, "m", 0.01),
        const("g", 9.81, "m/s^2"),
        const("x", 1.482, "m", 0.003),
        formula("t", "sqrt(2*h/g)"),
        formula("v", "x/t"),
        claim("t", "value", 0.495, 3, unit="s"),
        claim("v", "value", 3.00, 2, u=0.01, unit="m/s", text="v = 3.00 ± 0.01 m/s"),
    )
    assert run_checks(report) == []


def test_the_unit_of_a_slope_tells_which_axis_is_which() -> None:
    # T² = 4.032 s²/m · L. The reading has the axes swapped, but s²/m can only be T² over L.
    report = graph(
        column("L", [40, 50, 60, 70, 80, 90], "cm", anchor="t-1"),
        column("T2", [1.618, 2.014, 2.427, 2.819, 3.236, 3.629], "s^2", anchor="t-1"),
        claim("slope", "slope", 4.032, 3, unit="s^2/m", x="T2", y="L"),
        claim("slope", "intercept", 0.003, 3, x="T2", y="L"),
    )
    assert run_checks(report) == []


# A pump: without its last point the head falls as H = 21.61 − 9.31·10⁻⁴ Q², with r² 0.99985. All
# seven points against Q itself give an intercept of 23.5 and r² 0.891.
FLOW = [0.0, 20.0, 40.0, 60.0, 80.0, 100.0, 110.0]
HEAD = [21.6, 21.3, 20.1, 18.2, 15.7, 12.3, 8.6]


def test_the_unit_of_a_slope_tells_that_the_line_is_not_of_these_columns() -> None:
    pump = [column("Q", FLOW, "L/min", anchor="t-1"), column("H", HEAD, "m", anchor="t-1")]
    line = [
        claim("H", "slope", -0.000931, 6, unit="m/(L/min)^2", x="Q", y="H"),
        claim("H", "intercept", 21.61, 2, unit="m", x="Q", y="H"),
        claim("H", "r2", 0.9998, 4, x="Q", y="H"),
    ]
    assert run_checks(graph(*pump, *line)) == []
    # Nothing shows what the line is of when only its slope is missing.
    assert [f.check for f in run_checks(graph(*pump, *line[1:]))] == ["F-01", "F-01"]


@pytest.mark.parametrize(
    "line",
    [
        [("r2", 0.99994, 5)],
        [("slope", 0.499, 3), ("intercept", 0.303, 3), ("r2", 0.99994, 5)],  # log T against log L
        [("slope", 0.4993, 4), ("intercept", 0.697, 3)],  # ln T against ln L
        [("slope", 4.03, 2), ("intercept", 0.00, 2)],  # T² against L
        [("slope", 2.007, 3), ("intercept", 0.002, 3)],  # T against √L
    ],
)
def test_a_line_on_other_axes_accuses_nobody(line: list[tuple[str, float, int]]) -> None:
    # The report says "regression of log T on log L", and its table holds T and L. Those give a
    # slope of 1.26, an intercept of 0.78 and r² 0.9966.
    stated = [claim("b", stat, value, places, x="L", y="T") for stat, value, places in line]
    assert run_checks(_squares(*stated)) == []


def test_a_line_against_one_over_a_column_accuses_nobody() -> None:
    # Boyle's law: p against 1/V. The columns themselves give 132.14 kPa and 93.5 %.
    report = graph(
        column("V", [20.0, 25.0, 30.0, 40.0, 50.0], "mL", anchor="t-1"),
        column("p", [101.2, 81.1, 67.4, 50.8, 40.4], "kPa", anchor="t-1"),
        claim("p0", "intercept", 0.02, 2, unit="kPa", x="V", y="p"),
        claim("R2", "r2", 99.997, 3, unit="percent", x="V", y="p"),
    )
    assert run_checks(report) == []


def test_a_report_without_uncertainties_is_not_told_to_use_them() -> None:
    # A first-year course that only asks for the percent error.
    report = graph(
        const("c", 739.0, "J/(kg*K)"),
        const("c_ref", 897.0, "J/(kg*K)"),
        claim("c", "value", 739.0, 0, unit="J/(kg*K)"),
        claim("c", "percent_error", 17.6, 1, unit="%"),
        statement("percent_error_only", "c", "c_ref"),
    )
    assert run_checks(report) == []


def test_a_coefficient_of_determination_may_be_a_percentage() -> None:
    x, y = [1.0, 2.0, 3.0, 4.0], [2.1, 3.9, 6.1, 7.9]  # r² = 96.04/96.2 = 0.99834
    report = graph(
        column("x", x, "s", anchor="t-1"),
        column("y", y, "m", anchor="t-1"),
        claim("R2", "r2", 99.83, 2, unit="percent", x="x", y="y", text="R² = 99.83 %"),
    )
    assert run_checks(report) == []


def test_a_value_before_a_result_of_unknown_origin_may_be_a_step_to_it() -> None:
    # The formula v = x/t was not read, so nothing shows that v is computed from t.
    t = claim("t", "value", 0.495, 3, unit="s")
    h, g = const("h", 1.20, "m", 0.01), const("g", 9.81, "m/s^2")
    fall = formula("t", "sqrt(2*h/g)")
    assert [f.check for f in run_checks(graph(h, g, fall, t))] == ["B-02"]
    v = claim("v", "value", 3.00, 2, 0.01, unit="m/s")
    assert run_checks(graph(h, g, fall, t, v)) == []


# --- columns of results hold more digits than they show ------------------------------------------
#
# A spreadsheet goes on with every digit. The six rows above give g = 9.7599, 9.8031, 9.7583,
# 9.8029, 9.7586, 9.7907: mean 9.7789, sd 0.0224, se 0.0091. The cells alone, with two decimals,
# would give 9.7783, 0.0204 and 0.0083. T² against L has slope 4.0330 ± 0.0156 and R² 0.99994,
# and 4.0371 ± 0.0210 and 0.99989 from cells with two decimals.

SQUARES = [1.62, 2.01, 2.43, 2.82, 3.24, 3.63]


@pytest.mark.parametrize(
    "stat, value, decimals", [("mean", 9.779, 3), ("sd", 0.022, 3), ("se", 0.0091, 4)]
)
def test_a_statistic_of_results_may_use_digits_the_table_hides(
    stat: str, value: float, decimals: int
) -> None:
    report = _six_lengths(
        column("g", G_ROWS, "m/s^2", anchor="t-1"), claim("g", stat, value, decimals, unit="m/s^2")
    )
    assert run_checks(report) == []


def _squares(*items: Claim) -> ClaimGraph:
    """The column T² has no formula in the graph: the report only heads it T²."""
    return graph(
        column("L", LENGTHS, "m", anchor="t-1"),
        column("T", PERIODS, "s", anchor="t-1"),
        column("T2", SQUARES, "s^2", anchor="t-1"),
        *items,
    )


def test_a_fit_of_results_may_use_digits_the_table_hides() -> None:
    report = _squares(
        claim("k", "slope", 4.033, 3, u=0.016, unit="s^2/m", x="L", y="T2"),
        claim("k0", "intercept", 0.002, 3, u=0.010, unit="s^2", x="L", y="T2",
              text="0.002 ± 0.010 s^2"),
        claim("r2", "r2", 0.99994, 5, x="L", y="T2"),
    )  # fmt: skip
    assert run_checks(report) == []


def test_a_statistic_of_results_that_is_really_off_is_still_found() -> None:
    sd = claim("g", "sd", 0.035, 3, unit="m/s^2")
    mean = claim("g", "mean", 9.79, 2, unit="m/s^2")
    report = _six_lengths(column("g", G_ROWS, "m/s^2", anchor="t-1"), sd, mean)
    assert [f.anchor.id for f in run_checks(report)] == [sd.anchor_id, mean.anchor_id]
    slope = claim("k", "slope", 4.13, 2, unit="s^2/m", x="L", y="T2")
    assert [f.check for f in run_checks(_squares(slope))] == ["F-01"]


def test_readings_have_no_hidden_digits() -> None:
    # 1.272, 1.419, 1.558, 1.679, 1.799 and 1.905 average to 1.6053
    report = _squares(claim("T", "mean", 1.609, 3, unit="s"))
    assert [f.check for f in run_checks(report)] == ["A-01"]


# --- formulas that prove less than they seem to ---------------------------------------------------
#
# Spring: k = 4π²·0.200/0.569² = 24.387 N/m. Heat: 0.150·4186·7.6 = 4772 J.
# Vinegar: 51.2 g in 1 dm³ is 5.12 g in 100 cm³. Range: 12.4²·sin(2·35°)/9.8 = 14.74 m.
# Glycerine: Re = 1260·0.0290·0.00317/1.23 = 0.0942. Cube: 23.1³ mm³ = 12 326 mm³ = 12.3 cm³.


def test_a_sample_calculation_is_not_the_formula_of_an_average() -> None:
    # One burette reading worked out in numbers gives 21.65, the average of all three is 21.60.
    report = graph(
        formula("titre", "21.80 - 0.15"),
        claim("titre", "mean", 21.60, 2, unit="cm^3"),
    )
    assert run_checks(report) == []


SPRING = (const("m", 200.0, "g"), const("T", 0.569, "s"), formula("k", "4*pi^2*m/1000/T^2"))


@pytest.mark.parametrize(
    "report",
    [
        graph(*SPRING, claim("k", "value", 24.4, 1, unit="N/m")),
        graph(
            const("m", 150.0, "g"),
            const("dT", 7.6, "K"),
            formula("Q", "m*4186*dT"),
            claim("Q", "value", 4772.0, 0, unit="J"),
        ),
        graph(
            const("c", 51.2, "g/dm^3"),
            formula("acidity", "c/10"),
            claim("acidity", "value", 5.12, 2, unit="%"),
        ),
        graph(
            const("v", 12.4, "m/s"),
            const("theta", 35.0, "deg"),
            formula("R", "v^2*sin(2*theta)/9.8"),
            claim("R", "value", 14.7, 1, unit="m"),
        ),
    ],
    ids=["grams to kilograms", "specific heat of water", "grams per 100 cm3", "g as a number"],
)
def test_a_number_in_a_formula_may_carry_a_unit(report: ClaimGraph) -> None:
    assert run_checks(report) == []


def test_a_formula_with_a_conversion_in_it_accuses_nobody() -> None:
    # Whether the model or the student converted twice cannot be told from the formula.
    assert run_checks(graph(*SPRING, claim("k", "value", 26.1, 1, unit="N/m"))) == []


def test_a_wrong_uncertainty_is_found_next_to_a_conversion_in_the_formula() -> None:
    # u = 24.387·√(0.005² + (2·0.002/0.569)²) = 0.21
    report = graph(
        const("m", 200.0, "g", 1.0),
        const("T", 0.569, "s", 0.002),
        formula("k", "4*pi^2*m/1000/T^2"),
        claim("k", "value", 24.4, 1, u=0.9, unit="N/m", text="k = 24.4 ± 0.9 N/m"),
    )
    [flag] = run_checks(report)
    assert flag.check == "B-01"
    assert flag.expected is not None and flag.expected.uncertainty == 0.2


def _reynolds(value: float) -> ClaimGraph:
    return graph(
        const("rho", 1260.0, "kg/m^3"),
        const("v", 0.0290, "m/s"),
        const("d", 3.17, "mm"),
        const("eta", 1.23, "Pa*s"),
        formula("Re", "rho*v*d/eta"),
        claim("Re", "value", value, 3),
    )


def test_a_ratio_without_a_unit_is_computed_with_converted_inputs() -> None:
    assert run_checks(_reynolds(0.094)) == []


def test_a_wrong_ratio_without_a_unit_is_still_found() -> None:
    [flag] = run_checks(_reynolds(0.118))
    assert flag.check == "A-02"
    assert flag.expected is not None and flag.expected.value == 0.094


def test_a_result_without_a_unit_may_be_in_any_prefix() -> None:
    cube = (const("a", 23.1, "mm"), formula("V", "a^3"))
    assert run_checks(graph(*cube, claim("V", "value", 12.3, 1))) == []
    assert [f.check for f in run_checks(graph(*cube, claim("V", "value", 14.3, 1)))] == ["A-02"]


# --- statistics of a part of a column ------------------------------------------------------------
#
# Three groups of three in one column: means 18.0, 8.1 and 1.5; the whole column has mean 9.2.

GROUPS = [18.0, 18.9, 17.0, 8.0, 9.0, 7.2, 2.1, 1.4, 1.0]


@pytest.mark.parametrize("means", [[18.0, 8.1, 1.5], [18.0, 8.1, 1.5, 9.2]])
def test_means_of_the_groups_in_a_column_are_not_held_to_all_of_it(means: list[float]) -> None:
    claims = [claim("change", "mean", m, 1, unit="%") for m in means]
    assert run_checks(graph(column("change", GROUPS, "%"), *claims)) == []


def test_one_wrong_mean_stated_twice_is_still_found() -> None:
    whole = column("change", GROUPS, "%")
    twice = [
        claim("change", "mean", 9.92, 2, unit="%"),
        claim("change", "mean", 9.9, 1, unit="%"),
    ]
    assert [f.check for f in run_checks(graph(whole, *twice))] == ["A-01", "A-01"]


def test_a_reading_quoted_from_its_column_is_not_taken_for_the_mean() -> None:
    quoted = claim("T", "value", 1.419, 3, unit="s", text="at 50 cm the period was 1.419 s")
    assert run_checks(graph(column("T", PERIODS, "s"), quoted)) == []


# --- conclusions ---------------------------------------------------------------------------------


def test_a_percent_error_next_to_a_judged_agreement_is_no_shortcut() -> None:
    # The same quantity is compared with its uncertainty as well.
    report = pendulum(
        const("g_ref", 9.81, "m/s^2"),
        claim("g", "value", 9.62, 2, u=0.11, unit="m/s^2", text="g = 9,62 ± 0,11 m/s^2"),
        statement("percent_error_only", "g", "g_ref"),
        statement("agrees", "g", "g_ref"),
    )
    assert run_checks(report) == []


def test_two_figures_of_uncertainty_are_accepted_where_the_course_has_no_rule() -> None:
    lenient = Profile(uncertainty_sig_figs="one_or_two")
    rho = claim("rho", "value", 2.684, 3, u=0.022, unit="g/cm^3", text="2.684 ± 0.022 g/cm^3")
    assert [f.check for f in run_checks(_cylinder(rho))] == ["E-01", "E-02"]
    assert run_checks(_cylinder(rho), lenient) == []
    g = claim("g", "value", 9.62, 2, u=0.106, unit="m/s^2", text="g = 9.62 ± 0.106 m/s^2")
    assert [f.check for f in run_checks(pendulum(g), lenient)] == ["E-01"]


@pytest.mark.parametrize(
    "value, u, unit, flagged",
    [
        ("2.684", "0.022", "g/cm^3", []),
        ("2.68", "0.022", "g/cm^3", []),
        ("2.7", "0.022", "g/cm^3", ["E-02"]),
        ("2684", "22", "kg/m^3", []),
        ("2680", "22", "kg/m^3", []),
    ],
)
def test_a_value_may_end_at_either_figure_of_its_uncertainty(
    value: str, u: str, unit: str, flagged: list[str]
) -> None:
    decimals = len(value.partition(".")[2])
    text = f"rho = {value} ± {u} {unit}"
    rho = claim("rho", "value", float(value), decimals, u=float(u), unit=unit, text=text)
    lenient = Profile(uncertainty_sig_figs="one_or_two")
    assert [f.check for f in run_checks(_cylinder(rho), lenient)] == flagged
