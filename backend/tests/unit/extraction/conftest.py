"""Extraction fixtures: a document model and a scripted LLM. No test calls a real LLM."""

import copy
import json
from pathlib import Path
from typing import Any

import pytest

from lablint.extraction.client import DailyQuota, LLMClient, RateLimiter, Reply
from lablint.ingestion.document_model import DocumentModel

FIXTURES = Path(__file__).parent / "fixtures"
Script = list[Reply | Exception]


class FakeProvider:
    """Answers from a script, one entry per request, and records what it was asked."""

    def __init__(self, script: Script) -> None:
        self.script = list(script)
        self.calls: list[str] = []
        self.messages: list[list[dict[str, str]]] = []

    def complete(self, model: str, messages: list[dict[str, str]], schema: dict[str, Any]) -> Reply:
        self.calls.append(model)
        self.messages.append(messages)
        step = self.script.pop(0)
        if isinstance(step, Exception):
            raise step
        return step


def ok(output: dict[str, Any]) -> Reply:
    return Reply(json.dumps(output), "stop")


def make_client(
    script: Script, models: tuple[str, ...] = ("model-a", "model-b"), quota: int = 50
) -> tuple[LLMClient, FakeProvider]:
    provider = FakeProvider(script)
    client = LLMClient(
        provider,
        list(models),
        limiter=RateLimiter(1000),
        quota=DailyQuota(quota),
        sleep=lambda _: None,
    )
    return client, provider


@pytest.fixture
def doc() -> DocumentModel:
    return DocumentModel.model_validate_json((FIXTURES / "bandul_doc.json").read_text("utf-8"))


@pytest.fixture
def reply() -> dict[str, Any]:
    data: dict[str, Any] = json.loads((FIXTURES / "bandul_reply.json").read_text("utf-8"))
    return copy.deepcopy(data)


@pytest.fixture
def sound(reply: dict[str, Any]) -> dict[str, Any]:
    """A reading that makes no number look wrong, so nothing is asked a second time."""
    return {**reply, "formulas": []}
