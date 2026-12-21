import time
from collections.abc import Iterator

import pytest
from starlette.requests import Request

from lablint.core.errors import ProblemError
from lablint.services import rate_limit
from lablint.services.settings import get_run_settings

EDGE = "203.0.113.7"  # what Cloudflare puts in CF-Connecting-IP


@pytest.fixture(autouse=True)
def fresh(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    # Small numbers keep the counts readable: 2 an hour, and 5 times that per edge address.
    monkeypatch.setenv("EDGE_LIMIT_FACTOR", "5")
    get_run_settings.cache_clear()
    rate_limit.reset()
    yield
    rate_limit.reset()
    get_run_settings.cache_clear()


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
) -> bool:
    """Whether a request with these addresses gets through."""
    headers = [(b"x-forwarded-for", forwarded.encode())] if forwarded else []
    if edge:
        headers.append((b"cf-connecting-ip", edge.encode()))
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
