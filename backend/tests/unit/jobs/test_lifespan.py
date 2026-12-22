"""On Render the API asks for its own health, so that the free plan does not put it to sleep, and
asks its model for a reading, so that somebody notices when that is gone."""

import threading
from collections.abc import Callable, Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from queue import Queue

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from lablint.jobs import lifespan
from lablint.services.settings import get_run_settings


@pytest.fixture
def asked(monkeypatch: pytest.MonkeyPatch) -> Iterator["Queue[str]"]:
    """The paths asked for at the API's public address, which refuses every request."""
    paths: Queue[str] = Queue()

    class Refuse(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            paths.put(self.path)
            self.send_error(503)

        def log_message(self, format: str, *args: object) -> None:
            pass

    host = HTTPServer(("127.0.0.1", 0), Refuse)
    threading.Thread(target=host.serve_forever, daemon=True).start()
    monkeypatch.setenv("RENDER_EXTERNAL_URL", f"http://127.0.0.1:{host.server_port}")
    monkeypatch.setenv("KEEP_AWAKE_INTERVAL_S", "0.01")
    monkeypatch.setattr(lifespan, "recover_runs", lambda: None)
    monkeypatch.setattr(lifespan, "cleanup", lambda: None)
    monkeypatch.setattr(lifespan, "check_model", lambda: None)
    get_run_settings.cache_clear()
    yield paths
    host.shutdown()
    host.server_close()
    get_run_settings.cache_clear()


def test_asks_for_its_own_health_again_and_again_even_when_refused(asked: "Queue[str]") -> None:
    with TestClient(FastAPI(lifespan=lifespan.run_jobs)):
        assert [asked.get(timeout=5) for _ in range(3)] == ["/api/v1/health"] * 3


@pytest.mark.parametrize(
    ("name", "value"), [("RENDER_EXTERNAL_URL", ""), ("KEEP_AWAKE_INTERVAL_S", "0")]
)
def test_asks_for_nothing_off_render_or_when_told_to_sleep(
    asked: "Queue[str]", monkeypatch: pytest.MonkeyPatch, name: str, value: str
) -> None:
    monkeypatch.setenv(name, value)
    get_run_settings.cache_clear()
    before = set(threading.enumerate())
    with TestClient(FastAPI(lifespan=lifespan.run_jobs)):
        assert "keep-awake" not in {thread.name for thread in set(threading.enumerate()) - before}


@pytest.mark.parametrize(
    ("url", "in_each_round"),
    [("http://127.0.0.1:9", ["cleanup", "check_model"]), ("", ["cleanup"])],
)
def test_asks_the_model_at_startup_and_in_every_round_on_render_only(
    monkeypatch: pytest.MonkeyPatch, url: str, in_each_round: list[str]
) -> None:
    done = Queue[str]()

    def job(name: str) -> Callable[[], None]:
        def fail() -> None:
            done.put(name)
            raise RuntimeError("a job that fails does not stop the others")

        return fail

    for name in ("recover_runs", "cleanup", "check_model"):
        monkeypatch.setattr(lifespan, name, job(name))
    monkeypatch.setenv("RENDER_EXTERNAL_URL", url)
    monkeypatch.setenv("CLEANUP_INTERVAL_S", "0.01")
    get_run_settings.cache_clear()
    try:
        with TestClient(FastAPI(lifespan=lifespan.run_jobs)):
            seen = [done.get(timeout=5) for _ in range(1 + 3 * len(in_each_round))]
    finally:
        get_run_settings.cache_clear()

    assert seen == ["recover_runs", *in_each_round * 3]
