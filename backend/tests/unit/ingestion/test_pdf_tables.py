"""Tables as Word exports them to PDF, drawn in code with the shapes Word uses."""

from itertools import pairwise
from pathlib import Path

import pytest

from lablint.ingestion.document_model import Table
from tests.unit.ingestion.word_pdf import WordPdf, lines, tables


def test_a_shaded_cell_is_one_cell(pdf: WordPdf, tmp_path: Path) -> None:
    # Word paints the shade a second time behind the text. That box is no cell.
    xs = [60.0, 200.0, 340.0]
    pdf.shade(60, 114, 200, 128)
    pdf.shade(200, 114, 340, 128)
    for y in (100, 114, 128, 142):
        pdf.rule(y, *xs)
    for x in xs:
        pdf.border(x, 100, 142)
    pdf.row(101, xs, "f (Hz)", "L1 (cm)")
    pdf.row(115, xs, "288", "29.2")
    pdf.row(129, xs, "320", "26.0")

    assert tables(pdf.read(tmp_path)) == [[["f (Hz)", "L1 (cm)"], ["288", "29.2"], ["320", "26.0"]]]


def test_rows_without_a_shade_belong_to_a_banded_table(pdf: WordPdf, tmp_path: Path) -> None:
    # "Light Shading": no vertical borders, every other row shaded.
    xs = [60.0, 160.0, 260.0, 360.0]
    pdf.rule(100, *xs)
    pdf.row(101, xs, "t (s)", "V (V)", "ln V")
    pdf.rule(114, *xs)
    for y in (115, 141):
        for x0, x1 in pairwise(xs):
            pdf.shade(x0, y, x1, y + 13)
    for n, values in enumerate([("0", "9.00", "2.1972"), ("10", "7.49", "2.0136")]):
        pdf.row(115 + 13 * n, xs, *values)
    pdf.row(141, xs, "20", "6.21", "1.8262")
    pdf.row(154, xs, "Mean", "", "2.0123")
    pdf.rule(167, *xs)

    doc = pdf.read(tmp_path)

    assert tables(doc) == [
        [
            ["t (s)", "V (V)", "ln V"],
            ["0", "9.00", "2.1972"],
            ["10", "7.49", "2.0136"],
            ["20", "6.21", "1.8262"],
            ["Mean", "", "2.0123"],
        ]
    ]
    assert lines(doc) == []


def test_a_heading_over_two_columns_stays_in_one_cell(pdf: WordPdf, tmp_path: Path) -> None:
    xs = [60.0, 160.0, 260.0, 360.0]
    pdf.rule(100, 60, 160, 360)
    pdf.row(101, xs, "t (s)")
    pdf.text(230, 110, "Run 1, both readings")
    pdf.rule(114, *xs)
    pdf.row(115, xs, "", "V (V)", "ln V")
    pdf.rule(128, *xs)
    pdf.row(129, xs, "0", "9.00", "2.1972")
    pdf.rule(142, *xs)

    assert tables(pdf.read(tmp_path)) == [
        [
            ["t (s)", "Run 1, both readings", ""],
            ["", "V (V)", "ln V"],
            ["0", "9.00", "2.1972"],
        ]
    ]


def test_columns_begin_below_a_shaded_heading(pdf: WordPdf, tmp_path: Path) -> None:
    # The shade of the heading runs on over both columns. The rule below it does not.
    xs = [60.0, 160.0, 260.0, 360.0]
    pdf.shade(60, 101, 160, 128)
    pdf.shade(160, 101, 360, 114)
    pdf.rule(100, 60, 160, 360)
    pdf.row(101, xs, "Load P (N)", "Deflection (mm)")
    pdf.rule(114, *xs[1:])
    pdf.row(115, xs, "", "loading", "unloading")
    pdf.rule(128, *xs)
    pdf.row(129, xs, "9.81", "0.28", "0.30")
    pdf.rule(142, *xs)

    assert tables(pdf.read(tmp_path)) == [
        [
            ["Load P (N)", "Deflection (mm)", ""],
            ["", "loading", "unloading"],
            ["9.81", "0.28", "0.30"],
        ]
    ]


