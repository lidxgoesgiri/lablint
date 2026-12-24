"""Results recomputed straight from the numbers of the report.

The model writes how a result follows from the numbers in the text; the engine computes it and
decides. Hand-computed reference numbers:
- titration: 0.100 mol/L · 23.47 mL / 1000 = 0.002347 mol, written 2.35 × 10^-2
- calorimetry: 0.150·4186·7.6/(0.0850·68.4) = 4772.04/5.814 = 820.8 J/(kg·°C), written 739
- triplicate [12.4, 13.1, 12.8] mL: mean 12.767, sd (n−1) 0.3512, sd (n) 0.2867, se 0.2028
- titres [24.10, 23.45, 23.50, 23.45] mL: mean 23.625; without the rough 24.10 it is 23.467
- line y = 2x + 1 through (1, 3), (2, 5), (3, 7)
"""

import pytest

from lablint.engine import ClaimGraph, Flag, Match, check_report, run_checks
from lablint.engine.arithmetic import compute
from lablint.engine.expr import ExprError
from lablint.engine.graph import Recomputation
from tests.unit.engine.builders import claim, column, const, formula, graph, pendulum


def result(
    label: str,
    value: float,
    expr: str,
    *,
    decimals: int = 0,
    unit: str | None = None,
    text: str | None = None,
    anchor: str = "p-1",
) -> Recomputation:
    return Recomputation(
        label=label,
        value=value,
        decimals=decimals,
        unit=unit,
        expr=expr,
        anchor_id=anchor,
        source_text=text or f"{label} = {value}",
    )


def check(*results: Recomputation, base: ClaimGraph | None = None) -> list[Flag]:
    return run_checks((base or ClaimGraph()).model_copy(update={"recomputations": list(results)}))


# --- arithmetic ----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "expr, value",
    [
        ("0.100 * 23.47 / 1000", 0.002347),
        ("2*1.500/0.553^2", 9.80995),
        ("2*1.500/0.553**2", 9.80995),
        ("mean([12.4, 13.1, 12.8])", 12.766667),
        ("sd([12.4, 13.1, 12.8])", 0.351188),
        ("se([12.4, 13.1, 12.8])", 0.202759),
        ("sum([1.5, 2.5])", 4.0),
        ("slope([1, 2, 3], [3, 5, 7])", 2.0),
        ("intercept([1, 2, 3], [3, 5, 7])", 1.0),
        ("mean([1, 2 + 1]) - -1", 3.0),
        ("abs(9.79 - 9.81)/9.81*100", 0.203874),
        ("12.40^2*sin(2*35.0*pi/180)/9.81", 14.7286),
        ("max([0.41, 0.56, 0.52]) - min([0.41, 0.56, 0.52])", 0.15),
        ("at_max([10, 20, 30], [0.41, 0.56, 0.52])", 20.0),
        ("at_min([10, 20, 30], [0.41, 0.56, 0.52])", 10.0),
    ],
)
def test_arithmetic_is_computed(expr: str, value: float) -> None:
    assert compute(expr).value == pytest.approx(value, rel=1e-5)


@pytest.mark.parametrize(
    "expr",
    [
        "m*c",  # a name is not a number of the report
        "mean([])",
        "sd([1])",
        "slope([1, 2], [3])",
        "slope([1, 1, 1], [3, 5, 7])",
        "at_max([1, 2], [3])",
        "at_max([1, 2, 3], [0.56, 0.41, 0.56])",  # two rows share the highest value
        "mean(3)",
        "sqrt([4])",
        "1/0",
        "9^9^9^9",
        "__import__('os')",
        "1; 2",
        "+".join(["1"] * 3000),
    ],
)
def test_anything_else_is_refused(expr: str) -> None:
    with pytest.raises(ExprError):
        compute(expr)


def test_a_long_column_is_checked_at_once() -> None:
    # Trying every known mistake on 290 readings once took minutes.
    readings = ",".join(["1.51", "1.52"] * 145)
    [flag] = check(result("SD", 0.5, f"sd([{readings}])", decimals=1))
    assert flag.expected is not None and flag.expected.value == 0.005


def test_the_numbers_of_an_expression_are_listed() -> None:
    assert compute("4*pi^2*mean([0.40, 0.50])/1.27^2").numbers == (4.0, 2.0, 0.40, 0.50, 1.27, 2.0)


# --- the check -----------------------------------------------------------------------------------


def test_a_result_off_by_a_power_of_ten_is_named() -> None:
    [flag] = check(
        result(
            "Moles of NaOH", 0.0235, "0.100 * 0.02347", decimals=4, unit="mol",
            text="= 2.35 × 10^-2 mol",
        )
    )  # fmt: skip
    assert (flag.check, flag.severity, flag.anchor.id) == ("A-02", "warning", "p-1")
    assert flag.quantity == "Moles of NaOH"
    assert flag.fingerprint is not None and flag.fingerprint.code == "M-05"
    assert flag.expected is not None and flag.expected.value == 0.00235
    assert flag.explanation is not None and "0.100 * 0.02347" in flag.explanation


