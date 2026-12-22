"""One check run (PRD 7.2, 12.3): ingest_and_extract, then compute after confirmation.

A worker claims a run with one atomic UPDATE and fences every later write on that claim, so a
run is never processed twice, even if a stale worker is still busy with it (ADR-3).
"""

import re
import time
import uuid
from datetime import UTC, datetime
from importlib.metadata import version
from typing import Any

import structlog
from sqlalchemy import delete, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from lablint.db.session import get_engine
from lablint.engine import ClaimGraph, Profile, check_report
from lablint.extraction import ExtractionError, ExtractionFailed, QuotaExhausted, extract
from lablint.extraction import client_for as llm_client  # tests swap in a fake LLM
from lablint.extraction.schema import LLMOutput
from lablint.ingestion import DocumentModel, RejectedFile, read_document
from lablint.ingestion.document_model import Element, FileKind, Table
from lablint.jobs.executor import enqueue
from lablint.models.runs import (
    CheckRun,
    ClaimGraphVersion,
    ExtractionCacheRow,
    File,
    FlagRow,
    RunDocument,
    Submission,
)
from lablint.services.labs import labs
from lablint.storage import path_for

log = structlog.get_logger(__name__)

QUEUED = ("uploaded", "computing")  # statuses a worker picks up
MAX_ATTEMPTS = 3  # the first try plus 2 retries (PRD 16)
ENGINE_VERSION = version("lablint")

# User-facing messages for each failure (PRD 8.4). File rejections use the ingestion message.
MESSAGES = {
    "extraction_failed": "Extraction failed. Try again, or enter the claims by hand.",
    "quota_exhausted": (
        "Today's extraction quota is used up. Try again tomorrow, or enter the claims by hand."
    ),
    "file_missing": "The uploaded file is no longer on the server. Upload it again.",
    "internal_error": "Something went wrong while checking this report. Try again.",
    # Follows the ingestion message of each data file that was not read.
    "data_file_too_large": (
        "Enter the claims by hand, or check the report again without the large data file."
    ),
}
# After these failures the document exists, so the user can still enter claims by hand.
MANUAL_ENTRY_CODES = ("extraction_failed", "quota_exhausted", "data_file_too_large")
# What the log keeps of a failed extraction: per attempt the model, then a status code or the
# client's own wording. The provider's words stay out: they can quote the request, and the
# request is the report.
# shortcut: repeats the wording of extraction.client, so an attempt worded otherwise is missing
# from the log. Read the reasons as data once ExtractionFailed carries them.
_ATTEMPT = re.compile(
    r"(?:^|; )((?:[\w./:@-]+: )?(?:HTTP \d{3}|Error code: \d{3}|Request timed out"
    r"|Connection error|empty response|output cut off|output fails the schema \(\d+ errors\)))",
    re.ASCII,
)


class RunFailed(Exception):
    def __init__(self, code: str, message: str | None = None) -> None:
        super().__init__(code)
        self.code, self.message = code, message or MESSAGES[code]


class ClaimLost(Exception):
    """Another worker took the run over. Drop the work silently."""


def session() -> Session:
    return Session(get_engine(), expire_on_commit=False)


def now() -> datetime:
    return datetime.now(UTC)


def submit_run(
    submission_id: uuid.UUID, *, auto_confirm: bool = False, model: str | None = None
) -> uuid.UUID:
    """Create a run for a submission and queue it. With ``auto_confirm`` the run is computed
    right after extraction when no item was rejected (FR-CF-3, used by the demo batch seed).
    ``model`` is the one the visitor picked to read the report with."""
    with session() as s:
        # shortcut: the picked model waits in extractor_model, which extraction then confirms.
        # Give it a column of its own when a run may fall back to another model.
        run = CheckRun(
            submission_id=submission_id, auto_confirm=auto_confirm, extractor_model=model
        )
        s.add(run)
        s.commit()
        run_id = run.id
    enqueue(process, run_id)
    return run_id


