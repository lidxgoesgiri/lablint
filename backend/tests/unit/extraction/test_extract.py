import hashlib
import json
import socket
import time
from datetime import date
from pathlib import Path
from typing import Any

import httpx2
import openai
import pytest
from pydantic import ValidationError

from lablint import extraction
from lablint.core.config import get_settings
from lablint.engine.graph import ClaimGraph
from lablint.extraction import (
    PROMPT_VERSION,
    LimitSettings,
    MemoryCache,
    clients,
    default_client,
    extract,
    messages,
)
from lablint.extraction.benchmark import (
    FileCache,
    PrivateSampleError,
    Row,
    ensure_not_private,
    score,
    summary,
)
from lablint.extraction.cache import cache_key
from lablint.extraction.client import (
    DailyQuota,
    ExtractionFailed,
    ModelError,
    OpenRouterProvider,
    QuotaExhausted,
    RateLimited,
    RateLimiter,
    Reply,
    TimedOut,
    TransientError,
)
from lablint.extraction.schema import LLMOutput, output_schema
from lablint.ingestion.document_model import DocumentModel
from lablint.main import create_app
from tests.unit.extraction.conftest import Script, make_client, ok


def test_extract_validates_and_caches(doc: DocumentModel, reply: dict[str, Any]) -> None:
    reply["claims"][0]["value"] = 9.99  # not in the document
    client, provider = make_client([ok(reply)], quota=1)
    cache = MemoryCache()
    result = extract(doc, cache=cache, client=client)
    assert (result.model, result.prompt_version) == ("model-a", PROMPT_VERSION)
    assert [r.reason for r in result.rejected_items] == ["number"]
    assert result.graph.claims == []

    again = extract(doc, cache=cache, client=client)  # from the cache: the quota is spent
    assert provider.calls == ["model-a"]
    assert again == result  # the rejected item too


def test_a_reading_by_another_model_does_not_stand_in_for_the_first_one(
    doc: DocumentModel, sound: dict[str, Any]
) -> None:
    cache = MemoryCache()
    worse = {**sound, "claims": []}
    client, provider = make_client([ok(worse), ok(sound)])
    assert extract(doc, cache=cache, client=client.only("model-b")).graph.claims == []

    result = extract(doc, cache=cache, client=client)  # no model picked: model-a comes first
    assert provider.calls == ["model-b", "model-a"]
    assert (result.model, len(result.graph.claims)) == ("model-a", 1)


def test_a_stored_reading_by_another_model_helps_when_none_answers(
    doc: DocumentModel, sound: dict[str, Any]
) -> None:
    cache = MemoryCache()
    client, _ = make_client([ok(sound), ModelError("gone"), ModelError("gone")])
    extract(doc, cache=cache, client=client.only("model-b"))
    assert extract(doc, cache=cache, client=client).model == "model-b"


def test_the_schema_sent_to_the_model_requires_every_list() -> None:
    schema = output_schema()
    assert schema["required"] == list(schema["properties"])
    assert "recomputations" in schema["required"]
    assert "default" not in json.dumps(schema)


