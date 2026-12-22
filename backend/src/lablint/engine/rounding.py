"""Rounding-aware comparison (PRD 10.1) and significant-figure rules (PRD 7.3)."""

import re
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, localcontext
from typing import cast

# A number with the power of ten it may carry: 0,20, 2,70 × 10^3 or 2.5e-4. A float has no
# exponent of four digits, and int() refuses one of thousands.
_NUMBER = re.compile(
    r"(?P<digits>\d+(?:[.,]\d+)*)"
    r"(?:\s*(?:[eE]|[×x·*]\s*10\s*\^)\s*(?P<exp>[-−+]?\d{1,3})(?!\d))?"
)
_PLUS_MINUS = re.compile(r"±|\+/-|\+-")
_SUPERSCRIPT = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺", "0123456789-+")
_SUPERSCRIPT_RUN = re.compile("[⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺]+")
_GROUPED_SCI = re.compile(
    r"\(\s*(?P<a>[-−]?\d+(?:[.,]\d+)*)\s*(?P<pm>±|\+/-|\+-)\s*(?P<b>\d+(?:[.,]\d+)*)\s*\)"
    r"\s*(?P<pow>(?:[eE]|[×x·*]\s*10\s*\^)\s*[-−+]?\d{1,3})(?!\d)"
)


# Reports round on the way, and take 9.8 for 9.81. A difference this small accuses nobody. It does
# not hold for a statistic of a whole column, which is computed from the table in one step.
MARGIN = 0.005


def consistent(reported: float, computed: float, decimals: int, slack: float = 0.0) -> bool:
    """|r − c| ≤ 0.5 × 10^(−d) + slack + ε, with ε scaled to |c| and the rounding half-step."""
    half_step = 0.5 * 10.0**-decimals
    return abs(reported - computed) <= half_step + slack + 1e-9 * max(half_step, abs(computed))


def _decimal(x: float) -> Decimal:
    return Decimal(
        repr(float(x))
    )  # repr is the shortest form, i.e. how the number would be written


def decimals_of(x: float) -> int:
    # exponent is an int for finite numbers; NaN/inf were never valid input here
    return max(0, -cast(int, _decimal(x).normalize().as_tuple().exponent))


def mantissa(x: float) -> float:
    """``x`` without its sign and its power of ten: 23.47 mL and 0.02347 L agree."""
    return float(f"{abs(x):.9e}".partition("e")[0])


def is_round(x: float) -> bool:
    """A setting such as 0.4 m or 20 mA. Its missing zeros do not say how it was rounded."""
    return len(f"{abs(x):.12g}".replace(".", "").strip("0")) < 2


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
    sig = 2 if rule == "two" or (rule != "one" and _leading(d) == 1) else 1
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
    scientific: bool = False  # 2,70 × 10^3, whose mantissa says which zeros are digits


def sig_figs_ok(rule: str, w: Written) -> bool:
    """Whether an uncertainty written as ``w`` follows the profile's significant-figure rule."""
    if rule == "one":
        return w.sig_figs == 1
    if rule == "two":
        return w.sig_figs == 2
    if rule == "one_or_two":
        return w.sig_figs <= 2
    # Two figures are kept when the leading digit is 1; 0,195…0,199 rounds to 0,20.
    return w.sig_figs == 1 or (w.sig_figs == 2 and (w.leading == 1 or w.digits == "20"))


def _from_digits(integer: str, fraction: str, exp: int | None = None) -> Written:
    """``exp`` is the power of ten after the mantissa, None for a number written without one."""
    digits = (integer + fraction).lstrip("0") or "0"
    zeros = 0
    if not fraction:
        significant = digits.rstrip("0") or "0"  # trailing zeros of an integer are not significant
        zeros, digits = len(digits) - len(significant), significant
    place = (len(fraction) or -zeros) - (exp or 0)
    return Written(
        decimals=max(0, place),
        sig_figs=len(digits),
        leading=int(digits[0]),
        digits=digits,
        place=place,
        scientific=exp is not None,
    )


def _read(token: str, exp: int | None, number: float) -> Written | None:
    """Read a token with either decimal separator; keep the reading equal to ``number``."""
    for decimal_sep, thousands_sep in ((".", ","), (",", ".")):
        integer, _, fraction = token.replace(thousands_sep, "").partition(decimal_sep)
        if decimal_sep in fraction:
            continue
        reading = float(f"{integer}.{fraction or 0}") * 10.0 ** (exp or 0)
        # Relative for a power of ten: an absolute margin would match 1,6 × 10^-19 with any
        # other tiny number of the text.
        margin = 1e-9 * abs(number) if exp else 1e-12 * max(1.0, abs(number))
        if abs(reading - abs(number)) <= margin:
            return _from_digits(integer, fraction, exp)
    return None


def written(number: float, text: str | None) -> Written:
    """Decimals and significant figures of ``number`` as written in ``text``.

    Trailing zeros (0,10) only survive in the text, so the text is read first; numbers after
    a ± sign come first. Without a match the float itself is used, which loses trailing zeros.
    """
    # 10⁻³ becomes 10^-3, so the exponent cannot run into the digits before it.
    text = _SUPERSCRIPT_RUN.sub(lambda m: "^" + m[0].translate(_SUPERSCRIPT), text or "")
    text = _GROUPED_SCI.sub(lambda m: f"{m['a']} {m['pow']} {m['pm']} {m['b']} {m['pow']}", text)
    parts = _PLUS_MINUS.split(text)
    for chunk in (parts[1:] if len(parts) > 1 else []) + [text]:
        for m in _NUMBER.finditer(chunk):
            exp = int(m["exp"].replace("−", "-")) if m["exp"] else None
            if abs(exp or 0) <= 300 and (w := _read(m["digits"], exp, number)) is not None:
                return w
    d = _decimal(abs(number)).normalize()
    integer, _, fraction = f"{d:f}".partition(".")
    return _from_digits(integer, fraction)
