"""CSV export of a batch (FR-XP-1): one row of feedback per report, to paste into an LMS."""

import csv
import io
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence

from lablint.engine import Flag

HEADER = ("report", "errors", "warnings", "info", "checks", "feedback")
# A spreadsheet runs a cell that starts with one of these as a formula (PRD 15).
_FORMULA_STARTS = ("=", "+", "-", "@", "\t", "\r")


def _safe(cell: object) -> str:
    text = str(cell)
    return "'" + text if text.startswith(_FORMULA_STARTS) else text


def to_csv(header: Sequence[object], rows: Iterable[Sequence[object]]) -> str:
    """CSV text in which no cell can run as a formula: such a cell gets a leading single quote."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerows([_safe(cell) for cell in row] for row in (header, *rows))
    return buffer.getvalue()


def batch_csv(batch: Mapping[str, Sequence[Flag]]) -> str:
    """One row per report: its flag counts, the checks that fired, and every explanation."""
    rows = []
    for report, flags in batch.items():
        severity = Counter(flag.severity for flag in flags)
        rows.append(
            [
                report,
                severity["error"],
                severity["warning"],
                severity["info"],
                ", ".join(dict.fromkeys(flag.check for flag in flags)),
                " ".join(f"[{flag.check}] {flag.explanation or ''}".rstrip() for flag in flags),
            ]
        )
    return to_csv(HEADER, rows)
