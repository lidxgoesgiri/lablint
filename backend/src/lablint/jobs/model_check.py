"""Has the first model read one line every few hours, so that a model that is gone or a spent
credit shows in GET /ready and not first in a visitor's report."""

import time

import structlog

from lablint.extraction import ExtractionError, try_model

log = structlog.get_logger(__name__)

AGAIN_S = 3 * 3600.0
silent = False
_due = 0.0


def check_model() -> None:
    """Runs in every round of the background thread. It asks a silent model each time, and one
    that answered again after AGAIN_S, because every question counts in the daily quota."""
    global silent, _due
    if time.monotonic() < _due:
        return
    try:
        try_model()
    except ExtractionError as exc:
        silent = True
        log.error("model_check_failed", code=exc.code, error=str(exc))
    else:
        silent = False
        _due = time.monotonic() + AGAIN_S