def test_a_wrong_result_without_a_known_mistake_is_found() -> None:
    expr = "(0.150*4186*(29.6 - 22.0))/(0.0850*(98.0 - 29.6))"
    [flag] = check(result("c of aluminium", 739.0, expr, unit="J/(kg·°C)", text="c = 739 J/kg°C"))
    assert flag.check == "A-02"
    assert flag.expected is not None and flag.expected.value == 821.0
    assert flag.explanation == (
        "c of aluminium recomputed from the numbers in the report is 821 J/(kg·°C), "
        "but you wrote 739 J/(kg·°C). Check: " + expr + "."
    )


def test_a_population_sd_is_named() -> None:
    [flag] = check(result("SD at 20 °C", 0.29, "sd([12.4, 13.1, 12.8])", decimals=2, unit="mL"))
    assert flag.check == "A-01"
    assert flag.fingerprint is not None and flag.fingerprint.code == "M-04"
    assert flag.expected is not None and flag.expected.value == 0.35


@pytest.mark.parametrize(
    "value, decimals, expr",
    [
        (9.81, 2, "2*1.500/0.5530^2"),
        (0.35, 2, "sd([12.4, 13.1, 12.8])"),
        (30.42, 2, "mean([30.62, 30.62, 30.00, 30.62, 30.25])"),
        (0.2, 1, "abs(9.79 - 9.81)/9.81*100"),
        # computed by the student from 9.7913 before it was rounded: 0.19 % and not 0.20 %
        (0.19, 2, "abs(9.79 - 9.81)/9.81*100"),
        # 4·3.14²·1.000/2.026²
        (9.61, 2, "4*pi^2*1.000/2.026^2"),
        (1.56, 2, "0.333/0.213"),
    ],
)
def test_a_correct_result_is_not_flagged(value: float, decimals: int, expr: str) -> None:
    assert check(result("x", value, expr, decimals=decimals)) == []


@pytest.mark.parametrize(
    "value, expr",
    [
        # sd = 0.950, which the report gives as 1.0: 1.0/289.4 = 0.35 %. Unrounded it is 0.33 %.
        (0.35, "sd([290.3, 288.4, 289.4])/289.4*100"),
        # sd = 0.577, given as 0.6: 0.6/103.6 = 0.58 %. Unrounded it is 0.56 %.
        (0.58, "sd([103.3, 104.3, 103.3])/mean([103.3, 104.3, 103.3])*100"),
        # sd = 0.209, given as 0.2: 0.2/12.4 = 1.61 %. Unrounded it is 1.68 %.
        (1.61, "sd([12.16, 12.54, 12.50])/12.4*100"),
        # sd = 1.544, given as 1.5: 1.5/16.6 = 9.04 %. Unrounded it is 9.30 %.
        (9.04, "sd([15.16, 18.24, 16.50])/16.6*100"),
        # T = 0.5333 s, given as 0.53: 4π²·0.0700/0.53² = 9.84. Unrounded it is 9.72.
        (9.84, "4*pi^2*0.0700/mean([0.52, 0.55, 0.53])^2"),
    ],
)
def test_a_statistic_may_be_rounded_before_it_is_used(value: float, expr: str) -> None:
    assert check(result("x", value, expr, decimals=2)) == []


def test_a_wrong_result_of_a_rounded_statistic_is_still_found() -> None:
    # 0.95/289.4 = 0.33 %, and 0.35 % with 1.0
    [flag] = check(result("RSD", 0.42, "sd([290.3, 288.4, 289.4])/289.4*100", decimals=2, unit="%"))
    assert flag.expected is not None and flag.expected.value == 0.33


def test_an_average_that_leaves_one_reading_out_is_a_note() -> None:
    titres = "mean([24.10, 23.45, 23.50, 23.45])"
    [flag] = check(result("Average titre", 23.47, titres, decimals=2, unit="mL"))
    assert flag.severity == "info"
    assert flag.explanation is not None and "without 24.1" in flag.explanation


def test_an_average_without_its_minus_signs_is_an_error() -> None:
    # (2.1 − 1.4 + 1.0)/3 = 0.57. Without the sign it is 1.5, which 2.1 and 1.0 alone give as well.
    [flag] = check(result("Mean change", 1.5, "mean([2.1, -1.4, 1.0])", decimals=1, unit="%"))
    assert flag.severity == "error"
    assert flag.expected is not None and flag.expected.value == 0.57


def test_a_negative_reading_that_is_left_out_keeps_its_sign() -> None:
    # (2.0 + 2.2)/2 = 2.1
    [flag] = check(result("Mean change", 2.1, "mean([2.0, -7.0, 2.2])", decimals=1, unit="%"))
    assert flag.severity == "info"
    assert flag.explanation is not None and "without -7" in flag.explanation


def test_the_half_in_a_formula_is_exact() -> None:
    # 0.5 is no reading that was rounded from anything between 0.45 and 0.55.
    assert check(result("KE", 0.0758, "0.5*0.503*0.549^2", decimals=4)) == []
    [flag] = check(result("KE", 0.0798, "0.5*0.503*0.549^2", decimals=4))
    assert flag.check == "A-02"


