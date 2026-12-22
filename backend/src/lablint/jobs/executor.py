"""Run executor: thread pools inside the API process (ADR-3). Postgres is the queue."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import structlog

log = structlog.get_logger(__name__)

_pools: dict[str, ThreadPoolExecutor] = {}


def start(workers: int) -> None:
    for name in ("run", "quick"):
        _pools[name] = ThreadPoolExecutor(workers, thread_name_prefix=name)


def stop() -> None:
    for pool in _pools.values():
        pool.shutdown(wait=False, cancel_futures=True)
    _pools.clear()


def enqueue(fn: Callable[..., Any], *args: Any, quick: bool = False) -> None:
    """Run ``fn`` on a pool. Without started pools (scripts, tests) it runs inline.

    ``quick`` is for work that waits for no model. It has workers of its own, because a model
    that hangs keeps the others busy for minutes.
    """
    if _pools:
        _pools["quick" if quick else "run"].submit(_logged, fn, *args)
    else:
        _logged(fn, *args)


def _logged(fn: Callable[..., Any], *args: Any) -> None:
    try:
        fn(*args)
    except Exception:
        log.exception("job_failed", job=fn.__name__)
