"""Periodic cleanup (PRD 15): original files go after the retention time, unused uploads too.
Submissions go with their runs after a retention time of their own, and extraction cache entries
nobody read after theirs, so the database stays small."""

from datetime import timedelta

import structlog
from sqlalchemy import delete, select

from lablint import storage
from lablint.models.runs import ExtractionCacheRow, File, Submission, Upload
from lablint.services.run_pipeline import now, session
from lablint.services.settings import get_run_settings

log = structlog.get_logger(__name__)

UNUSED_UPLOAD_GRACE = timedelta(hours=1)  # after the token expired, for a slow submit


def cleanup() -> None:
    at = now()
    settings = get_run_settings()
    retention = timedelta(hours=settings.file_retention_hours)
    with session() as s:
        files = s.scalars(
            select(File).where(File.deleted_at.is_(None), File.created_at < at - retention)
        ).all()
        for f in files:
            storage.delete(f.storage_key)
            f.deleted_at = at
        uploads = s.scalars(
            select(Upload).where(
                Upload.status.not_in(("consumed", "expired")),
                Upload.expires_at < at - UNUSED_UPLOAD_GRACE,
            )
        ).all()
        for u in uploads:
            storage.delete(u.storage_key)
            u.status = "expired"
        s.commit()

        submissions = cache = 0
        if settings.run_retention_days > 0:
            before = at - timedelta(days=settings.run_retention_days)
            old = select(Submission.id).where(Submission.created_at < before)
            for key in s.scalars(select(File.storage_key).where(File.submission_id.in_(old))):
                storage.delete(key)
            # ON DELETE CASCADE takes their runs, with documents, claims and flags, and file rows.
            removed = s.execute(delete(Submission).where(Submission.created_at < before))
            submissions = removed.rowcount  # type: ignore[attr-defined]
            # By now every upload that old was consumed or expired, and its file deleted.
            s.execute(delete(Upload).where(Upload.created_at < before))
        if settings.cache_retention_days > 0:
            before = at - timedelta(days=settings.cache_retention_days)
            removed = s.execute(
                delete(ExtractionCacheRow).where(ExtractionCacheRow.used_at < before)
            )
            cache = removed.rowcount  # type: ignore[attr-defined]
        s.commit()
    log.info(
        "cleanup", files=len(files), uploads=len(uploads), submissions=submissions, cache=cache
    )