def test_numbers_at_the_ends_of_the_float_range_do_not_stop_the_run() -> None:
    far = [
        result("a", 1e300, "2.5e-300*3"),
        result("b", 1e-300, "2.5e300*3", anchor="p-2"),
        result("c", 3.0, "1e300/7", anchor="p-3"),
    ]
    assert check(*far) == []


def test_an_expression_the_engine_cannot_compute_is_skipped() -> None:
    assert check(result("x", 3.0, "m/V")) == []


# --- next to the checks of the claim graph -------------------------------------------------------


def test_a_mistake_the_graph_already_shows_is_not_repeated() -> None:
    base = graph(column("V", [12.4, 13.1, 12.8], "mL", anchor="t-1"))
    sd = claim("V", "sd", 0.29, 2, unit="mL")
    base = base.model_copy(update={"claims": [sd]})
    again = result("SD", 0.29, "sd([12.4, 13.1, 12.8])", decimals=2, anchor=sd.anchor_id)
    assert [f.check for f in check(again, base=base)] == ["A-01"]


def test_a_statistic_the_data_confirm_is_not_accused() -> None:
    # The model took the wrong row for its expression; the table itself gives the claim right.
    mean = claim("V", "mean", 12.77, 2, unit="mL")
    base = graph(column("V", [12.4, 13.1, 12.8], "mL", anchor="t-1"), mean)
    wrong_row = result("Mean", 12.77, "mean([19.6, 20.3, 20.1])", decimals=2, anchor=mean.anchor_id)
    assert check(wrong_row, base=base) == []


def test_a_percent_error_is_flagged_once() -> None:
    percent = claim("g", "percent_error", 1.8, 1, unit="%")
    base = graph(
        const("g", 9.79, "m/s^2"),
        const("g_ref", 9.81, "m/s^2"),
        claim("g", "value", 9.79, 2, unit="m/s^2"),
        percent,
    )
    again = result("percent error", 1.8, "abs(9.79 - 9.81)/9.81*100", decimals=1, anchor="p-9")
    again = again.model_copy(update={"anchor_id": percent.anchor_id})
    assert [f.check for f in check(again, base=base)] == ["G-04"]


def test_a_result_the_numbers_confirm_is_not_accused_by_a_misread_column() -> None:
    # The model took the column of means for repeated readings. Its own average is no claim.
    mean = claim("Mean", "mean", 12.77, 2, unit="mL")
    base = graph(column("Mean", [12.77, 20.0], "mL", anchor="t-1"), mean)
    assert [f.check for f in run_checks(base)] == ["A-01"]
    right = result("Mean", 12.77, "mean([12.4, 13.1, 12.8])", decimals=2, anchor=mean.anchor_id)
    assert check(right, base=base) == []


def test_a_named_mistake_stays_when_the_model_agrees_with_the_student() -> None:
    sd = claim("V", "sd", 0.29, 2, unit="mL")
    base = graph(column("V", [12.4, 13.1, 12.8], "mL", anchor="t-1"), sd)
    # An expression bent to reproduce the student's number: sqrt of the mean square deviation.
    bent = "sqrt(((12.4-12.767)^2 + (13.1-12.767)^2 + (12.8-12.767)^2)/3)"
    [flag] = check(result("SD", 0.29, bent, decimals=2, anchor=sd.anchor_id), base=base)
    assert flag.fingerprint is not None and flag.fingerprint.code == "M-04"


@pytest.mark.parametrize(
    "text, checks",
    [
        ("percentage error = 6.17 / 6.63 x 100% = 93%", ["G-04"]),
        ("dengan kesalahan relatif 93%", ["G-04"]),
        ("that is 93% of the limit", []),
        ("93%", []),
    ],
)
def test_the_ratio_of_two_values_is_not_their_percent_error(text: str, checks: list[str]) -> None:
    # The error is 6.9 %: 6.17 is 93 % of 6.63. The model writes the quotient of the student.
    percent = claim("h", "percent_error", 93.0, 0, unit="%", text=text)
    base = graph(const("h_ref", 6.63), claim("h", "value", 6.17, 2), percent)
    quotient = result("h", 93.0, "6.17 / 6.63 * 100", unit="%", anchor=percent.anchor_id)
    flags = check(quotient, base=base)
    assert [f.check for f in flags] == checks
    if flags:
        assert flags[0].explanation_key == "G-04.ratio"
        report = base.model_copy(update={"recomputations": [quotient]})
        assert check_report(report).matches == []


def test_the_likelier_of_two_corrections_is_shown() -> None:
    sd = claim("SD", "sd", 0.29, 2, unit="mL")
    base = graph(column("SD", [0.29, 0.29], "mL", anchor="t-1"), sd)
    # The graph would say "the data give 0": it took the column of SDs for readings.
    right = result("SD at 20 °C", 0.29, "sd([12.4, 13.1, 12.8])", decimals=2, anchor=sd.anchor_id)
    [flag] = check(right, base=base)
    assert flag.expected is not None and flag.expected.value == 0.35


def test_a_result_is_not_blamed_for_a_mistake_in_its_input() -> None:
    # c = 0.002347/0.025 = 0.0939 is right, although the moles before it are written 0.0235.
    moles = result("Moles", 0.0235, "0.100*0.02347", decimals=4, unit="mol", text="2.35 × 10^-2")
    c = result("c", 0.0939, "0.0235/(25.00/1000)", decimals=4, unit="mol/L", anchor="p-2")
    assert [f.quantity for f in check(moles, c)] == ["Moles"]


