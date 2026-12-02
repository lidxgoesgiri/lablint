"""The synthetic samples through the validators, without any LLM.

A perfect extraction returns the ground-truth graph of a report. The validators must keep all of
it, otherwise no model can make the engine find the planted errors.
"""

import json
from pathlib import Path
from typing import Any

import pytest

from lablint.engine import ClaimGraph, Profile, run_checks
from lablint.extraction.schema import LLMOutput
from lablint.extraction.validators import validate
from lablint.ingestion import read_document

SYNTHETIC = Path(__file__).resolve().parents[4] / "samples" / "synthetic"
TRUTHS = sorted(p for p in SYNTHETIC.glob("*/*.json") if p.parent.name != "demo")


def _order(flag: dict[str, Any]) -> str:
    return json.dumps(flag, sort_keys=True)


def test_samples_are_found() -> None:
    assert TRUTHS  # an empty list would skip the test below without a word


@pytest.mark.parametrize("path", TRUTHS, ids=lambda p: p.stem)
def test_validators_keep_the_ground_truth(path: Path) -> None:
    truth = json.loads(path.read_text(encoding="utf-8"))
    true_graph = ClaimGraph.model_validate(truth["graph"])
    output = LLMOutput.model_validate(true_graph.model_dump(exclude={"version"}))

    graph, rejected = validate(read_document(path.with_suffix(".docx"), "docx"), output)

    assert rejected == []
    found = [
        {
            "check": flag.check,
            "severity": flag.severity,
            "anchor_id": flag.anchor.id,
            "quantity": flag.quantity,
            "fingerprint": flag.fingerprint.model_dump(include={"code", "confidence"})
            if flag.fingerprint
            else None,
        }
        for flag in run_checks(graph, Profile.model_validate(truth["profile"]))
    ]
    assert sorted(found, key=_order) == sorted(truth["expected_flags"], key=_order)
