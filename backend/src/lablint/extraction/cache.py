"""Extraction cache, keyed by document, prompt version and model (PRD 11.2).

Re-running the engine, the benchmark or re-uploading the same file costs no LLM quota.
An entry is the model's output as it came, before the validators: they run again on every hit,
so a cached report gets the same graph and rejected items as a fresh read, by today's rules.
The Postgres implementation belongs to runs-api.
"""

import hashlib
import json
from typing import Protocol

from lablint.extraction.schema import LLMOutput
from lablint.ingestion.document_model import DocumentModel


class ExtractionCache(Protocol):
    def get(self, key: str) -> LLMOutput | None: ...

    def put(self, key: str, output: LLMOutput) -> None: ...


def cache_key(doc: DocumentModel, prompt_version: str, model: str) -> str:
    payload = {
        "doc": doc.model_dump(mode="json", exclude_none=True),
        "prompt_version": prompt_version,
        "model": model,
        # Keys without this belong to entries that hold a validated graph. Those lack the
        # rejected items, so they are never looked up again and the report is read once more.
        "entry": "output",
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


class MemoryCache:
    """Dict-backed cache for tests and one-off scripts."""

    def __init__(self) -> None:
        self.items: dict[str, LLMOutput] = {}

    def get(self, key: str) -> LLMOutput | None:
        return self.items.get(key)

    def put(self, key: str, output: LLMOutput) -> None:
        self.items[key] = output
