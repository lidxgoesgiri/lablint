"""The second reading: a number that looks wrong, recomputed by a reader who cannot see it.

The arithmetic that a result is checked with comes from a model, and a wrong formula blames a
right number. So before the report gets the blame, the number is replaced by a mark, and the
model writes once more how the number at the mark is computed. It cannot work towards a number
that it does not see. When its arithmetic gives the number, the first formula was wrong. When it
gives a third number, nobody knows which formula is right, and the first one blames nobody.

A number of the method reading is hidden together with the arithmetic of the report, which the
second reader would only copy. It is blamed when both readers come to the same other number.
"""

import re
from bisect import bisect_left
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field, replace

from lablint.engine.arithmetic import compute
from lablint.engine.checks.recomputed import agrees
from lablint.engine.expr import ExprError
from lablint.engine.flag import Flag
from lablint.engine.graph import MAX_RECOMPUTATIONS, ClaimGraph, Recomputation
from lablint.extraction.measured import PLAIN, Measured, _size
from lablint.extraction.schema import LLMOutput, LLMRecomputation, SecondReading
from lablint.extraction.validators import (
    _NUMBER,
    _Anchors,
    _close,
    _folded,
    _minus_before,
    _recomputation,
)
from lablint.ingestion.document_model import DocumentModel, Table

# Two corrections are the same when they lie this much closer together than to the stated number.
SAME = 0.1
_EQUALS = re.compile(r"[=≈]\s*$")
_TOKEN = re.compile(r"\d+(?:[.,]\d+)*|π|[^\W\dπ_]+|\S")
_POWER = re.compile(r"(?:\^[-+]?|[^\W\dπ_])$")  # before the 2 of v^2, s^-2 and cm2
_CALLS = {"sqrt", "sin", "cos", "tan", "ln", "log", "exp"}


@dataclass(frozen=True)
class Asked:
    """A number that is hidden from the second reader."""

    label: str
    value: float
    unit: str | None
    anchor_id: str
    source_text: str  # the number as the report writes it
    correction: float | None = None  # what the first reading says it should be
    methods: list[Recomputation] = field(default_factory=list)  # what the method reading says


def _spans(anchors: _Anchors, place: str, value: float) -> list[tuple[int, int]]:
    """Where the text at ``place`` says ``value``."""
    plain, at = _folded(anchors.texts[place][0])
    spans = []
    for m in _NUMBER.finditer(plain):
        minus = _minus_before(plain, m.start()) if value < 0 and not m["sign"] else None
        start, size = (minus.start(), -value) if minus else (m.start(), value)
        numbers = anchors.read(place, m[0], anchors.unsettled)
        if any(_close(n.value, size) and not n.ambiguous for n in numbers):
            spans.append((at[start], at[m.end() - 1] + 1))
    return spans


def _working(plain: str, end: int) -> int:
    """Where the arithmetic before the result at ``end`` begins: the 12 of T = 12 * √318 = 214.

    A formula in symbols names the quantity, so it is no part of that.
    """
    while equals := _EQUALS.search(plain[:end]):
        start, after, depth = end, "", 0
        for token in reversed(list(_TOKEN.finditer(plain, 0, equals.start()))):
            text, before = token[0], plain[: token.start()]
            if text[0].isdigit():
                if not _POWER.search(before):
                    start = token.start()
            elif text == ")":
                depth += 1
            elif text == "(" and depth:
                start, depth = token.start(), depth - 1
            elif text in ("√", "π", "|") or (text in _CALLS and after == "("):
                start = token.start()
            elif text.isalpha() and text not in "xX":
                is_unit = _size(text) or before.rstrip()[-1:].isdigit()
                if not is_unit or after == "(" or after[:1].isdigit():
                    break
            elif text not in "+-*/^%°xX" and not (text in ".:" and before.endswith(" ")):
                break
            after = text
        if start == end:
            break
        end = start
    return end


def _with_working(text: str, start: int, end: int) -> tuple[int, int]:
    plain, at = _folded(text)
    return at[_working(plain, bisect_left(at, start))], end


def _correction(flag: Flag) -> float | None:
    """The recomputed number of ``flag``, before it was rounded for the reader."""
    for step in flag.trace:
        if step.get("step") == "compare":
            return float(step["computed"])
    return flag.expected.value if flag.expected else None


