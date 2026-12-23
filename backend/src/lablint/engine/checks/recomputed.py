"""Results recomputed straight from the numbers of the report (A-01, A-02, G-04).

The claim graph follows names and units, so it checks uncertainties and conclusions, but one
missing link hides a whole result from it. A recomputation needs no link: the model writes the
arithmetic on numbers of the report, and here it is computed and compared.

Both readings come from a model, so each one also guards the other: a number that one confirms is
not blamed because the other was misread.
"""

import contextlib
import math
import re
from collections import defaultdict
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, replace
from typing import Any

from lablint.engine import fingerprints as fp
from lablint.engine.arithmetic import (
    HALF_RANGE,
    PICKS,
    POPULATION,
    STATS,
    SWAPPED,
    Computed,
    compute,
)
from lablint.engine.checks import compare_step, make_flag, near, other_estimate
from lablint.engine.context import Context
from lablint.engine.expr import ExprError
from lablint.engine.flag import Flag, Reading
from lablint.engine.graph import Recomputation
from lablint.engine.rounding import (
    MARGIN,
    consistent,
    decimals_of,
    mantissa,
    round_decimals,
    trailing_zeros,
    written,
)

_POINT = re.compile(r"(?<=\d)\.(?!\d)")  # it marks a whole number that may have been rounded
# Checks that say a stated number is wrong. The others judge uncertainties and conclusions.
VALUE_CHECKS = {"A-01", "A-02", "D-02", "F-01", "G-04"}
# Powers of ten between the prefixes a lab uses, as in cm³ and m³.
UNIT_STEPS = 6
# A result further off than this, by no power of ten, points at a misread expression.
FAR = 3
# What a formula lacks or holds once too often when a whole column is wrong: ½, a diameter for a
# radius, 4/3, π, g, minutes for seconds, log for ln.
FACTORS = (2, 3, 4, 8, 4 / 3, math.pi, 2 * math.pi, 4 * math.pi, 9.8, 60, 3600, math.log(10))
_DIFFERENCE = re.compile(r"differ|selisih|beda", re.I)
_UNCERTAINTY = re.compile(r"uncertain|error|relati|ketidakpastian|ralat|galat|[Δδσ±]", re.I)


@dataclass(frozen=True)
class _Result:
    stated: Recomputation
    computed: Computed
    value: float
    margin: float  # the share of the value that rounding on the way may explain
    scale: float = 1.0  # what the computed value was multiplied by

    @property
    def right(self) -> bool:
        return self._near(self.value) or any(
            self._near(value * self.scale) for value in self.computed.rounded
        )

    def _near(self, value: float) -> bool:
        slack = self.computed.slack * self.scale + self.margin * abs(value)
        return consistent(self.stated.value, value, self.stated.place, slack)

    def is_at(self, value: float | None, anchor: str) -> bool:
        """The same number at the same place, or in a table and one of its cells."""
        return value == self.stated.value and near(anchor, self.stated.anchor_id)


def _result(stated: Recomputation, margin: float = MARGIN, times: float = 1.0) -> _Result:
    """The expression, multiplied by ``times`` and in the way that the report computed it."""
    computed = compute(stated.expr)
    result = _Result(stated, computed, computed.value * times, margin, times)
    if result.right:
        return result
    others = (replace(result, value=value * times) for value in _other_ways(stated, computed))
    return next((other for other in others if other.right), result)


def _other_ways(stated: Recomputation, computed: Computed) -> Iterator[float]:
    """The result as a right report may give it too.

    Uncertainties may be added up and not combined in quadrature. A difference in percent may be
    relative to either number or to their mean.
    """
    percent = stated.unit in ("%", "percent")
    if percent or _UNCERTAINTY.search(stated.label):
        with contextlib.suppress(ExprError):
            yield computed.again(linear=True)
    if percent and (computed.is_difference or _DIFFERENCE.search(stated.label)):
        yield from computed.relative_differences


def agrees(stated: Recomputation, times: float = 1.0) -> bool:
    """The expression, multiplied by ``times``, gives the stated number."""
    return _result(stated, times=times).right


def fitting(line: list[Recomputation]) -> list[Recomputation]:
    """What one formula says about the table cells it was filled into. Nothing when it was misread.

    Slips are rare, so a formula that gives fewer than half of its cells was read wrong. Not when
    the cells share a known mistake, as an SD computed with n or a missing ½: then the student
    used a wrong formula for all of them, which is one mistake and not one for every row.
    """
    results = [_result(stated) for stated in line]
    right = sum(r.right for r in results)
    if len(line) < 2 or 2 * right >= len(line):
        return line
    shared = defaultdict[str, list[Recomputation]](list)
    for r in results:
        if not r.right and (mistake := _mistake(r)):
            shared[mistake].append(r.stated)
    most = max(shared.values(), key=len, default=[])
    if len(most) < 2 or 2 * (right + len(most)) < len(line):
        return []
    others = [stated for stated in line if not any(stated is each for each in most[1:])]
    return [s.model_copy(update={"cells": len(most)}) if s is most[0] else s for s in others]


