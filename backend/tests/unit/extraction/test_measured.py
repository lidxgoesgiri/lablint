"""The power of ten of a recomputed result, as the units of the report give it."""

from typing import Any

import pytest

from lablint.engine import ClaimGraph, Profile, run_checks
from lablint.engine.arithmetic import compute
from lablint.engine.flag import Flag
from lablint.engine.graph import Recomputation
from lablint.ingestion.document_model import DocumentModel
from tests.unit.extraction.test_table_formulas import checked, filled
from tests.unit.extraction.test_validators import printed, recomputed, report


def one(doc: DocumentModel, line: str, value: float, unit: str | None, expr: str) -> list[Any]:
    """What stays of a recomputation of ``value`` in the last ``line`` of ``doc``."""
    return recomputed(doc, value=value, unit=unit, expr=expr, source_text=line)


def flags(found: list[Recomputation]) -> list[Flag]:
    return run_checks(ClaimGraph(recomputations=found), Profile())


BEAM = "The slope is 35.19 N/mm, the span 400 mm and I = 229.7 mm⁴. E = kL³/(48I)."


def test_a_conversion_that_the_expression_lacks_is_added() -> None:
    # 35.19 N/mm × (400 mm)³ / (48 × 229.7 mm⁴) = 204 266 N/mm² = 204.27 GPa
    expr = "35.19*400^3/(48*229.7)"
    [r] = one(report(BEAM, "E = 204 GPa"), "E = 204 GPa", 204, "GPa", expr)
    assert r.expr == f"({expr})/1000"
    assert flags([r]) == []


def test_the_unit_that_the_report_writes_counts_and_not_the_one_of_the_model() -> None:
    doc = report(BEAM, "E = (204 ± 3) GPa")
    [r] = one(doc, "E = (204 ± 3) GPa", 204, "MPa", "35.19*400^3/(48*229.7)")
    assert compute(r.expr).value == pytest.approx(204.27, abs=0.01)


# v = Q / (π/4 × (0.0160 m)²): 2.109, 1.666 and 0.885 m/s
VENTURI = [
    ["Q (m³/s)", "v (m/s)"],
    ["4.24 × 10⁻⁴", "2.11"],
    ["3.35 × 10⁻⁴", "1.67"],
    ["1.78 × 10⁻⁴", "0.89"],
]
THROAT = "The throat is 0.0160 m wide."
TOO_SMALL = "r1c0/((pi/4)*(0.0160/1000)^2)"  # as if it were 0.0160 mm


@pytest.mark.parametrize("measured", ["g = 9.79", "g = 9.79 ± 0.05"])
def test_a_line_of_a_pdf_can_end_before_the_unit(measured: str) -> None:
    doc = printed(
        f"The slope gives {measured}", "m/s². It should be 9.81 m/s².", "The error is 1.8%."
    )
    [r] = one(doc, "The error is 1.8%", 1.8, "%", "abs(9.79-9.81)/9.81*100")
    assert [f.expected.value for f in flags([r]) if f.expected] == [0.2]


def test_the_name_that_starts_the_next_line_is_no_unit() -> None:
    doc = printed("A wire of 5.0 cm hangs from a beam of 0.20 m.", "Ratio = 0.25", "m = 3.0 kg")
    [r] = one(doc, "Ratio = 0.25", 0.25, None, "5.0/0.20")
    assert flags([r]) == []


def test_a_conversion_too_many_is_taken_out_of_a_whole_column() -> None:
    found = filled(VENTURI, text=THROAT, r1c1=TOO_SMALL)
    assert [r.value for r in found] == [2.11, 1.67, 0.89]
    assert found[0].expr == "(4.24e-04/((pi/4)*(0.0160/1000)^2))/1000000"
    assert flags(found) == []


def test_a_wrong_number_is_corrected_in_its_own_unit() -> None:
    rows = [*VENTURI[:2], ["3.35 × 10⁻⁴", "1.76"], VENTURI[3]]
    [flag] = flags(filled(rows, text=THROAT, r1c1=TOO_SMALL))
    assert flag.reported and flag.expected
    assert (flag.reported.value, flag.expected.value) == (1.76, 1.67)


def test_a_result_with_its_units_not_converted_stays_wrong() -> None:
    # 0.100 mol/L × 23.47 mL = 2.347 mmol
    titre = "The titre was 23.47 mL of 0.100 M NaOH."
    [r] = one(report(titre, "n = 2.35 mol"), "n = 2.35 mol", 2.35, "mol", "0.100*23.47/1000")
    [flag] = flags([r])
    assert flag.fingerprint and flag.fingerprint.code == "M-05"
    assert flag.expected and flag.expected.value == 0.00235
    # In mmol it is right.
    [r] = one(report(titre, "n = 2.35 mmol"), "n = 2.35 mmol", 2.35, "mmol", "0.100*23.47/1000")
    assert flags([r]) == []


