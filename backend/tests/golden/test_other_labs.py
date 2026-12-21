"""Ordinary course reports from labs LabLint has no profile for (samples/other_labs/).

Each comes with three readings, stored as the extraction model gave them. The tests judge what a
student would see: every planted mistake with its correction, and no other number accused.
"""

import json
from pathlib import Path
from typing import Any

import pytest

from lablint.engine import run_checks
from lablint.extraction.schema import LLMOutput
from lablint.extraction.validators import validate
from lablint.ingestion import read_document
from lablint.services.labs import labs

OTHER = Path(__file__).resolve().parents[3] / "samples" / "other_labs"
TRUTHS: dict[str, dict[str, Any]] = {
    p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted(OTHER.glob("*.json"))
}


def test_some_of_the_reports_are_right() -> None:
    assert (len(TRUTHS), sum(not t["wrong"] for t in TRUTHS.values())) == (15, 3)


@pytest.mark.parametrize("reading", range(3))
@pytest.mark.parametrize("name", TRUTHS)
def test_the_planted_mistakes_are_found_and_nothing_else(name: str, reading: int) -> None:
    truth = TRUTHS[name]
    doc = read_document(OTHER / f"{name}.docx", "docx")
    graph, _ = validate(doc, LLMOutput.model_validate(truth["readings"][reading]))
    flags = [f for f in run_checks(graph, labs()[truth["lab"]].profile) if f.severity != "info"]
    found = {f.reported and f.reported.value: f.expected and f.expected.value for f in flags}
    for number in truth["follows"]:  # computed from a wrong one: it may be flagged as well
        found.pop(number, None)
    assert found == {w["written"]: pytest.approx(w["right"], rel=0.03) for w in truth["wrong"]}