def test_a_negative_result_that_is_wrong_is_put_right_as_well() -> None:
    cooled = result("Change of temperature", -8.2, "20.4 - 29.4", decimals=1, anchor="p-1")
    heat = result("Heat", -36.0, "4.0 * -8.2", decimals=1, anchor="p-2")
    assert [f.quantity for f in check(cooled, heat)] == ["Change of temperature"]


def test_a_needless_unit_conversion_does_not_blow_up_the_correction() -> None:
    # 54.3/6.9 = 7.87 g/cm³; the model added a conversion to kg/m³
    [flag] = check(result("Density", 0.95, "54.3/(56.9-50.0)*1000", decimals=2, unit="g/cm^3"))
    assert flag.expected is not None and flag.expected.value == 7.9


@pytest.mark.parametrize("expr", ["23.47 * 0.001", "0.01 * 23.47 * 0.1", "23.47 / 1000"])
def test_a_conversion_factor_is_exact(expr: str) -> None:
    # Read as a rounded number, 0.001 could be 0.0015, and 0.034 would pass for 0.0235.
    [flag] = check(result("Volume", 0.034, expr, decimals=3, unit="L"))
    assert flag.check == "A-02"
    assert flag.expected is not None and flag.expected.value == 0.023


def test_a_power_of_ten_next_to_a_unit_conversion_is_only_a_warning() -> None:
    # Either the student or the model slipped a unit, so nobody is accused.
    [flag] = check(result("Density", 7.87, "54.3/(56.9-50.0)*1000", decimals=2, unit="g/cm^3"))
    assert (flag.severity, flag.explanation_key) == ("warning", "recomputed.M-05")
    assert flag.explanation is not None and "Check the units" in flag.explanation


def test_a_slope_the_columns_confirm_is_not_accused_of_a_unit_slip() -> None:
    # V over mA gives 0.0482; the report writes 48.2 ohm, which the units of the columns confirm.
    current, voltage = [9.9, 19.9, 30.0, 40.1], [0.47, 0.96, 1.44, 1.93]
    slope = claim("R", "slope", 48.3, 1, unit="ohm", x="I", y="V")
    base = graph(
        column("I", current, "mA", anchor="t-1"), column("V", voltage, "V", anchor="t-1"), slope
    )
    assert run_checks(base) == []
    expr = f"slope({current}, {voltage})"
    unconverted = result("Slope R", 48.3, expr, decimals=1, unit="ohm", anchor=slope.anchor_id)
    assert check(unconverted, base=base) == []


def test_a_derived_value_the_units_confirm_is_not_accused() -> None:
    value = claim("R", "value", 4710.0, 0, unit="ohm")
    base = graph(const("V", 9.42, "V"), const("I", 2.00, "mA"), formula("R", "V/I"), value)
    unconverted = result("R", 4710.0, "9.42/2.00", unit="ohm", anchor=value.anchor_id)
    assert check(unconverted, base=base) == []


def test_a_pure_power_of_ten_is_never_more_than_a_warning() -> None:
    # The model may have left a conversion out, so the student is asked and not accused.
    [flag] = check(result("R", 4710.0, "9.42/2.00", unit="ohm", text="R = 4710 ohm"))
    assert flag.severity == "warning"


def test_an_expression_that_misses_by_far_says_nothing() -> None:
    assert check(result("x", 3.0, "2.5*10^30/7.1")) == []


def test_a_percent_error_given_as_a_fraction_shows_the_percent() -> None:
    [flag] = check(
        result("Percent error", 0.016, "abs(12.00 - 12.20)/12.20*100", decimals=3, unit="percent")
    )
    assert (flag.check, flag.explanation_key) == ("G-04", "recomputed.M-08")
    assert flag.expected is not None and flag.expected.value == 1.6


def test_a_unit_slip_the_graph_names_is_not_repeated() -> None:
    value = claim("c", "value", 0.000385, 6, unit="J/(kg*K)")
    base = graph(
        const("Q", 4.62, "kJ"), const("m", 300.0, "g"), const("dT", 40.0, "K"),
        formula("c", "Q/(m*dT)"), value,
    )  # fmt: skip
    again = result("c", 0.000385, "4.62*1000/(300.0/1000*40.0)", decimals=6, unit="J/(kg*K)",
                   anchor=value.anchor_id)  # fmt: skip
    assert [f.check for f in check(again, base=base)] == ["D-02"]


# --- how close is close enough -------------------------------------------------------------------
#
# Heights 3.942, 3.941, 3.949, 3.939, 3.934 average to 3.941.
# T² of the periods in test_correct_reports is 1.617984 … 3.629025: its slope against L is 4.0330,
# and 4.0371 from the cells, which show two decimals.

HEIGHTS = [3.942, 3.941, 3.949, 3.939, 3.934]
LENGTHS = [0.40, 0.50, 0.60, 0.70, 0.80, 0.90]
SQUARES = [1.62, 2.01, 2.43, 2.82, 3.24, 3.63]


