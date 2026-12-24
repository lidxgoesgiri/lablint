"""Arithmetic on the numbers of a report, such as ``0.100 * 23.47 / 1000``. No names.

A model writes the expression, so it is data: it goes through the formula grammar (expr), never
through eval. Added to that grammar are ``**``, ``radians`` and lists for the statistics and the
line fit of a data column. The result is computed with floats, step by step along the parse
tree, so no expression can keep the engine busy.
"""

import contextlib
import math
import re
from collections.abc import Callable, Mapping, Sequence
from functools import cached_property, lru_cache, partial

from lark import Lark, Token, Tree
from lark.exceptions import LarkError

from lablint.engine.expr import ExprError
from lablint.engine.expr.parser import GRAMMAR, depth
from lablint.engine.rounding import decimals_of, round_decimals

MAX_LENGTH = 1500
MAX_DEPTH = 60
MAX_NUMBERS = 300

_GRAMMAR = (
    GRAMMAR.replace('atom "^" unary', 'atom ("^" | "**") unary').replace(
        '| "(" sum ")"\n', '| "(" sum ")"\n    | NAME "(" list ("," list)? ")" -> stat\n'
    )
    + 'list: "[" sum ("," sum)* "]"\n'
)
_PARSER = Lark(_GRAMMAR, parser="lalr", maybe_placeholders=False)

# 1000, 0.01 or 1e-3: a factor between units. 0.100 is a measured value.
_FACTOR = re.compile(r"10+|0?\.0*1|1e[+-]?\d+", re.I)

Column = Sequence[float]
Stat = Callable[..., float]

_TRIG: Mapping[str, Callable[[float], float]] = {
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
}
_INVERSE: Mapping[str, Callable[[float], float]] = {
    "asin": math.asin,
    "acos": math.acos,
    "atan": math.atan,
}
_FUNCTIONS: Mapping[str, Callable[[float], float]] = {
    "sqrt": math.sqrt,
    "ln": math.log,
    "log10": math.log10,
    "exp": math.exp,
    "abs": abs,
    "radians": math.radians,
}


def _mean(x: Column) -> float:
    return math.fsum(x) / len(x)


def _sd(x: Column, ddof: int = 1) -> float:
    if len(x) <= ddof:
        raise ExprError("sd needs at least two numbers")
    mean = _mean(x)
    return math.sqrt(math.fsum((v - mean) ** 2 for v in x) / (len(x) - ddof))


def _se(x: Column, ddof: int = 1) -> float:
    return _sd(x, ddof) / math.sqrt(len(x))


def _slope(x: Column, y: Column) -> float:
    if len(x) != len(y) or len(x) < 2:
        raise ExprError("a fit needs two columns of the same length")
    mx, my = _mean(x), _mean(y)
    sxy = math.fsum((a - mx) * (b - my) for a, b in zip(x, y, strict=True))
    return sxy / math.fsum((a - mx) ** 2 for a in x)


def _intercept(x: Column, y: Column) -> float:
    return _mean(y) - _slope(x, y) * _mean(x)


def _at(pick: Callable[[Column], float], x: Column, y: Column) -> float:
    """The entry of ``x`` in the row where ``y`` is highest or lowest."""
    if len(x) != len(y) or list(y).count(pick(y)) != 1:
        raise ExprError("the lists do not point at one row")
    return x[list(y).index(pick(y))]


# These pick a number that is written in the report, so no digit of it is hidden.
PICKS: Mapping[str, Stat] = {
    "max": max,
    "min": min,
    "at_max": partial(_at, max),
    "at_min": partial(_at, min),
}
STATS: Mapping[str, Stat] = {
    "mean": _mean,
    "sum": math.fsum,
    "sd": _sd,
    "se": _se,
    "slope": _slope,
    "intercept": _intercept,
    **PICKS,
}
_PAIRS = {"slope", "intercept", "at_max", "at_min"}
# The same expression with a known mistake in it (PRD 10.4).
POPULATION = {**STATS, "sd": lambda x: _sd(x, 0), "se": lambda x: _se(x, 0)}
SWAPPED = {**STATS, "sd": _se, "se": _sd}
HALF_RANGE = {**STATS, "sd": lambda x: (max(x) - min(x)) / 2}


def _as_read(stat: Stat) -> Stat:
    """``stat`` rounded to the decimals of its readings."""
    return lambda x: float(round_decimals(stat(x), max(map(decimals_of, x))))


def _figures(n: int, stat: Stat) -> Stat:
    return lambda x: float(f"{stat(x):.{n - 1}e}")


