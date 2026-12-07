"""Rounding-aware comparison (PRD 10.1) and significant-figure rules (PRD 7.3)."""

import re
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, localcontext
from typing import cast

_NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
_PLUS_MINUS = re.compile(r"±|\+/-|\+-")


def consistent(reported: float, computed: float, decimals: int) -> bool:
    """|r − c| ≤ 0.5 × 10^(−d) + ε, with ε = 1e-9 × max(1, |c|)."""
    return abs(reported - computed) <= 0.5 * 10.0**-decimals + 1e-9 * max(1.0, abs(computed))


def _decimal(x: float) -> Decimal:
    return Decimal(
        repr(float(x))
    )  # repr is the shortest form, i.e. how the number would be written


def decimals_of(x: float) -> int:
    # exponent is an int for finite numbers; NaN/inf were never valid input here
    return max(0, -cast(int, _decimal(x).normalize().as_tuple().exponent))


def trailing_zeros(x: float) -> int:
    """Zeros that end a whole number (1 for 2680). They may hold a place, not a measured digit."""
    return max(0, cast(int, _decimal(x).normalize().as_tuple().exponent))


def place_in(d: Decimal) -> int:
    """Decimal place of the last digit of ``d``; below zero from the tens up (2E+1 is -1)."""
    return -cast(int, d.as_tuple().exponent)


def decimals_in(d: Decimal) -> int:
    return max(0, place_in(d))


def round_decimals(x: float, decimals: int) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = 800  # enough digits for any float at any written precision (1e308, 1e-324)
        return _decimal(x).quantize(Decimal(1).scaleb(-decimals), rounding=ROUND_HALF_UP)


def _leading(d: Decimal) -> int:
    return int(abs(d).scaleb(-d.adjusted()))


def round_sig(x: float, rule: str) -> Decimal:
    """Round an uncertainty to the significant figures the profile asks for."""
    d = _decimal(x)
    if d == 0:
        return Decimal(0)
    sig = 2 if rule == "two" or (rule == "one_or_two_if_leading_one" and _leading(d) == 1) else 1
    rounded = d.quantize(Decimal(1).scaleb(d.adjusted() - sig + 1), rounding=ROUND_HALF_UP)
    if rounded.adjusted() > d.adjusted():  # 0.096 → 0.10 → write it as 0.1
        rounded = rounded.quantize(Decimal(1).scaleb(rounded.adjusted() - sig + 1))
    return rounded


@dataclass(frozen=True)
class Written:
    """How a number was written in the report."""

    decimals: int
    sig_figs: int
    leading: int
    digits: str  # significant digits, e.g. "20" for 0,20
    place: int  # decimal place of the last significant digit: 2 for 0,20 and -1 for 20


def sig_figs_ok(rule: str, w: Written) -> bool:
    """Whether an uncertainty written as ``w`` follows the profile's significant-figure rule."""
    if rule == "one":
        return w.sig_figs == 1
    if rule == "two":
        return w.sig_figs == 2
    # Two figures are kept when the leading digit is 1; 0,195…0,199 rounds to 0,20.
    return w.sig_figs == 1 or (w.sig_figs == 2 and (w.leading == 1 or w.digits == "20"))


def _from_digits(integer: str, fraction: str) -> Written:
    digits = (integer + fraction).lstrip("0") or "0"
    zeros = 0
    if not fraction:
        significant = digits.rstrip("0") or "0"  # trailing zeros of an integer are not significant
        zeros, digits = len(digits) - len(significant), significant
    return Written(
        decimals=len(fraction),
        sig_figs=len(digits),
        leading=int(digits[0]),
        digits=digits,
        place=len(fraction) or -zeros,
    )


def _read(token: str, number: float) -> Written | None:
    """Read a token with either decimal separator; keep the reading equal to ``number``."""
    for decimal_sep, thousands_sep in ((".", ","), (",", ".")):
        integer, _, fraction = token.replace(thousands_sep, "").partition(decimal_sep)
        if decimal_sep in fraction:
            continue
        if abs(float(f"{integer}.{fraction or 0}") - abs(number)) <= 1e-12 * max(1.0, abs(number)):
            return _from_digits(integer, fraction)
    return None


def written(number: float, text: str | None) -> Written:
    """Decimals and significant figures of ``number`` as written in ``text``.

    Trailing zeros (0,10) only survive in the text, so the text is read first; numbers after
    a ± sign come first. Without a match the float itself is used, which loses trailing zeros.
    """
    text = text or ""
    parts = _PLUS_MINUS.split(text)
    for chunk in (parts[1:] if len(parts) > 1 else []) + [text]:
        for token in _NUMBER.findall(chunk):
            if (w := _read(token, number)) is not None:
                return w
    d = _decimal(abs(number)).normalize()
    integer, _, fraction = f"{d:f}".partition(".")
    return _from_digits(integer, fraction)
