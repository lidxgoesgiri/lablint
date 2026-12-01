from collections.abc import Callable, Iterator

import pytest
from fastapi.testclient import TestClient

from lablint.core.config import get_settings
from lablint.db.session import get_engine
from lablint.main import create_app

# Nothing listens on port 1, so connecting fails fast with "connection refused".
DEAD_DATABASE_URL = "postgresql+psycopg://nobody:wrong@127.0.0.1:1/nothing"

ClientFactory = Callable[[str], TestClient]


def _clear_caches() -> None:
    get_settings.cache_clear()
    get_engine.cache_clear()


@pytest.fixture
def make_client(monkeypatch: pytest.MonkeyPatch) -> Iterator[ClientFactory]:
    """Factory fixture: make_client(database_url) builds a fresh app that uses that database."""
    clients: list[TestClient] = []

    def factory(database_url: str) -> TestClient:
        monkeypatch.setenv("DATABASE_URL", database_url)
        _clear_caches()
        client = TestClient(create_app())
        clients.append(client)
        return client

    yield factory
    for client in clients:
        client.close()
    _clear_caches()
