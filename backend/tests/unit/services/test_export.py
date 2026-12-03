"""CSV export of a batch (FR-XP-1), safe against CSV injection (PRD 15)."""

import csv
import io

import pytest

from lablint.engine import Flag
from lablint.engine.flag import Anchor
from lablint.services.export import batch_csv, to_csv


def parse(text: str) -> list[list[str]]:
    """The cells as a spreadsheet would split them."""
    return list(csv.reader(io.StringIO(text, newline="")))


def flag(check: str, severity: str, explanation: str) -> Flag:
    return Flag.model_validate(
        {
            "id": f"flg_{check}",
            "check": check,
            "severity": severity,
            "anchor": Anchor(id="p-1"),
            "explanation_key": check,
            "explanation": explanation,
        }
    )


@pytest.mark.parametrize("start", ["=", "+", "-", "@", "\t", "\r"])
def test_a_cell_that_starts_like_a_formula_gets_a_leading_single_quote(start: str) -> None:
    cell = f'{start}HYPERLINK("https://example.com")'

    assert parse(to_csv(["report"], [[cell]])) == [["report"], ["'" + cell]]


@pytest.mark.parametrize("cell", ["bandul-01.docx", "g = 9.81", "a-b", "3 + 4", "'=1", "", " =1"])
def test_any_other_cell_is_written_as_it_is(cell: str) -> None:
    assert parse(to_csv(["report"], [[cell]])) == [["report"], [cell]]


def test_the_header_is_guarded_like_any_other_cell() -> None:
    assert parse(to_csv(["=1+1"], []))[0] == ["'=1+1"]


def test_a_formula_cannot_leave_its_cell_through_a_quote_a_comma_or_a_new_line() -> None:
    cells = ['x","=1+1', "a,=2+2", "b\n=3+3"]

    assert parse(to_csv(["a", "b", "c"], [cells])) == [["a", "b", "c"], cells]


def test_numbers_are_written_as_text() -> None:
    assert to_csv(["n"], [[3], [-3]]) == "n\n3\n'-3\n"


def test_a_batch_gets_one_row_of_feedback_per_report() -> None:
    reports = {
        "bandul-01.docx": [
            flag("B-01", "error", "The uncertainty of g does not match."),
            flag("H-01", "warning", "T is written more finely than the stopwatch resolves."),
            flag("B-01", "error", "The uncertainty of h does not match."),
        ],
        "bandul-02.docx": [],
    }

    assert parse(batch_csv(reports)) == [
        ["report", "errors", "warnings", "info", "checks", "feedback"],
        [
            "bandul-01.docx",
            "2",
            "1",
            "0",
            "B-01, H-01",
            "[B-01] The uncertainty of g does not match. "
            "[H-01] T is written more finely than the stopwatch resolves. "
            "[B-01] The uncertainty of h does not match.",
        ],
        ["bandul-02.docx", "0", "0", "0", "", ""],
    ]


def test_text_taken_from_a_report_cannot_plant_a_formula_in_the_export() -> None:
    reports = {"=cmd|' /C calc'!A0.docx": [flag("@SUM(1)", "info", "-2+3 is what you wrote.")]}

    name, *_, checks, feedback = parse(batch_csv(reports))[1]

    assert name == "'=cmd|' /C calc'!A0.docx"
    assert checks == "'@SUM(1)"
    # The feedback cell starts with the bracketed check code, never with the report's own text.
    assert feedback == "[@SUM(1)] -2+3 is what you wrote."
