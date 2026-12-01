"""Run executor: a thread pool inside the API process (ADR-3). Postgres is the queue."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import structlog

log = structlog.get_logger(__name__)

_pool: ThreadPoolExecutor | None = None


def start(workers: int) -> None:
    global _pool
    _pool = ThreadPoolExecutor(workers, thread_name_prefix="run")


def stop() -> None:
    global _pool
    if _pool is not None:
        _pool.shutdown(wait=False, cancel_futures=True)
        _pool = None


def enqueue(fn: Callable[..., Any], *args: Any) -> None:
    """Run ``fn`` on the pool. Without a started pool (scripts, tests) it runs inline."""
    if _pool is None:
        _logged(fn, *args)
    else:
        _pool.submit(_logged, fn, *args)


def _logged(fn: Callable[..., Any], *args: Any) -> None:
    try:
        fn(*args)
    except Exception:
        log.exception("job_failed", job=fn.__name__)
