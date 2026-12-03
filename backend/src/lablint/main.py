import re
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from uuid import uuid4

import structlog
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from lablint.api.v1.router import router
from lablint.core.config import get_settings
from lablint.core.errors import install_error_handlers, problem_response
from lablint.core.logging import configure_logging, memory_mb
from lablint.extraction import LimitSettings
from lablint.jobs.lifespan import run_jobs
from lablint.services.settings import get_run_settings

REQUEST_ID_HEADER = "X-Request-ID"
_VALID_REQUEST_ID = re.compile(r"[A-Za-z0-9._-]{1,64}")

log = structlog.get_logger("lablint.request")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    async with run_jobs(app):
        # Render's free plan shows no memory chart, so this log line is the only figure there.
        structlog.get_logger(__name__).info("memory", **memory_mb())
        yield


def create_app() -> FastAPI:
    configure_logging(get_settings().log_level)
    LimitSettings()  # a mistyped limit or reasoning effort fails the deploy, not every upload
    app = FastAPI(title="LabLint API", version="0.1.0", lifespan=lifespan)
    install_error_handlers(app)
    app.include_router(router)
    # Browsers PUT files straight to the API (ADR-11); everything else goes through the rewrite.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[get_run_settings().frontend_origin],
        allow_methods=["PUT"],
        allow_headers=["Content-Type"],
    )

    @app.middleware("http")
    async def request_context(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        incoming = request.headers.get(REQUEST_ID_HEADER, "")
        request_id = incoming if _VALID_REQUEST_ID.fullmatch(incoming) else uuid4().hex
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=request_id)
        started = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            log.exception("unhandled_error")
            response = problem_response(500, "internal_error")
        response.headers[REQUEST_ID_HEADER] = request_id
        log.info(
            "request",
            method=request.method,
            path=request.url.path,
            status=response.status_code,
            duration_ms=round((time.perf_counter() - started) * 1000, 1),
        )
        return response

    return app


app = create_app()
