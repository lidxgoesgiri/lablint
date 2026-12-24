"""The power of ten of a recomputed result, as the units of the report give it.

The model converts the units in the arithmetic that it writes, and one conversion too many or too
few makes a right number look wrong by a power of ten. The report writes a unit with most of its
numbers. So each number gets the unit it has there, the conversions of the model are left out, and
the result comes out in the unit of the stated number, whatever the model did.
"""

import contextlib
import math
import re
import unicodedata
from collections import defaultdict
from collections.abc import Iterator, Sequence
from functools import cached_property, lru_cache
from itertools import pairwise, product
from typing import TYPE_CHECKING, cast

from lablint.engine.arithmetic import Computed, compute
from lablint.engine.checks.recomputed import agrees
from lablint.engine.expr import ExprError
from lablint.engine.graph import Recomputation
from lablint.engine.rounding import consistent, mantissa
from lablint.engine.units import Unit, UnitError, parse_unit, ureg
from lablint.ingestion.units import header_unit

if TYPE_CHECKING:
    from lablint.extraction.validators import _Anchors

# Counts, powers and unit conversions, which an expression may use although no report writes them.
PLAIN = {0.5, *range(13), 24, 60, 90, 180, 360, 3600, 86400}
# Constants of nature in SI units. A report may use them without writing them.
CONSTANTS = {
    273.15: "K",
    273.0: "K",
    9.81: "m/s^2",
    9.8: "m/s^2",
    8.314: "J/mol/K",
    8.31: "J/mol/K",
    6.022e23: "1/mol",
    6.626e-34: "J*s",
    1.381e-23: "J/K",
    1.602e-19: "C",
    2.998e8: "m/s",
    4186.0: "J/kg/K",
}
MAX_WAYS = 256  # to give the numbers of one expression their units
# A ten that counts something, as ten swings. The one in 10^-3 does not.
_TEN = re.compile(r"(?<![\d.])10(?![\d.]|\s*(?:\^|\*\*))")

# One unit in SI units, and in two systems with far larger and far smaller base units. A result that
# comes out the same in all of them has the dimensions of the unit it is given in.
Size = tuple[float, float, float]
Way = tuple[Size, ...]  # the size of each number of an expression
_ONE: Size = (1.0, 1.0, 1.0)
_OTHER = {
    "[length]": 110.0,
    "[mass]": 130.0,
    "[time]": 170.0,
    "[current]": 190.0,
    "[temperature]": 230.0,
    "[substance]": 290.0,
}
_NAMES = {
    "°C": "K",
    "M": "mol/L",
    "menit": "min",
    "detik": "s",
    "sekon": "s",
    "jam": "hour",
    "persen": "%",
}
_NEXT = re.compile(r"\w+\s*=")  # a line that starts with the next quantity, such as m = 3.0 kg
_NAME = re.compile(r"° ?C|\b(?:M|menit|detik|sekon|jam|persen)\b")
# LaTeX and some keyboards write another small circle for a degree.
_CIRCLE = str.maketrans("◦˚º", "°°°")
# What a whole column is multiplied by, as in a (10^8 m), n (×10⁻³ mol) and ε (10⁻³).
_SCALE = re.compile(r"[×x·*]?\s*10(?:\s*\^\s*([-−–+]?\d{1,2})|([⁻⁺]?[⁰¹²³⁴-⁹]{1,2}))(?!\d)\s*")
_TURN = re.compile(r"\b(?:sin|cos|tan)\(")
_IN_RADIANS = re.compile(r"pi|radians|asin|acos|atan")
_FIT = re.compile(r"\b(slope|intercept)\((\[[^][]*\]),\s*(\[[^][]*\])\)")
# The uncertainty between a number and its unit: 9.79 ± 0.05 m/s^2.
_SPREAD = re.compile(
    r"\s*(?:(?:±|\+/-|\+-)\s*[\d.,]+(?:\s*(?:[eE]|[×x·*]\s*10\s*\^)\s*[-−+]?\d+)?\s*\)?\s*)?"
)