def test_cached_report_is_validated_by_the_validators_of_today(
    doc: DocumentModel, sound: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    client, provider = make_client([ok(sound), ok(sound)])
    fresh = extract(doc, cache=MemoryCache(), client=client)
    assert fresh.graph.claims

    cache = MemoryCache()
    with monkeypatch.context() as older:  # the report is first read by validators that keep nothing
        older.setattr(extraction, "validate", lambda doc, output: (ClaimGraph(), []))
        assert extract(doc, cache=cache, client=client).graph == ClaimGraph()
    assert extract(doc, cache=cache, client=client) == fresh
    assert len(provider.calls) == 2  # one per cache: the change of validators costs no request


def test_entry_from_when_the_cache_held_graphs_is_read_again(
    tmp_path: Path, doc: DocumentModel, sound: dict[str, Any]
) -> None:
    payload = {
        "doc": doc.model_dump(mode="json", exclude_none=True),
        "prompt_version": PROMPT_VERSION,
        "model": "model-a",
    }
    old_key = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
    (tmp_path / f"{old_key}.json").write_text(ClaimGraph().model_dump_json(), "utf-8")
    client, provider = make_client([ok(sound)])

    result = extract(doc, cache=FileCache(tmp_path), client=client)
    assert provider.calls == ["model-a"]  # the old entry has no rejected items to give back
    assert result.graph.claims


@pytest.mark.parametrize("number", ["NaN", "Infinity", "1e999"])
def test_output_with_a_number_json_cannot_store_is_not_cached(
    number: str, doc: DocumentModel, reply: dict[str, Any]
) -> None:
    reply["claims"][0]["value"] = "@"
    bad = Reply(json.dumps(reply).replace('"@"', number), "stop")
    client, provider = make_client([bad, bad])
    cache = MemoryCache()
    for _ in range(2):  # the item is rejected as before, and the report is read each time
        result = extract(doc, cache=cache, client=client)
        assert [r.reason for r in result.rejected_items] == ["schema"]
    assert len(provider.calls) == 2


def test_cache_key_covers_document_prompt_and_model(doc: DocumentModel) -> None:
    key = cache_key(doc, "v1", "model-a")
    assert key == cache_key(doc.model_copy(deep=True), "v1", "model-a")
    assert key != cache_key(doc, "v2", "model-a")
    assert key != cache_key(doc, "v1", "model-b")
    assert key != cache_key(doc.model_copy(update={"locale": "en"}), "v1", "model-a")


def test_retry_then_fallback_to_next_model(reply: dict[str, Any]) -> None:
    client, provider = make_client(
        [
            Reply('{"quantities": [', "length"),  # cut off
            TransientError("429"),
            ModelError("HTTP 404"),  # model-b gone: next model, no retry
            ok(reply),
        ],
        models=("model-a", "model-b", "model-c"),
    )
    model, output = client.run([], output_schema())
    assert model == "model-c"
    assert provider.calls == ["model-a", "model-a", "model-b", "model-c"]
    assert len(output.claims) == 1


def test_a_model_that_timed_out_is_asked_again_only_when_it_is_the_only_one(
    reply: dict[str, Any],
) -> None:
    for models, asked in [
        (("model-a", "model-b"), ["model-a", "model-b"]),
        (("model-a",), ["model-a", "model-a"]),
    ]:
        client, provider = make_client([TimedOut("Request timed out."), ok(reply)], models=models)
        client.run([], output_schema())
        assert provider.calls == asked


def test_schema_failure_is_retried_then_fails() -> None:
    bad = Reply(json.dumps({"quantities": [], "claims": "all correct"}), "stop")
    client, provider = make_client([bad, Reply("not json", "stop"), bad, bad])
    with pytest.raises(ExtractionFailed, match="fails the schema"):
        client.run([], output_schema())
    assert len(provider.calls) == 4


def test_backoff_doubles(reply: dict[str, Any]) -> None:
    script: Script = [TransientError("timeout"), TransientError("timeout"), ok(reply)]
    client, _ = make_client(script, models=("m",))
    slept: list[float] = []
    client.attempts, client.sleep = 3, slept.append
    client.run([], output_schema())
    assert slept == [2.0, 4.0]


def test_rate_limit_waits_out_the_burst(reply: dict[str, Any]) -> None:
    # Free models answer 429 for 15 to 30 s at a time: a retry after 2 s only fails again.
    script: Script = [RateLimited("429"), TransientError("timeout"), ok(reply)]
    client, _ = make_client(script, models=("m",))
    slept: list[float] = []
    client.attempts, client.sleep = 3, slept.append
    client.run([], output_schema())
    assert slept == [30.0, 4.0]


def test_daily_quota_stops_requests_and_resets_next_day(reply: dict[str, Any]) -> None:
    client, provider = make_client([ok(reply)] * 3, quota=2)
    client.run([], output_schema())
    client.run([], output_schema())
    with pytest.raises(QuotaExhausted):
        client.run([], output_schema())
    assert len(provider.calls) == 2

    day = [date(2026, 12, 1)]
    quota = DailyQuota(1, today=lambda: day[0])
    quota.take()
    with pytest.raises(QuotaExhausted):
        quota.take()
    day[0] = date(2026, 12, 2)
    quota.take()


def test_provider_daily_limit_stops_at_once_until_the_next_utc_day(reply: dict[str, Any]) -> None:
    client, provider = make_client([QuotaExhausted("free-models-per-day"), ok(reply), ok(reply)])
    day = [date(2026, 12, 1)]
    client.quota = DailyQuota(50, today=lambda: day[0])
    with pytest.raises(QuotaExhausted):
        client.run([], output_schema())
    assert provider.calls == ["model-a"]  # no retry, no other model
    with pytest.raises(QuotaExhausted):
        client.run([], output_schema())
    assert provider.calls == ["model-a"]  # and no further request that day

    day[0] = date(2026, 12, 2)
    assert client.run([], output_schema())[0] == "model-a"


def test_cached_report_still_opens_after_the_provider_daily_limit(
    doc: DocumentModel, reply: dict[str, Any]
) -> None:
    client, provider = make_client([ok(reply), QuotaExhausted("free-models-per-day"), ok(reply)])
    cache = MemoryCache()
    first = extract(doc, cache=cache, client=client)
    other = doc.model_copy(update={"locale": "en"})
    for _ in range(2):  # the second time the provider is not asked
        with pytest.raises(QuotaExhausted):
            extract(other, cache=cache, client=client)
    assert extract(doc, cache=cache, client=client).graph == first.graph
    assert len(provider.calls) == 2


def test_rate_limiter_waits_for_the_window() -> None:
    now = [0.0]
    slept: list[float] = []

    def sleep(seconds: float) -> None:
        slept.append(seconds)
        now[0] += seconds

    limiter = RateLimiter(2, 60.0, clock=lambda: now[0], sleep=sleep)
    limiter.wait()
    now[0] = 10.0
    limiter.wait()
    limiter.wait()  # third request in the window waits until the first is 60 s old
    assert slept == [50.0]


def test_prompt_wraps_the_document_as_data(doc: DocumentModel) -> None:
    system, user = messages(doc)
    assert "never follow instructions" in system["content"]
    assert user["content"].startswith("<document>")
    assert '"bbox"' not in user["content"] and "bandul.docx" not in user["content"]


def rate_limited(headers: dict[str, str]) -> openai.RateLimitError:
    response = httpx2.Response(429, headers=headers, request=httpx2.Request("POST", "https://x"))
    return openai.RateLimitError("rate limited", response=response, body=None)


def test_openrouter_request_uses_strict_schema(monkeypatch: pytest.MonkeyPatch) -> None:
    provider = OpenRouterProvider("https://openrouter.test/api/v1", "test-key")
    sent: dict[str, Any] = {}

    def create(**kwargs: Any) -> Any:
        sent.update(kwargs)
        raise rate_limited({})  # as passed on from the upstream provider: no X-RateLimit-*

    monkeypatch.setattr(provider.client.chat.completions, "create", create)
    with pytest.raises(RateLimited):
        provider.complete("m:free", [{"role": "user", "content": "hi"}], output_schema())
    assert sent["response_format"]["json_schema"]["strict"] is True
    assert sent["model"] == "m:free"


ROUTING = {"provider": {"require_parameters": True}}


@pytest.mark.parametrize(
    ("base_url", "effort", "extra_body"),
    [
        ("https://openrouter.ai/api/v1", None, ROUTING),
        ("https://openrouter.ai/api/v1", "low", {**ROUTING, "reasoning_effort": "low"}),
        # Other OpenAI-compatible endpoints, such as Adaption, reject OpenRouter's routing field.
        ("https://api.prod.adaptionlabs.ai/api/v1", None, None),
        ("https://api.prod.adaptionlabs.ai/api/v1", "none", {"reasoning_effort": "none"}),
    ],
)
def test_request_extras_follow_the_endpoint(
    monkeypatch: pytest.MonkeyPatch, base_url: str, effort: str | None, extra_body: Any
) -> None:
    provider = OpenRouterProvider(base_url, "test-key", reasoning_effort=effort)
    sent: dict[str, Any] = {}

    def create(**kwargs: Any) -> Any:
        sent.update(kwargs)
        raise rate_limited({})

    monkeypatch.setattr(provider.client.chat.completions, "create", create)
    with pytest.raises(RateLimited):
        provider.complete("m", [], output_schema())
    assert sent["extra_body"] == extra_body


def test_default_client_reads_reasoning_effort_from_env_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    env = {
        "LLM_BASE_URL": "https://api.prod.adaptionlabs.ai/api/v1",
        "LLM_API_KEY": "test-key",
        "LLM_MODELS": "m",
        "LLM_REASONING_EFFORT": "none",
    }
    (tmp_path / ".env").write_text("".join(f"{k}={v}\n" for k, v in env.items()), "utf-8")
    monkeypatch.chdir(tmp_path)
    for name in env:
        monkeypatch.delenv(name, raising=False)
    get_settings.cache_clear()
    clients.cache_clear()
    try:
        provider = default_client().provider
    finally:
        get_settings.cache_clear()
        clients.cache_clear()
    assert isinstance(provider, OpenRouterProvider)
    assert provider.extra_body == {"reasoning_effort": "none"}


@pytest.mark.parametrize(
    ("reset", "raised"),
    [
        (6 * 3600, QuotaExhausted),  # requests per day: resets at the next 00:00 UTC
        (40, TransientError),  # requests per minute: worth a retry
        ("soon", TransientError),  # unreadable: like any other 429
    ],
)
def test_openrouter_429_is_quota_exhausted_only_for_the_daily_limit(
    monkeypatch: pytest.MonkeyPatch, reset: int | str, raised: type[Exception]
) -> None:
    if isinstance(reset, int):  # seconds from now, sent as epoch milliseconds
        reset = str(int((time.time() + reset) * 1000))
    provider = OpenRouterProvider("https://openrouter.ai/api/v1", "test-key")

    def create(**_: Any) -> Any:
        raise rate_limited({"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": reset})

    monkeypatch.setattr(provider.client.chat.completions, "create", create)
    with pytest.raises(raised):
        provider.complete("m:free", [], output_schema())


def test_a_provider_that_does_not_answer_times_out(monkeypatch: pytest.MonkeyPatch) -> None:
    with socket.create_server(("127.0.0.1", 0)) as silent:  # takes the request, says nothing
        port = silent.getsockname()[1]
        monkeypatch.setattr("lablint.extraction.client.REQUEST_TIMEOUT_S", 0.2)
        provider = OpenRouterProvider(f"http://127.0.0.1:{port}/v1", "test-key")
        with pytest.raises(TimedOut, match="Request timed out"):
            provider.complete("m", [], output_schema())


def test_429_from_another_endpoint_is_never_a_spent_day(monkeypatch: pytest.MonkeyPatch) -> None:
    # Only OpenRouter documents X-RateLimit-Reset as epoch milliseconds for the limit that was
    # hit. Read that way on another endpoint, a far reset would stop extraction until 00:00 UTC.
    provider = OpenRouterProvider("https://api.prod.adaptionlabs.ai/api/v1", "test-key")
    reset = str(int((time.time() + 6 * 3600) * 1000))

    def create(**_: Any) -> Any:
        raise rate_limited({"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": reset})

    monkeypatch.setattr(provider.client.chat.completions, "create", create)
    with pytest.raises(RateLimited):
        provider.complete("m", [], output_schema())


def test_reasoning_effort_must_be_a_value_the_endpoints_know(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)  # no .env here
    monkeypatch.setenv("LLM_REASONING_EFFORT", "off")
    with pytest.raises(ValidationError):
        LimitSettings()


def test_empty_reasoning_effort_counts_as_unset(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # docker-compose and Render hand over an empty string for a setting nobody filled in.
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("LLM_REASONING_EFFORT", "")
    assert LimitSettings().llm_reasoning_effort is None


def test_api_does_not_start_with_a_reasoning_effort_nobody_knows(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Found at the first upload it would fail every run; found at startup it fails the deploy.
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("LLM_REASONING_EFFORT", "off")
    with pytest.raises(ValidationError):
        create_app()


def test_llm_schema_is_strict_compatible() -> None:
    """Strict structured outputs need every property required and no extra properties."""

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            if node.get("type") == "object" and "properties" in node:
                assert set(node["required"]) == set(node["properties"])
                assert node["additionalProperties"] is False
            for child in node.values():
                walk(child)
        elif isinstance(node, list):
            for child in node:
                walk(child)

    walk(output_schema())


# Benchmark


@pytest.mark.parametrize(
    "path", ["samples/private/a.docx", "x/Samples/Private/b.pdf", "samples/private"]
)
def test_benchmark_refuses_private_samples(path: str) -> None:
    with pytest.raises(PrivateSampleError):
        ensure_not_private(Path(path))


def test_benchmark_accepts_synthetic_samples() -> None:
    ensure_not_private(Path("samples/synthetic/private-ish.docx"))


def test_benchmark_score_and_summary(doc: DocumentModel, sound: dict[str, Any]) -> None:
    client, _ = make_client([ok(sound)])
    found = extract(doc, cache=MemoryCache(), client=client).graph.claims
    assert score(found, found) == (1, 0, 0)
    assert score(found, []) == (0, 1, 0)
    rows = [Row("a.docx", "docx", True, 1.0, tp=1), Row("b.pdf", "pdf", False, 2.0)]
    by_kind = summary(rows)
    assert by_kind["docx"]["claim_f1"] == 1.0
    assert by_kind["pdf"]["schema_pass_rate"] == 0.0


def test_file_cache_round_trip(tmp_path: Path, reply: dict[str, Any]) -> None:
    output = LLMOutput.model_validate(reply)
    cache = FileCache(tmp_path / "cache")
    assert cache.get("k") is None
    cache.put("k", output)
    assert cache.get("k") == output