def test_a_small_slip_in_the_mean_of_readings_is_found() -> None:
    mean = claim("h", "mean", 3.934, 3, unit="cm")
    base = graph(column("h", HEIGHTS, "cm", anchor="t-1"), mean)
    again = result("Mean of h", 3.934, f"mean({HEIGHTS})", decimals=3, anchor=mean.anchor_id)
    [flag] = check(again, base=base)
    assert (flag.check, flag.severity) == ("A-01", "error")
    assert flag.expected is not None and flag.expected.value == 3.941


def test_a_fit_of_rounded_results_may_differ_in_its_last_digits() -> None:
    # The spreadsheet went on with all the digits of T², and the table shows two decimals.
    slope = claim("k", "slope", 4.033, 3, unit="s^2/m", x="L", y="T2")
    base = graph(
        column("L", LENGTHS, "m", anchor="t-1"),
        column("T", [1.272, 1.419, 1.558, 1.679, 1.799, 1.905], "s", anchor="t-1"),
        column("T2", SQUARES, "s^2", anchor="t-1"),
        slope,
    )
    again = result("Slope", 4.033, f"slope({LENGTHS}, {SQUARES})", decimals=3, unit="s^2/m",
                   anchor=slope.anchor_id)  # fmt: skip
    assert run_checks(base) == []
    assert check(again, base=base) == []


def test_a_zero_with_a_huge_power_of_ten_is_no_crash() -> None:
    assert check(result("Area", 6.0, "2.0 * 3.0 + 0.0e400", decimals=1)) == []


@pytest.mark.parametrize("item", ["{}/1000", "{}*0.001", "0.001*{}"])
def test_a_wrong_slope_stays_wrong_when_the_lists_convert_the_unit(item: str) -> None:
    # The points give 46.8 ohm, whether the current is written in mA or converted in the list.
    current, voltage = [10.0, 20.0, 30.0, 40.0], [0.52, 0.93, 1.47, 1.90]
    slope = claim("R", "slope", 47.0, 1, unit="ohm", x="I", y="V")
    base = graph(
        column("I", current, "mA", anchor="t-1"), column("V", voltage, "V", anchor="t-1"), slope
    )
    converted = ", ".join(item.format(i) for i in current)
    again = result("Slope R", 47.0, f"slope([{converted}], {voltage})", decimals=1, unit="ohm",
                   anchor=slope.anchor_id)  # fmt: skip
    assert [f.check for f in run_checks(base)] == ["F-01"]
    [flag] = check(again, base=base)
    assert flag.check == "F-01"
    assert flag.expected is not None and flag.expected.value == pytest.approx(46.8)


def test_a_left_out_reading_is_seen_when_the_list_converts_the_unit() -> None:
    # 12.5 mm is the average without 20.0. The reader wrote the readings in metres.
    mean = "mean([10.0/1000, 15.0/1000, 20.0/1000])"
    [flag] = check(result("Mean", 12.5, mean, decimals=1, unit="mm"))
    assert flag.severity == "info"
    assert flag.expected is not None and flag.expected.value == 15.0


def test_a_wrong_uncertainty_of_a_confirmed_slope_is_kept() -> None:
    current, voltage = [9.9, 19.9, 30.0, 40.1], [0.47, 0.96, 1.44, 1.93]
    # the scatter of the points gives 48.26 ± 0.19 ohm
    slope = claim("R", "slope", 48.3, 1, u=1.7, unit="ohm", x="I", y="V")
    base = graph(
        column("I", current, "mA", anchor="t-1"), column("V", voltage, "V", anchor="t-1"), slope
    )
    again = result("Slope R", 48.3, f"slope({current}, {voltage})*1000", decimals=1, unit="ohm",
                   anchor=slope.anchor_id)  # fmt: skip
    [flag] = check(again, base=base)
    assert flag.check == "F-01"
    assert flag.expected is not None and flag.expected.uncertainty == 0.19


def test_a_wrong_fit_is_reported_once_with_its_uncertainty() -> None:
    current = [9.9, 9.9, 15.0, 20.0, 25.0, 30.0, 34.8]
    voltage = [0.70, 0.70, 1.02, 1.38, 1.71, 2.06, 2.38]
    b = claim("b", "intercept", -0.023, 3, u=0.010, unit="V", x="I", y="V",
              text="b = -0.023 ± 0.010 V")  # fmt: skip
    base = graph(
        column("I", current, "mA", anchor="t-1"), column("V", voltage, "V", anchor="t-1"), b
    )
    again = result("Intercept b", -0.023, f"intercept({current}, {voltage})", decimals=3, unit="V",
                   anchor=b.anchor_id)  # fmt: skip
    flags = [f for f in check(again, base=base) if f.check != "H-02"]
    assert [f.check for f in flags] == ["F-01"]
    assert flags[0].expected is not None and flags[0].expected.uncertainty is not None


def test_a_fit_only_the_recomputation_shows_is_a_regression_flag() -> None:
    [flag] = check(result("Slope", 2.5, "slope([1, 2, 3], [3, 5, 7])", decimals=1))
    assert flag.check == "F-01"
    assert flag.expected is not None and flag.expected.value == 2.0


