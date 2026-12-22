"""OpenRouter calls: model fallback, retry with backoff, rate limit and daily quota (PRD 11.2).

The provider is a Protocol so tests and benchmarks can swap in a fake. CI never calls a real LLM.
"""

import copy
import threading
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any, Protocol, cast
from urllib.parse import urlsplit

import openai
from openai.types.chat import ChatCompletionMessageParam
from openai.types.shared_params import ResponseFormatJSONSchema
from pydantic import BaseModel, ValidationError

from lablint.extraction.schema import LLMOutput

OPENROUTER_PROVIDER = {"require_parameters": True}  # only endpoints that enforce the schema
# shortcut: a limit on the silence between two bytes, not on the whole answer. Adaption sends
# nothing until its answer is complete. Give the call a deadline of its own before using a
# provider that sends blank bytes in the meantime.
REQUEST_TIMEOUT_S = 90.0
# OpenRouter's free-model limits reset within a minute or at 00:00 UTC, so a reset further away
# than this is the daily one. The margin over a minute is for clock skew.
# shortcut: in the last five minutes of the UTC day a spent day is retried like the per-minute
# limit. Upgrade when OpenRouter documents a field that names the limit a 429 is for.
PER_MINUTE_RESET_S = 300.0


class ExtractionError(Exception):
    code = "extraction_failed"


class ExtractionFailed(ExtractionError):
    """Every model and retry failed. The user can still enter claims by hand (PRD 8.4)."""


class QuotaExhausted(ExtractionError):
    """Today's requests are used up: by our own count, or the provider said so."""

    code = "quota_exhausted"


@dataclass(frozen=True)
class Reply:
    content: str | None
    finish_reason: str | None


class TransientError(Exception):
    """Worth retrying on the same model: rate limit (429), connection, 5xx."""


class RateLimited(TransientError):
    """HTTP 429. Free models are rate limited upstream for 15 to 30 s at a time."""


class TimedOut(TransientError):
    """No answer within REQUEST_TIMEOUT_S. The next model, if any, is the better retry."""


class ModelError(Exception):
    """This model cannot serve the request (unknown model, unsupported schema): try the next."""


class Provider(Protocol):
    def complete(
        self, model: str, messages: list[dict[str, str]], schema: dict[str, Any]
    ) -> Reply: ...


class OpenRouterProvider:
    """Chat completions through the ``openai`` SDK with strict structured outputs.

    Works with any OpenAI-compatible endpoint. OpenRouter's provider routing is sent only to
    openrouter.ai, because other endpoints such as Adaption reject fields they do not know.
    """

    def __init__(self, base_url: str, api_key: str, *, reasoning_effort: str | None = None) -> None:
        # Retries are ours, so every request is counted by the rate limiter and the quota.
        self.client = openai.OpenAI(
            base_url=base_url, api_key=api_key, max_retries=0, timeout=REQUEST_TIMEOUT_S
        )
        self.openrouter = urlsplit(base_url).hostname == "openrouter.ai"
        extra: dict[str, Any] = {}
        if self.openrouter:
            extra["provider"] = OPENROUTER_PROVIDER
        if reasoning_effort:
            extra["reasoning_effort"] = reasoning_effort
        self.extra_body = extra or None

    def complete(self, model: str, messages: list[dict[str, str]], schema: dict[str, Any]) -> Reply:
        response_format = ResponseFormatJSONSchema(
            type="json_schema",
            json_schema={"name": "claim_graph", "strict": True, "schema": schema},
        )
        try:
            response = self.client.chat.completions.create(
                model=model,
                messages=cast(list[ChatCompletionMessageParam], messages),
                temperature=0,
                response_format=response_format,
                extra_body=self.extra_body,
            )
        except openai.RateLimitError as exc:
            # The reset header is OpenRouter's. Another endpoint may use the same name for
            # something else, and a misread one would stop extraction until the next UTC day.
            if self.openrouter and _daily_limit(exc):
                raise QuotaExhausted(str(exc)) from exc
            raise RateLimited(str(exc)) from exc
        except openai.APITimeoutError as exc:
            raise TimedOut(str(exc)) from exc
        except (openai.APIConnectionError, openai.InternalServerError) as exc:
            raise TransientError(str(exc)) from exc
        except openai.APIStatusError as exc:
            raise ModelError(f"HTTP {exc.status_code}: {exc.message}") from exc
        if not response.choices:
            raise TransientError("empty response")
        choice = response.choices[0]
        return Reply(choice.message.content, choice.finish_reason)


