"""Run endpoints: status, document model, claim graph, edits, confirmation, results (PRD 14)."""

import uuid
from datetime import datetime
from typing import Any, Literal

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from lablint import storage
from lablint.core.errors import ProblemError
from lablint.engine import ClaimGraph, Flag, Match
from lablint.engine.expr import ExprError, parse
from lablint.extraction import RejectedItem, still_valid
from lablint.ingestion import DocumentModel
from lablint.jobs.executor import enqueue
from lablint.models.runs import (
    CheckRun,
    ClaimGraphVersion,
    File,
    FlagRow,
    RunDocument,
    Submission,
    Upload,
)
from lablint.services.rate_limit import rate_limit
from lablint.services.run_pipeline import MANUAL_ENTRY_CODES, latest_graph, now, process, session
from lablint.services.settings import get_run_settings

router = APIRouter(tags=["runs"])

RunStatus = Literal[
    "uploaded",
    "ingesting",
    "extracting",
    "awaiting_confirmation",
    "computing",
    "completed",
    "failed",
]


class RunError(BaseModel):
    code: str
    message: str


class RunOut(BaseModel):
    id: uuid.UUID
    submission_id: uuid.UUID
    status: RunStatus
    error: RunError | None
    editable: bool  # claims can be saved and confirmed now
    attempts: int
    extractor_model: str | None
    prompt_version: str | None
    engine_version: str | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None

    @classmethod
    def of(cls, run: CheckRun) -> "RunOut":
        return cls(
            id=run.id,
            submission_id=run.submission_id,
            status=run.status,
            error=RunError.model_validate(run.error) if run.error else None,
            editable=_editable(run),
            attempts=run.attempts,
            extractor_model=run.extractor_model,
            prompt_version=run.prompt_version,
            engine_version=run.engine_version,
            created_at=run.created_at,
            started_at=run.started_at,
            finished_at=run.finished_at,
        )


class ClaimsOut(BaseModel):
    version: int
    source: Literal["extracted", "edited"]
    confirmed: bool
    graph: ClaimGraph
    rejected_items: list[RejectedItem]


class ClaimsIn(BaseModel):
    graph: ClaimGraph


NOT_FOUND = ProblemError(404, "run_not_found", "No run with this ID.")
# Reports have a few formulas. Each one is parsed on save, up to 20 ms for the slowest that fit in
# 200 characters, so their number bounds what one request costs.
MAX_FORMULAS = 50
# Every save stores the whole graph again, so their number bounds what one run holds.
MAX_GRAPH_VERSIONS = 100


def _limit_edits(request: Request) -> None:
    rate_limit(request, "run_edits", get_run_settings().run_edits_per_hour)


@router.get("/runs/{run_id}")
def get_run(run_id: uuid.UUID) -> RunOut:
    """Status and progress. Poll every 2 seconds while the run is working (ADR-8)."""
    with session() as s:
        return RunOut.of(_run(s, run_id))


@router.get("/runs/{run_id}/document")
def get_document(run_id: uuid.UUID) -> DocumentModel:
    """The document model: the report, then each data file with element IDs prefixed d1:, d2:."""
    with session() as s:
        _run(s, run_id)
        doc = s.get(RunDocument, run_id)
        if doc is None:
            raise ProblemError(409, "not_ready", "The document is not read yet.")
        return DocumentModel.model_validate(doc.model)


@router.get("/runs/{run_id}/claims")
def get_claims(run_id: uuid.UUID) -> ClaimsOut:
    """The latest claim graph version, with the items the validators rejected."""
    with session() as s:
        _run(s, run_id)
        latest = latest_graph(s, run_id)
        if latest is None:
            raise ProblemError(409, "not_ready", "The claims are not extracted yet.")
        return _claims(latest)


@router.put("/runs/{run_id}/claims", dependencies=[Depends(_limit_edits)])
def save_claims(run_id: uuid.UUID, body: ClaimsIn) -> ClaimsOut:
    """Save the user's edits as a new version. Allowed while the run awaits confirmation, or
    after extraction failed, so claims can be entered by hand (PRD 8.4). An edit after which a
    formula cannot be parsed or uses an undefined name is refused: the engine would skip it
    without a word.
    Recomputations cannot be edited: the stored ones stay as far as the edited numbers allow."""
    with session() as s:
        run = _run(s, run_id)
        if not _editable(run):
            raise ProblemError(409, "not_editable", "The claims of this run cannot change now.")
        latest = latest_graph(s, run_id)
        if latest and latest.version >= MAX_GRAPH_VERSIONS:
            detail = (
                f"A run keeps at most {MAX_GRAPH_VERSIONS} versions of its claims."
                " Check the report again to start over."
            )
            raise ProblemError(422, "too_many_edits", detail)
        if len(body.graph.formulas) > MAX_FORMULAS:
            detail = f"At most {MAX_FORMULAS} formulas can be saved."
            raise ProblemError(422, "too_many_formulas", detail)
        before = ClaimGraph.model_validate(latest.graph) if latest else ClaimGraph()
        unusable = _unusable_formulas(body.graph)
        # One that was read like this stays: it may start from a formula that was left out, and
        # it still tells the engine that its column was computed.
        as_read = _unusable_formulas(before) if unusable else {}
        refused = [why for key, why in unusable.items() if as_read.get(key) != why]
        if refused:
            raise ProblemError(422, "invalid_formula", "; ".join(refused))
        checks = still_valid(before, body.graph)
        row = ClaimGraphVersion(
            run_id=run_id,
            version=latest.version + 1 if latest else 1,
            graph=body.graph.model_copy(update={"recomputations": checks}).model_dump(mode="json"),
            source="edited",
            rejected=latest.rejected if latest else [],
        )
        s.add(row)
        try:
            s.commit()
        except IntegrityError:
            raise ProblemError(409, "edit_conflict", "Another save came first. Reload.") from None
        return _claims(row)


