from typing import Literal

import structlog
from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from lablint.core.errors import PROBLEM_JSON, Problem, ProblemError
from lablint.db.session import get_engine
from lablint.jobs import model_check

router = APIRouter(tags=["health"])
log = structlog.get_logger(__name__)


class Status(BaseModel):
    status: Literal["ok"] = "ok"


@router.get("/health")
def health() -> Status:
    """Liveness. Never touches the database, so pings do not wake Neon (PRD 12.7)."""
    return Status()


@router.get("/ready", responses={503: {"model": Problem, "content": {PROBLEM_JSON: {}}}})
def ready() -> Status:
    """Readiness. Runs `SELECT 1` against the database, and tells the last check of the model."""
    try:
        with get_engine().connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        log.warning("database_unreachable", error=type(exc).__name__)
        raise ProblemError(503, "database_unavailable", "The database is not reachable.") from exc
    if model_check.silent:
        raise ProblemError(503, "model_silent", "The model that reads the reports does not answer.")
    return Status()