def test_a_power_of_ten_that_no_unit_explains_accuses_nobody() -> None:
    doc = report("A dose of 12.5 IU in 2.50 mL.", "c = 5000 IU/L")
    assert one(doc, "c = 5000 IU/L", 5000, "IU/L", "12.5/2.50") == []
    # Other digits are no matter of units.
    doc = report("A dose of 12.5 IU in 2.50 mL.", "c = 5600 IU/L")
    assert len(one(doc, "c = 5600 IU/L", 5600, "IU/L", "12.5/2.50*1000")) == 1


def test_a_result_that_is_out_of_all_proportion_is_no_crash() -> None:
    # The model forgot that the exponent has no unit: exp(-720) is 2.0e-313.
    line = "At 720 mV the current is 5.0 mA."
    [r] = one(report(line), "the current is 5.0 mA", 5.0, "mA", "exp(-720)")
    assert r.expr == "exp(-720)"


def test_a_power_of_ten_that_is_too_small_for_a_float_is_no_crash() -> None:
    line = "At 720 mV the current is 5.0 mA."
    assert len(one(report(line), "the current is 5.0 mA", 5.0, "mA", "720 + 1e-400")) == 1


def test_a_column_that_no_unit_explains_is_listed_as_not_checked() -> None:
    rows = [["dose (IU)", "V (mL)", "c (IU/L)"], ["12.5", "2.50", "5000"], ["10.0", "4.00", "2500"]]
    found, [note] = checked(rows, r1c2="r1c0/r1c1")
    assert found == []
    assert (note.reason, note.detail) == ("misfit", "12.5/2.50 is 5, but the table says 5000")


def test_a_column_without_any_unit_confirms_nobody() -> None:
    # 23.47 may be in mL, and then 2.347 is wrong.
    rows = [["c", "V", "n"], ["0.100", "23.47", "2.347"], ["0.100", "24.01", "2.401"]]
    found, [note] = checked(rows, r1c2="r1c0*r1c1/1000")
    assert (found, note.reason) == ([], "misfit")


def test_units_that_cancel_settle_a_result_without_one() -> None:
    doc = report("The pipe is 0.0160 m wide, ν = 1.004 × 10⁻⁶ m²/s.", "v = 2.11 m/s", "Re = 33600")
    [r] = one(doc, "Re = 33600", 33600, None, "2.11*(0.0160/1000)/1.004e-6")
    assert r.expr == "(2.11*(0.0160/1000)/1.004e-6)*1000"
    assert flags([r]) == []


@pytest.mark.parametrize(
    "way", ["The bubble moved 1.47 m in 4.90 min.", "Waktu 4.90 menit untuk 1.47 m."]
)
def test_minutes_become_seconds(way: str) -> None:
    # 1.47 m / 294 s
    doc = report(way, "v = 0.00500 m/s")
    [r] = one(doc, "v = 0.00500 m/s", 0.005, "m/s", "1.47/4.90")
    assert r.expr == "(1.47/4.90)/60"
    assert flags([r]) == []


def test_a_term_of_another_kind_shows_however_small_it_is() -> None:
    # π/4 × (0.0160 m)² = 2.01 × 10⁻⁴ m², but nothing is 1 − (0.0160 m)⁸ or 1 − 1/(1.60 m)¹⁶.
    doc = report("The pipe is 0.0160 m wide and 21.60 km long.", "A = 2.11 × 10⁻⁴ m²")
    area = "(pi/4)*(0.0160/1000)^2"
    for term in ("(0.0160/1000)^8", "1/(21.60*1000)^2"):
        found = one(doc, "A = 2.11 × 10⁻⁴ m²", 2.11e-4, "m^2", f"{area}/(1 - {term})")
        assert flags(found) == []


def test_a_number_that_is_written_in_two_units_decides_nothing() -> None:
    doc = report("The cart moves 2.00 m in 4.00 s on a rail 2.00 mm wide.", "v = 0.000500 m/s")
    assert one(doc, "v = 0.000500 m/s", 0.0005, "m/s", "2.00/4.00") == []


