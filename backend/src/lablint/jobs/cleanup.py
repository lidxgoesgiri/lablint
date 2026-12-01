"""Periodic cleanup (PRD 15): original files go after the retention time, unused uploads too."""

from datetime import timedelta

import structlog
from sqlalchemy import select

from lablint.models.runs import File, Upload
from lablint.services.run_pipeline import now, session
from lablint.services.settings import get_run_settings
from lablint.storage import delete

log = structlog.get_logger(__name__)

UNUSED_UPLOAD_GRACE = timedelta(hours=1)  # after the token expired, for a slow submit


def cleanup() -> None:
    at = now()
    retention = timedelta(hours=get_run_settings().file_retention_hours)
    with session() as s:
        files = s.scalars(
            select(File).where(File.deleted_at.is_(None), File.created_at < at - retention)
        ).all()
        for f in files:
            delete(f.storage_key)
            f.deleted_at = at
        uploads = s.scalars(
            select(Upload).where(
                Upload.status.not_in(("consumed", "expired")),
                Upload.expires_at < at - UNUSED_UPLOAD_GRACE,
            )
        ).all()
        for u in uploads:
            delete(u.storage_key)
            u.status = "expired"
        s.commit()
    log.info("cleanup", files=len(files), uploads=len(uploads))