def test_a_table_with_three_rules_has_its_rows(pdf: WordPdf, tmp_path: Path) -> None:
    # The style of printed papers: a rule above and below the header and one at the end.
    xs = [60.0, 160.0, 260.0, 360.0]
    pdf.rule(100, *xs)
    pdf.row(101, xs, "Tube", "Volume", "Mean")
    pdf.row(113, xs, "", "(mL)", "(m s-2)")
    pdf.rule(127, *xs)
    pdf.row(128, xs, "1", "0.2", "0.104")
    pdf.row(141, xs, "2, with", "0.4", "0.191")
    pdf.row(153, xs, "water")
    pdf.row(166, xs, "3", "", "0.296")
    pdf.rule(180, *xs)

    assert tables(pdf.read(tmp_path)) == [
        [
            ["Tube", "Volume\n(mL)", "Mean\n(m s-2)"],
            ["1", "0.2", "0.104"],
            ["2, with\nwater", "0.4", "0.191"],
            ["3", "", "0.296"],
        ]
    ]


def test_a_first_and_a_last_row_without_a_rule_belong_to_the_table(
    pdf: WordPdf, tmp_path: Path
) -> None:
    # "Plain Table 3": a rule below the header, every other row shaded, and nothing around it.
    xs = [60.0, 160.0, 260.0, 360.0]
    pdf.text(65.4, 87, "Table 1")
    pdf.row(94, xs, "Trial", "m", "Loss (%)")
    pdf.row(105, xs, "", "(kg)")
    pdf.rule(124, *xs)
    for x0, x1 in pairwise(xs):
        pdf.shade(x0, 125, x1, 138)
    pdf.row(125, xs, "1", "0.503", "1.1")
    pdf.row(138, xs, "Mean", "", "1.1")
    pdf.text(65.4, 162, "The loss is small in every trial.")

    doc = pdf.read(tmp_path)

    assert tables(doc) == [
        [["Trial", "m\n(kg)", "Loss (%)"], ["1", "0.503", "1.1"], ["Mean", "", "1.1"]]
    ]
    assert lines(doc) == ["Table 1", "The loss is small in every trial."]


def test_a_last_row_with_a_box_around_its_first_cell_is_whole(pdf: WordPdf, tmp_path: Path) -> None:
    # "Plain Table 5" shades the first column white, also in the last row.
    xs = [60.0, 160.0, 260.0]
    for n, row in enumerate([("t (s)", "V (V)"), ("0", "9.00"), ("10", "7.49")]):
        pdf.shade(60, 100 + 13 * n, 160, 113 + 13 * n)
        if n < 2:
            pdf.shade(160, 100 + 13 * n, 260, 113 + 13 * n)
        pdf.row(100 + 13 * n, xs, *row)

    assert tables(pdf.read(tmp_path)) == [[["t (s)", "V (V)"], ["0", "9.00"], ["10", "7.49"]]]


def test_text_below_a_closed_table_stays_outside(pdf: WordPdf, tmp_path: Path) -> None:
    pdf.grid(100, [60.0, 200.0, 340.0], ("V (V)", "I (A)"), ("2.0", "0.31"))
    pdf.row(129, [60.0, 200.0], "V = IR", "(1)")

    doc = pdf.read(tmp_path)

    assert tables(doc) == [[["V (V)", "I (A)"], ["2.0", "0.31"]]]
    assert lines(doc) == ["V = IR (1)"]


def test_words_set_close_together_are_told_apart(pdf: WordPdf, tmp_path: Path) -> None:
    # TeX writes no space characters, and leaves as little as 2.2 pt between words of 10 pt.
    x = 60.0
    for word in ("The", "slope", "is", "4.54", "V/Hz."):
        pdf.text(x, 100, word)
        x += pdf.get_string_width(word) + 2.4

    assert lines(pdf.read(tmp_path)) == ["The slope is 4.54 V/Hz."]


def test_a_rule_in_one_piece_leaves_the_columns_to_the_text(pdf: WordPdf, tmp_path: Path) -> None:
    # LaTeX draws each rule of a "booktabs" table once, for all of its columns.
    xs = [60.0, 160.0, 260.0]
    for x0, y, x1 in ((60, 100, 340), (165, 114, 340), (60, 128, 340), (60, 170, 340)):
        pdf.rect(x0, y, x1 - x0, 0.5, style="F")
    pdf.text(215, 110, "Discharge, both runs")
    pdf.row(115, xs, "t (s)", "V (V)", "ln (V / 1 volt)")
    for n, row in enumerate([("0", "9.00", "2.1972"), ("10", "7.49", ""), ("Mean", "", "2.0123")]):
        pdf.row(129 + 13 * n, xs, *row)
    pdf.text(60, 200, "The rule below ends the page.")
    pdf.rect(60, 210, 280, 0.5, style="F")

    doc = pdf.read(tmp_path)

    assert tables(doc) == [
        [
            ["t (s)", "Discharge, both runs", ""],
            ["", "V (V)", "ln (V / 1 volt)"],
            ["0", "9.00", "2.1972"],
            ["10", "7.49", ""],
            ["Mean", "", "2.0123"],
        ]
    ]
    assert lines(doc) == ["The rule below ends the page."]


