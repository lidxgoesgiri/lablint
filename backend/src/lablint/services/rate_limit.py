"""Per-IP rate limit for unauthenticated endpoints (ADR-14)."""

import hmac
import threading
import time
from collections import OrderedDict, deque

from fastapi import Request

from lablint.core.config import get_settings
from lablint.core.errors import ProblemError
from lablint.services.settings import get_run_settings

WINDOW_S = 3600.0
MAX_KEYS = 10_000  # forged addresses cannot grow the memory past this many
MAX_ADDRESS = 64  # characters kept of an address; an IP address has at most 45

# shortcut: in-process memory, so limits reset on restart and are per instance. Fine for one
# Render instance; move to Postgres or Redis if the API ever runs more than one.
# Least recently used first. Every deque in it holds at least one hit.
_hits: OrderedDict[tuple[str, str, str], deque[float]] = OrderedDict()
_lock = threading.Lock()


def rate_limit(request: Request, bucket: str, per_hour: int) -> None:
    """Count the request for its visitor, and for its edge address unless it came through Vercel.

    The visitor is the first X-Forwarded-For entry. The Vercel rewrite overwrites that header
    with the visitor's address and adds ORIGIN_SECRET, so such a request counts for its visitor
    only. A client calling Render directly can forge the entry, so a request without the secret
    also counts for its edge address: CF-Connecting-IP, which Cloudflare sets in front of Render
    and refuses to take from a client. Without either header, the peer address stands in.
    """
    peer = request.client.host if request.client else "unknown"
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip() or peer
    limits = {(bucket, "visitor", visitor[:MAX_ADDRESS]): per_hour}
    # Vercel's requests lack the secret while it is unset on either side. Their edge address is
    # Vercel's, shared by every visitor: its limit is a flood cap (RunSettings.edge_limit_factor).
    factor = get_run_settings().edge_limit_factor
    if factor > 0 and not _through_vercel(request):
        edge = request.headers.get("cf-connecting-ip", "").strip() or peer
        limits[(bucket, "edge", edge[:MAX_ADDRESS])] = per_hour * factor
    at = time.monotonic()
    with _lock:
        recent = {key: _recent(key, at) for key in limits}
        if any(len(recent[key]) >= limit for key, limit in limits.items()):
            raise ProblemError(429, "rate_limited", "Too many requests. Try again later.")
        for key, hits in recent.items():
            hits.append(at)
            _hits[key] = hits
        # Least recently used first: keys whose hits all expired, then any past MAX_KEYS.
        while _hits and (len(_hits) > MAX_KEYS or next(iter(_hits.values()))[-1] <= at - WINDOW_S):
            _hits.popitem(last=False)


def _through_vercel(request: Request) -> bool:
    """Whether the request carries ORIGIN_SECRET, which only the Vercel rewrite adds."""
    secret = get_settings().origin_secret
    expected = secret.get_secret_value().encode() if secret else b""
    sent = request.headers.get("x-origin-secret", "").encode()
    return bool(expected) and hmac.compare_digest(sent, expected)


def _recent(key: tuple[str, str, str], at: float) -> deque[float]:
    """The hits of ``key`` within the window. A key left without any is dropped."""
    hits = _hits.get(key, deque())
    while hits and hits[0] <= at - WINDOW_S:
        hits.popleft()
    if hits:
        _hits.move_to_end(key)
    else:
        _hits.pop(key, None)
    return hits


def reset() -> None:
    with _lock:
        _hits.clear()
