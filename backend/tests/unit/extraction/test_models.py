"""Which models a visitor may pick, and that a pick goes to the provider that has the model."""

from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from lablint.core.config import get_settings
from lablint.extraction import ExtractionFailed, Offered, client_for, clients, offered
from lablint.extraction.client import OpenRouterProvider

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
    assert client.models == ["deepseek-v4-flash"]
    provider = client.provider
    assert isinstance(provider, OpenRouterProvider)
    assert provider.client.base_url.host == "api.prod.adaptionlabs.ai"
    assert provider.extra_body == {"reasoning_effort": "none"}


def test_picks_from_one_provider_share_its_daily_quota(configure: Callable[..., None]) -> None:
    configure(**TWO_PROVIDERS)
    # Each pick with a quota of its own would multiply the day's allowance.
    assert client_for("vendor/other").quota is client_for(ERNIE).quota
    assert client_for("deepseek-v4-flash").quota is not client_for(ERNIE).quota


def test_a_model_nobody_offers_fails_the_extraction(configure: Callable[..., None]) -> None:
    configure(**TWO_PROVIDERS)
    with pytest.raises(ExtractionFailed):
        client_for("made-up")


def test_without_a_pick_the_first_provider_tries_its_models_in_order(
    configure: Callable[..., None],
) -> None:
    configure(**TWO_PROVIDERS)
    assert client_for(None).models == [ERNIE, "vendor/other"]