def test_the_borders_of_one_table_do_not_cut_the_next(pdf: WordPdf, tmp_path: Path) -> None:
    # LaTeX draws a rule in one piece here too, and the vertical lines row by row.
    rows = [("Run", "V (V)"), ("1", "2.01"), ("2", "4.02")]
    for top, xs in ((100, [60.0, 144.0, 300.0]), (200, [60.0, 150.0, 340.0])):
        for n, row in enumerate(rows):
            pdf.row(top + 14 * n + 1, xs, *row)
            for x in xs:
                pdf.line(x, top + 14 * n, x, top + 14 * n + 14)
        for n in range(4):
            pdf.line(60, top + 14 * n, xs[-1], top + 14 * n)

    assert tables(pdf.read(tmp_path)) == [[[*row] for row in rows]] * 2


def test_two_tables_of_the_same_width_are_both_read(pdf: WordPdf, tmp_path: Path) -> None:
    rows = [("Trial", "t (s)"), ("1", "5.32"), ("2", "5.43")]
    for top in (100, 200):
        for y in (top, top + 14, top + 42):
            pdf.rect(60, y, 280, 0.5, style="F")
        for n, row in enumerate(rows):
            pdf.row(top + 1 + 14 * n, [60.0, 200.0], *row)

    assert tables(pdf.read(tmp_path)) == [[[*row] for row in rows]] * 2


def test_a_page_between_two_rules_is_no_table(pdf: WordPdf, tmp_path: Path) -> None:
    # The rules below the header, below the title and above the footer, and a table in between.
    pdf.text(60, 50, "Physics 1")
    pdf.rect(60, 55, 400, 0.5, style="F")
    pdf.text(60, 67, "Discharge of a capacitor")
    pdf.rect(60, 70, 400, 0.5, style="F")
    pdf.text(60, 90, "The voltage of the capacitor falls with the time constant of the circuit:")
    pdf.row(100, [150.0, 420.0], "V = V0 exp(-t / RC)", "(1)")
    pdf.grid(130, [100.0, 200.0, 340.0], ("t (s)", "V (V)"), ("0", "9.00"))
    pdf.rect(60, 780, 400, 0.5, style="F")
    pdf.text(250, 795, "Page 1")

    doc = pdf.read(tmp_path)

    assert tables(doc) == [[["t (s)", "V (V)"], ["0", "9.00"]]]
    assert lines(doc) == [
        "Physics 1",
        "Discharge of a capacitor",
        "The voltage of the capacitor falls with the time constant of the circuit:",
        "V = V0 exp(-t / RC) (1)",
        "Page 1",
    ]


@pytest.mark.parametrize(
    ("width", "rows"),
    [
        (30.3, [["1", "0.4125", "22.42"], ["2", "0.6940", "1,19\n7.6"]]),
        # There is room for one more digit in these cells, so the lines are rows.
        (45.0, [["1", "0.41", "22."], ["", "25", "42"], ["2", "0.69", "1,19"], ["", "40", "7.6"]]),
    ],
    ids=["narrow cells", "wide cells"],
)
def test_a_number_too_long_for_its_cell_is_one_number(
    pdf: WordPdf, tmp_path: Path, width: float, rows: list[list[str]]
) -> None:
    # Word goes on with the last digits on the next line of the cell.
    xs = [60.0, 60 + width, 60 + 2 * width, 60 + 3 * width]
    pdf.text(60, 80, "Table 1. Both runs")
    pdf.grid(100, xs, ("n", "x", "y"))
    for y, first, second in (
        (115, ("1", "0.41", "22."), ("", "25", "42")),
        (141, ("2", "0.69", "1,19"), ("", "40", "7.6")),
    ):
        pdf.row(y, xs, *first)
        pdf.row(y + 12, xs, *second)
        pdf.rule(y + 25, *xs)
    for x in xs:
        pdf.border(x, 100, 166)

    assert tables(pdf.read(tmp_path)) == [[["n", "x", "y"], *rows]]


