import time
from collections.abc import Iterator

import pytest
from starlette.requests import Request

from lablint.core.config import get_settings
from lablint.core.errors import ProblemError
from lablint.services import rate_limit
from lablint.services.settings import get_run_settings

EDGE = "203.0.113.7"  # what Cloudflare puts in CF-Connecting-IP
SECRET = "a7f3c9e1d2b84f6a0c5e7d9b1a3f5c7e"  # ORIGIN_SECRET, which the Vercel rewrite sends


@pytest.fixture(autouse=True)
def fresh(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    # Small numbers keep the counts readable: 2 an hour, and 5 times that per edge address.
    monkeypatch.setenv("EDGE_LIMIT_FACTOR", "5")
    monkeypatch.delenv("ORIGIN_SECRET", raising=False)
    get_run_settings.cache_clear()
    get_settings.cache_clear()
    rate_limit.reset()
    yield
    rate_limit.reset()
    get_run_settings.cache_clear()
    get_settings.cache_clear()


def configure_secret(monkeypatch: pytest.MonkeyPatch, value: str) -> None:
    monkeypatch.setenv("ORIGIN_SECRET", value)
    get_settings.cache_clear()


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    now = [1000.0]
    monkeypatch.setattr(time, "monotonic", lambda: now[0])
    return now


def hit(
    bucket: str = "submissions",
    per_hour: int = 2,
    *,
    forwarded: str = "",
    edge: str = "",
    peer: str = "10.0.0.1",
    secret: str | None = None,
) -> bool:
    """Whether a request with these addresses, and this x-origin-secret header, gets through."""
    headers = [(b"x-forwarded-for", forwarded.encode())] if forwarded else []
    if edge:
        headers.append((b"cf-connecting-ip", edge.encode()))
    if secret is not None:
        headers.append((b"x-origin-secret", secret.encode()))
    request = Request({"type": "http", "headers": headers, "client": (peer, 50000)})
    try:
        rate_limit.rate_limit(request, bucket, per_hour)
    except ProblemError as exc:
        assert (exc.status, exc.code) == (429, "rate_limited")
        return False
    return True


def test_a_visitor_is_limited_by_the_first_forwarded_address() -> None:
    assert [hit(forwarded="198.51.100.1, 10.1.2.3") for _ in range(3)] == [True, True, False]
    assert hit(forwarded="198.51.100.2, 10.1.2.3")


def test_a_forged_first_address_is_still_limited_by_the_edge_address() -> None:
    # Calling Render directly, a client can put anything first in X-Forwarded-For.
    passed = [hit(forwarded=f"198.51.100.{i}, {EDGE}", edge=EDGE) for i in range(12)]

    assert passed == [True] * 10 + [False] * 2  # 2 an hour, and 5 times that per edge address


def test_the_edge_address_is_cf_connecting_ip_rather_than_the_peer() -> None:
    # Render's balancer connects from another internal address on each request.
    passed = [hit(forwarded=f"198.51.100.{i}", edge=EDGE, peer=f"10.0.0.{i}") for i in range(11)]

    assert passed.count(True) == 10
    assert hit(forwarded="198.51.100.99", edge="203.0.113.8", peer="10.0.0.1")


def test_without_cf_connecting_ip_the_edge_address_is_the_peer() -> None:
    passed = [hit(forwarded=f"198.51.100.{i}", peer="127.0.0.1") for i in range(11)]

    assert passed.count(True) == 10
    assert hit(forwarded="198.51.100.99", peer="127.0.0.2")


def test_a_refused_request_is_not_counted() -> None:
    assert [hit(forwarded="198.51.100.1", edge=EDGE) for _ in range(3)] == [True, True, False]

    # The refused third request took nothing from the edge address: 8 of its 10 are left.
    assert sum(hit(forwarded=f"198.51.100.{i}", edge=EDGE) for i in range(2, 12)) == 8


def test_each_bucket_counts_on_its_own() -> None:
    assert [hit("submissions", forwarded="198.51.100.1") for _ in range(3)] == [True, True, False]
    assert hit("uploads", forwarded="198.51.100.1")


def test_a_key_is_dropped_once_its_hits_expire(clock: list[float]) -> None:
    hit(forwarded="198.51.100.1", edge=EDGE)
    assert len(rate_limit._hits) == 2  # the visitor and the edge address

    clock[0] += rate_limit.WINDOW_S
    hit(forwarded="198.51.100.2", edge="203.0.113.8")

    assert set(rate_limit._hits) == {
        ("submissions", "visitor", "198.51.100.2"),
        ("submissions", "edge", "203.0.113.8"),
    }


def test_the_number_of_keys_is_bounded(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(rate_limit, "MAX_KEYS", 3)

    for i in range(5):
        assert hit(forwarded=f"198.51.100.{i}", edge=EDGE)

    assert len(rate_limit._hits) == 3
    assert ("submissions", "edge", EDGE) in rate_limit._hits  # used by every request
    assert ("submissions", "visitor", "198.51.100.4") in rate_limit._hits
    assert ("submissions", "visitor", "198.51.100.0") not in rate_limit._hits


def test_a_long_forged_address_is_cut_short() -> None:
    hit(forwarded="1" * 10_000)

    assert max(len(address) for _, _, address in rate_limit._hits) <= 64


def test_by_default_the_edge_limit_is_a_flood_cap(monkeypatch: pytest.MonkeyPatch) -> None:
    # Through the Vercel rewrite every visitor shares Vercel's edge address: their own traffic
    # must never reach its limit, and a flood of junk must not lock them all out cheaply.
    monkeypatch.delenv("EDGE_LIMIT_FACTOR")
    get_run_settings.cache_clear()
    passed = [hit(forwarded=f"198.51.100.{i}", edge=EDGE) for i in range(101)]

    assert passed == [True] * 100 + [False]  # 2 an hour, 50 times that per edge address


def test_the_edge_limit_can_be_turned_off(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("EDGE_LIMIT_FACTOR", "0")
    get_run_settings.cache_clear()

    assert all(hit(forwarded=f"198.51.100.{i}", edge=EDGE) for i in range(60))
    assert [hit(forwarded="198.51.100.200", edge=EDGE) for _ in range(3)] == [True, True, False]


def test_through_vercel_each_visitor_is_limited_on_their_own(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Vercel puts the visitor first in X-Forwarded-For and adds the secret; Cloudflare then sees
    # Vercel's address, which every visitor shares and which must not cap them together.
    configure_secret(monkeypatch, SECRET)

    def via_vercel(visitor: str) -> bool:
        return hit(forwarded=f"{visitor},{EDGE}, 172.68.164.67", edge=EDGE, secret=SECRET)

    assert all(via_vercel(f"198.51.100.{i}") for i in range(12))  # past the edge address's 10
    assert [via_vercel("198.51.100.1") for _ in range(2)] == [True, False]  # its own 2 an hour


@pytest.mark.parametrize(
    "sent",
    [
        None,
        "a guess",
        SECRET[:-1],
        SECRET + "0",
        "$ORIGIN_SECRET",  # what Vercel sends while its own ORIGIN_SECRET is unset
    ],
)
def test_without_the_right_secret_the_edge_address_still_limits(
    monkeypatch: pytest.MonkeyPatch, sent: str | None
) -> None:
    configure_secret(monkeypatch, SECRET)
    passed = [hit(forwarded=f"198.51.100.{i}, {EDGE}", edge=EDGE, secret=sent) for i in range(12)]

    assert passed == [True] * 10 + [False] * 2


@pytest.mark.parametrize("sent", ["", "$ORIGIN_SECRET", SECRET])
@pytest.mark.parametrize("configured", [None, ""])  # Render hands over "" for an unset value
def test_without_a_configured_secret_nothing_changes(
    monkeypatch: pytest.MonkeyPatch, configured: str | None, sent: str
) -> None:
    if configured is not None:
        configure_secret(monkeypatch, configured)
    passed = [hit(forwarded=f"198.51.100.{i}, {EDGE}", edge=EDGE, secret=sent) for i in range(12)]

    assert passed == [True] * 10 + [False] * 2
