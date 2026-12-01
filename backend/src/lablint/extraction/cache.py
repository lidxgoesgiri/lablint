"""Extraction cache, keyed by document, prompt version and model (PRD 11.2).

Re-running the engine, the benchmark or re-uploading the same file costs no LLM quota.
The Postgres implementation belongs to runs-api.
"""

import hashlib
import json
from typing import Protocol

from lablint.engine.graph import ClaimGraph
from lablint.ingestion.document_model import DocumentModel


class ExtractionCache(Protocol):
    def get(self, key: str) -> ClaimGraph | None: ...

    def put(self, key: str, graph: ClaimGraph) -> None: ...


def cache_key(doc: DocumentModel, prompt_version: str, model: str) -> str:
    payload = {
        "doc": doc.model_dump(mode="json", exclude_none=True),
        "prompt_version": prompt_version,
        "model": model,
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


class MemoryCache:
    """Dict-backed cache for tests and one-off scripts."""

    def __init__(self) -> None:
        self.items: dict[str, ClaimGraph] = {}

    def get(self, key: str) -> ClaimGraph | None:
        return self.items.get(key)

    def put(self, key: str, graph: ClaimGraph) -> None:
        self.items[key] = graph
