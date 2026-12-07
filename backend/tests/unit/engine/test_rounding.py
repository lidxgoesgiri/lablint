"""Rounding-aware comparison (PRD 10.1) and significant-figure rules (PRD 7.3)."""

from decimal import Decimal

import pytest

from lablint.engine.rounding import (
    consistent,
    decimals_of,
    round_decimals,
    round_sig,
    sig_figs_ok,
    written,
)
from tests.unit.engine.builders import claim


@pytest.mark.parametrize(
    "reported, computed, decimals, ok",
    [
        (9.62, 9.6178, 2, True),  # pendulum g: |diff| = 0.0022 <= 0.005
        (9.71, 9.62, 2, False),
        (2.03, 2.025, 2, True),  # exactly half a unit in the last place
        (2.04, 2.025, 2, False),
        (10, 10.4, 0, True),
        (10, 10.6, 0, False),
        (0.06, 0.0558, 2, True),  # M-01 reproduction from PRD 10.3
        (0.06, 0.1062, 2, False),
        (1e6, 1e6 + 0.0004, 3, True),  # epsilon scales with |c|
        (2680, 2684.0, -1, True),  # written to the tens
        (2680, 2686.0, -1, False),
    ],
)
def test_consistent(reported: float, computed: float, decimals: int, ok: bool) -> None:
    assert consistent(reported, computed, decimals) is ok


@pytest.mark.parametrize(
    "x, rule, expected",
    [
        (0.10619, "one_or_two_if_leading_one", "0.11"),
        (0.0532, "one_or_two_if_leading_one", "0.05"),
        (0.0558, "one_or_two_if_leading_one", "0.06"),
        (0.0196, "one_or_two_if_leading_one", "0.020"),
        (0.096, "one_or_two_if_leading_one", "0.1"),  # rounding up across a power of ten
        (0.125, "one", "0.1"),
        (0.15, "one", "0.2"),  # half up, not banker's rounding
        (0.0532, "two", "0.053"),
        (1234, "two", "1.2E+3"),
        (0.0, "one", "0"),
    ],
)
def test_round_sig(x: float, rule: str, expected: str) -> None:
    assert round_sig(x, rule) == Decimal(expected)
    assert str(round_sig(x, rule)) == expected


@pytest.mark.parametrize(
    "x, d, expected",
    [
        (9.6184, 2, "9.62"),
        (2.025, 2, "2.03"),
        (9.6178, 0, "10"),
        (-1.235, 2, "-1.24"),
        (2684.0, -1, "2.68E+3"),  # to the tens
    ],
)
def test_round_decimals(x: float, d: int, expected: str) -> None:
    assert str(round_decimals(x, d)) == expected


@pytest.mark.parametrize(
    "x, expected", [(0.06, 2), (9.0, 0), (1.2345, 4), (100.0, 0), (1e-5, 5), (2.5e-7, 8)]
)
def test_decimals_of(x: float, expected: int) -> None:
    assert decimals_of(x) == expected


@pytest.mark.parametrize(
    "number, text, decimals, sig_figs",
    [
        (0.06, "g = 9,62 ± 0,06 m/s²", 2, 1),
        (0.1, "g = 9,60 ± 0,10 m/s²", 2, 2),  # trailing zero kept from the text
        (0.0532, "δg = 0.0532 m/s^2", 4, 3),
        (0.11, "g = (9.6184 +/- 0.11) m/s^2", 2, 2),
        (1250.0, "m = 12.500 ± 1.250 kg", 0, 3),  # Indonesian thousands separator
        (0.05, "no numbers here", 2, 1),  # falls back to the float itself
        (2.0, "x = 10 ± 2", 0, 1),
        (1e-4, "I = 2,0 × 10^-3 A ± 1,0 × 10^-4 A", 5, 2),  # the mantissa keeps its zero
        (2e-4, "I = 2,00 × 10^-3 A ± 0,20 × 10^-3 A", 5, 2),
        (3e-5, "I = (1,52 ± 0,03) × 10^-3 A", 5, 1),
        (3e-5, "I = (1.52 ± 0.03) × 10⁻³ A", 5, 1),
        (1e-4, "± 1,0 × 10⁻⁴", 5, 2),
        (2.5e-4, "± 2.5e-4", 5, 2),
        (5e4, "± 5 × 10^4", 0, 1),
    ],
)
def test_written(number: float, text: str, decimals: int, sig_figs: int) -> None:
    w = written(number, text)
    assert (w.decimals, w.sig_figs) == (decimals, sig_figs)