# --- the other accepted ways to a result ----------------------------------------------------------


@pytest.mark.parametrize(
    "label, value, decimals, unit, expr",
    [
        # 55.16 % is 0.04 points above 55.12 %, which is 0.073 % of it.
        ("Difference from K2SO4", 0.07, 2, "%", "abs(55.16 - 55.12)"),
        ("Difference from the reference", -4.7, 1, "percent", "9.35 - 9.81"),
        # 2.0 on 10.0, on 12.0 and on their mean
        ("Percent difference", 20.0, 1, "%", "abs(10.0 - 12.0)/12.0*100"),
        ("Percent difference", 16.7, 1, "%", "100*abs(10.0 - 12.0)/10.0"),
        ("Selisih kedua metode", 18.2, 1, "%", "abs(10.0 - 12.0)/10.0*100"),
        # 0.97 + 0.17 + 1.30 = 2.44, and in quadrature 1.63
        ("α (sum)", 2.4, 1, "percent", "sqrt(0.97^2 + 0.17^2 + 1.30^2)"),
        ("Uncertainty of V", 0.16, 2, "V", "5.0*sqrt(0.012^2 + (2*0.010)**2)"),
    ],
)
def test_a_result_is_right_in_another_accepted_way(
    label: str, value: float, decimals: int, unit: str, expr: str
) -> None:
    assert check(result(label, value, expr, decimals=decimals, unit=unit)) == []


@pytest.mark.parametrize(
    "label, value, decimals, unit, expr",
    [
        ("Difference from K2SO4", 0.7, 1, "%", "abs(55.16 - 55.12)"),
        ("Difference in mass", 20.0, 1, "g", "abs(10.0 - 12.0)"),  # no percent is meant
        # The error of a result is taken from the reference and from nothing else.
        ("Percent error of g", 18.2, 1, "%", "abs(10.0 - 12.0)/12.0*100"),
        ("Resultant force", 7.0, 1, "N", "sqrt(3.0^2 + 4.0^2)"),  # components are no uncertainties
        ("Relative uncertainty", 3.4, 1, "%", "sqrt(0.97^2 + 0.17^2 + 1.30^2)"),
    ],
)
def test_a_result_that_no_accepted_way_gives_is_found(
    label: str, value: float, decimals: int, unit: str, expr: str
) -> None:
    [flag] = check(result(label, value, expr, decimals=decimals, unit=unit))
    assert flag.expected is not None
    assert flag.expected.value == pytest.approx(compute(expr).value, rel=0.05)


def test_half_the_range_is_right_when_the_report_takes_it_as_the_uncertainty() -> None:
    # se = 0.023. Only the arithmetic says here what the number is.
    u = claim("t", "se", 0.065, 3, unit="s", text="Δt = 0.065 s")
    base = graph(column("t", [5.32, 5.43, 5.36, 5.30, 5.39], "s"), u)
    assert [f.check for f in run_checks(base)] == ["A-01"]
    half = result("Half-range of t", 0.065, "(5.43 - 5.30)/2", decimals=3, anchor=u.anchor_id)
    assert check(half, base=base) == []
    # Arithmetic that was bent to give the number is no reason.
    bent = result("SE of t", 0.065, "(5.43 - 5.30)/2", decimals=3, anchor=u.anchor_id)
    assert [f.check for f in check(bent, base=base)] == ["A-01"]


# --- a wrong method ------------------------------------------------------------------------------

HALF = "2*pi^2*1.000/2.026^2"  # g = 2π²L/T² = 4.81, where the definition has 4π²


def test_a_wrong_formula_is_found_although_the_report_confirms_the_number() -> None:
    # The claim graph repeats the formula of the student, so it can only confirm the number.
    stated = claim("g", "value", 4.81, 2, unit="m/s^2")
    base = graph(
        column("L", [1.000], "m"),
        column("T", [2.031, 2.024, 2.023], "s"),
        formula("g", "2*pi^2*L/T^2"),
        stated,
    )
    assert [m.quantity for m in check_report(base).matches] == ["g"]
    right = result(
        "g", 4.81, "4*pi^2*1.000/2.026^2", decimals=2, unit="m/s^2", anchor=stated.anchor_id
    )
    assert check(right, base=base) == []  # one reading alone does not outweigh the report

    accused = right.model_copy(update={"method": True})
    [flag] = check(accused, base=base)
    assert (flag.check, flag.severity) == ("A-02", "error")
    assert flag.explanation_key == "recomputed.method"
    assert flag.expected is not None and flag.expected.value == 9.62
    assert check_report(base.model_copy(update={"recomputations": [accused]})).matches == []
    elsewhere = accused.model_copy(update={"anchor_id": "t-3:r1:c2"})
    assert check_report(base.model_copy(update={"recomputations": [elsewhere]})).matches == []