def process(run_id: uuid.UUID) -> None:
    """Claim the run and do the next stage. A no-op if the run is not queued or already held."""
    structlog.contextvars.bind_contextvars(run_id=str(run_id))
    claim = uuid.uuid4()
    with session() as s:
        row = s.execute(
            update(CheckRun)
            .where(CheckRun.id == run_id, CheckRun.claim_id.is_(None), CheckRun.status.in_(QUEUED))
            .values(
                claim_id=claim,
                attempts=CheckRun.attempts + 1,
                started_at=func.coalesce(CheckRun.started_at, func.now()),
            )
            .returning(CheckRun.status, CheckRun.attempts)
        ).one_or_none()
        s.commit()
    if row is None:
        return
    status, attempts = row
    started = time.perf_counter()
    try:
        if attempts > MAX_ATTEMPTS:
            raise RunFailed("internal_error")
        if status == "uploaded":
            ingest_and_extract(run_id, claim)
        else:
            compute(run_id, claim)
    except ClaimLost:
        log.warning("run_claim_lost")
    except RunFailed as exc:
        log.info("run_failed", code=exc.code, reason=_ATTEMPT.findall(str(exc.__cause__)))
        _fail(run_id, claim, exc.code, exc.message)
    except Exception:
        log.exception("run_error", attempts=attempts)
        if attempts < MAX_ATTEMPTS:
            back = "uploaded" if status == "uploaded" else "computing"
            with session() as s:
                _advance(s, run_id, claim, status=back, claim_id=None)
                s.commit()
            enqueue(process, run_id, quick=back == "computing")
        else:
            _fail(run_id, claim, "internal_error", MESSAGES["internal_error"])
    finally:
        log.info(
            "run_stage", stage=status, duration_ms=round((time.perf_counter() - started) * 1e3)
        )


def ingest_and_extract(run_id: uuid.UUID, claim: uuid.UUID) -> None:
    with session() as s:
        _advance(s, run_id, claim, status="ingesting")
        s.commit()
        run = s.get_one(CheckRun, run_id)
        files = s.scalars(
            select(File).where(File.submission_id == run.submission_id).order_by(File.position)
        ).all()
        auto_confirm, picked = run.auto_confirm, run.extractor_model
    docs, too_large = [], []
    for f in files:
        try:
            docs.append(_read(f))
        except RunFailed as exc:
            # A data file over the size limits of ingestion, such as a long sensor log: the
            # report can still be checked with values entered by hand.
            if f.role != "data" or exc.code != "file_rejected.too_large":
                raise
            too_large.append(exc.message)
    doc = merge(docs)

    with session() as s:
        _advance(s, run_id, claim, status="extracting")
        s.merge(RunDocument(run_id=run_id, model=doc.model_dump(mode="json", exclude_none=True)))
        s.commit()
    if too_large:
        raise RunFailed(
            "data_file_too_large", " ".join([*too_large, MESSAGES["data_file_too_large"]])
        )
    try:
        result = extract(doc, cache=PgExtractionCache(), client=llm_client(picked))
    except QuotaExhausted as exc:
        raise RunFailed("quota_exhausted") from exc
    except (ExtractionFailed, ExtractionError) as exc:
        raise RunFailed("extraction_failed") from exc

    auto = auto_confirm and not result.rejected_items
    with session() as s:
        _advance(
            s,
            run_id,
            claim,
            status="computing" if auto else "awaiting_confirmation",
            claim_id=claim if auto else None,
            attempts=0,
            extractor_model=result.model,
            prompt_version=result.prompt_version,
        )
        s.execute(delete(ClaimGraphVersion).where(ClaimGraphVersion.run_id == run_id))
        s.add(
            ClaimGraphVersion(
                run_id=run_id,
                version=1,
                graph=result.graph.model_dump(mode="json"),
                source="extracted",
                rejected=[r.model_dump(mode="json") for r in result.rejected_items],
                confirmed_at=now() if auto else None,
            )
        )
        s.commit()
    if auto:
        compute(run_id, claim)


def compute(run_id: uuid.UUID, claim: uuid.UUID) -> None:
    with session() as s:
        run = s.get_one(CheckRun, run_id)
        lab = labs().get(s.get_one(Submission, run.submission_id).lab)
        latest = latest_graph(s, run_id)
        if latest is None:
            raise RunFailed("internal_error")
        graph = ClaimGraph.model_validate(latest.graph)
    flags, matches = check_report(graph, lab.profile if lab else Profile())

    with session() as s:
        _advance(
            s,
            run_id,
            claim,
            status="completed",
            claim_id=None,
            attempts=0,
            engine_version=ENGINE_VERSION,
            matches=[m.model_dump(mode="json") for m in matches],
            finished_at=now(),
        )
        s.execute(delete(FlagRow).where(FlagRow.run_id == run_id))
        s.add_all(
            FlagRow(
                run_id=run_id,
                position=i,
                check_code=f.check,
                severity=f.severity,
                anchor=f.anchor.model_dump(mode="json", exclude_none=True),
                payload=f.model_dump(mode="json"),
                fingerprint_code=f.fingerprint.code if f.fingerprint else None,
            )
            for i, f in enumerate(flags)
        )
        s.commit()


