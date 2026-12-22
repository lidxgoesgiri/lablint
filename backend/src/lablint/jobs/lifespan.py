"""Background work in the API process: the run executor, the cleanup loop (ADR-3), and on Render
the requests that keep the API awake and the check of the model."""

import threading
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from urllib.request import Request, urlopen

import structlog
from fastapi import FastAPI

from lablint.jobs import executor
from lablint.jobs.cleanup import cleanup
from lablint.jobs.model_check import check_model
from lablint.services.run_pipeline import recover_runs
from lablint.services.settings import get_run_settings

log = structlog.get_logger(__name__)


@asynccontextmanager
async def run_jobs(_: FastAPI) -> AsyncIterator[None]:
    settings = get_run_settings()
    executor.start(settings.run_workers)
    stop = threading.Event()
    # Only the deployed API asks its model: a development server would spend the quota on it.
    jobs = (cleanup, check_model) if settings.render_external_url else (cleanup,)
    threading.Thread(
        target=_background, args=(stop, settings.cleanup_interval_s, jobs), daemon=True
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


def _background(
    stop: threading.Event, interval: float, jobs: tuple[Callable[[], None], ...]
) -> None:
    # Off the startup path: a sleeping Neon database must not delay the first request.
    _run(recover_runs, *jobs)
    while not stop.wait(interval):
        _run(*jobs)


def _run(*jobs: Callable[[], None]) -> None:
    for job in jobs:
        try:
            job()
        except Exception:
            log.exception("job_failed", job=job.__name__)


def _keep_awake(stop: threading.Event, url: str, interval: float) -> None:
    # Render's free plan puts a service to sleep after 15 minutes without a request from outside,
    # and then refuses most of the requests that would wake it.
    request = Request(f"{url}/api/v1/health", headers={"User-Agent": "lablint-keep-awake"})
    while not stop.wait(interval):
        try:
            urlopen(request, timeout=30).close()
        except Exception:
            log.exception("job_failed", job="keep_awake")