@pytest.mark.parametrize("method", [False, True])
def test_a_result_from_the_right_value_is_not_blamed_for_the_wrong_one(method: bool) -> None:
    # The report writes 99.2 ohm as 0.0992 ohm, and its percent error comes from the right one.
    # The flag shows 99 ± 1 ohm, which is 1 % off.
    text = "R = 0.0992 ± 0.0010 ohm"
    slope = claim("R", "slope", 0.0992, 4, u=0.0010, unit="ohm", text=text, x="I", y="V")
    percent = claim("R", "percent_error", 0.8, 1, unit="%")
    base = graph(
        column("I", [10.0, 20.0, 30.0, 40.0, 50.0, 60.0], "mA"),
        column("V", [1.02, 1.98, 3.05, 3.97, 5.03, 5.95], "V"),
        const("R_nominal", 100.0, "ohm"),
        slope,
        percent,
    )
    assert [f.check for f in run_checks(base)] == ["F-01"]
    blamed = result(
        "Percent error of R",
        0.8,
        "abs(0.0992 - 100)/100*100",
        decimals=1,
        unit="%",
        anchor=percent.anchor_id,
    ).model_copy(update={"method": method})
    assert [f.check for f in check(blamed, base=base)] == ["F-01"]
    # With any other number the percent error is a mistake of its own.
    other = blamed.model_copy(update={"value": 0.6})
    assert [f.check for f in check(other, base=base)] == ["F-01", "G-04"]


def test_a_wrong_result_is_no_excuse_for_itself() -> None:
    # 8.0/2.0 is 4.0. The 2.0 that it divides by only has the digits of the result.
    [flag] = check(result("t", 2.0, "8.0/2.0", decimals=1))
    assert flag.expected is not None and flag.expected.value == 4.0


def test_a_wrong_method_wins_over_the_correction_by_the_formula_of_the_report() -> None:
    stated = claim("g", "value", 4.90, 2, unit="m/s^2")  # a slip on top of the missing factor
    base = graph(
        column("L", [1.000], "m"), column("T", [2.026], "s"), formula("g", "2*pi^2*L/T^2"), stated
    )
    [slip] = check(base=base)
    assert slip.expected is not None and slip.expected.value == 4.81
    right = result(
        "g", 4.90, "4*pi^2*1.000/2.026^2", decimals=2, text="g = 4.90", anchor=stated.anchor_id
    )
    [flag] = check(right.model_copy(update={"method": True}), base=base)
    assert flag.expected is not None and flag.expected.value == 9.62


def test_a_number_of_another_row_is_not_called_a_formula() -> None:
    wrong = result("Speed at load 5", 2070, "1810", unit="rpm").model_copy(update={"method": True})
    [flag] = check(wrong)
    assert flag.explanation_key == "recomputed.other"
    assert flag.explanation == (
        "Speed at load 5 is 1810 rpm elsewhere in the report, but here you wrote 2070 rpm."
    )


def test_the_highest_of_the_results_in_a_table_has_no_hidden_digits() -> None:
    base = graph(
        column("F", [0.49, 0.98], "N"),
        column("x", [0.0160, 0.0307], "m"),
        column("k", [30.6, 31.9], "N/m"),
        formula("k", "F/x"),
    )
    assert check(result("Highest k", 31.9, "max([30.6, 31.9])", decimals=1), base=base) == []
    [flag] = check(result("Highest k", 30.6, "max([30.6, 31.9])", decimals=1), base=base)
    assert flag.expected is not None and flag.expected.value == 31.9


def test_the_sum_of_results_in_a_table_may_use_digits_the_table_hides() -> None:
    # 0.014994 + 0.047850 + 0.086868 + 0.111936 + 0.065730 + 0.019680 = 0.347058
    flows = {
        0.015: "0.147*0.17*0.60",
        0.048: "0.275*0.29*0.60",
        0.087: "0.381*0.38*0.60",
        0.112: "0.424*0.44*0.60",
        0.066: "0.313*0.35*0.60",
        0.020: "0.164*0.20*0.60",
    }
    cells = [
        result("q", value, expr, decimals=3, anchor=f"t-1:r{r}:c5")
        for r, (value, expr) in enumerate(flows.items(), 1)
    ]
    base = graph(column("q", list(flows), "m^3/s"))

    def total(value: float) -> Recomputation:
        return result("Sum of q", value, f"sum({list(flows)})", decimals=3, anchor="t-1:r7:c5")

    assert check(*cells, total(0.347), base=base) == []
    [flag] = check(*cells, total(0.374), base=base)
    assert flag.reported is not None and flag.reported.value == 0.374
    # Readings have no other digits than the ones in the table.
    [flag] = check(cells[0], total(0.347), base=base)
    assert flag.reported is not None and flag.reported.value == 0.347


def test_a_unit_that_the_report_forgot_to_convert_is_shown_converted() -> None:
    # The formula takes km: 12·√0.3184 = 6.77 mm. Without the conversion it is the student's 214.1.
    wrong = result("Tolerance", 214.1, "12*sqrt(318.4/1000)", decimals=1, unit="mm")
    [flag] = check(wrong.model_copy(update={"method": True}))
    assert flag.expected is not None and flag.expected.value == 6.771


# --- results that come out as the report states them ---------------------------------------------


def matches(*results: Recomputation, base: ClaimGraph | None = None) -> list[Match]:
    g = (base or ClaimGraph()).model_copy(update={"recomputations": list(results)})
    return check_report(g).matches