def recover_runs() -> None:
    """At startup: release claims left by a dead process, then queue every waiting run.

    shortcut: assumes one API instance, so any claim held at startup is stale. With several
    instances, give claims a lease time instead. Fencing still keeps results single-written.
    """
    with session() as s:
        s.execute(
            update(CheckRun)
            .where(CheckRun.claim_id.is_not(None), CheckRun.status.in_(("ingesting", "extracting")))
            .values(status="uploaded", claim_id=None)
        )
        s.execute(update(CheckRun).where(CheckRun.claim_id.is_not(None)).values(claim_id=None))
        waiting = s.execute(
            select(CheckRun.id, CheckRun.status)
            .where(CheckRun.status.in_(QUEUED))
            .order_by(CheckRun.created_at)
        ).all()
        s.commit()
    log.info("runs_recovered", count=len(waiting))
    for run_id, status in waiting:
        enqueue(process, run_id, quick=status == "computing")


def latest_graph(s: Session, run_id: uuid.UUID) -> ClaimGraphVersion | None:
    return s.scalars(
        select(ClaimGraphVersion)
        .where(ClaimGraphVersion.run_id == run_id)
        .order_by(ClaimGraphVersion.version.desc())
        .limit(1)
    ).first()


def merge(docs: list[DocumentModel]) -> DocumentModel:
    """One document for extraction: the report, then each data file with IDs prefixed d1:, d2:."""
    report, *data = docs
    elements = list(report.elements)
    for i, doc in enumerate(data, 1):
        elements += [_prefixed(el, f"d{i}:") for el in doc.elements]
    return report.model_copy(update={"elements": elements})


class PgExtractionCache:
    """Postgres ExtractionCache (PRD 11.2). Each call uses its own short transaction."""

    def get(self, key: str) -> LLMOutput | None:
        with session() as s:
            output = s.scalar(
                update(ExtractionCacheRow)
                .where(ExtractionCacheRow.key == key)
                .values(used_at=func.now())
                .returning(ExtractionCacheRow.output)
            )
            s.commit()
            return LLMOutput.model_validate(output) if output is not None else None

    def put(self, key: str, output: LLMOutput) -> None:
        with session() as s:
            s.execute(
                insert(ExtractionCacheRow)
                .values(key=key, output=output.model_dump(mode="json"))
                .on_conflict_do_nothing()
            )
            s.commit()


def _read(f: File) -> DocumentModel:
    path = path_for(f.storage_key)
    if f.deleted_at is not None or not path.exists():
        raise RunFailed("file_missing")
    kind: FileKind = f.kind  # type: ignore[assignment]  # checked when the upload was created
    try:
        doc = read_document(path, kind)
    except RejectedFile as exc:
        raise RunFailed(f"file_rejected.{exc.reason}", f"{f.filename}: {exc.message}") from exc
    return doc.model_copy(update={"source": doc.source.model_copy(update={"filename": f.filename})})


def _prefixed(el: Element, prefix: str) -> Element:
    if isinstance(el, Table):
        rows = [[c.model_copy(update={"id": prefix + c.id}) for c in row] for row in el.rows]
        return el.model_copy(update={"id": prefix + el.id, "rows": rows})
    return el.model_copy(update={"id": prefix + el.id})


def _advance(s: Session, run_id: uuid.UUID, claim: uuid.UUID, **values: Any) -> None:
    """Update the run only while this worker still holds it."""
    result = s.execute(
        update(CheckRun).where(CheckRun.id == run_id, CheckRun.claim_id == claim).values(**values)
    )
    if result.rowcount == 0:  # type: ignore[attr-defined]
        s.rollback()
        raise ClaimLost


def _fail(run_id: uuid.UUID, claim: uuid.UUID, code: str, message: str) -> None:
    try:
        with session() as s:
            _advance(
                s,
                run_id,
                claim,
                status="failed",
                claim_id=None,
                error={"code": code, "message": message},
                finished_at=now(),
            )
            s.commit()
    except ClaimLost:
        log.warning("run_claim_lost")
