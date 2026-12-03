"""Extraction: document model to a validated claim graph through an LLM (PRD 11.2, 11.3).

See docs/features/extraction.md.
"""

import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

from lablint.core.config import get_settings
from lablint.extraction.cache import ExtractionCache, MemoryCache, cache_key
from lablint.extraction.client import (
    DailyQuota,
    ExtractionError,
    ExtractionFailed,
    LLMClient,
    OpenRouterProvider,
    QuotaExhausted,
    RateLimiter,
)
from lablint.extraction.schema import ExtractionResult, LLMOutput, RejectedItem, output_schema
from lablint.extraction.validators import validate
from lablint.ingestion.document_model import DocumentModel, Table

__all__ = [
    "PROMPT_VERSION",
    "ExtractionCache",
    "ExtractionError",
    "ExtractionFailed",
    "ExtractionResult",
    "MemoryCache",
    "QuotaExhausted",
    "RejectedItem",
    "default_client",
    "extract",
]

PROMPT_VERSION = "v2"
_PROMPTS = Path(__file__).parent / "prompts"


class LimitSettings(BaseSettings):
    """Self-imposed limits, and the reasoning effort sent with each request.

    The defaults sit under OpenRouter's free tier (20 per minute, 50 per day). On an endpoint
    that bills per token, such as Adaption, the daily quota is a budget of your own choosing.
    """

    model_config = SettingsConfigDict(env_file=".env", extra="ignore", env_ignore_empty=True)

    llm_requests_per_minute: int = 15
    llm_daily_quota: int = 50  # 1000 after a one-time $10 credit purchase (PRD 11.4)
    # Unset sends nothing. Adaption's deepseek-v4-flash needs "none", or it spends the whole
    # output on reasoning and returns no JSON. It goes with every request, to every model in
    # LLM_MODELS, and an endpoint answers 400 to a value it does not know: hence the fixed set.
    llm_reasoning_effort: Literal["none", "minimal", "low", "medium", "high", "xhigh"] | None = None


@lru_cache
def default_client() -> LLMClient:
    """The process-wide client, so the rate limit and quota cover every run."""
    settings, limits = get_settings(), LimitSettings()
    if settings.llm_api_key is None:
        raise ExtractionFailed("LLM_API_KEY is not set")
    models = [m.strip() for m in settings.llm_models.split(",") if m.strip()]
    return LLMClient(
        OpenRouterProvider(
            settings.llm_base_url,
            settings.llm_api_key.get_secret_value(),
            reasoning_effort=limits.llm_reasoning_effort,
        ),
        models,
        limiter=RateLimiter(limits.llm_requests_per_minute),
        quota=DailyQuota(limits.llm_daily_quota),
    )


def messages(doc: DocumentModel) -> list[dict[str, str]]:
    system = (_PROMPTS / f"{PROMPT_VERSION}.md").read_text(encoding="utf-8")
    return [{"role": "system", "content": system}, {"role": "user", "content": _user(doc)}]


def _user(doc: DocumentModel) -> str:
    # Layout (page, bbox) and file details do not help extraction and cost tokens.
    elements: list[dict[str, Any]] = []
    for el in doc.elements:
        if isinstance(el, Table):
            rows = [[c.model_dump(exclude_none=True) for c in row] for row in el.rows]
            elements.append({"id": el.id, "type": el.type, "rows": rows})
        else:
            elements.append({"id": el.id, "type": el.type, "text": el.text})
    body = json.dumps({"locale": doc.locale, "elements": elements}, ensure_ascii=False)
    return f"<document>\n{body}\n</document>"


def _storable(output: LLMOutput) -> bool:
    """False for an output with a NaN or an Infinity (1e999 reads as one): JSON has neither.

    The validators reject the item that holds it. Not cached, the report is read again next time.
    """
    try:
        json.dumps(output.model_dump(), allow_nan=False)
    except ValueError:
        return False
    return True


def extract(
    doc: DocumentModel, *, cache: ExtractionCache, client: LLMClient | None = None
) -> ExtractionResult:
    """Extract and validate the claim graph of ``doc``.

    Raises ExtractionFailed when every model fails, QuotaExhausted when the daily quota is used.
    A cache hit costs no quota. The cache holds what the model returned, and the validators run
    on it as on a fresh answer, so a hit gives the same graph and the same rejected items.
    """
    client = client or default_client()
    for model in client.models:
        output = cache.get(cache_key(doc, PROMPT_VERSION, model))
        if output is not None:
            break
    else:
        model, output = client.run(messages(doc), output_schema())
        if _storable(output):
            cache.put(cache_key(doc, PROMPT_VERSION, model), output)
    graph, rejected = validate(doc, output)
    return ExtractionResult(
        graph=graph, rejected_items=rejected, model=model, prompt_version=PROMPT_VERSION
    )
