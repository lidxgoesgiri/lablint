"""The second reading: a number that looks wrong, recomputed by a reader who cannot see it.

The arithmetic that a result is checked with comes from a model, and a wrong formula blames a
right number. So before the report gets the blame, the number is replaced by a mark, and the
model writes once more how the number at the mark is computed. It cannot work towards a number
that it does not see. When its arithmetic gives the number, the first formula was wrong. When it
gives a third number, nobody knows which formula is right, and the first one blames nobody.
"""

from collections import defaultdict
from dataclasses import dataclass

from lablint.engine.arithmetic import compute
from lablint.engine.checks.recomputed import agrees
from lablint.engine.flag import Flag
from lablint.engine.graph import MAX_RECOMPUTATIONS, ClaimGraph, Recomputation
from lablint.extraction.measured import Measured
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


@dataclass(frozen=True)
class Asked:
    """A number that is hidden from the second reader."""

    label: str
    value: float
    unit: str | None
    correction: float | None  # what the first reading says it should be
    anchor_id: str
    source_text: str  # the number as the report writes it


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


def _correction(flag: Flag) -> float | None:
    """The recomputed number of ``flag``, before it was rounded for the reader."""
    for step in flag.trace:
        if step.get("step") == "compare":
            return float(step["computed"])
    return flag.expected.value if flag.expected else None


def hide(doc: DocumentModel, flags: list[Flag]) -> tuple[DocumentModel, list[Asked]]:
    """``doc`` with ``[?1]``, ``[?2]`` in place of the numbers of ``flags``, and those numbers.

    A number that the table of its flag holds in several cells is left alone: nothing tells which
    of them is meant.
    shortcut: a number that a PDF line cuts from its power of ten is left alone as well, have the
    reader keep the two together when a real report trips over it.
    """
    anchors = _Anchors(doc)
    asked: dict[tuple[str, float], Asked] = {}
    marks = defaultdict[str, list[tuple[int, int, str]]](list)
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
            correction=_correction(flag),
            anchor_id=place,
            source_text=anchors.texts[place][0][start:end],
        )
        marks[place] += [(*span, f"[?{len(asked)}]") for span in spans]
    hidden = doc.model_copy(deep=True)
    for el in hidden.elements:
        for part in [c for row in el.rows for c in row] if isinstance(el, Table) else [el]:
            for start, end, mark in sorted(marks[part.id], reverse=True):
                part.text = part.text[:start] + mark + part.text[end:]
    return hidden, list(asked.values())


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
    corrections = {(a.anchor_id, a.value): a.correction for a in asked}
    kept = {(r.anchor_id, r.value): r for r in graph.recomputations}
    for raw in output.recomputations:
        second = _recomputation(raw, anchors, written, set())
        second = measured.settled(second) if second else None
        if second is None:
            continue
        at = second.anchor_id, second.value
        if agrees(second):
            kept[at] = second
        elif at in kept and not _same(second, corrections.get(at)):
            del kept[at]
    recomputations = list(kept.values())[-MAX_RECOMPUTATIONS:]
    return graph.model_copy(update={"recomputations": recomputations})


def _same(second: Recomputation, correction: float | None) -> bool:
    computed = compute(second.expr)
    if correction is None:
        return True
    near = computed.slack + SAME * abs(correction - second.value)
    return abs(computed.value - correction) <= near