@pytest.mark.parametrize(
    "number, text, place",
    [
        (0.06, "g = 9,62 ± 0,06 m/s²", 2),
        (2.0, "x = 10 ± 2", 0),
        (20.0, "rho = 2680 ± 20 kg/m^3", -1),  # zeros that end a whole number hold a place
        (100.0, "R = 4700 ± 100 ohm", -2),
        (1250.0, "m = 12.500 ± 1.250 kg", -1),
        (20.0, "x = 100,0 ± 20,0", 1),
        (0.0, "± 0", 0),
        (2700.0, "rho = 2,70 × 10^3 kg/m^3", -1),  # the mantissa says which zeros are digits
        (340.0, "x = 3,40 × 10^2", 0),
        (1e6, "R = 1,00 × 10^6 Ω", -4),
        (5e4, "± 5 × 10^4", -4),
        (1.602e-19, "e = 1,602 × 10^-19 C", 22),
    ],
)
def test_written_place(number: float, text: str, place: int) -> None:
    assert written(number, text).place == place


@pytest.mark.parametrize(
    "text, value, decimals, u, place",
    [
        ("g = 9,77 ± 0,03", 9.77, 2, 0.03, 2),
        ("rho = 2680 ± 20", 2680.0, 0, 20.0, -1),
        ("rho = 2700 ± 20", 2700.0, 0, 20.0, -1),  # the uncertainty says where the digits end
        ("rho = 2700 ± 100", 2700.0, 0, 100.0, -2),
        ("rho = 2680 ± 5", 2680.0, 0, 5.0, 0),
        ("rho = 2684 ± 20", 2684.0, 0, 20.0, 0),
        ("rho = 2700", 2700.0, 0, None, -2),  # no uncertainty: the zeros may all hold a place
        ("I = 6 × 10^-3", 0.006, 0, None, 3),  # scientific notation says where the digits end
        ("rho = 2,70 × 10^3", 2700.0, 0, None, -1),
        ("x = 3,40 × 10^2", 340.0, 0, None, 0),
        ("R = 1,4 × 10^6", 1.4e6, 0, None, -5),
        ("R = 2,7 × 10^3 ± 5", 2700.0, 0, 5.0, -2),  # E-02 tells it to follow the uncertainty
    ],
)
def test_claim_place(text: str, value: float, decimals: int, u: float | None, place: int) -> None:
    assert claim("x", "value", value, decimals, u=u, text=text).place == place


def test_a_count_is_exact() -> None:
    assert claim("T", "n", 10.0, 0, text="n = 10").place == 0


def test_written_leading_digit() -> None:
    assert written(0.0196, "± 0.0196").leading == 1
    assert written(0.06, "± 0,06").leading == 6


def test_consistent_checks_sub_1e9_values() -> None:
    assert consistent(1.6e-19, 1.62e-19, 20)
    assert not consistent(1.6e-19, 3.2e-19, 20)
    assert not consistent(5e-11, 1e-11, 12)
    assert consistent(0.0, 0.0, 2)


@pytest.mark.parametrize(
    "rule, text, ok",
    [
        ("one", "0,1", True),
        ("one", "0,11", False),
        ("one", "0,5", True),
        ("one", "0,50", False),
        ("two", "0,11", True),
        ("two", "0,1", False),
        ("two", "0,53", True),
        ("two", "0,532", False),
        ("one_or_two_if_leading_one", "0,1", True),
        ("one_or_two_if_leading_one", "0,11", True),
        ("one_or_two_if_leading_one", "0,5", True),
        ("one_or_two_if_leading_one", "0,53", False),
        ("one_or_two_if_leading_one", "0,20", True),  # 0,195 rounded to two figures
        ("one_or_two_if_leading_one", "0,30", False),
        ("one_or_two_if_leading_one", "0,113", False),
    ],
)
def test_sig_figs_ok(rule: str, text: str, ok: bool) -> None:
    number = float(text.replace(",", "."))
    assert sig_figs_ok(rule, written(number, f"± {text}")) is ok


def test_round_decimals_handles_the_whole_float_range() -> None:
    assert round_decimals(2.225073858507203e-309, 309) > 0
    assert round_decimals(1e300, 3) == Decimal("1e300")