def _daily_limit(exc: openai.RateLimitError) -> bool:
    """Whether a 429 is OpenRouter's daily free-model limit, not its per-minute one.

    On its own 429 OpenRouter sends X-RateLimit-Reset, in epoch milliseconds, for the limit that
    was hit (https://openrouter.ai/docs/api-reference/limits). A 429 passed on from the upstream
    provider has no such header.
    """
    try:
        wait = float(exc.response.headers["X-RateLimit-Reset"]) / 1000 - time.time()
    except (KeyError, ValueError):
        return False
    return wait > PER_MINUTE_RESET_S


class RateLimiter:
    """At most ``limit`` requests per ``window`` seconds, across threads."""

    def __init__(
        self,
        limit: int,
        window: float = 60.0,
        *,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.limit, self.window, self.clock, self.sleep = limit, window, clock, sleep
        self._sent: deque[float] = deque()
        self._lock = threading.Lock()

    def wait(self) -> None:
        with self._lock:
            while True:
                now = self.clock()
                while self._sent and now - self._sent[0] >= self.window:
                    self._sent.popleft()
                if len(self._sent) < self.limit:
                    self._sent.append(now)
                    return
                self.sleep(self.window - (now - self._sent[0]))


class DailyQuota:
    """Counts requests per UTC day, the period OpenRouter's free-model limit uses.

    shortcut: the count lives in this process and restarts at 0 on a restart. The provider's own
    limit still holds: its 429 for a spent day ends the day here too (``spend``), at the cost of
    one refused request per restart. Upgrade to a database counter when more than one process
    shares the API key.
    """

    def __init__(self, limit: int, *, today: Callable[[], date] | None = None) -> None:
        self.limit = limit
        self.today = today or (lambda: datetime.now(UTC).date())
        self.day, self.used = self.today(), 0
        self._lock = threading.Lock()

    def take(self) -> None:
        with self._lock:
            if self.today() != self.day:
                self.day, self.used = self.today(), 0
            if self.used >= self.limit:
                raise QuotaExhausted(f"daily LLM quota of {self.limit} requests used up")
            self.used += 1

    def spend(self) -> None:
        """The provider's own daily limit is used up: ask it no more until the next UTC day."""
        with self._lock:
            self.used = self.limit


class LLMClient:
    """Tries each model in order, retrying transient failures with exponential backoff.

    A 429 is retried after ``rate_limit_wait`` seconds instead, long enough to outlast the burst.
    A model that timed out is only asked again when it is the only one.
    """

    def __init__(
        self,
        provider: Provider,
        models: list[str],
        *,
        limiter: RateLimiter,
        quota: DailyQuota,
        attempts: int = 2,
        backoff: float = 2.0,
        rate_limit_wait: float = 30.0,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if not models:
            raise ExtractionFailed("no LLM model configured (LLM_MODELS)")
        self.provider, self.models = provider, models
        self.limiter, self.quota = limiter, quota
        self.attempts, self.backoff, self.sleep = attempts, backoff, sleep
        self.rate_limit_wait = rate_limit_wait

    def only(self, model: str) -> "LLMClient":
        """This client for one model: the same provider, rate limit and quota."""
        one = copy.copy(self)
        one.models = [model]
        return one

    def run(self, messages: list[dict[str, str]], schema: dict[str, Any]) -> tuple[str, LLMOutput]:
        """Return the model that answered and its schema-valid output."""
        return self.ask(messages, schema, LLMOutput)

    def ask[M: BaseModel](
        self, messages: list[dict[str, str]], schema: dict[str, Any], answer: type[M]
    ) -> tuple[str, M]:
        """As ``run``, for an output of another kind."""
        errors: list[str] = []
        for model in self.models:
            wait = 0.0
            for attempt in range(self.attempts):
                if wait:
                    self.sleep(wait)
                wait = self.backoff * 2**attempt
                self.quota.take()
                self.limiter.wait()
                try:
                    reply = self.provider.complete(model, messages, schema)
                except QuotaExhausted:
                    self.quota.spend()
                    raise
                except TransientError as exc:
                    errors.append(f"{model}: {exc}")
                    if isinstance(exc, TimedOut) and len(self.models) > 1:
                        break
                    if isinstance(exc, RateLimited):
                        wait = self.rate_limit_wait  # a retry inside the burst only fails again
                    continue
                except ModelError as exc:
                    errors.append(f"{model}: {exc}")
                    break
                if reply.finish_reason == "length":
                    errors.append(f"{model}: output cut off (finish_reason=length)")
                    continue
                try:
                    return model, answer.model_validate_json(reply.content or "")
                except ValidationError as exc:
                    errors.append(f"{model}: output fails the schema ({exc.error_count()} errors)")
        raise ExtractionFailed("; ".join(errors))
