"""Per-IP rate limit for unauthenticated endpoints (ADR-14)."""

import threading
import time
from collections import defaultdict, deque

from fastapi import Request

from lablint.core.errors import ProblemError

WINDOW_S = 3600.0

# shortcut: in-process memory, so limits reset on restart and are per instance. Fine for one
# Render instance; move to Postgres or Redis if the API ever runs more than one.
_hits: dict[tuple[str, str], deque[float]] = defaultdict(deque)
_lock = threading.Lock()


def client_ip(request: Request) -> str:
    # Vercel and Render put the client first in X-Forwarded-For.
    # shortcut: a client calling Render directly can spoof it; acceptable for the demo.
    forwarded = request.headers.get("x-forwarded-for", "")
    first = forwarded.split(",")[0].strip()
    return first or (request.client.host if request.client else "unknown")


def rate_limit(bucket: str, ip: str, per_hour: int) -> None:
    at = time.monotonic()
    with _lock:
        hits = _hits[(bucket, ip)]
        while hits and hits[0] <= at - WINDOW_S:
            hits.popleft()
        if len(hits) >= per_hour:
            raise ProblemError(429, "rate_limited", "Too many requests. Try again later.")
        hits.append(at)


def reset() -> None:
    with _lock:
        _hits.clear()
