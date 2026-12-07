"""Which models a visitor may pick, and that a pick goes to the provider that has the model."""

from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from lablint.core.config import get_settings
from lablint.extraction import (
    ExtractionFailed,
    FallbackClient,
    Offered,
    QuotaExhausted,
    client_for,
    clients,
    offered,
)
from lablint.extraction.client import (
    DailyQuota,
    LLMClient,
    OpenRouterProvider,
    RateLimiter,
    Reply,
    TransientError,
)

ADAPTION = "https://api.prod.adaptionlabs.ai/api/v1"
ERNIE = "baidu/ernie-5.5-flash-preview:free"
TWO_PROVIDERS = {
    "LLM_API_KEY": "key-one",
    "LLM_MODELS": f"{ERNIE}, vendor/other",
    "LLM2_BASE_URL": ADAPTION,
    "LLM2_API_KEY": "key-two",
    "LLM2_MODELS": "deepseek-v4-flash",
    "LLM2_REASONING_EFFORT": "none",
}
NAMES = ("BASE_URL", "API_KEY", "MODELS", "REASONING_EFFORT", "DAILY_QUOTA", "REQUESTS_PER_MINUTE")


@pytest.fixture
def configure(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Callable[..., None]]:
    """Sets the provider settings for one test: no .env, nothing left over from the shell."""

    def apply(**env: str) -> None:
        monkeypatch.chdir(tmp_path)
        for prefix in ("LLM_", "LLM2_"):
            for name in NAMES:
                monkeypatch.delenv(prefix + name, raising=False)
        for name, value in env.items():
            monkeypatch.setenv(name, value)
        get_settings.cache_clear()
        clients.cache_clear()

    yield apply
    get_settings.cache_clear()
    clients.cache_clear()


def test_models_of_both_providers_are_offered_by_name_with_the_first_recommended(
    configure: Callable[..., None],
) -> None:
    configure(**TWO_PROVIDERS)
    assert offered() == [
        Offered(ERNIE, "ernie-5.5-flash-preview", True),
        Offered("vendor/other", "other", False),
        Offered("deepseek-v4-flash", "deepseek-v4-flash", False),
    ]


def test_a_provider_without_a_key_offers_nothing(configure: Callable[..., None]) -> None:
    configure(LLM_MODELS="vendor/model", LLM2_BASE_URL=ADAPTION, LLM2_MODELS="deepseek-v4-flash")
    assert offered() == []


def test_a_picked_model_goes_to_its_own_provider_and_no_other_model(
    configure: Callable[..., None],
) -> None:
    configure(**TWO_PROVIDERS)
    client = client_for("deepseek-v4-flash")
    assert isinstance(client, LLMClient)
    assert client.models == ["deepseek-v4-flash"]
    provider = client.provider
    assert isinstance(provider, OpenRouterProvider)
    assert provider.client.base_url.host == "api.prod.adaptionlabs.ai"
    assert provider.extra_body == {"reasoning_effort": "none"}


def test_picks_from_one_provider_share_its_daily_quota(configure: Callable[..., None]) -> None:
    configure(**TWO_PROVIDERS)
    # Each pick with a quota of its own would multiply the day's allowance.
    other, ernie, deepseek = (
        client_for("vendor/other"),
        client_for(ERNIE),
        client_for("deepseek-v4-flash"),
    )
    assert isinstance(other, LLMClient) and isinstance(ernie, LLMClient)
    assert isinstance(deepseek, LLMClient)
    assert other.quota is ernie.quota
    assert deepseek.quota is not ernie.quota


def test_a_model_nobody_offers_fails_the_extraction(configure: Callable[..., None]) -> None:
    configure(**TWO_PROVIDERS)
    with pytest.raises(ExtractionFailed):
        client_for("made-up")


def test_without_a_pick_all_providers_are_tried_in_order(
    configure: Callable[..., None],
) -> None:
    configure(**TWO_PROVIDERS)
    assert client_for(None).models == [ERNIE, "vendor/other", "deepseek-v4-flash"]


def test_fallback_client_tries_second_provider_when_first_fails_or_hits_quota() -> None:
    empty_graph = '{"quantities":[],"formulas":[],"claims":[],"statements":[]}'

    class FailingProvider:
        def complete(
            self, model: str, messages: list[dict[str, str]], schema: dict[str, object]
        ) -> Reply:
            raise TransientError("timeout")

    class OkProvider:
        def complete(
            self, model: str, messages: list[dict[str, str]], schema: dict[str, object]
        ) -> Reply:
            return Reply(empty_graph, "stop")

    p1 = LLMClient(
        FailingProvider(),
        ["deepseek-v4-flash"],
        limiter=RateLimiter(10),
        quota=DailyQuota(10),
        attempts=1,
        sleep=lambda _: None,
    )
    p2 = LLMClient(
        OkProvider(),
        ["particle-ai/particle-1:free"],
        limiter=RateLimiter(10),
        quota=DailyQuota(10),
        attempts=1,
        sleep=lambda _: None,
    )
    model, output = FallbackClient((p1, p2)).run([], {})
    assert model == "particle-ai/particle-1:free"
    assert output.claims == []

    # When provider 1 hits daily quota, provider 2 still answers.
    exhausted = LLMClient(
        OkProvider(),
        ["deepseek-v4-flash"],
        limiter=RateLimiter(10),
        quota=DailyQuota(0),
        attempts=1,
        sleep=lambda _: None,
    )
    model2, _ = FallbackClient((exhausted, p2)).run([], {})
    assert model2 == "particle-ai/particle-1:free"

    # When every provider is out of quota, QuotaExhausted is raised.
    exhausted2 = LLMClient(
        OkProvider(),
        ["particle-ai/particle-1:free"],
        limiter=RateLimiter(10),
        quota=DailyQuota(0),
        attempts=1,
        sleep=lambda _: None,
    )
    with pytest.raises(QuotaExhausted):
        FallbackClient((exhausted, exhausted2)).run([], {})