def _mistake(r: _Result) -> str | None:
    """The known mistake that gives the stated number, or the factor that the formula misses."""
    decision = fp.decide(r.stated.value, r.stated.place, _candidates(r))
    if code := decision.fingerprint.code:
        return f"{code} {decision.steps[0].get('factor', '')}"
    for factor in (*FACTORS, *(1 / f for f in FACTORS)):
        if replace(r, value=r.value * factor, scale=factor).right:
            return f"{factor:.3g}"
    return None


def merge(ctx: Context, found: list[Flag]) -> list[Flag]:
    """``found``, the flags of the claim graph, joined with those of the recomputed results."""
    results = _results(ctx, found)
    right = [r for r in results if r.right]
    kept = [
        f
        for f in found
        if not (
            f.check in VALUE_CHECKS
            and not _on_uncertainty(ctx, f)
            and any(
                r.is_at(f.reported.value if f.reported else None, f.anchor.id)
                # A named mistake reproduces the number, which no misread column does by chance.
                and (not _named(f) or other_estimate(r.stated.label))
                for r in right
            )
        )
    ]
    for r in results:
        cleared = any(r.is_at(value, anchor) for value, anchor in ctx.confirmed)
        if r.right or (cleared and not r.stated.method):
            continue
        flag = _flag(r)
        if flag is None:
            continue
        same = next(
            (
                f
                for f in kept
                if f.check in VALUE_CHECKS and f.reported and r.is_at(f.reported.value, f.anchor.id)
            ),
            None,
        )
        if same is None:
            kept.append(flag)
        elif not (_named(same) or _gives(same, r.value)) and (
            r.stated.method or _distance(flag) < _distance(same)
        ):
            kept[kept.index(same)] = flag
    for r in right:
        if not any(r.is_at(value, anchor) for value, anchor in ctx.confirmed):
            ctx.confirm(r.stated, r.value)
    return kept


def _on_uncertainty(ctx: Context, flag: Flag) -> bool:
    """A fit whose value the graph confirms is flagged for its uncertainty."""
    value = flag.reported.value if flag.reported else None
    return flag.check == "F-01" and (value, flag.anchor.id) in ctx.confirmed


def _gives(flag: Flag, value: float) -> bool:
    """The flag already shows ``value`` as the correction, rounded in its own way."""
    shown = flag.expected.value if flag.expected else None
    if not shown:  # none, or 0, which does not say to how many decimals
        return False
    return consistent(shown, value, decimals_of(shown) or -trailing_zeros(shown))


def _named(flag: Flag) -> bool:
    """The flag says by which mistake the student got the number."""
    likely = flag.fingerprint is not None and flag.fingerprint.confidence == "likely"
    return likely or flag.explanation_key == "G-04.ratio"


def doubtful(flags: list[Flag]) -> list[Flag]:
    """The flags on a stated number that a wrong formula of the model may have caused.

    A named mistake gives the very number of the student, so it leaves no doubt. Only a power of
    ten also comes out when the model forgets a conversion.
    """
    return [
        f
        for f in flags
        if f.check in VALUE_CHECKS
        and f.severity != "info"
        and (not _named(f) or (f.fingerprint and f.fingerprint.code == "M-05"))
    ]


def correction(flag: Flag) -> float | None:
    """The recomputed number of ``flag``, before it was rounded for the reader."""
    for step in flag.trace:
        if step.get("step") == "compare":
            return float(step["computed"])
        if step.get("step") == "result":
            return float(step["value"])
    return flag.expected.value if flag.expected else None


def _results(ctx: Context, found: list[Flag]) -> list[_Result]:
    results = []
    for stated in ctx.graph.recomputations:
        with contextlib.suppress(ExprError):
            results.append(_result(stated, _margin(ctx, compute(stated.expr))))
    wrong = defaultdict[float, list[tuple[float, str, float]]](list)
    for f in found:
        value, right = f.reported.value if f.reported else None, correction(f)
        if f.check in VALUE_CHECKS and value and right is not None:
            wrong[mantissa(value)].append((value, f.anchor.id, right))
    for r in results:
        if not r.right and r.stated.value:
            wrong[mantissa(r.stated.value)].append((r.stated.value, r.stated.anchor_id, r.value))
    return [r if r.right else _carried(r, wrong) for r in results]


def _margin(ctx: Context, computed: Computed) -> float:
    if computed.statistic is None or computed.statistic[0] in PICKS:
        return MARGIN
    stat, columns = computed.statistic
    names = [name for cells in columns if (name := ctx.column_of(cells))]
    if len(names) < len(columns):
        return MARGIN  # numbers the graph does not know: they may be results that were rounded
    value = STATS[stat](*columns)
    return ctx.hidden(stat, *names) / abs(value) if value else 0.0


def _carried(r: _Result, wrong: Mapping[float, list[tuple[float, str, float]]]) -> _Result:
    """``r`` with the wrong results among its inputs put right, when that explains it.

    A result can be right although the number before it was copied wrong. ``wrong`` holds what
    was written, where, and what it should be, by the digits that were written, in whatever power
    of ten they are used.
    """
    numbers = list(r.computed.numbers)
    for i, x in enumerate(r.computed.numbers):
        for value, anchor, right in wrong.get(mantissa(x), ()):
            if not r.is_at(value, anchor):
                numbers[i] = x * right / value
    try:
        other = replace(r, value=r.computed.again(numbers))
    except ExprError:
        return r
    return other if other.right else r


