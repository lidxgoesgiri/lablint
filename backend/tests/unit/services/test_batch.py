"""Class summary of a batch (FR-BT-1). The expected numbers are counted by hand from BATCH."""

from typing import Literal

from lablint.engine import Flag
from lablint.engine.flag import Anchor, Fingerprint
from lablint.services.batch import summarize

Severity = Literal["error", "warning", "info"]


def flag(check: str, fingerprint: Fingerprint | None = None, severity: Severity = "error") -> Flag:
    return Flag(
        id=f"flg_{check}",
        check=check,
        severity=severity,
        anchor=Anchor(id="p-1"),
        explanation_key=check,
        fingerprint=fingerprint,
    )


def likely(code: str) -> Fingerprint:
    return Fingerprint(code=code, confidence="likely")


ONE_OF_SEVERAL = Fingerprint(code="M-02", confidence="possible")
NO_CANDIDATE = Fingerprint(code=None, confidence="unclassified")

# r1 makes the same mistake twice, r2 has a number two mistakes reproduce, r3 is clean,
# r4 has a wrong number that no known mistake reproduces.
BATCH = {
    "r1": [
        flag("B-01", likely("M-01")),
        flag("B-01", likely("M-01")),
        flag("H-01", None, "warning"),
    ],
    "r2": [flag("B-01", ONE_OF_SEVERAL), flag("A-01", likely("M-04"))],
    "r3": [],
    "r4": [flag("A-01", NO_CANDIDATE), flag("B-01", likely("M-01")), flag("G-02", None, "info")],
}


def test_a_report_counts_once_per_check_however_many_flags_it_has() -> None:
    checks = {row.code: row for row in summarize(BATCH).checks}

    assert checks["B-01"].report_ids == ["r1", "r2", "r4"]
    assert checks["B-01"].flags == 4
    assert checks["A-01"].report_ids == ["r2", "r4"]
    assert checks["A-01"].flags == 2


def test_only_a_mistake_that_alone_reproduces_the_number_counts_as_a_fingerprint() -> None:
    fingerprints = {row.code: row for row in summarize(BATCH).fingerprints}

    # M-02 is one of several candidates in r2, and the A-01 flag of r4 has no candidate at all.
    assert sorted(fingerprints) == ["M-01", "M-04"]
    assert fingerprints["M-01"].report_ids == ["r1", "r4"]
    assert fingerprints["M-01"].flags == 3
    assert fingerprints["M-04"].report_ids == ["r2"]


def test_a_report_without_flags_stays_in_the_total() -> None:
    summary = summarize(BATCH)

    assert (summary.reports, summary.flagged, summary.flags) == (4, 3, 8)
    assert summary.severity == {"error": 6, "warning": 1, "info": 1}


def test_the_most_common_code_comes_first_and_ties_go_by_code() -> None:
    summary = summarize(BATCH)

    assert [row.code for row in summary.checks] == ["B-01", "A-01", "G-02", "H-01"]
    assert [row.code for row in summary.fingerprints] == ["M-01", "M-04"]


def test_an_empty_batch_has_no_rows() -> None:
    summary = summarize({})

    assert (summary.reports, summary.flagged, summary.flags) == (0, 0, 0)
    assert summary.checks == [] and summary.fingerprints == []
