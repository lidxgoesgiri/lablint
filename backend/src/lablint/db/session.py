from functools import lru_cache

from sqlalchemy import Engine, create_engine

from lablint.core.config import get_settings


@lru_cache
def get_engine() -> Engine:
    # create_engine does not connect; the first query does.
    return create_engine(
        get_settings().database_url,
        pool_pre_ping=True,
        connect_args={"connect_timeout": 10},
    )
