"""Background work in the API process: the run executor, the cleanup loop (ADR-3), and the
requests that keep the API awake on Render."""

import threading
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from urllib.request import Request, urlopen

import structlog
from fastapi import FastAPI

from lablint.jobs import executor
from lablint.jobs.cleanup import cleanup
from lablint.services.run_pipeline import recover_runs
from lablint.services.settings import get_run_settings

log = structlog.get_logger(__name__)


@asynccontextmanager
async def run_jobs(_: FastAPI) -> AsyncIterator[None]:
    settings = get_run_settings()
    executor.start(settings.run_workers)
    stop = threading.Event()
    threading.Thread(
        target=_background, args=(stop, settings.cleanup_interval_s), daemon=True
    ).start()
    if settings.render_external_url and settings.keep_awake_interval_s > 0:
        threading.Thread(
            target=_keep_awake,
            args=(stop, settings.render_external_url, settings.keep_awake_interval_s),
            name="keep-awake",
            daemon=True,
        ).start()
    yield
    stop.set()
    executor.stop()


def _background(stop: threading.Event, interval: float) -> None:
    # Off the startup path: a sleeping Neon database must not delay the first request.
    for job in (recover_runs, cleanup):
        try:
            job()
        except Exception:
            log.exception("job_failed", job=job.__name__)
    while not stop.wait(interval):
        try:
            cleanup()
        except Exception:
            log.exception("job_failed", job="cleanup")


def _keep_awake(stop: threading.Event, url: str, interval: float) -> None:
    # Render's free plan puts a service to sleep after 15 minutes without a request from outside,
    # and then refuses most of the requests that would wake it.
    request = Request(f"{url}/api/v1/health", headers={"User-Agent": "lablint-keep-awake"})
    while not stop.wait(interval):
        try:
            urlopen(request, timeout=30).close()
        except Exception:
            log.exception("job_failed", job="keep_awake")
