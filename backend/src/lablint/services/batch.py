"""Class summary of a batch (FR-BT-1): which checks and which mistakes its reports share."""

from collections.abc import Mapping, Sequence

from pydantic import BaseModel

from lablint.engine import Flag


class CodeCount(BaseModel):
    code: str
    flags: int
    # Every report with such a flag, in batch order: its length over the batch size is the share.
    report_ids: list[str]


class Summary(BaseModel):
    reports: int
    flagged: int
    flags: int
    severity: dict[str, int]
    checks: list[CodeCount]
    fingerprints: list[CodeCount]


def named_mistake(flag: Flag) -> str | None:
    """The fingerprint that alone reproduces the flagged number, if there is one.

    "possible" is one of several candidates and "unclassified" has none (PRD 10.4): neither names
    the mistake, so neither goes on the class map.
    """
    fp = flag.fingerprint
    return fp.code if fp and fp.confidence == "likely" else None


def summarize(batch: Mapping[str, Sequence[Flag]]) -> Summary:
    """Count the flags of ``batch`` (report ID to its flags) per check and per error fingerprint."""
    checks: dict[str, CodeCount] = {}
    fingerprints: dict[str, CodeCount] = {}
    severity = dict.fromkeys(("error", "warning", "info"), 0)
    for report_id, flags in batch.items():
        for flag in flags:
            severity[flag.severity] += 1
            _count(checks, flag.check, report_id)
            if code := named_mistake(flag):
                _count(fingerprints, code, report_id)
    return Summary(
        reports=len(batch),
        flagged=sum(1 for flags in batch.values() if flags),
        flags=sum(severity.values()),
        severity=severity,
        checks=_ranked(checks),
        fingerprints=_ranked(fingerprints),
    )


def _count(rows: dict[str, CodeCount], code: str, report_id: str) -> None:
    row = rows.setdefault(code, CodeCount(code=code, flags=0, report_ids=[]))
    row.flags += 1
    if report_id not in row.report_ids:
        row.report_ids.append(report_id)


def _ranked(rows: dict[str, CodeCount]) -> list[CodeCount]:
    return sorted(rows.values(), key=lambda row: (-len(row.report_ids), row.code))
