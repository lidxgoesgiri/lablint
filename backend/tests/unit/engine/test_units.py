"""Unit whitelist (PRD 10.5)."""

import pytest

from lablint.engine.units import UnitError, parse_unit, ureg


@pytest.mark.parametrize(
    "text, expected",
    [
        ("m/s^2", "meter / second ** 2"),
        ("m/s²", "meter / second ** 2"),
        ("m s^-2", "meter / second ** 2"),
        ("kg·m/s²", "kilogram * meter / second ** 2"),
        ("cm", "centimeter"),
        ("mm", "millimeter"),
        ("µs", "microsecond"),
        ("ms", "millisecond"),
        ("s", "second"),
        ("g/cm^3", "gram / centimeter ** 3"),
        ("kg/m^3", "kilogram / meter ** 3"),
        ("V", "volt"),
        ("mA", "milliampere"),
        ("Ω", "ohm"),
        ("kΩ", "kiloohm"),
        ("N", "newton"),
        ("J", "joule"),
        ("W", "watt"),
        ("Pa", "pascal"),
        ("Hz", "hertz"),
        ("rad", "radian"),
        ("deg", "degree"),
        ("°", "degree"),
        ("K", "kelvin"),
        ("mL", "milliliter"),
        ("%", "percent"),
        ("menit", "minute"),
        ("m/detik^2", "meter / second ** 2"),
        ("jam^-1", "1 / hour"),
        ("derajat", "degree"),
    ],
)
def test_whitelisted_units(text: str, expected: str) -> None:
    assert str(parse_unit(text)) == expected


@pytest.mark.parametrize("text", ["", "1", "-"])
def test_dimensionless(text: str) -> None:
    assert parse_unit(text).dimensionless


@pytest.mark.parametrize(
    "text",
    [
        "furlong",
        "lightyear",
        "degF",
        "degC",  # offset units break multiplication
        "Mm/fortnight",
        "m; import os",
        "__import__('os')",
        "m.__class__",
        "m" * 80,
        "2*m",
        "m**1000",
        "byte",
    ],
)
def test_rejected_units(text: str) -> None:
    with pytest.raises(UnitError):
        parse_unit(text)


@pytest.mark.parametrize("text", ["J/(kg·°C)", "J/(kg °C)", "J/kg/°C", "J/(kg*degC)"])
def test_a_degree_celsius_within_a_unit_is_a_kelvin(text: str) -> None:
    assert (1 * parse_unit(text)).to("J/(kg*K)").magnitude == pytest.approx(1)


def test_conversion_uses_registry() -> None:
    assert (1 * ureg.cm).to(ureg.m).magnitude == pytest.approx(0.01)