# The ways a report rounds a statistic before it goes on with it.
_ROUNDED = [
    {**STATS, "mean": _as_read(_mean), "sd": spread(_sd), "se": spread(_se)}
    for spread in (_as_read, partial(_figures, 1), partial(_figures, 2))
]


class Computed:
    """An expression and its value. ``again`` computes it with something in it changed."""

    def __init__(self, tree: Tree[Token]) -> None:
        self._tree = tree
        self._tokens = sorted(tree.scan_values(_is_number), key=lambda t: t.start_pos or 0)
        self._index = {t.start_pos: i for i, t in enumerate(self._tokens)}
        # every number of the expression, as written
        self.numbers = tuple(float(t) for t in self._tokens)
        self.value = self.again()

    def again(
        self,
        numbers: Sequence[float] | None = None,
        *,
        stats: Mapping[str, Stat] = STATS,
        turn: float = 1.0,
        linear: bool = False,
    ) -> float:
        """The value with other ``numbers`` or ``stats``, or with every angle times ``turn``.

        ``linear`` adds up what the expression adds in quadrature.
        """

        inputs = self.numbers if numbers is None else numbers

        def walk(node: Tree[Token] | Token) -> float:
            assert isinstance(node, Tree)  # every token is read by the branch that holds it
            first, *rest = node.children
            match node.data:
                case "number":
                    assert isinstance(first, Token)
                    return inputs[self._index[first.start_pos]]
                case "name":
                    if first != "pi":
                        raise ExprError(f"not a number of the report: {first}")
                    return math.pi
                case "call":
                    if linear and first == "sqrt" and (terms := _squared(rest[0])):
                        return math.fsum(abs(walk(term)) for term in terms)
                    x = walk(rest[0])
                    if first in _TRIG:
                        return _TRIG[str(first)](x * turn)
                    if first in _INVERSE:
                        return _INVERSE[str(first)](x) / turn
                    if first not in _FUNCTIONS:
                        raise ExprError(f"function not allowed: {first}")
                    return _FUNCTIONS[str(first)](x)
                case "stat":
                    if first not in stats:
                        raise ExprError(f"function not allowed: {first}")
                    if len(rest) != (2 if first in _PAIRS else 1):
                        raise ExprError(f"{first} takes another number of lists")
                    lists = [each.children for each in rest if isinstance(each, Tree)]
                    return stats[str(first)](*([walk(item) for item in each] for each in lists))
                case "neg":
                    return -walk(first)
                case "add":
                    return walk(first) + walk(rest[0])
                case "sub":
                    return walk(first) - walk(rest[0])
                case "mul":
                    return walk(first) * walk(rest[0])
                case "div":
                    return walk(first) / walk(rest[0])
                case _:
                    return math.pow(walk(first), walk(rest[0]))

        try:
            value = walk(self._tree)
        except ExprError:
            raise
        except (ArithmeticError, ValueError) as exc:
            raise ExprError(f"cannot be computed: {exc}") from exc
        if not math.isfinite(value):
            raise ExprError("result is not a finite number")
        return value

    @cached_property
    def slack(self) -> float:
        """How far the rounding of the written inputs can move the value."""
        readings = {
            t.start_pos
            for each in self._tree.find_data("list")
            for item in map(_unconverted, each.children)
            if isinstance(item, Tree) and item.data == "number"
            for t in item.children
            if isinstance(t, Token)
        }
        slack = 0.0
        for i, token in enumerate(self._tokens):
            mantissa, _, exponent = token.lower().partition("e")
            _, point, decimals = mantissa.partition(".")
            # A whole number is a count, a power or a factor, 0.001 is a factor too, 0.5 is one
            # half, and a reading in a list is the data itself. Any other number may have been
            # rounded before the student went on with it, also a whole one with its point: 24.
            if not point or token == "0.5" or token.start_pos in readings:
                continue
            if _FACTOR.fullmatch(token):
                continue
            moved = list(self.numbers)
            with contextlib.suppress(ExprError, OverflowError):  # the power of 0.0e400
                moved[i] += 0.5 * 10.0 ** (int(exponent or 0) - len(decimals))
                slack += abs(self.again(moved) - self.value)
        return slack

    @cached_property
    def rounded(self) -> list[float]:
        """The values when a statistic in the expression was rounded before it was used."""
        if self.statistic or not any(self._tree.find_data("stat")):
            return []
        values = []
        for stats in _ROUNDED:
            with contextlib.suppress(ExprError):
                values.append(self.again(stats=stats))
        return values

    @property
    def is_difference(self) -> bool:
        """The whole expression is ``a - b`` or ``abs(a - b)``."""
        node: Tree[Token] | Token = self._tree
        if self._tree.data == "call" and self._tree.children[0] == "abs":
            node = self._tree.children[1]
        return isinstance(node, Tree) and node.data == "sub"

    @property
    def relative_differences(self) -> list[float]:
        """The one difference in the expression, in percent of either number and of their mean."""
        found = list(self._tree.find_data("sub"))
        if len(found) != 1:
            return []
        a, b = (Computed(x).value for x in found[0].children if isinstance(x, Tree))
        size = math.copysign(abs(a - b) * 100, self.value)
        return [size / abs(x) for x in (a, b, (a + b) / 2) if x]

    @property
    def factors(self) -> set[int]:
        """Which of the numbers are powers of ten, and so may convert between units."""
        return {i for i, t in enumerate(self._tokens) if _FACTOR.fullmatch(t)}

    @property
    def columns(self) -> list[list[int]]:
        """Which of the numbers are the cells of one column, and so have one unit.

        The terms of a sum may be different things.
        """
        return [
            [
                self._index[t.start_pos]
                for cell in map(_unconverted, column.children)
                if isinstance(cell, Tree) and _written(cell) is not None
                for t in cell.scan_values(_is_number)
            ]
            for stat in self._tree.find_data("stat")
            if stat.children[0] != "sum"
            for column in stat.children[1:]
            if isinstance(column, Tree)
        ]

    @property
    def average_of(self) -> tuple[float, ...]:
        """The readings with their signs, when the expression is one plain average."""
        if self.statistic is None or self._tree.data != "stat" or self.statistic[0] != "mean":
            return ()
        [readings] = self.statistic[1]
        return tuple(readings)

    @property
    def statistic(self) -> tuple[str, list[list[float]]] | None:
        """Name and columns, when the expression is one statistic of written numbers.

        At most a conversion of units comes with it, so nothing was rounded on the way. The
        columns hold the numbers as written, also when the conversion stands in the list.
        """
        node = _unconverted(self._tree)
        if not (isinstance(node, Tree) and node.data == "stat"):
            return None
        name, *lists = node.children
        columns = [
            [_written(_unconverted(x)) for x in each.children]
            for each in lists
            if isinstance(each, Tree)
        ]
        plain = [[x for x in each if x is not None] for each in columns]
        return (str(name), plain) if plain == columns else None

    @property
    def is_number(self) -> bool:
        """The whole expression is one number as written."""
        return _written(self._tree) is not None

    @property
    def has_angles(self) -> bool:
        called = {node.children[0] for node in self._tree.find_data("call")}
        return bool(called & {*_TRIG, *_INVERSE})


