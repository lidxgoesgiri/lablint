"""Submissions without login (ADR-14): privacy consent, a lab profile, and uploaded files."""

import uuid
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import select

from lablint.api.v1.routes.runs import RunOut
from lablint.core.errors import ProblemError
from lablint.models.runs import CheckRun, File, Submission, Upload
from lablint.services.labs import labs
from lablint.services.rate_limit import client_ip, rate_limit
from lablint.services.run_pipeline import session, submit_run
from lablint.services.settings import get_run_settings

router = APIRouter(tags=["submissions"])

MAX_SUBMISSION_BYTES = 25 * 1024 * 1024
REPORT_KINDS = ("docx", "pdf")


class LabOut(BaseModel):
    id: str
    title: str


class SubmissionIn(BaseModel):
    upload_ids: list[uuid.UUID] = Field(
        min_length=1, max_length=6, description="One DOCX or PDF report, plus XLSX or CSV data"
    )
    lab: str = Field(description="A lab profile ID from GET /labs")
    privacy_consent: bool = Field(description="The user ticked the privacy notice (FR-UP-6)")


class SubmissionCreated(BaseModel):
    submission_id: uuid.UUID
    run_id: uuid.UUID


class FileOut(BaseModel):
    id: uuid.UUID
    role: Literal["report", "data"]
    kind: Literal["docx", "pdf", "xlsx", "csv"]
    filename: str
    size_bytes: int
    deleted: bool


class SubmissionOut(BaseModel):
    id: uuid.UUID
    lab: str
    created_at: datetime
    files: list[FileOut]
    runs: list[RunOut]  # newest first


def _limit_submissions(request: Request) -> None:
    rate_limit("submissions", client_ip(request), get_run_settings().submissions_per_hour)


@router.get("/labs")
def list_labs() -> list[LabOut]:
    """Lab profiles to choose from on the upload page."""
    return [LabOut(id=lab.id, title=lab.title) for lab in labs().values()]


@router.post("/submissions", status_code=202, dependencies=[Depends(_limit_submissions)])
def create_submission(body: SubmissionIn) -> SubmissionCreated:
    """Create a submission from received uploads and queue its first run."""
    if not body.privacy_consent:
        raise ProblemError(422, "consent_required", "Accept the privacy notice to continue.")
    if body.lab not in labs():
        raise ProblemError(422, "unknown_lab", "Choose one of the lab profiles.")
    with session() as s:
        uploads = s.scalars(
            select(Upload).where(Upload.id.in_(body.upload_ids)).with_for_update()
        ).all()
        if len(uploads) != len(set(body.upload_ids)) or any(
            u.status != "received" for u in uploads
        ):
            raise ProblemError(409, "upload_not_ready", "Some files are not uploaded yet.")
        reports = [u for u in uploads if u.kind in REPORT_KINDS]
        if len(reports) != 1:
            raise ProblemError(422, "one_report_required", "Upload exactly one DOCX or PDF report.")
        if sum(u.received_size or 0 for u in uploads) > MAX_SUBMISSION_BYTES:
            raise ProblemError(
                413, "file_rejected.too_large", "All files together must be at most 25 MB."
            )
        submission = Submission(lab=body.lab)
        s.add(submission)
        s.flush()
        data = [u for u in uploads if u.kind not in REPORT_KINDS]
        for position, u in enumerate([*reports, *data]):
            u.status = "consumed"
            s.add(
                File(
                    submission_id=submission.id,
                    role="report" if position == 0 else "data",
                    kind=u.kind,
                    filename=u.filename,
                    size_bytes=u.received_size or 0,
                    storage_key=u.storage_key,
                    position=position,
                )
            )
        s.commit()
        submission_id = submission.id
    return SubmissionCreated(submission_id=submission_id, run_id=submit_run(submission_id))


@router.get("/submissions/{submission_id}")
def get_submission(submission_id: uuid.UUID) -> SubmissionOut:
    with session() as s:
        submission = s.get(Submission, submission_id)
        if submission is None:
            raise ProblemError(404, "submission_not_found", "No submission with this ID.")
        files = s.scalars(
            select(File).where(File.submission_id == submission_id).order_by(File.position)
        )
        runs = s.scalars(
            select(CheckRun)
            .where(CheckRun.submission_id == submission_id)
            .order_by(CheckRun.created_at.desc())
        )
        return SubmissionOut(
            id=submission.id,
            lab=submission.lab,
            created_at=submission.created_at,
            files=[
                FileOut(
                    id=f.id,
                    role=f.role,
                    kind=f.kind,
                    filename=f.filename,
                    size_bytes=f.size_bytes,
                    deleted=f.deleted_at is not None,
                )
                for f in files
            ],
            runs=[RunOut.of(r) for r in runs],
        )