@router.post("/runs/{run_id}/confirm", status_code=202, dependencies=[Depends(_limit_edits)])
def confirm(run_id: uuid.UUID) -> RunOut:
    """Confirm the latest claim graph and start computing."""
    with session() as s:
        run = _run(s, run_id)
        if not _editable(run):
            raise ProblemError(409, "not_editable", "This run cannot be confirmed now.")
        latest = latest_graph(s, run_id)
        if latest is None:
            raise ProblemError(409, "no_claims", "Save the claims before confirming.")
        moved = s.execute(
            update(CheckRun)
            .where(
                CheckRun.id == run_id, CheckRun.status == run.status, CheckRun.claim_id.is_(None)
            )
            .values(status="computing", error=None, finished_at=None, attempts=0)
        )
        if moved.rowcount == 0:  # type: ignore[attr-defined]
            raise ProblemError(409, "not_editable", "This run cannot be confirmed now.")
        latest.confirmed_at = now()
        s.commit()
        s.refresh(run)
        out = RunOut.of(run)
    enqueue(process, run_id, quick=True)
    return out


@router.get("/runs/{run_id}/flags")
def get_flags(run_id: uuid.UUID) -> list[Flag]:
    """The flags of a completed run, in the engine's order."""
    with session() as s:
        _completed(s, run_id)
        rows = s.scalars(select(FlagRow).where(FlagRow.run_id == run_id).order_by(FlagRow.position))
        return [Flag.model_validate(r.payload) for r in rows]


@router.get("/runs/{run_id}/matches")
def get_matches(run_id: uuid.UUID) -> list[Match] | None:
    """The results of a completed run that come out as the report states them. Null when the run
    was computed before these were stored."""
    with session() as s:
        matches = _completed(s, run_id).matches
        return None if matches is None else [Match.model_validate(m) for m in matches]


@router.delete("/runs/{run_id}", status_code=204, dependencies=[Depends(_limit_edits)])
def delete_run(run_id: uuid.UUID) -> None:
    """Delete the run with its document, claims and flags. With the last run of a submission,
    the submission and its uploaded files go too (PRD 15). A worker still busy with the run
    finds it gone and drops its work."""
    with session() as s:
        submission_id = _run(s, run_id).submission_id
        # Locked, so two deletes of the last runs of a submission cannot both leave it behind.
        s.get(Submission, submission_id, with_for_update=True)
        other = s.scalar(
            select(CheckRun.id)
            .where(CheckRun.submission_id == submission_id, CheckRun.id != run_id)
            .limit(1)
        )
        if other:
            s.execute(delete(CheckRun).where(CheckRun.id == run_id))
        else:
            keys = s.scalars(
                select(File.storage_key).where(File.submission_id == submission_id)
            ).all()
            # Before the commit: a file that cannot be deleted keeps the rows for a retry.
            for key in keys:
                storage.delete(key)
            # Each file came from one upload, whose row holds its name too.
            s.execute(delete(Upload).where(Upload.storage_key.in_(keys)))
            s.execute(delete(Submission).where(Submission.id == submission_id))
        s.commit()  # ON DELETE CASCADE removes the rows that belong to what was deleted


def _run(s: Session, run_id: uuid.UUID) -> CheckRun:
    run = s.get(CheckRun, run_id)
    if run is None:
        raise NOT_FOUND
    return run


def _completed(s: Session, run_id: uuid.UUID) -> CheckRun:
    run = _run(s, run_id)
    if run.status != "completed":
        raise ProblemError(409, "not_ready", "The run has not finished computing.")
    return run


def _editable(run: CheckRun) -> bool:
    if run.claim_id is not None:
        return False
    if run.status == "awaiting_confirmation":
        return True
    error: dict[str, Any] = run.error or {}
    return run.status == "failed" and error.get("code") in MANUAL_ENTRY_CODES


def _unusable_formulas(graph: ClaimGraph) -> dict[tuple[str, str], str]:
    """Each formula that cannot be parsed or uses a name nothing defines, with the reason.

    The two formula checks of ``extraction.validators``. Its anchor and number checks are left
    out on purpose: a value typed by hand is not written in the report.
    """
    defined = {q.name for q in graph.quantities} | {f.target for f in graph.formulas}
    unusable = {}
    for f in graph.formulas:
        try:
            missing = sorted({s.name for s in parse(f.expr).free_symbols} - defined)
            reason = f"undefined: {', '.join(missing)}" if missing else None
        except ExprError as exc:
            reason = str(exc)
        if reason:
            unusable[f.target, f.expr] = f"Formula {f.target}: {reason}"
    return unusable


def _claims(row: ClaimGraphVersion) -> ClaimsOut:
    return ClaimsOut(
        version=row.version,
        source=row.source,
        confirmed=row.confirmed_at is not None,
        graph=ClaimGraph.model_validate(row.graph),
        rejected_items=[RejectedItem.model_validate(r) for r in row.rejected],
    )