def test_an_expression_that_converts_the_same_unit_elsewhere_did_not_overlook_it() -> None:
    # 2.00 is also an extension in mm, but the extension in the expression is converted.
    readings = "It got 2.00 mm longer with 39.24 N and 2.49 mm with 49.05 N."
    wire = "The wire is 2.00 m long, A = 1.96 × 10⁻⁷ m²."
    doc = report(wire, readings, "E = 2.01 × 10⁸ N/m²")
    expr = "49.05*2.00/(1.96e-7*(2.49/1000))"
    [r] = one(doc, "E = 2.01 × 10⁸ N/m²", 2.01e8, "N/m^2", expr)
    [flag] = flags([r])
    assert flag.fingerprint and (r.expr, flag.fingerprint.code) == (expr, "M-05")


@pytest.mark.parametrize(
    "head", ["Strain (10^−3)", "Strain (10⁻³)", "Strain [×10^–3]", "Strain / 10^-3"]
)
def test_the_power_of_ten_in_a_header_is_part_of_the_unit(head: str) -> None:
    # MPa over 10⁻³ is GPa already, so nothing is left to convert.
    rows = [[head, "Stress (MPa)"], ["0.248", "50.8"], ["0.492", "101.7"], ["0.742", "152.5"]]
    expr = "slope([0.248, 0.492, 0.742], [50.8, 101.7, 152.5])/1000"
    [r] = one(report("The slope is 206 GPa", rows=rows), "206 GPa", 206, "GPa", expr)
    assert flags([r]) == []


def test_a_power_of_ten_that_the_report_forgot_stays_wrong() -> None:
    # 1.23 × 10⁻³ mol / 0.0250 L
    rows = [["n (×10⁻³ mol)", "V (mL)"], ["1.23", "25.0"]]
    doc = report("c = 49.2 mol/L", rows=rows)
    [flag] = flags(one(doc, "c = 49.2 mol/L", 49.2, "mol/L", "1.23e-3/(25.0/1000)"))
    assert flag.expected and flag.expected.value == 0.0492


RATES = [
    ["Time (min)", "k (10^−3 min^−1)"],
    *(["40", "3.14"], ["80", "3.19"], ["120", "3.19"]),
    *(["160", "3.18"], ["200", "3.22"], ["240", "3.18"]),
]


@pytest.mark.parametrize(("stated", "corrected"), [("3.18", None), ("3.35", 0.00318)])
def test_a_power_of_ten_that_the_model_gives_with_the_unit_belongs_to_the_number(
    stated: str, corrected: float | None
) -> None:
    # 19.10 / 6 = 3.183
    line = f"k = {stated} × 10^−3 min^−1"
    mean = "mean([3.14, 3.19, 3.19, 3.18, 3.22, 3.18])"
    found = recomputed(
        report("Rates at 25.0 °C.", line, rows=RATES),
        **{"value": float(stated), "unit": "10^-3 min^-1", "expr": mean, "source_text": line},
    )
    assert [(r.value, r.unit, r.decimals) for r in found] == [(float(f"{stated}e-3"), "min^-1", 5)]
    assert [f.expected and f.expected.value for f in flags(found)] == (
        [corrected] if corrected else []
    )


@pytest.mark.parametrize("expr", ["35.19*400^3/(48*229.7)", "35.19*400^3/(48*229.7)/100000"])
@pytest.mark.parametrize(("stated", "corrected"), [("2.04", None), ("2.40", 204000.0)])
def test_the_expression_may_give_the_number_with_or_without_that_power(
    expr: str, stated: str, corrected: float | None
) -> None:
    line = f"E = {stated} × 10⁵ N/mm²"
    found = one(report(BEAM, line), line, float(stated), "10^5 N/mm^2", expr)
    assert [(r.value, r.unit) for r in found] == [(float(f"{stated}e5"), "N/mm^2")]
    assert [f.expected and f.expected.value for f in flags(found)] == (
        [corrected] if corrected else []
    )


def test_an_expression_that_gives_the_whole_number_is_not_changed() -> None:
    line = "The strain is ε = 0.0124/50.0 = 0.248 × 10^−3"
    [r] = one(report(line), line, 0.248, "10^−3", "0.0124/50.0")
    assert (r.value, r.unit, r.expr) == (0.000248, None, "0.0124/50.0")


def test_a_large_power_of_ten_stays_readable_in_the_expression() -> None:
    line = "h = 3.85 × 10^−15 V s × 1.602 × 10^−19 C = 6.17 × 10^−34 J s"
    [r] = one(report(line), line, 6.17, "10^-34 J s", "3.85*1.602")
    assert (r.value, r.expr) == (6.17e-34, "(3.85*1.602)/1e+34")
    assert flags([r]) == []


