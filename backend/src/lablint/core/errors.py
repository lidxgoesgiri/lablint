"""RFC 9457 problem details. Every API error is application/problem+json with a `code` field."""

from http import HTTPStatus
from typing import Any

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException

PROBLEM_JSON = "application/problem+json"


class Problem(BaseModel):
    type: str = "about:blank"
    title: str
    status: int
    detail: str | None = None
    code: str


class ProblemError(Exception):
    """Raise from a route to return a problem response.

    Example: ProblemError(422, "file_rejected.pdf_scanned", "The PDF has no text layer.")
    """

    def __init__(self, status: int, code: str, detail: str | None = None) -> None:
        super().__init__(detail or code)
        self.status = status
        self.code = code
        self.detail = detail


def problem_response(
    status: int, code: str, detail: str | None = None, **extensions: Any
) -> JSONResponse:
    # With type "about:blank" the title is the HTTP status phrase (RFC 9457, section 4.2.1).
    problem = Problem(title=HTTPStatus(status).phrase, status=status, detail=detail, code=code)
    content = problem.model_dump(exclude_none=True) | jsonable_encoder(extensions)
    return JSONResponse(content, status_code=status, media_type=PROBLEM_JSON)


def _code_for_status(status: int) -> str:
    return HTTPStatus(status).phrase.lower().replace(" ", "_").replace("-", "_")


async def _problem_error(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, ProblemError)
    return problem_response(exc.status, exc.code, exc.detail)


async def _http_error(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, HTTPException)
    response = problem_response(exc.status_code, _code_for_status(exc.status_code), exc.detail)
    if exc.headers:
        response.headers.update(exc.headers)
    return response


async def _validation_error(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)
    return problem_response(
        422, "validation_error", "The request is not valid.", errors=exc.errors()
    )


def install_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(ProblemError, _problem_error)
    app.add_exception_handler(HTTPException, _http_error)
    app.add_exception_handler(RequestValidationError, _validation_error)