@lru_cache(maxsize=4096)
def _parsed(text: str) -> Unit | None:
    """The unit ``text``. None when it is no unit of a lab."""
    try:
        name = _NAME.sub(lambda m: _NAMES[m[0].replace(" ", "")], text.translate(_CIRCLE))
        return parse_unit(name)
    except UnitError:
        return None


def split_power(unit: str) -> tuple[int, str]:
    """The power of ten that ``unit`` starts with, and the rest of it: 8 and m for 10^8 m."""
    scale = _SCALE.match(unit)
    if scale is None:
        return 0, unit
    exponent = unicodedata.normalize("NFKC", scale[1] or scale[2])
    return int(re.sub("[−–]", "-", exponent)), unit[scale.end() :]


@lru_cache(maxsize=4096)
def _size(text: str) -> Size | None:
    """The size of a unit such as ``N/mm`` or ``10^8 m``."""
    power, name = split_power(text)
    unit = _parsed(name)
    if unit is None:
        return None
    if unit == ureg.degree:  # an expression converts its angles by itself
        return _ONE
    si = float(ureg.Quantity(1.0, unit).to_base_units().magnitude) * 10.0**power
    powers = {d: float(cast(float, p)) for d, p in unit.dimensionality.items()}
    other = math.prod(_OTHER[d] ** p for d, p in powers.items())
    return si, si * other, si / other


def _times(size: Size, factor: float) -> Size:
    """``size`` multiplied by ``factor``, without the noise of the last digits."""
    si, larger, smaller = (float(f"{x * factor:.9g}") for x in size)
    return si, larger, smaller


def _units_after(text: str, below: str) -> Iterator[str]:
    """What may be the unit of the number that ``text`` follows, the longest first.

    A line can end between a number and its unit, which then starts the line ``below``.
    """
    spread = _SPREAD.match(f"{text} {below}")
    start = spread.end() if spread else 0
    words = (f"{text} {below}" if start >= len(text) else text)[start:].split()[:3]
    if words and (words[0][0].isalpha() or words[0][0] in "°◦˚µ%"):
        for n in range(len(words), 0, -1):
            unit = " ".join(words[:n]).rstrip(".,;:")
            yield unit[:-1] if unit.count(")") > unit.count("(") else unit


def _unit(texts: Sequence[str]) -> Size | None:
    return next(filter(None, map(_size, texts)), None)


def _is_degree(texts: Sequence[str]) -> bool:
    units = map(_parsed, texts)
    return next((unit for unit in units if unit is not None), None) == ureg.degree


def _decades(a: float, b: float) -> float:
    """How many powers of ten lie between two numbers."""
    return abs(math.log10(abs(a / b)))


def _overlooks(model: Way, report: Way) -> bool:
    """Read as in ``report``, the model converts a unit in one number and overlooks it in others."""
    seen = {a for a, b in zip(model, report, strict=True) if a == b != _ONE}
    return all(b in seen for a, b in zip(model, report, strict=True) if a != b)


def scaled(r: Recomputation, times: float) -> Recomputation | None:
    """``r`` with its expression multiplied by ``times``."""
    by, sign = (times, "*") if times > 1 else (1 / times, "/")
    whole = math.isclose(by, round(by), rel_tol=1e-6)
    return _rewritten(r, f"({r.expr}){sign}{round(by) if whole else by:.10g}")


def _rewritten(r: Recomputation, expr: str) -> Recomputation | None:
    with contextlib.suppress(ExprError):  # it is too long now
        compute(expr)
        return r.model_copy(update={"expr": expr})
    return None