def _decades(a: float, b: float) -> float:
    """How many powers of ten lie between two numbers."""
    return abs(math.log10(abs(a)) - math.log10(abs(b)))


def _distance(flag: Flag) -> float:
    a = flag.reported.value if flag.reported else None
    b = flag.expected.value if flag.expected else None
    return _decades(a, b) if a and b else math.inf


def _check(r: _Result) -> str:
    stated, expr = r.stated, r.stated.expr.replace(" ", "")
    if r.computed.statistic and r.computed.statistic[0] in ("slope", "intercept"):
        return "F-01"
    if expr.startswith(("mean([", "sd([", "se([")):
        return "A-01"
    if stated.unit in ("%", "percent") and "abs(" in expr and "100" in expr:
        return "G-04"
    return "A-02"


def _flag(r: _Result) -> Flag | None:
    """What is wrong with the stated number. None when the expression cannot belong to it."""
    stated, value = r.stated, r.value
    left_out = _left_out(r)
    decision = None
    if left_out is None:
        decision = fp.decide(stated.value, stated.place, _candidates(r))
    code = decision.fingerprint.code if decision else None
    if code is None:
        value = _nearer(r)
        if left_out is None and value and stated.value and _decades(value, stated.value) > FAR:
            return None
    digits = max(2, written(stated.value, stated.source_text).sig_figs)
    place = digits - 1 - math.floor(math.log10(abs(value))) if value else stated.place
    trace: list[dict[str, Any]] = [
        {"step": "formula", "target": stated.label, "expr": _POINT.sub("", stated.expr)},
        {"step": "evaluate", "result": fp.sig(value), "unit": stated.unit},
        compare_step(stated.value, value, stated.place),
    ]
    severity = "error"
    if left_out is not None:
        trace.append({"step": "without", "reading": left_out})
        severity = "info"
    elif code == "M-05" or (code is None and stated.cells > 1 and not stated.method):
        # The units of the numbers are not known here, so the slip may be in the expression. One
        # expression against a whole column may be wrong as well, unless two readers have it.
        severity = "warning"
    if stated.cells > 1:
        trace.append({"step": "line", "n": stated.cells})
    flag = make_flag(
        _check(r),
        severity,
        stated,
        quantity=stated.label,
        reported=Reading(value=stated.value, unit=stated.unit),
        expected=Reading(value=float(round_decimals(value, place)), unit=stated.unit),
        trace=trace,
        decision=decision,
        key=(stated.value, stated.expr),
    )
    kind = "without" if left_out is not None else None
    if stated.method and not kind:
        stat = r.computed.statistic
        kind = "other" if r.computed.is_number or stat and stat[0] in PICKS else "method"
    if _named(flag):
        kind = code
    flag.explanation_key = f"recomputed.{kind}" if kind else "recomputed"
    return flag


def _nearer(r: _Result) -> float:
    """The value, or the one without the unit conversion when that is much nearer.

    The model writes the conversion and may write one too many, as a factor 1000 for a density
    the report gives in g/cm³. The correction shown to the student should not carry that slip.
    Two readers do not both add one: then the report itself forgot to convert.
    """
    if r.stated.method:
        return r.value
    factors = r.computed.factors
    try:
        bare = r.computed.again(
            [1.0 if i in factors else x for i, x in enumerate(r.computed.numbers)]
        )
    except ExprError:
        return r.value
    if not (bare and r.value and r.stated.value) or _decades(r.value, bare) > UNIT_STEPS:
        return r.value
    off, off_bare = _decades(r.value, r.stated.value), _decades(bare, r.stated.value)
    return bare if off_bare + 1 < off else r.value


def _left_out(r: _Result) -> float | None:
    """The one reading without which the average is what the student wrote."""
    readings, stated = r.computed.average_of, r.stated
    if len(readings) < 3:
        return None
    if min(readings) < 0:
        unsigned = math.fsum(map(abs, readings)) / len(readings)
        if consistent(stated.value, unsigned, stated.place):
            return None  # the student left out the minus signs
    for v in readings:
        if consistent(stated.value, (sum(readings) - v) / (len(readings) - 1), stated.place):
            return v
    return None


def _candidates(r: _Result) -> list[fp.Candidate]:
    """The number each known mistake would give (PRD 10.4)."""
    unit = (r.stated.unit or "").strip()
    out = fp.scaled(r.value, unit not in ("", "%", "percent"))
    for code, stats in (("M-03", SWAPPED), ("M-04", POPULATION), ("M-10", HALF_RANGE)):
        with contextlib.suppress(ExprError):
            other = r.computed.again(stats=stats)
            if other != r.computed.value:
                out.append(fp.Candidate(code, other))
    if r.computed.has_angles:
        for turn in (math.radians(1), math.degrees(1)):
            with contextlib.suppress(ExprError):
                out.append(fp.Candidate("M-11", r.computed.again(turn=turn)))
    return out