def _is_number(token: object) -> bool:
    return isinstance(token, Token) and token.type == "NUMBER"


def _written(node: object) -> float | None:
    """The number, when ``node`` is one as written, with its sign."""
    if not isinstance(node, Tree) or node.data not in ("number", "neg"):
        return None
    [inner] = node.children
    if node.data == "neg":
        x = _written(inner)
        return None if x is None else -x
    return float(str(inner))


def _squared(node: object) -> list[Tree[Token] | Token]:
    """What is squared in a sum of squares. Nothing when ``node`` is anything else."""
    if not isinstance(node, Tree) or node.data not in ("add", "pow"):
        return []
    left, right = node.children
    if node.data == "pow":
        return [left] if _written(right) == 2 else []
    a, b = _squared(left), _squared(right)
    return [*a, *b] if a and b else []


def _unconverted(node: Tree[Token] | Token) -> Tree[Token] | Token:
    """``node`` without the conversion of units around it: ``10.0`` of ``10.0/1000``."""
    while isinstance(node, Tree) and node.data in ("mul", "div"):
        left, right = node.children
        if _is_conversion(right):
            node = left
        elif node.data == "mul" and _is_conversion(left):
            node = right
        else:
            break
    return node


def _is_conversion(node: object) -> bool:
    if not isinstance(node, Tree) or node.data != "number":
        return False
    return _FACTOR.fullmatch(str(node.children[0])) is not None


@lru_cache(maxsize=512)
def compute(text: str) -> Computed:
    """Compute ``text``. Raises ExprError for anything but arithmetic on written numbers."""
    if len(text) > MAX_LENGTH:
        raise ExprError(f"expression longer than {MAX_LENGTH} characters")
    try:
        tree = _PARSER.parse(text)
    except LarkError as exc:
        raise ExprError(f"invalid expression: {text!r}") from exc
    if depth(tree) > MAX_DEPTH:
        raise ExprError("expression nested too deeply")
    if sum(1 for _ in tree.scan_values(_is_number)) > MAX_NUMBERS:
        raise ExprError(f"more than {MAX_NUMBERS} numbers")
    return Computed(tree)