def test_a_number_can_go_on_in_the_next_line_of_its_cell(pdf: WordPdf, tmp_path: Path) -> None:
    # Word also ends a line at a space and after a hyphen, when the rest does not fit in the cell.
    xs = [60.0, 100.0, 145.0, 175.0]
    pdf.text(60, 80, "Table 1. Both runs")
    pdf.grid(100, xs, ("Run", "Q", "%"))
    pdf.row(115, xs, "Tube", "4.24E-", "-")
    pdf.row(127, xs, "one", "04", "14.9")
    pdf.rule(140, *xs)
    pdf.row(141, xs, "Tube", "28.4 \xb1", "+18.")
    pdf.row(153, xs, "two", "1.0", "0")
    pdf.rule(166, *xs)
    pdf.row(167, xs, "Tube", "128 -", "2.5")
    pdf.row(179, xs, "three", "130")
    pdf.rule(192, *xs)
    for x in xs:
        pdf.border(x, 100, 192)

    assert tables(pdf.read(tmp_path)) == [
        [
            ["Run", "Q", "%"],
            ["Tube\none", "4.24E-04", "-14.9"],
            ["Tube\ntwo", "28.4 ±\n1.0", "+18.0"],
            ["Tube\nthree", "128 -\n130", "2.5"],
        ]
    ]


@pytest.mark.parametrize(
    ("caption", "runs", "borders"),
    [
        # TeX makes a column as wide as its longest number, and cuts none.
        ("Runs", ("A", "B"), True),
        ("Table 1. Both runs", ("1", "2"), True),
        ("Table 1. Both runs", ("A", "B"), False),
    ],
    ids=["TeX", "numbered rows", "no borders"],
)
def test_rows_without_a_rule_between_them_are_two_rows(
    pdf: WordPdf, tmp_path: Path, caption: str, runs: tuple[str, str], borders: bool
) -> None:
    xs = [60.0, 78.0, 110.0]
    pdf.text(60, 80, caption)
    pdf.grid(100, xs, ("n", "x"))
    pdf.row(115, xs, runs[0], "10.5")
    pdf.row(127, xs, runs[1], "3")
    pdf.rule(140, *xs)
    for x in xs if borders else ():
        pdf.border(x, 100, 140)

    assert tables(pdf.read(tmp_path)) == [[["n", "x"], [runs[0], "10.5"], [runs[1], "3"]]]


def test_a_gap_in_the_text_of_a_cell_is_no_border(pdf: WordPdf, tmp_path: Path) -> None:
    pdf.grid(100, [60.0, 200.0, 340.0], ("t (s)", "V (V)"), ("0", "9.00     (twice)"))

    assert tables(pdf.read(tmp_path)) == [[["t (s)", "V (V)"], ["0", "9.00 (twice)"]]]


def test_two_tables_with_a_caption_between_stay_two(pdf: WordPdf, tmp_path: Path) -> None:
    xs = [60.0, 160.0, 260.0]
    for top in (100, 180):
        pdf.rule(top, *xs)
        pdf.row(top + 1, xs, "V (V)", "I (A)")
        pdf.rule(top + 14, *xs)
        pdf.row(top + 15, xs, "2.0", "0.31")
        pdf.rule(top + 28, *xs)
    pdf.text(65.4, 165, "Table 2")

    doc = pdf.read(tmp_path)

    assert tables(doc) == [[["V (V)", "I (A)"], ["2.0", "0.31"]]] * 2
    assert lines(doc) == ["Table 2"]


def _notebook_table(pdf: WordPdf, top: float, *rows: tuple[str, ...]) -> None:
    """As a browser prints it: high rows, a rule below the header, every other row shaded."""
    xs = [60.0, 160.0, 260.0]
    pdf.rule(top + 23, *xs)
    for n, row in enumerate(rows):
        if n and n % 2 == 0:
            for x0, x1 in pairwise(xs):
                pdf.shade(x0, top + 23 * n, x1, top + 23 * n + 23)
        pdf.row(top + 23 * n + 10, xs, *row)


def test_an_open_last_row_can_be_as_high_as_the_others(pdf: WordPdf, tmp_path: Path) -> None:
    rows = [("V (V)", "I (A)"), ("2.0", "0.31"), ("4.0", "0.62"), ("6.0", "0.93")]
    _notebook_table(pdf, 100, *rows)
    pdf.text(65.4, 215, "The current grows with the voltage.")

    doc = pdf.read(tmp_path)

    assert tables(doc) == [[[*row] for row in rows]]
    assert lines(doc) == ["The current grows with the voltage."]


