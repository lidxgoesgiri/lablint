"""Tables of the runs-api feature (PRD 13). No users yet: access is by random ID (ADR-14)."""

import secrets
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from lablint.db.base import Base


def new_id() -> uuid.UUID:
    """128 random bits. IDs in URLs are the only access control before login exists (ADR-14)."""
    return uuid.UUID(bytes=secrets.token_bytes(16))


def _now() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now())


class Upload(Base):
    __tablename__ = "uploads"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=new_id)
    filename: Mapped[str] = mapped_column(String(255))
    kind: Mapped[str] = mapped_column(String(8))  # docx, pdf, xlsx, csv
    declared_mime: Mapped[str] = mapped_column(String(255))
    declared_size: Mapped[int] = mapped_column(BigInteger)
    received_size: Mapped[int | None] = mapped_column(BigInteger)
    storage_key: Mapped[str] = mapped_column(String(64))
    # pending -> receiving -> received -> consumed; failed and expired are final
    status: Mapped[str] = mapped_column(String(16), default="pending")
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = _now()


class Submission(Base):
    __tablename__ = "submissions"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=new_id)
    lab: Mapped[str] = mapped_column(String(32))
    created_at: Mapped[datetime] = _now()


class File(Base):
    __tablename__ = "files"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=new_id)
    submission_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("submissions.id", ondelete="CASCADE"), index=True
    )
    role: Mapped[str] = mapped_column(String(8))  # report, data
    kind: Mapped[str] = mapped_column(String(8))
    filename: Mapped[str] = mapped_column(String(255))
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    storage_key: Mapped[str] = mapped_column(String(64))
    position: Mapped[int]
    created_at: Mapped[datetime] = _now()
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CheckRun(Base):
    __tablename__ = "check_runs"
    __table_args__ = (Index("ix_check_runs_submission_created", "submission_id", "created_at"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=new_id)
    submission_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("submissions.id", ondelete="CASCADE")
    )
    status: Mapped[str] = mapped_column(String(32), default="uploaded")
    auto_confirm: Mapped[bool] = mapped_column(default=False)
    # Set while a worker holds the run. Writes are fenced on it, so a stale worker cannot
    # overwrite the result of the one that took over (ADR-3).
    claim_id: Mapped[uuid.UUID | None]
    attempts: Mapped[int] = mapped_column(default=0)
    engine_version: Mapped[str | None] = mapped_column(String(32))
    extractor_model: Mapped[str | None] = mapped_column(String(255))
    prompt_version: Mapped[str | None] = mapped_column(String(32))
    error: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    # The engine's Match list. Null for a run that was computed before this column was there.
    matches: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = _now()
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class RunDocument(Base):
    __tablename__ = "run_documents"

    run_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("check_runs.id", ondelete="CASCADE"), primary_key=True
    )
    model: Mapped[dict[str, Any]] = mapped_column(JSONB)


class ClaimGraphVersion(Base):
    __tablename__ = "claim_graphs"
    __table_args__ = (Index("ix_claim_graphs_run_version", "run_id", "version", unique=True),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("check_runs.id", ondelete="CASCADE"))
    version: Mapped[int]
    graph: Mapped[dict[str, Any]] = mapped_column(JSONB)
    source: Mapped[str] = mapped_column(String(16))  # extracted, edited
    rejected: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list)
    created_at: Mapped[datetime] = _now()
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class FlagRow(Base):
    __tablename__ = "flags"
    __table_args__ = (Index("ix_flags_check_code_fingerprint", "check_code", "fingerprint_code"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    run_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("check_runs.id", ondelete="CASCADE"), index=True
    )
    position: Mapped[int]
    check_code: Mapped[str] = mapped_column(String(16))
    severity: Mapped[str] = mapped_column(String(8))
    anchor: Mapped[dict[str, Any]] = mapped_column(JSONB)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB)  # the engine Flag as JSON
    fingerprint_code: Mapped[str | None] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(16), default="open")
    created_at: Mapped[datetime] = _now()


class ExtractionCacheRow(Base):
    __tablename__ = "extraction_cache"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    # The LLM output before the validators, never a graph the engine may take as it is.
    # shortcut: the column is still named graph, for what it held at first, so that this change
    # needs no migration. Rename it when the table next gets one.
    output: Mapped[dict[str, Any]] = mapped_column("graph", JSONB)
    # Renewed by every read, so cleanup keeps the entries in use (the demo samples, for one).
    # shortcut: the column is still named created_at, for what it held at first, so that this
    # change needs no migration. Rename it when the table next gets one.
    used_at: Mapped[datetime] = mapped_column(
        "created_at", DateTime(timezone=True), server_default=func.now()
    )