def test_a_number_that_the_report_writes_without_the_power_stays_as_it_is() -> None:
    cell = {"value": 3.19, "unit": "10^-3 min^-1", "expr": "ln(23.80/20.95)/40*1000"}
    doc = report("23.80 mL and 20.95 mL.", "k is 3.19 (10^−3 min^−1) after 40 min")
    [r] = recomputed(doc, **cell, source_text="k is 3.19")
    assert (r.value, r.unit) == (3.19, "10^-3 min^-1")
    assert recomputed(doc, **{**cell, "value": 3.91}, source_text="k is 3.19") == []


def test_ten_swings_are_no_conversion() -> None:
    # 4π² × 1.00 m / (2.01 s)² = 9.77 m/s². Without the division by ten it is 0.0977.
    doc = report("10 swings of a 1.00 m pendulum took 20.1 s.", "g = 0.0977 m/s²")
    [r] = one(doc, "g = 0.0977 m/s²", 0.0977, "m/s^2", "4*pi^2*1.00/(20.1/10)^2")
    [flag] = flags([r])
    assert flag.expected and flag.expected.value == 9.77


@pytest.mark.parametrize(
    "stated, value, expr, code",
    [
        # |9.62 − 9.81| / 9.81 = 1.94 %
        ("The error is 0.0194 %", 0.0194, "abs(9.62 - 9.81)/9.81*100", "M-08"),
        ("The error is 1.94 %", 1.94, "abs(9.62 - 9.81)/9.81", None),
    ],
)
@pytest.mark.parametrize("measured", ["g = 9.62 m/s²", "g = 9.62"])
def test_a_percentage_is_a_hundred_times_the_ratio(
    stated: str, value: float, expr: str, code: str | None, measured: str
) -> None:
    found = one(report(measured, stated), stated, value, "%", expr)
    assert [f.fingerprint and f.fingerprint.code for f in flags(found)] == ([code] if code else [])


def test_a_constant_needs_no_unit_in_the_report() -> None:
    # 0.250 kg × 9.81 m/s² = 2.45 N
    doc = report("A load of 250 g.", "F = 2.45 N")
    [r] = one(doc, "F = 2.45 N", 2.45, "N", "250*9.81")
    assert flags([r]) == []


def test_celsius_and_the_gas_constant() -> None:
    # 1.00 mol × 8.314 J/(mol K) × 298.15 K / 0.0245 m³ = 101.2 kPa
    doc = report("1.00 mol at 25.0 °C fills 24.5 L.", "p = 101.2 kPa")
    [r] = one(doc, "p = 101.2 kPa", 101.2, "kPa", "1.00*8.314*(25.0+273.15)/24.5*1000")
    assert flags([r]) == []


def test_an_expression_with_very_many_ways_to_read_it_is_not_searched() -> None:
    # Each number is written in seven units.
    units = ["mm", "cm", "m", "km", "g", "kg", "s"]
    numbers = [f"{i}.7" for i in range(13, 25)]  # 230.4 together
    text = " ".join(f"{n} {u}," for n in numbers for u in units)
    doc = report(text, "L = 2.304 m")
    assert one(doc, "L = 2.304 m", 2.304, "m", " + ".join(numbers)) == []


PROFILE = [["Depth (m)", "Rate"], ["0.5", "0.238"], ["1.0", "0.300"], ["2.0", "0.204"]]


@pytest.mark.parametrize(
    "rates", ["0.238, 0.300, 0.204", "0.238 * 1000, 0.300 * 1000, 0.204 * 1000"]
)
def test_the_numbers_of_a_column_share_one_unit(rates: str) -> None:
    # Only the 0.300 of the rates is written with a unit, in the text. It is no 0.0003 for that.
    doc = report("The smallest change is 0.3 mg.", "It is highest at 0.5 m.", rows=PROFILE)
    expr = f"at_max([0.5, 1.0, 2.0], [{rates}])"
    [r] = one(doc, "It is highest at 0.5 m", 0.5, "m", expr)
    assert r.expr == expr


def test_a_zero_in_a_column_needs_no_unit() -> None:
    rows = [["Depth", "Rate"], ["0", "0.210"], ["50 cm", "0.238"], ["100 cm", "0.300"]]
    doc = report("It is highest at 1.00 m.", rows=rows)
    expr = "at_max([0, 50, 100], [0.210, 0.238, 0.300])"
    [r] = one(doc, "It is highest at 1.00 m", 1.00, "m", expr)
    assert flags([r]) == []


def test_the_cells_of_a_column_may_be_worked_out_from_different_things() -> None:
    doc = report("The stones are 12.5 g in 5.00 mL and 13.6 g in 5.20 mL.", "ρ = 2558 kg/m^3")
    [r] = one(doc, "ρ = 2558 kg/m^3", 2558, "kg/m^3", "mean([12.5/5.00, 13.6/5.20])")
    assert flags([r]) == []


