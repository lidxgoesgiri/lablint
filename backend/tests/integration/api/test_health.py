import os
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi import Request, Response
from fastapi.testclient import TestClient

from lablint.ingestion.limits import MAX_FILE_BYTES
from lablint.jobs import model_check
from lablint.main import MAX_BODY_BYTES, create_app
from lablint.services.settings import get_run_settings
from tests.conftest import DEAD_DATABASE_URL, ClientFactory


def test_health_is_ok_even_with_a_wrong_database_url(make_client: ClientFactory) -> None:
    response = make_client(DEAD_DATABASE_URL).get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_ready_returns_problem_when_database_is_down(make_client: ClientFactory) -> None:
    response = make_client(DEAD_DATABASE_URL).get("/api/v1/ready")

    assert response.status_code == 503
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json() == {
        "type": "about:blank",
        "title": "Service Unavailable",
        "status": 503,
        "detail": "The database is not reachable.",
        "code": "database_unavailable",
    }


@pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"), reason="TEST_DATABASE_URL not set")
def test_ready_is_ok_when_database_is_up(make_client: ClientFactory) -> None:
    response = make_client(os.environ["TEST_DATABASE_URL"]).get("/api/v1/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"), reason="TEST_DATABASE_URL not set")
def test_ready_returns_problem_when_the_model_is_silent(
    make_client: ClientFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(model_check, "silent", True)

    response = make_client(os.environ["TEST_DATABASE_URL"]).get("/api/v1/ready")

    assert response.status_code == 503
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["code"] == "model_silent"


def test_unknown_route_returns_problem(make_client: ClientFactory) -> None:
    response = make_client(DEAD_DATABASE_URL).get("/api/v1/nope")

    assert response.status_code == 404
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["code"] == "not_found"


def test_unhandled_error_returns_problem_with_request_id() -> None:
    app = create_app()

    @app.get("/boom")
    def boom() -> None:
        raise RuntimeError("boom")

    response = TestClient(app).get("/boom")

    assert response.status_code == 500
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["code"] == "internal_error"
    assert response.headers["x-request-id"]


def test_request_id_is_echoed_only_when_valid(make_client: ClientFactory) -> None:
    client = make_client(DEAD_DATABASE_URL)

    echoed = client.get("/api/v1/health", headers={"X-Request-ID": "abc-123"})
    replaced = client.get("/api/v1/health", headers={"X-Request-ID": "bad id\nwith newline"})

    assert echoed.headers["x-request-id"] == "abc-123"
    assert replaced.headers["x-request-id"] not in ("", "bad id\nwith newline")


def test_request_body_over_limit_by_content_length_returns_413() -> None:
    app = create_app()

    @app.post("/echo")
    async def echo(request: Request) -> dict[str, int]:
        return {"size": len(await request.body())}

    client = TestClient(app)
    ok = client.post("/echo", content=b"x" * 1024)
    assert ok.status_code == 200
    assert ok.json() == {"size": 1024}

    too_large = client.post("/echo", content=b"x" * (MAX_BODY_BYTES + 1))
    assert too_large.status_code == 413
    assert too_large.headers["content-type"] == "application/problem+json"
    assert too_large.json()["code"] == "payload_too_large"
    assert too_large.headers["x-request-id"]


def test_streamed_request_body_over_limit_returns_413() -> None:
    app = create_app()

    @app.post("/echo")
    async def echo(request: Request) -> dict[str, int]:
        return {"size": len(await request.body())}

    def chunks() -> Iterator[bytes]:
        chunk = b"a" * (256 * 1024)
        for _ in range(5):
            yield chunk

    response = TestClient(app).post("/echo", content=chunks())
    assert response.status_code == 413
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["code"] == "payload_too_large"
    assert response.headers["x-request-id"]


def test_upload_put_uses_file_limit_instead_of_json_limit() -> None:
    app = create_app()

    @app.put("/api/v1/uploads/test-limit/echo")
    async def put_test(request: Request) -> dict[str, int]:
        return {"size": len(await request.body())}

    client = TestClient(app)
    over_json = client.put("/api/v1/uploads/test-limit/echo", content=b"x" * (MAX_BODY_BYTES + 10))
    assert over_json.status_code == 200
    assert over_json.json() == {"size": MAX_BODY_BYTES + 10}

    over_file = client.put(
        "/api/v1/uploads/test-limit/echo",
        content=b"",
        headers={"Content-Length": str(MAX_FILE_BYTES + 1)},
    )
    assert over_file.status_code == 413
    assert over_file.headers["content-type"] == "application/problem+json"
    assert over_file.json()["code"] == "payload_too_large"


def test_every_response_carries_the_security_headers(make_client: ClientFactory) -> None:
    client = make_client(DEAD_DATABASE_URL)

    for response in (client.get("/api/v1/health"), client.get("/api/v1/nope")):
        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.headers["x-frame-options"] == "DENY"
        assert response.headers["referrer-policy"] == "no-referrer"
        assert response.headers["cache-control"] == "no-store"


def test_a_route_keeps_its_own_cache_control() -> None:
    app = create_app()

    @app.get("/cached")
    def cached(response: Response) -> dict[str, str]:
        response.headers["Cache-Control"] = "public, max-age=60"
        return {}

    response = TestClient(app).get("/cached")

    assert response.headers["cache-control"] == "public, max-age=60"
    assert response.headers["x-content-type-options"] == "nosniff"


def test_uploads_may_come_from_each_listed_frontend_origin(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("FRONTEND_ORIGIN", "https://lablint.vercel.app, https://preview.example,")
    get_run_settings.cache_clear()
    try:
        client = TestClient(create_app())
    finally:
        get_run_settings.cache_clear()

    def preflight(origin: str) -> Any:
        headers = {"Origin": origin, "Access-Control-Request-Method": "PUT"}
        return client.options("/api/v1/uploads/some-id", headers=headers)

    for origin in ("https://lablint.vercel.app", "https://preview.example"):
        response = preflight(origin)
        assert response.status_code == 200
        assert response.headers["access-control-allow-origin"] == origin
    refused = preflight("https://elsewhere.example")
    assert refused.status_code == 400
    assert "access-control-allow-origin" not in refused.headers
