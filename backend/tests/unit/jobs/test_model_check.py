"""On Render the API asks its first model now and then, and GET /ready tells when it is silent."""

import time
from typing import Any

import pytest

from lablint import extraction
from lablint.extraction.client import ModelError
from lablint.jobs import model_check
from tests.unit.extraction.conftest import make_client, ok

EMPTY: dict[str, Any] = {
    "quantities": [],
    "formulas": [],
    "claims": [],
    "statements": [],
    "recomputations": [],
}


def test_a_silent_model_is_asked_each_time_and_one_that_answers_again_after_three_hours(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    llm, provider = make_client([ModelError("HTTP 404"), ok(EMPTY), ok(EMPTY)])
    monkeypatch.setattr(extraction, "clients", lambda: (llm,))
    monkeypatch.setattr(model_check, "silent", False)
    monkeypatch.setattr(model_check, "_due", 0.0)

    seen = []
    for hours in (0, 1, 2, 3, 5):
        monkeypatch.setattr(time, "monotonic", lambda at=hours: 1000.0 + at * 3600)
        model_check.check_model()
        seen.append((hours, model_check.silent, len(provider.calls)))

    assert seen == [(0, True, 1), (1, False, 2), (2, False, 2), (3, False, 2), (5, False, 3)]
    # The next model in the list reads the reports meanwhile, and does not hide the silence.
    assert set(provider.calls) == {"model-a"}
