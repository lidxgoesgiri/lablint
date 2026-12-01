import os

import pytest
from fastapi.testclient import TestClient

from lablint.main import create_app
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
