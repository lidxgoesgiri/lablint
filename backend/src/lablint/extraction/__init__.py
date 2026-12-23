"""Extraction: document model to a validated claim graph through an LLM (PRD 11.2, 11.3).

See docs/features/extraction.md.
"""

import json
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import lru_cache, partial
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel
from pydantic_settings import BaseSettings, SettingsConfigDict

from lablint.core.config import get_settings
from lablint.engine import ClaimGraph, run_checks
from lablint.engine.checks.recomputed import doubtful
from lablint.extraction import method_reading, second_reading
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
from lablint.extraction.method_reading import proposals
from lablint.extraction.schema import (
    ExtractionResult,
    LLMOutput,
    MethodReading,
    RejectedItem,
    SecondReading,
    output_schema,
)
from lablint.extraction.second_reading import hide, settled
from lablint.extraction.validators import still_valid, validate
from lablint.ingestion.document_model import DocumentModel, Paragraph, Source, Table

__all__ = [
    "PROMPT_VERSION",
    "ExtractionCache",
    "ExtractionError",
    "ExtractionFailed",
    "ExtractionResult",
    "FallbackClient",
    "MemoryCache",
    "Offered",
    "QuotaExhausted",
    "RejectedItem",
    "client_for",
    "clients",
    "default_client",
    "extract",
    "offered",
    "still_valid",
    "try_model",
]

PROMPT_VERSION = "v6"
SECOND_PROMPT_VERSION = "second-v2"
METHOD_PROMPT_VERSION = "method-v1"
_PROMPTS = Path(__file__).parent / "prompts"


Effort = Literal["none", "minimal", "low", "medium", "high", "xhigh"]


class LimitSettings(BaseSettings):
    """Self-imposed limits, and the reasoning effort sent with each request.

    The defaults sit under OpenRouter's free tier (20 per minute, 50 per day) and under Adaption,
    which refused requests at 15 per minute. On an endpoint that bills per token, such as Adaption,
    the daily quota is a budget of your own choosing. One report takes three or four requests.
    """

    model_config = SettingsConfigDict(env_file=".env", extra="ignore", env_ignore_empty=True)

    llm_requests_per_minute: int = 12
    llm_daily_quota: int = 50  # 1000 after a one-time $10 credit purchase (PRD 11.4)
    # Unset sends nothing. Adaption's deepseek-v4-flash needs "none", or it spends the whole
    # output on reasoning and returns no JSON. It goes with every request, to every model in
    # LLM_MODELS, and an endpoint answers 400 to a value it does not know: hence the fixed set.
    llm_reasoning_effort: Effort | None = None
    # The same three for the second provider (LLM2_BASE_URL, LLM2_API_KEY, LLM2_MODELS).
    llm2_requests_per_minute: int = 12
    llm2_daily_quota: int = 50
    llm2_reasoning_effort: Effort | None = None


@dataclass(frozen=True)
class Offered:
    """A model a visitor may pick. ``name`` is the model's own name, without vendor or price tag."""

    id: str
    name: str
    recommended: bool


@lru_cache
def clients() -> tuple[LLMClient, ...]:
    """One client per configured provider, process-wide, so its rate limit and its quota cover
    every run. A provider counts once it has an address, a key and at least one model."""
    settings, limits = get_settings(), LimitSettings()
    slots = [
        (
            settings.llm_base_url,
            settings.llm_api_key,
            settings.llm_models,
            limits.llm_requests_per_minute,
            limits.llm_daily_quota,
            limits.llm_reasoning_effort,
        ),
        (
            settings.llm2_base_url,
            settings.llm2_api_key,
            settings.llm2_models,
            limits.llm2_requests_per_minute,
            limits.llm2_daily_quota,
            limits.llm2_reasoning_effort,
        ),
    ]
    found = []
    for base_url, key, listed, per_minute, per_day, effort in slots:
        models = [m.strip() for m in listed.split(",") if m.strip()]
        if base_url and key and models:
            provider = OpenRouterProvider(base_url, key.get_secret_value(), reasoning_effort=effort)
            found.append(
                LLMClient(
                    provider,
                    models,
                    limiter=RateLimiter(per_minute),
                    quota=DailyQuota(per_day),
                )
            )
    return tuple(found)


class FallbackClient:
    """Tries each configured provider in order when the visitor did not pick a specific model."""

    def __init__(self, provider_clients: tuple[LLMClient, ...]) -> None:
        self._clients = provider_clients
        self.models = list(dict.fromkeys(m for c in provider_clients for m in c.models))

    def run(self, messages: list[dict[str, str]], schema: dict[str, Any]) -> tuple[str, LLMOutput]:
        errors: list[str] = []
        quota_error: QuotaExhausted | None = None
        all_quota = True
        for client in self._clients:
            try:
                return client.run(messages, schema)
            except QuotaExhausted as exc:
                quota_error = exc
                errors.append(str(exc))
            except ExtractionFailed as exc:
                all_quota = False
                errors.append(str(exc))
        if all_quota and quota_error is not None:
            raise quota_error
        raise ExtractionFailed("; ".join(errors))

    def only(self, model: str) -> LLMClient:
        return next(c for c in self._clients if model in c.models).only(model)