def test_a_caption_is_no_row_between_two_open_tables(pdf: WordPdf, tmp_path: Path) -> None:
    rows = [("V (V)", "I (A)"), ("2.0", "0.31"), ("4.0", "0.62"), ("6.0", "0.93")]
    _notebook_table(pdf, 100, *rows)
    pdf.text(65.4, 215, "Table 2")
    _notebook_table(pdf, 220, *rows)

    doc = pdf.read(tmp_path)

    assert tables(doc) == [[[*row] for row in rows]] * 2
    assert lines(doc) == ["Table 2"]


def test_a_sentence_beside_a_table_is_no_caption(pdf: WordPdf, tmp_path: Path) -> None:
    xs = [300.0, 400.0, 500.0]
    for y in (100, 114, 142):
        pdf.rect(300, y, 200, 0.5, style="F")
    for n, row in enumerate([("V (V)", "I (A)"), ("2.0", "0.31"), ("4.0", "0.62")]):
        pdf.row(101 + 14 * n, xs, *row)
    pdf.text(60, 131, "table lists the readings.")

    assert tables(pdf.read(tmp_path)) == [[["V (V)", "I (A)"], ["2.0", "0.31"], ["4.0", "0.62"]]]


def test_text_between_two_rules_is_no_table(pdf: WordPdf, tmp_path: Path) -> None:
    pdf.rule(80, 60, 300, 500)
    pdf.text(65, 100, "The period was measured with a stopwatch, ten swings at a time.")
    pdf.text(65, 114, "The string was 0.70 m long and the angle stayed below 10 degrees.")
    pdf.rule(130, 60, 300, 500)

    doc = pdf.read(tmp_path)

    assert tables(doc) == []
    assert len(lines(doc)) == 2


COLUMNS = [60.0, 200.0, 340.0]
HEADER, *ROWS = ("t (s)", "V (V)"), ("0", "9.00"), ("10", "7.49"), ("20", "6.21")


def test_a_table_runs_on_over_page_breaks(pdf: WordPdf, tmp_path: Path) -> None:
    for page, rows in enumerate([(HEADER, ROWS[0]), (ROWS[1],), (ROWS[2],)], start=1):
        if page > 1:
            pdf.add_page()
        pdf.text(60, 40, "Physics 1, group 4")
        pdf.grid(700 if page == 1 else 72, COLUMNS, *rows)
        pdf.text(290, 800, f"Page {page} of 3")
    pdf.text(60, 130, "The voltage falls by half in 18 s.")

    doc = pdf.read(tmp_path)

    [table] = [el for el in doc.elements if isinstance(el, Table)]
    assert [tuple(c.text for c in row) for row in table.rows] == [HEADER, *ROWS]
    assert table.page == 1
    assert [row[1].id for row in table.rows] == [f"pg-1:t1:r{r}:c1" for r in range(4)]
    assert "The voltage falls by half in 18 s." in lines(doc)


def test_a_header_repeated_on_the_next_page_is_left_out(pdf: WordPdf, tmp_path: Path) -> None:
    pdf.grid(700, COLUMNS, HEADER, *ROWS[:2])
    pdf.add_page()
    pdf.grid(72, COLUMNS, HEADER, ROWS[2])

    assert tables(pdf.read(tmp_path)) == [[list(row) for row in (HEADER, *ROWS)]]


def test_a_row_cut_by_a_page_break_is_one_row(pdf: WordPdf, tmp_path: Path) -> None:
    pdf.grid(700, COLUMNS, ("Trial", "1"), ("Speed after", "0.272"))
    pdf.add_page()
    pdf.grid(72, COLUMNS, ("(m/s)", ""), ("Lost (%)", "1.1"))

    assert tables(pdf.read(tmp_path)) == [
        [["Trial", "1"], ["Speed after\n(m/s)", "0.272"], ["Lost (%)", "1.1"]]
    ]


@pytest.mark.parametrize(
    ("caption", "second"),
    [("Table 2. Discharge", (HEADER, ROWS[1])), ("", (("V (V)", "I (A)"), ("2.0", "0.31")))],
    ids=["a caption between", "another header"],
)
def test_a_new_table_on_the_next_page_stays_apart(
    pdf: WordPdf, tmp_path: Path, caption: str, second: tuple[tuple[str, str], ...]
) -> None:
    pdf.grid(700, COLUMNS, HEADER, ROWS[0])
    pdf.add_page()
    pdf.text(60, 80, caption)
    pdf.grid(90, COLUMNS, *second)

    assert tables(pdf.read(tmp_path)) == [
        [list(HEADER), list(ROWS[0])],
        [list(row) for row in second],
    ]
