import re
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from uuid import uuid4

import structlog
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from starlette.datastructures import Headers
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from lablint.api.v1.router import router
from lablint.core.config import get_settings
from lablint.core.errors import install_error_handlers, problem_response
from lablint.core.logging import configure_logging, memory_mb
from lablint.extraction import LimitSettings
from lablint.ingestion.limits import MAX_FILE_BYTES
from lablint.jobs.lifespan import run_jobs
from lablint.services.settings import get_run_settings

REQUEST_ID_HEADER = "X-Request-ID"
_VALID_REQUEST_ID = re.compile(r"[A-Za-z0-9._-]{1,64}")
# JSON endpoints stay well under 1 MB; file uploads stream up to MAX_FILE_BYTES (10 MB).
MAX_BODY_BYTES = 1024 * 1024
_UPLOAD_PREFIX = "/api/v1/uploads/"
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
}

log = structlog.get_logger("lablint.request")


class _BodyTooLarge(Exception):
    pass


class BodySizeLimitMiddleware:
    """Reject oversized HTTP request bodies before they are buffered in memory."""

    def __init__(
        self,
        app: ASGIApp,
        *,
        default_limit: int = MAX_BODY_BYTES,
        upload_limit: int = MAX_FILE_BYTES,
    ) -> None:
        self.app = app
        self.default_limit = default_limit
        self.upload_limit = upload_limit

    def _limit_for(self, scope: Scope) -> int:
        if scope.get("method") == "PUT" and str(scope.get("path", "")).startswith(_UPLOAD_PREFIX):
            return self.upload_limit
        return self.default_limit

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        limit = self._limit_for(scope)
        content_length = Headers(scope=scope).get("content-length")
        if content_length is not None:
            stripped = content_length.strip()
            if stripped.isdigit() and int(stripped) > limit:
                response = problem_response(413, "payload_too_large", "Request body is too large.")
                await response(scope, receive, send)
                return

        received = 0
        response_started = False

        async def limited_receive() -> Message:
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                body = message.get("body", b"")
                received += len(body)
                if received > limit:
                    raise _BodyTooLarge
            return message

        async def track_send(message: Message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, limited_receive, track_send)
        except _BodyTooLarge:
            if response_started:
                raise
            response = problem_response(413, "payload_too_large", "Request body is too large.")
            await response(scope, receive, send)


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
    app.add_middleware(BodySizeLimitMiddleware)
    # Browsers PUT files straight to the API (ADR-11); everything else goes through the rewrite.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            o.strip() for o in get_run_settings().frontend_origin.split(",") if o.strip()
        ],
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
        response.headers.update(SECURITY_HEADERS)
        # Keeps run data out of browser caches and Vercel's CDN, unless a route says otherwise.
        response.headers.setdefault("Cache-Control", "no-store")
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