def test_the_terms_of_a_sum_may_have_their_own_units() -> None:
    doc = report("The dish is 12.5 g and the salt 830 mg.", "Together 13.3 g")
    [r] = one(doc, "Together 13.3 g", 13.3, "g", "sum([12.5, 830])")
    assert flags([r]) == []


THROW = "The ball leaves at 6.0 m/s, at {angle} above the floor."
RANGE = "6.0^2*sin(2*35)/9.81"  # 3.45 m with 70 degrees, 2.84 m with 70 radians


@pytest.mark.parametrize("angle", ["35 degrees", "35°", "35 ± 1°", "35 derajat", "35◦"])
def test_an_angle_that_the_report_gives_in_degrees_is_converted(angle: str) -> None:
    [r] = one(report(THROW.format(angle=angle), "R = 3.45 m"), "R = 3.45 m", 3.45, "m", RANGE)
    assert r.expr == "6.0^2*sin(radians(2*35))/9.81"
    assert flags([r]) == []


def test_a_slip_of_the_calculator_is_found_when_the_expression_has_it_too() -> None:
    doc = report(THROW.format(angle="35 degrees"), "R = 2.84 m")
    [flag] = flags(one(doc, "R = 2.84 m", 2.84, "m", RANGE))
    assert flag.fingerprint and flag.fingerprint.code == "M-11"
    assert flag.expected and flag.expected.value == 3.45


@pytest.mark.parametrize(
    "expr",
    [
        "6.0^2*sin(2*35*pi/180)/9.81",
        "6.0^2*sin(radians(2*35))/9.81",
        "6.0^2*sin(2*atan(tan(35*pi/180)))/9.81",
    ],
)
def test_an_angle_is_converted_only_once(expr: str) -> None:
    doc = report(THROW.format(angle="35 degrees"), "R = 3.45 m")
    [r] = one(doc, "R = 3.45 m", 3.45, "m", expr)
    assert r.expr == expr


def test_a_phase_is_no_angle_in_degrees() -> None:
    # 0.050 m × sin(35 rad/s × 0.20 s) = 0.050 m × sin 7.0 = 0.0328 m
    doc = report(
        "On a track at 35° the cart swings with ω = 35 rad/s, A = 0.050 m.",
        "At 0.20 s x = 0.0328 m",
    )
    [r] = one(doc, "x = 0.0328 m", 0.0328, "m", "0.050*sin(35*0.20)")
    assert r.expr == "0.050*sin(35*0.20)"
    assert flags([r]) == []


def test_a_column_of_angles_in_degrees_is_converted() -> None:
    rows = [["θ (°)", "sin θ"], ["10.0", "0.174"], ["20.0", "0.342"], ["30.0", "0.510"]]
    found = filled(rows, r1c1="sin(r1c0)")
    assert [r.expr for r in found] == [f"sin(radians({x}))" for x in ("10.0", "20.0", "30.0")]
    [flag] = flags(found)
    assert flag.reported and flag.expected
    assert (flag.reported.value, flag.expected.value) == (0.51, 0.5)


# A line through (10 mA, 1.02 V) to (40 mA, 3.97 V): 0.0992 V/mA. The other way round 10.08 mA/V.
CURRENTS = "I was 10 mA, 20 mA, 30 mA and 40 mA, and V was 1.02 V, 1.98 V, 3.05 V and 3.97 V."
V_AGAINST_I = "slope([1.02, 1.98, 3.05, 3.97], [10, 20, 30, 40])"


def test_a_line_with_its_axes_exchanged_is_put_right() -> None:
    # A graph of "V against I" names y first, and a model copies that order.
    [r] = one(report(CURRENTS, "R = 99.2 ohm"), "R = 99.2 ohm", 99.2, "ohm", V_AGAINST_I)
    assert r.expr == "(slope([10, 20, 30, 40], [1.02, 1.98, 3.05, 3.97]))*1000"
    assert flags([r]) == []


@pytest.mark.parametrize(
    "line, value, expr",
    [
        ("R = 95.2 ohm", 95.2, V_AGAINST_I),  # wrong in either order
        ("R = 99.4 ohm", 99.4, V_AGAINST_I),  # also this close, a fit is computed in one step
        ("The slope is 0.4", 0.4, "slope([10, 20, 30, 40], [3.97, 3.97, 3.97, 3.97])"),
    ],
)
def test_a_line_that_fits_in_neither_order_stays_as_it_is(
    line: str, value: float, expr: str
) -> None:
    [r] = one(report(CURRENTS, line), line, value, None, expr)
    assert r.expr == expr