class Measured:
    """The numbers of a report with their units."""

    def __init__(self, anchors: "_Anchors") -> None:
        self._anchors = anchors

    def line(self, line: list[Recomputation]) -> list[Recomputation]:
        """The cells of one table formula, settled. None of them when the units leave one open."""
        line = [self._turned(r) for r in line]
        if 2 * sum(map(agrees, line)) >= len(line):
            return line  # the cells vouch for the formula
        settled = [s for r in line if (s := self.settled(r))]
        return settled if len(settled) == len(line) else []

    def settled(self, r: Recomputation) -> Recomputation | None:
        """``r`` as the units and the axes of the report have it. None when that stays open.

        A graph of "V against I" names y first, and a model copies that order into slope(x, y).
        """
        one = self._in_unit(r)
        if (one and agrees(one)) or not _FIT.search(r.expr):
            return one
        other = _rewritten(r, _FIT.sub(r"\1(\3, \2)", r.expr))
        other = self._in_unit(other) if other else None
        # A fit is computed from the table in one step, so it gives every digit.
        same = other and consistent(other.value, compute(other.expr).value, other.place)
        return other if same else one

    def _in_unit(self, r: Recomputation) -> Recomputation | None:
        """``r`` with the power of ten that the units give it.

        None when it differs from the stated number by a power of ten and the units do not tell
        which of the two is right.
        """
        r = self._turned(r)
        computed = compute(r.expr)
        value, stated = computed.value, self._stated(r)
        # No unit explains numbers this far apart, and their ratio may not fit a float.
        if agrees(r) or not (value and 1e-99 < abs(r.value / value) < 1e99):
            return r
        ten = _TEN.search(r.expr) is not None
        possible = self._possible(computed, stated, ten)
        right = next((x for x in possible if agrees(r, x / value)), None)
        proven = next((x for x in possible if math.isclose(x, value, rel_tol=1e-6)), None)
        if right is not None:
            if proven is not None:
                # The report writes a number in two units, or the ten may count or convert.
                sure = ten or all(
                    any(_overlooks(model, report) for model in possible[proven])
                    for report in possible[right]
                )
                return r if sure else None
            # Without any unit there was nothing to go by.
            units = stated != {_ONE} or any(
                self._ways(x, False, ten, False) != {_ONE}
                for i, x in enumerate(computed.numbers)
                if x and i not in computed.factors
            )
            return scaled(r, right / value) if units else None
        if proven is not None:
            return r
        shift = round(math.log10(abs(r.value / value)))
        if shift and agrees(r, 10.0**shift):
            return None
        # The correction shown to the student should not carry a slip of the model.
        near = min(possible, key=lambda x: _decades(x, r.value), default=value)
        closer = _decades(near, r.value) + 1 <= _decades(value, r.value)
        return scaled(r, near / value) if closer else r

    def _turned(self, r: Recomputation) -> Recomputation:
        """``r`` with the angles in radians that the report writes in degrees.

        A model may leave that out, and then a right number looks like the slip of a calculator.
        """
        expr = r.expr
        for call in reversed([*_TURN.finditer(expr)]):
            start = end = call.end()
            depth = 1
            while depth:
                depth += {"(": 1, ")": -1}.get(expr[end], 0)
                end += 1
            angle = expr[start : end - 1]
            if self._in_degrees(angle):
                expr = f"{expr[:start]}radians({angle}){expr[end - 1 :]}"
        return r if expr == r.expr else _rewritten(r, expr) or r

    def _in_degrees(self, angle: str) -> bool:
        """The report writes the numbers of ``angle`` in degrees, and nothing converts them."""
        if _IN_RADIANS.search(angle):
            return False
        numbers = {x for x in compute(angle).numbers if x}
        degrees = {
            x
            for x in numbers
            for value, units in self._by_digits.get(mantissa(x), ())
            if math.isclose(value, x) and _is_degree(units)
        }
        return bool(degrees) and numbers - degrees <= PLAIN

    def _possible(self, computed: Computed, stated: set[Size], ten: bool) -> dict[float, list[Way]]:
        """The results that the units of the numbers allow, in a unit of ``stated``.

        Each comes with the sizes of the numbers that give it.
        """
        factors = computed.factors
        numbers = [(x, i in factors or x in (60, 3600)) for i, x in enumerate(computed.numbers)]
        # At first 2 is a power or a count, and 100 converts units. Only when nothing comes out that
        # way may they be the 2 cm and the 0.100 mol/L of the report.
        for measured in (False, True):
            ways = {n: self._ways(*n, ten, measured) for n in numbers if n[0]}
            if math.prod(map(len, ways.values())) > MAX_WAYS:
                return {}
            found = defaultdict[float, list[Way]](list)
            columns = [[numbers[i] for i in each] for each in computed.columns]
            for way in product(*ways.values()):
                sizes = {n: _ONE for n in numbers} | dict(zip(ways, way, strict=True))
                if any(len({sizes[n] for n in column if n[0]}) > 1 for column in columns):
                    continue
                with contextlib.suppress(ExprError):
                    si, *others = (
                        computed.again([n[0] * sizes[n][system] for n in numbers])
                        for system in range(3)
                    )
                    for unit, *same in stated:
                        if si and all(
                            math.isclose(si * a, b * unit, rel_tol=1e-6)
                            for a, b in zip(same, others, strict=True)
                        ):
                            found[float(f"{si / unit:.9g}")].append(way)
            if found:
                return found
        return {}

    def _ways(self, x: float, factor: bool, ten: bool, measured: bool) -> set[Size]:
        """What turns ``x`` of an expression into what the report means, for each unit it may have.

        A ``factor``, such as 1000 or 60, converts units, unless the report writes that number.
        ``measured`` says that a count or a factor may be any number with the same digits.
        """
        if not measured and not factor and x in PLAIN:
            return {_ONE}
        written = [(v, _unit(units)) for v, units in self._by_digits.get(mantissa(x), ())]
        ways = {
            _times(size, v / x)
            for v, size in written
            if size and (measured or not factor or math.isclose(v, x))
        }
        if factor:
            if ten if x == 10 else any(size is None and math.isclose(v, x) for v, size in written):
                ways.add(_ONE)
            return {_times(_ONE, 1 / x), *ways}
        for constant, unit in CONSTANTS.items():
            if not ways and mantissa(constant) == mantissa(x) and (size := _size(unit)):
                return {_ONE, _times(size, constant / x)}
        return ways or {_ONE}

    def _stated(self, r: Recomputation) -> set[Size]:
        """The unit of the result: the one written with it, or else the one that ``r`` names."""
        here = {
            size
            for value, units in self._written.get(r.anchor_id, ())
            if math.isclose(value, abs(r.value), rel_tol=1e-9) and (size := _unit(units))
        }
        if here or not r.unit:
            return here or {_ONE}
        named = _size(r.unit)
        return {named} if named else set()

    @cached_property
    def _written(self) -> dict[str, list[tuple[float, tuple[str, ...]]]]:
        """The numbers of each element and cell, each with the texts that may be its unit."""
        texts = self._anchors.texts
        below = {
            line: texts[after][0]
            for line, after in pairwise(self._anchors.line_ids)
            if not _NEXT.match(texts[after][0])
        }
        written = {
            i: [
                (abs(n.value), tuple(_units_after(n.after, below.get(i, ""))))
                for n in self._anchors.numbers(i)
            ]
            for i in self._anchors.texts
            if i not in self._anchors.tables
        }
        for table in self._anchors.tables.values():
            sheet = self._anchors.sheet(table)
            for r, row in enumerate(sheet.numbers):
                for c, number in enumerate(row):
                    if number is None:
                        continue
                    above = [sheet.label(i, c) for i in reversed(range(r))]
                    beside = [sheet.label(r, i) for i in reversed(range(c))]
                    heads = tuple(u for h in (*above, *beside) if (u := header_unit(h)))
                    cell = sheet.id_of(r, c)
                    written[cell] = [(value, (*own, *heads)) for value, own in written[cell]]
        return written

    @cached_property
    def _by_digits(self) -> dict[float, set[tuple[float, tuple[str, ...]]]]:
        """Every number of the report by its digits, as the power of ten may be another one."""
        found = defaultdict[float, set[tuple[float, tuple[str, ...]]]](set)
        for numbers in self._written.values():
            for number in numbers:
                found[mantissa(number[0])].add(number)
        return found