def test_each_result_that_comes_out_as_stated_is_listed_once() -> None:
    mean = claim("T", "mean", 2.026, 3, unit="s")
    base = graph(column("T", [2.031, 2.024, 2.023], "s"), mean)
    again = result(
        "Mean of T", 2.026, "mean([2.031, 2.024, 2.023])", decimals=3, anchor=mean.anchor_id
    )
    moles = result("Moles", 0.00235, "0.100*23.47/1000", decimals=5, unit="mol")
    wrong = result("Volume", 30.0, "2*10.0", decimals=1)
    found = matches(again, moles, wrong, base=base)
    assert [(m.quantity, m.stat, m.value, m.decimals, m.unit, m.anchor.id) for m in found] == [
        ("T", "mean", 2.026, 3, "s", mean.anchor_id),
        ("Moles", None, 0.00235, 5, "mol", "p-1"),
    ]
    assert [m.computed for m in found] == pytest.approx([2.026, 0.002347])
    assert all(m.exact for m in found)


def test_a_result_with_a_flag_of_its_own_is_not_listed() -> None:
    # 9.62 is right, but its uncertainty is not: 0.11 with the power of T.
    base = pendulum(claim("g", "value", 9.62, 2, u=0.06, unit="m/s^2"))
    assert [f.check for f in run_checks(base)] == ["B-01"]
    assert matches(base=base) == []
    fine = pendulum(claim("g", "value", 9.62, 2, u=0.11, unit="m/s^2"))
    assert [(m.quantity, m.stat) for m in matches(base=fine)] == [("g", "value")]


def test_a_number_that_is_called_wrong_elsewhere_is_not_listed() -> None:
    # 47.4 beats in 10 s are 284.4 a minute. The formula of the column takes 15 s in every row.
    cell = result("Heart rate, row 5", 189.6, "47.4*60/15", decimals=1, anchor="t-2:r5:c2")
    again = result("Heart rate at 30 °C", 189.6, "47.4*60/10", decimals=1, anchor="t-3:r4:c2")
    assert [m.quantity for m in matches(cell)] == ["Heart rate, row 5"]
    assert matches(cell, again) == []


@pytest.mark.parametrize(
    "right, wrong",
    [
        pytest.param(
            result("(O − E)², row 3", 4, "2^2", anchor="t-2:r3:c4"),
            result("Degrees of freedom", 4, "4 - 1", anchor="p-17"),
            id="a small number is in many places",
        ),
        pytest.param(
            result("tan θ", 0.412, "30.9/75.0", decimals=3, anchor="t-1:r6:c5"),
            result("sin θ", 0.412, "sin(22.39*pi/180)", decimals=3, anchor="t-1:r6:c7"),
            id="equal cells of one table are two results",
        ),
        pytest.param(
            result("Loss in run 4", 5.7, "(3281 - 3093)/3281*100", decimals=1, anchor="t-2:r4:c5"),
            result("Largest loss", 5.7, "max([4.2, 7.4, 5.7])", decimals=1).model_copy(
                update={"method": True}
            ),
            id="right for its run and not the largest",
        ),
        pytest.param(
            result("Mean titre", 23.47, "mean([23.45, 23.50, 23.45])", decimals=2),
            result("Mean, row 1", 23.47, "mean([24.10, 23.45, 23.50, 23.45])", decimals=2,
                   anchor="t-1:r1:c5"),
            id="without the rough titre",
        ),
    ],
)  # fmt: skip
def test_a_right_number_is_listed_although_a_flag_elsewhere_has_its_digits(
    right: Recomputation, wrong: Recomputation
) -> None:
    assert [f.quantity for f in check(right, wrong)] == [wrong.label]
    assert [m.quantity for m in matches(right, wrong)] == [right.label]


def test_a_value_is_listed_although_its_uncertainty_is_wrong_elsewhere() -> None:
    cell = result("g", 9.62, "4*pi^2*1.000/2.026^2", decimals=2, anchor="t-2:r1:c2")
    base = pendulum(claim("g", "value", 9.62, 2, u=0.06, unit="m/s^2"))  # 0.11 with the power of T
    assert [f.check for f in check(cell, base=base)] == ["B-01"]
    assert [m.anchor.id for m in matches(cell, base=base)] == ["t-2:r1:c2"]

    current, voltage = [9.9, 19.9, 30.0, 40.1], [0.47, 0.96, 1.44, 1.93]
    slope = claim("R", "slope", 48.3, 1, u=1.7, unit="ohm", x="I", y="V")  # 48.26 ± 0.19 ohm
    base = graph(column("I", current, "mA"), column("V", voltage, "V"), slope)
    cell = result("R", 48.3, f"slope({current}, {voltage})*1000", decimals=1, anchor="t-2:r1:c2")
    assert [f.check for f in check(cell, base=base)] == ["F-01"]
    assert [m.anchor.id for m in matches(cell, base=base)] == ["t-2:r1:c2"]


def test_a_result_that_rounding_on_the_way_explains_is_not_called_exact() -> None:
    [close] = matches(result("c", 818, "0.150*4186*7.6/(0.0850*68.4)"))
    assert (close.exact, round(close.computed, 1)) == (False, 820.8)
