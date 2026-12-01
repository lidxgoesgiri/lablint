"""Upload slots and direct file upload with a signed, single-use token (ADR-11, PRD 15)."""

import hashlib
import hmac
import secrets
import time
import uuid
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import PurePath
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import update
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import Headers

from lablint.core.config import get_settings
from lablint.core.errors import ProblemError
from lablint.ingestion.limits import MAX_FILE_BYTES
from lablint.models.runs import Upload
from lablint.services.rate_limit import client_ip, rate_limit
from lablint.services.run_pipeline import session
from lablint.services.settings import get_run_settings
from lablint.storage import TooLarge, write_limited

router = APIRouter(tags=["uploads"])

KINDS = {".docx": "docx", ".pdf": "pdf", ".xlsx": "xlsx", ".csv": "csv"}
MACRO = (".docm", ".xlsm")


class UploadIn(BaseModel):
    filename: str = Field(min_length=1, max_length=255)
    size: int = Field(gt=0, description="Size in bytes, at most 10 MB")
    content_type: str = Field(min_length=1, max_length=255)


class UploadOut(BaseModel):
    id: uuid.UUID
    kind: Literal["docx", "pdf", "xlsx", "csv"]
    status: str
    upload_url: str = Field(description="PUT the file body here, on the API origin")
    expires_at: datetime


class Received(BaseModel):
    id: uuid.UUID
    status: Literal["received"] = "received"
    size: int


def _limit_uploads(request: Request) -> None:
    rate_limit("uploads", client_ip(request), get_run_settings().uploads_per_hour)


@router.post("/uploads", status_code=201, dependencies=[Depends(_limit_uploads)])
def create_upload(body: UploadIn) -> UploadOut:
    """Make a slot for one file. Send the file body with `PUT upload_url` within 5 minutes."""
    ext = PurePath(body.filename).suffix.lower()
    if ext in MACRO:
        raise ProblemError(422, "file_rejected.macro_enabled", "Files with macros are refused.")
    if ext not in KINDS:
        raise ProblemError(
            422, "file_rejected.unsupported_type", "Upload a DOCX, PDF, XLSX or CSV file."
        )
    if body.size > MAX_FILE_BYTES:
        raise ProblemError(413, "file_rejected.too_large", "Each file must be at most 10 MB.")
    upload_id = uuid.uuid4()  # only the token protects the slot, so no need for 128 bits here
    expires = int(time.time()) + get_run_settings().upload_token_ttl_s
    upload = Upload(
        id=upload_id,
        filename=PurePath(body.filename).name,
        kind=KINDS[ext],
        declared_mime=body.content_type,
        declared_size=body.size,
        storage_key=upload_id.hex,
        expires_at=datetime.fromtimestamp(expires, UTC),
    )
    with session() as s:
        s.add(upload)
        s.commit()
        token = _sign(upload_id, expires, body.content_type, body.size)
        return UploadOut(
            id=upload_id,
            kind=KINDS[ext],
            status=upload.status,
            upload_url=f"/api/v1/uploads/{upload_id}?token={token}",
            expires_at=upload.expires_at,
        )


@router.put("/uploads/{upload_id}", responses={413: {}, 409: {}, 410: {}, 403: {}})
async def put_upload(
    upload_id: uuid.UUID, request: Request, token: Annotated[str, Query()]
) -> Received:
    """Receive the file body. The token works once, and writing stops past the declared size."""
    upload = await run_in_threadpool(_claim, upload_id, token, request.headers)
    try:
        size = await write_limited(upload.storage_key, request.stream(), upload.declared_size)
    except TooLarge:
        await run_in_threadpool(_set_status, upload_id, "failed", None)
        raise ProblemError(
            413, "file_rejected.too_large", "The file is larger than declared."
        ) from None
    except BaseException:
        await run_in_threadpool(_set_status, upload_id, "failed", None)
        raise
    await run_in_threadpool(_set_status, upload_id, "received", size)
    return Received(id=upload_id, size=size)


def _claim(upload_id: uuid.UUID, token: str, headers: Headers) -> Upload:
    with session() as s:
        upload = s.get(Upload, upload_id)
        if upload is None or not _valid(token, upload):
            raise ProblemError(403, "upload_token_invalid", "The upload link is not valid.")
        if int(token.split(".")[0]) < time.time():
            raise ProblemError(410, "upload_token_expired", "The upload link has expired.")
        if headers.get("content-type", "").split(";")[0].strip() != upload.declared_mime:
            raise ProblemError(415, "content_type_mismatch", "Content-Type differs from declared.")
        declared = headers.get("content-length")
        if declared is not None and declared.isdigit() and int(declared) > upload.declared_size:
            raise ProblemError(413, "file_rejected.too_large", "The file is larger than declared.")
        claimed = s.execute(
            update(Upload)
            .where(Upload.id == upload_id, Upload.status == "pending")
            .values(status="receiving")
        )
        s.commit()
        if claimed.rowcount == 0:  # type: ignore[attr-defined]
            raise ProblemError(409, "upload_token_used", "This upload link was already used.")
        return upload


def _set_status(upload_id: uuid.UUID, status: str, size: int | None) -> None:
    with session() as s:
        s.execute(
            update(Upload).where(Upload.id == upload_id).values(status=status, received_size=size)
        )
        s.commit()


@lru_cache
def _secret() -> bytes:
    configured = get_settings().upload_token_secret
    # Without a configured secret, tokens only work in this process; fine for one instance.
    return configured.get_secret_value().encode() if configured else secrets.token_bytes(32)


def _sign(upload_id: uuid.UUID, expires: int, mime: str, size: int) -> str:
    message = f"{upload_id}|{expires}|{mime}|{size}".encode()
    return f"{expires}.{hmac.new(_secret(), message, hashlib.sha256).hexdigest()}"


def _valid(token: str, upload: Upload) -> bool:
    expires, _, _sig = token.partition(".")
    if not expires.isdigit():
        return False
    expected = _sign(upload.id, int(expires), upload.declared_mime, upload.declared_size)
    return hmac.compare_digest(token, expected)