def hide(
    doc: DocumentModel, flags: list[Flag], proposals: Sequence[Recomputation] = ()
) -> tuple[DocumentModel, list[Asked]]:
    """``doc`` with ``[?1]``, ``[?2]`` in place of the numbers of ``flags``, and those numbers.

    A number of ``proposals`` takes the arithmetic of the report before it along, unless the
    proposal only repeats the correction of the flag. A number that the text only repeats is asked
    about in its first place.
    A number that the table of its flag holds in several cells is left alone: nothing tells which
    of them is meant.
    shortcut: a number that a PDF line cuts from its power of ten is left alone as well, have the
    reader keep the two together when a real report trips over it.
    """
    anchors = _Anchors(doc)
    asked: dict[tuple[str, float], Asked] = {}
    for flag in flags:
        value = flag.reported.value if flag.reported else None
        table = anchors.tables.get(flag.anchor.id)
        places = [c.id for row in table.rows for c in row] if table else [flag.anchor.id]
        if value is None or not set(places) <= anchors.texts.keys():
            continue
        found = [(place, spans) for place in places if (spans := _spans(anchors, place, value))]
        if len(found) != 1 or (found[0][0], value) in asked:
            continue
        place, spans = found[0]
        start, end = spans[0]
        asked[place, value] = Asked(
            label=flag.quantity or "Result",
            value=value,
            unit=flag.reported.unit if flag.reported else None,
            anchor_id=place,
            source_text=anchors.texts[place][0][start:end],
            correction=_correction(flag),
        )
    blamed = defaultdict[tuple[str, float], list[Recomputation]](list)
    for r in proposals:
        blamed[r.anchor_id, r.value].append(r)
    for at, methods in blamed.items():
        if at in asked:
            first = asked[at].correction
            if first is None or not any(_same(r, first) for r in methods):
                asked[at] = replace(asked[at], methods=methods)
        elif not _is_repeated(at, asked) and _spans(anchors, *at):
            r = methods[0]
            asked[at] = Asked(r.label, r.value, r.unit, r.anchor_id, r.source_text, methods=methods)
    marks = defaultdict[str, list[tuple[int, int, str]]](list)
    for mark, a in enumerate(asked.values(), 1):
        for span in _spans(anchors, a.anchor_id, a.value):
            whole = _with_working(anchors.texts[a.anchor_id][0], *span) if a.methods else span
            marks[a.anchor_id].append((*whole, f"[?{mark}]"))
    hidden = doc.model_copy(deep=True)
    for el in hidden.elements:
        for part in [c for row in el.rows for c in row] if isinstance(el, Table) else [el]:
            text, done = "", 0
            for start, end, name in sorted(marks[part.id], key=lambda m: (m[0], -m[1])):
                if start >= done:  # else it is part of arithmetic that is hidden already
                    text, done = text + part.text[done:start] + name, end
            part.text = text + part.text[done:]
    return hidden, list(asked.values())


def _is_repeated(at: tuple[str, float], asked: Iterable[tuple[str, float]]) -> bool:
    """Equal cells of one table are two results, and a number such as 5 is in many places."""
    return at[1] not in PLAIN and any(
        value == at[1] and place.split(":")[0] != at[0].split(":")[0] for place, value in asked
    )


def as_output(asked: list[Asked], reading: SecondReading) -> LLMOutput:
    """The answers as a reading of the report that only recomputes, which the cache can hold."""
    answers = {a.mark: a.expr for a in reversed(reading.answers) if a.expr}
    recomputations = [
        LLMRecomputation(
            label=a.label,
            value=a.value,
            unit=a.unit,
            expr=answers[mark],
            anchor_id=a.anchor_id,
            source_text=a.source_text,
        )
        for mark, a in enumerate(asked, 1)
        if mark in answers
    ]
    return LLMOutput(
        quantities=[], formulas=[], claims=[], statements=[], recomputations=recomputations
    )


def settled(
    doc: DocumentModel, graph: ClaimGraph, asked: list[Asked], output: LLMOutput
) -> ClaimGraph:
    """``graph`` with the numbers of ``asked`` judged by both readings."""
    anchors = _Anchors(doc)
    written, measured = anchors.written(), Measured(anchors)
    questions = {(a.anchor_id, a.value): a for a in asked}
    kept = {(r.anchor_id, r.value): r for r in graph.recomputations}
    for raw in output.recomputations:
        second = _recomputation(raw, anchors, written, set())
        second = measured.settled(second) if second else None
        at = (second or raw).anchor_id, raw.value
        question = questions.get(at)
        # The number of a row, such as 2, is no arithmetic, yet it says which row is meant.
        blamed = [
            r
            for r in (question.methods if question else [])
            if any(_same(second or raw, value) for value in _ways(r.expr))
        ]
        if second and agrees(second):
            kept[at] = second
        elif blamed:
            kept[at] = blamed[0]
        elif second and at in kept and not _same(second, question.correction if question else None):
            del kept[at]
    recomputations = _joined(graph, list(kept.values()))[-MAX_RECOMPUTATIONS:]
    return graph.model_copy(update={"recomputations": recomputations})


def _joined(graph: ClaimGraph, found: list[Recomputation]) -> list[Recomputation]:
    """``found`` with one entry for the cells of a row or a column that share a wrong formula."""
    first = {(r.anchor_id, r.value) for r in graph.recomputations}
    joined: list[Recomputation] = []
    for r in found:
        same = next((i for i, one in enumerate(joined) if r.method and _shared(one, r, first)), -1)
        if same < 0:
            joined.append(r)
        elif joined[same].method:
            cells = joined[same].cells + 1
            joined[same] = joined[same].model_copy(update={"cells": cells})
    return joined


def _shared(one: Recomputation, r: Recomputation, first: set[tuple[str, float]]) -> bool:
    """``r`` is another cell with the mistake of ``one``."""
    (table, *cell), (its_table, *its_cell) = one.anchor_id.split(":"), r.anchor_id.split(":")
    if table != its_table or not any(a == b for a, b in zip(cell, its_cell, strict=False)):
        return False
    if one.method:
        return _NUMBER.sub("0", one.expr) == _NUMBER.sub("0", r.expr)
    # The first reading names one cell for all of them and drops the others.
    return one.cells > 1 and (r.anchor_id, r.value) not in first


def _same(second: Recomputation | LLMRecomputation, correction: float | None) -> bool:
    if correction is None:
        return True
    try:
        near = compute(second.expr).slack + SAME * abs(correction - second.value)
        return any(abs(value - correction) <= near for value in _ways(second.expr))
    except ExprError:
        return False


def _ways(expr: str) -> list[float]:
    """What ``expr`` gives, also with uncertainties added up and not combined in quadrature."""
    computed = compute(expr)
    return [computed.value, computed.again(linear=True)]
