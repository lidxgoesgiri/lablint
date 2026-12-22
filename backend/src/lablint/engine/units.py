"""Units through pint, restricted to a whitelist of lab units (PRD 10.5)."""

from typing import cast

import pint

ureg = pint.UnitRegistry()  # no cache folder: pint only reads its bundled definitions
for _words in ("minute = menit", "second = detik = sekon", "hour = jam", "degree = derajat"):
    ureg.define(f"@alias {_words}")  # as Indonesian reports write them
Unit = pint.Unit

MAX_LENGTH = 40
MAX_POWER = 4
BASE_UNITS = frozenset(
    {
        "meter",
        "gram",
        "second",
        "minute",
        "hour",
        "ampere",
        "kelvin",
        "delta_degree_Celsius",  # °C within a unit, as in J/(kg·°C); on its own it has an offset
        "mole",
        "newton",
        "joule",
        "watt",
        "pascal",
        "volt",
        "ohm",
        "coulomb",
        "farad",
        "tesla",
        "hertz",
        "radian",
        "degree",
        "liter",
        "percent",
    }
)
PREFIXES = frozenset(
    {"", "pico", "nano", "micro", "milli", "centi", "deci", "kilo", "mega", "giga"}
)


class UnitError(ValueError):
    """Unit text is not a whitelisted lab unit."""


def parse_unit(text: str | None) -> pint.Unit:
    """Parse a unit string such as ``m/s^2`` or ``kΩ``. Only whitelisted units are accepted."""
    text = (text or "").strip().replace("·", "*").replace("⋅", "*")
    if len(text) > MAX_LENGTH:
        raise UnitError("unit text too long")
    if text in ("", "-", "1"):
        return ureg.dimensionless
    try:
        unit = ureg.parse_units(text)
    except Exception as exc:  # pint raises several unrelated types for bad input
        raise UnitError(f"unknown unit: {text!r}") from exc
    for name, power in unit._units.items():
        prefix, base, suffix = ureg.parse_unit_name(name)[0]
        if (
            base not in BASE_UNITS
            or prefix not in PREFIXES
            or suffix
            or abs(cast(float, power)) > MAX_POWER
        ):
            raise UnitError(f"unit not allowed: {text!r}")
    return unit