def default_client() -> LLMClient:
    """The first provider with all its models, tried in order."""
    if not clients():
        raise ExtractionFailed("no model provider is configured (LLM_API_KEY and LLM_MODELS)")
    return clients()[0]


def try_model() -> None:
    """Have the first model read one line, with the prompt and the schema of a real report.

    Raises ExtractionError without a valid answer: the model is gone, the credit is spent, the
    key is refused, or today's quota is used up.
    """
    client = default_client()
    doc = DocumentModel(
        source=Source(kind="docx", filename="", sha256=""),
        locale="en",
        elements=[Paragraph(id="p-1", text="Length: L = 1.00 m")],
    )
    client.only(client.models[0]).run(messages(doc), output_schema())


def offered() -> list[Offered]:
    """The models to pick from, the recommended one first: it is the first model configured."""
    # A model listed by both providers is the first one's.
    ids = list(dict.fromkeys(model for client in clients() for model in client.models))
    return [
        Offered(id=model, name=model.rsplit("/", 1)[-1].split(":", 1)[0], recommended=i == 0)
        for i, model in enumerate(ids)
    ]


def client_for(model: str | None = None) -> LLMClient | FallbackClient:
    """The client for a run: only the model it picked, or every configured provider in order."""
    if model is None:
        configured = clients()
        if not configured:
            raise ExtractionFailed("no model provider is configured (LLM_API_KEY and LLM_MODELS)")
        return configured[0] if len(configured) == 1 else FallbackClient(configured)
    for client in clients():
        if model in client.models:
            return client.only(model)
    raise ExtractionFailed(f"model {model!r} is not offered")


def messages(doc: DocumentModel, prompt: str = PROMPT_VERSION) -> list[dict[str, str]]:
    system = (_PROMPTS / f"{prompt}.md").read_text(encoding="utf-8")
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
    doc: DocumentModel,
    *,
    cache: ExtractionCache,
    client: LLMClient | FallbackClient | None = None,
) -> ExtractionResult:
    """Extract and validate the claim graph of ``doc``.

    Raises ExtractionFailed when every model fails, QuotaExhausted when the daily quota is used.
    A cache hit costs no quota. The cache holds what the model returned, and the validators run
    on it as on a fresh answer, so a hit gives the same graph and the same rejected items.
    A reading by a later model only counts when no model answers: it may be a worse one.
    """
    client = client or default_client()
    model, *others = client.models
    output = cache.get(cache_key(doc, PROMPT_VERSION, model))
    if output is None:
        try:
            model, output = client.run(messages(doc), output_schema())
        except ExtractionError:
            stored = ((m, cache.get(cache_key(doc, PROMPT_VERSION, m))) for m in others)
            found = next(((m, o) for m, o in stored if o is not None), None)
            if found is None:
                raise
            model, output = found
        else:
            if _storable(output):
                cache.put(cache_key(doc, PROMPT_VERSION, model), output)
    graph, rejected = validate(doc, output)
    graph = _read_again(doc, graph, cache=cache, client=client.only(model))
    return ExtractionResult(
        graph=graph, rejected_items=rejected, model=model, prompt_version=PROMPT_VERSION
    )


def _read_again(
    doc: DocumentModel, graph: ClaimGraph, *, cache: ExtractionCache, client: LLMClient
) -> ClaimGraph:
    """``graph`` after a second look at the numbers that a reader calls wrong.

    Without an answer they stay as the first reading has them.
    """

    def ask[M: BaseModel](
        about: DocumentModel,
        prompt: str,
        answer: type[M],
        as_output: Callable[..., LLMOutput],
        times: int = 1,
    ) -> LLMOutput | None:
        def once(_: int) -> M | None:
            try:
                return client.ask(messages(about, prompt), output_schema(answer), answer)[1]
            except ExtractionError:
                return None

        key = cache_key(about, prompt, client.models[0])
        output = cache.get(key)
        if output is None:
            with ThreadPoolExecutor(times) as pool:
                readings = [r for r in pool.map(once, range(times)) if r is not None]
            if not readings:
                return None
            output = as_output(*readings)
            if len(readings) == times and _storable(output):
                cache.put(key, output)
        return output

    # A model names a wrong formula in one answer and misses it in the next, so it gives two.
    found = ask(doc, METHOD_PROMPT_VERSION, MethodReading, method_reading.as_output, times=2)
    blamed = proposals(doc, graph, found) if found else []
    hidden, asked = hide(doc, doubtful(run_checks(graph)), blamed)
    if not asked:
        return graph
    answers = ask(
        hidden, SECOND_PROMPT_VERSION, SecondReading, partial(second_reading.as_output, asked)
    )
    return settled(doc, graph, asked, answers) if answers else graph
