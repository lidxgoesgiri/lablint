"""The method reading: numbers whose arithmetic may be right while the formula behind it is wrong.

The first reading follows the report, so it computes a wrong formula as faithfully as a right one
and confirms the number. This reader looks for nothing but wrong formulas, wrong numbers and wrong
units, and writes the arithmetic that the definition of the quantity asks for. Models often take a
right formula for a wrong one, so its word blames nobody: ``second_reading`` asks a reader who sees
neither the number nor the arithmetic of the report, and only the two together count.
"""

import re

from lablint.engine.arithmetic import compute
from lablint.engine.checks.recomputed import agrees
from lablint.engine.graph import ClaimGraph, Recomputation
from lablint.extraction.measured import PLAIN, Measured
from lablint.extraction.schema import LLMOutput, LLMRecomputation, MethodReading
from lablint.extraction.validators import _Anchors, _recomputation
from lablint.ingestion.document_model import DocumentModel

# One half in a formula, but it may also be a difference that was rounded to 0.5.
_HALF = re.compile(r"(?<![\d.])0\.5(?!\d)")


def as_output(*readings: MethodReading) -> LLMOutput:
    """The mistakes as a reading of the report that only recomputes, which the cache can hold."""
    recomputations = [
        LLMRecomputation(**m.model_dump(exclude={"problem"}))
        for reading in readings
        for m in reading.mistakes
    ]
    return LLMOutput(
        quantities=[], formulas=[], claims=[], statements=[], recomputations=recomputations
    )


def proposals(doc: DocumentModel, graph: ClaimGraph, output: LLMOutput) -> list[Recomputation]:
    """The numbers that the data of the report contradict, computed as ``output`` says.

    A number that the report computed from a wrong one is no mistake of its own. ``graph``, the
    first reading, has the arithmetic of the report.
    """
    anchors = _Anchors(doc)
    written, measured = anchors.written(), Measured(anchors)
    found: list[Recomputation] = []
    for raw in output.recomputations:
        one = _recomputation(raw, anchors, written, set(), restated=True)
        one = measured.settled(one) if one else None
        # Arithmetic takes 0.5 as exact and .5 as rounded.
        if one and not agrees(one.model_copy(update={"expr": _HALF.sub(".5", one.expr)})):
            found.append(one.model_copy(update={"method": True}))
    wrong = {abs(r.value) for r in [*graph.recomputations, *found] if not agrees(r)} - PLAIN
    follow = set[tuple[str, float]]()
    for r in graph.recomputations:
        used = set(map(abs, compute(r.expr).numbers)) - {abs(r.value)}
        if agrees(r) and used & wrong:
            follow.add((r.anchor_id, r.value))
            wrong |= {abs(r.value)} - PLAIN
    again = {abs(value) for _, value in follow} - PLAIN
    return [r for r in found if (r.anchor_id, r.value) not in follow and abs(r.value) not in again]
