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


def test_a_heading_in_two_lines_beside_a_tall_cell_is_one_row(pdf: WordPdf, tmp_path: Path) -> None:
    # "15 seconds" begins with a number, as a row does.
    xs = [60.0, 160.0, 260.0, 360.0]
    for y in (100, 144, 158):
        pdf.rule(y, *xs)
    pdf.rule(130, *xs[1:])
    for x, top in zip(xs, (100, 100, 130, 100), strict=True):
        pdf.border(x, top, 158)
    pdf.text(65.4, 124, "Name")
    pdf.text(165.4, 112, "Pulse in")
    pdf.text(165.4, 126, "15 seconds")
    pdf.row(131, xs, "", "Rest", "Run")
    pdf.row(145, xs, "Dewi", "18", "31")

    assert tables(pdf.read(tmp_path)) == [
        [["Name", "Pulse in\n15 seconds", ""], ["", "Rest", "Run"], ["Dewi", "18", "31"]]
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


@pytest.mark.parametrize(
    ("end", "short"),
    [
        (430, [(165, 290), (302, 424)]),  # "\cmidrule(lr)" leaves a gap on both sides
        (401, [(165, 262), (305, 394)]),  # a wide gap, and no room behind the last column
        (430, [(165, 305.4), (305.4, 430)]),  # "\cline" up to the first letter of a column
    ],
    ids=["shortened", "far apart", "side by side"],
)
def test_headings_over_two_groups_of_columns_are_two_cells(
    pdf: WordPdf, tmp_path: Path, end: float, short: list[tuple[float, float]]
) -> None:
    xs = [60.0, 160.0, 230.0, 300.0, 370.0]
    for y, rules in ((100, [(60, end)]), (114, short), (128, [(60, end)]), (157, [(60, end)])):
        for x0, x1 in rules:
            pdf.rect(x0, y, x1 - x0, 0.5, style="F")
    pdf.text(210, 110, "Trial A")
    pdf.text(350, 110, "Trial B")
    pdf.row(115, xs, "Mass (g)", "t (s)", "T (s)", "t (s)", "T (s)")
    pdf.row(129, xs, "50", "8.12", "0.812", "8.15", "0.815")
    pdf.row(142, xs, "100", "11.4", "1.14", "11.5", "1.15")

    assert tables(pdf.read(tmp_path)) == [
        [
            ["Mass (g)", "Trial A", "", "Trial B", ""],
            ["", "t (s)", "T (s)", "t (s)", "T (s)"],
            ["50", "8.12", "0.812", "8.15", "0.815"],
            ["100", "11.4", "1.14", "11.5", "1.15"],
        ]
    ]


def test_the_rules_below_two_headings_can_end_over_the_text(pdf: WordPdf, tmp_path: Path) -> None:
    # "\cmidrule(lr)" cuts more from a rule than the room that narrow columns leave.
    xs = [60.0, 100.0, 126.0, 152.0, 178.0]
    for x0, y, x1 in ((60, 100, 206), (107, 114, 149), (159, 114, 201), (60, 128, 206)):
        pdf.rect(x0, y, x1 - x0, 0.5, style="F")
    pdf.rect(60, 142, 146, 0.5, style="F")
    pdf.text(125, 110, "A")
    pdf.text(177, 110, "B")
    pdf.row(115, xs, "Run", "t1", "t2", "t1", "t2")
    pdf.row(129, xs, "1", "8.12", "8.15", "9.31", "9.35")

    assert tables(pdf.read(tmp_path)) == [
        [
            ["Run", "A", "", "B", ""],
            ["", "t1", "t2", "t1", "t2"],
            ["1", "8.12", "8.15", "9.31", "9.35"],
        ]
    ]


def test_one_heading_alone_in_its_row_stands_over_its_columns(pdf: WordPdf, tmp_path: Path) -> None:
    xs = [60.0, 160.0, 210.0, 260.0]
    for x0, y, x1 in ((60, 100, 310), (165, 119, 304), (60, 138, 310), (60, 172, 310)):
        pdf.rect(x0, y, x1 - x0, 0.5, style="F")
    pdf.text(200, 113, "Time for ten swings")
    pdf.row(122, xs, "Mass (g)", "1", "2", "3")
    pdf.row(141, xs, "50", "8.12", "8.10", "8.14")
    pdf.row(155, xs, "100", "11.4", "11.5", "11.3")

    assert tables(pdf.read(tmp_path)) == [
        [
            ["Mass (g)", "Time for ten swings", "", ""],
            ["", "1", "2", "3"],
            ["50", "8.12", "8.10", "8.14"],
            ["100", "11.4", "11.5", "11.3"],
        ]
    ]


def test_headings_in_two_rows_stand_over_their_columns(pdf: WordPdf, tmp_path: Path) -> None:
    xs = [60.0, 160.0, 230.0, 300.0, 370.0]
    for x0, y, x1 in ((60, 100, 430), (165, 119, 424), (165, 138, 290), (302, 138, 424)):
        pdf.rect(x0, y, x1 - x0, 0.5, style="F")
    for y in (157, 176):
        pdf.rect(60, y, 370, 0.5, style="F")
    pdf.text(240, 113, "Time for ten swings")
    pdf.text(210, 132, "Short")
    pdf.text(350, 132, "Long")
    pdf.row(141, xs, "Mass (g)", "first", "second", "first", "second")
    pdf.row(160, xs, "50", "8.12", "8.10", "14.1", "14.2")

    assert tables(pdf.read(tmp_path)) == [
        [
            ["Mass (g)", "Time for ten swings", "", "", ""],
            ["", "Short", "", "Long", ""],
            ["", "first", "second", "first", "second"],
            ["50", "8.12", "8.10", "14.1", "14.2"],
        ]
    ]


def test_a_short_rule_below_numbers_is_below_no_heading(pdf: WordPdf, tmp_path: Path) -> None:
    # TeX writes no spaces, and "\multirow" puts the name of a group in the middle of its rows.
    xs = [60.0, 160.0, 230.0]
    for x0, y, x1 in ((60, 100, 300), (60, 114, 300), (165, 141, 294), (60, 155, 300)):
        pdf.rect(x0, y, x1 - x0, 0.5, style="F")
    pdf.row(101, xs, "m(g)", "Trial", "t(s)")
    pdf.row(114.5, xs, "", "1", "8.12")
    pdf.row(128, xs, "50", "2", "8.16")
    pdf.row(141.5, xs, "", "Mean", "8.14")

    assert tables(pdf.read(tmp_path)) == [
        [
            ["m(g)", "Trial", "t(s)"],
            ["50", "1", "8.12"],
            ["", "2", "8.16"],
            ["", "Mean", "8.14"],
        ]
    ]


def test_rows_of_one_group_are_rows_of_their_own(pdf: WordPdf, tmp_path: Path) -> None:
    xs = [60.0, 160.0, 230.0]
    for y in (100, 114, 184):
        pdf.rect(60, y, 240, 0.5, style="F")
    pdf.row(101, xs, "m(g)", "Run", "a(cm)")
    for n, row in enumerate([("first", "51.2"), ("second", "49.8"), ("mean", "50.5")]):
        pdf.row(115 + 13.6 * n, xs, "50" if n == 1 else "", *row)
    pdf.row(155.8, xs, "", "first", "31.2")
    pdf.row(162.6, xs, "100")
    pdf.row(169.4, xs, "", "mean", "30.9")

    assert tables(pdf.read(tmp_path)) == [
        [
            ["m(g)", "Run", "a(cm)"],
            ["", "first", "51.2"],
            ["50", "second", "49.8"],
            ["", "mean", "50.5"],
            ["100", "first", "31.2"],
            ["", "mean", "30.9"],
        ]
    ]


@pytest.mark.parametrize("ruled", [True, False], ids=["between rules", "without rules"])
def test_the_name_of_a_group_is_a_row_of_its_own(pdf: WordPdf, tmp_path: Path, ruled: bool) -> None:
    # TeX writes no spaces.
    xs = [60.0, 160.0, 230.0]
    rows = [("x(cm)", "t(s)", "v"), ("First", "", ""), ("10", "2.11", "4.74")]
    rows += [("20", "4.20", "4.76"), ("Second", "", ""), ("10", "1.52", "6.58")]
    y = 100.0
    pdf.rect(60, y, 240, 0.5, style="F")
    for n, row in enumerate(rows):
        pdf.row(y + 4, xs, *row)
        y += 19 if n in (0, 1, 3, 4, 5) else 13
        if ruled or n in (0, 5):
            pdf.rect(60, y, 240, 0.5, style="F")

    assert tables(pdf.read(tmp_path)) == [[[*row] for row in rows]]


def test_a_heading_above_a_table_is_no_row_of_it(pdf: WordPdf, tmp_path: Path) -> None:
    xs = [60.0, 160.0]
    for y in (81, 100, 119, 138, 171):
        pdf.rect(60, y, 200, 0.5, style="F")
    pdf.text(65.4, 94, "A cart on a ramp")
    pdf.text(65.4, 113, "Data")
    for y, row in ((122, ("Trial", "t (s)")), (141, ("1", "5.32")), (155, ("2", "5.43"))):
        pdf.row(y, xs, *row)

    doc = pdf.read(tmp_path)

    assert tables(doc) == [[["Trial", "t (s)"], ["1", "5.32"], ["2", "5.43"]]]
    assert lines(doc) == ["A cart on a ramp", "Data"]


def test_short_rules_between_the_rows_of_a_group_belong_to_the_table(
    pdf: WordPdf, tmp_path: Path
) -> None:
    xs = [60.0, 160.0, 230.0]
    rows = [("Mass (g)", "Trial", "t (s)"), ("50", "1", "8.12"), ("", "2", "8.15")]
    rows += [("", "3", "8.16")]
    for x0, y in ((60, 100), (60, 114), (160, 128), (160, 142), (60, 156)):
        pdf.rect(x0, y, 300 - x0, 0.5, style="F")
    for n, row in enumerate(rows):
        pdf.row(101 + 14 * n, xs, *row)

    assert tables(pdf.read(tmp_path)) == [[[*row] for row in rows]]


def test_short_rules_beside_the_mean_of_a_group_belong_to_the_table(
    pdf: WordPdf, tmp_path: Path
) -> None:
    xs = [60.0, 160.0, 230.0]
    rows = [("Mass (g)", "t (s)", "Mean (s)"), ("50", "8.12", "8.14"), ("50", "8.16", "")]
    rows += [("100", "11.4", "11.5"), ("100", "11.6", "")]
    for x1, y in ((300, 100), (300, 114), (225, 128), (300, 142), (225, 156), (300, 170)):
        pdf.rect(60, y, x1 - 60, 0.5, style="F")
    for n, row in enumerate(rows):
        pdf.row(101 + 14 * n, xs, *row)

    assert tables(pdf.read(tmp_path)) == [[[*row] for row in rows]]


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


@pytest.mark.parametrize(("text", "second"), [("", 200), ("Table 2", 161), ("With a load:", 172)])
def test_two_tables_of_the_same_width_are_both_read(
    pdf: WordPdf, tmp_path: Path, text: str, second: int
) -> None:
    rows = [("Trial", "t (s)"), ("1", "5.32"), ("2", "5.43")]
    for top, column in ((100, 200.0), (second, 130.0)):
        for y in (top, top + 14, top + 42):
            pdf.rect(60, y, 280, 0.5, style="F")
        for n, row in enumerate(rows):
            pdf.row(top + 1 + 14 * n, [60.0, column], *row)
    pdf.text(65.4, second - 6, text)

    doc = pdf.read(tmp_path)

    assert tables(doc) == [[[*row] for row in rows]] * 2
    assert "".join(lines(doc)) == text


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


def test_coloured_rows_close_below_a_rule_keep_their_header(pdf: WordPdf, tmp_path: Path) -> None:
    # "\rowcolors" of LaTeX, with the room that "booktabs" leaves below a rule.
    xs = [60.0, 160.0, 260.0]
    for y in (100, 119, 164):
        pdf.rect(60, y, 200, 0.5, style="F")
    pdf.row(104, xs, "Metal", "c(J/gK)")
    body = ((123.5, ("Steel", "0.452")), (137.1, ("Brass", "0.380")), (150.7, ("Lead", "")))
    for top, row in body:
        for x0, x1 in pairwise(xs):
            pdf.shade(x0, top, x1, top + 13.6)
        pdf.row(top, xs, *row)

    rows = tables(pdf.read(tmp_path))[-1]

    assert rows == [["Metal", "c(J/gK)"], ["Steel", "0.452"], ["Brass", "0.380"], ["Lead", ""]]


def test_a_row_of_the_table_above_is_no_first_row(pdf: WordPdf, tmp_path: Path) -> None:
    run = [("x (cm)", "t (s)", "v (cm/s)"), ("10.0", "2.11", "4.74")]
    masses = [("Quantity", "Value"), ("Cart (g)", "502.3")]
    pdf.grid(100, [60.0, 120.0, 180.0, 240.0], *run)
    pdf.text(65.4, 138, "Masses:")
    pdf.grid(142, [60.0, 250.0, 340.0], *masses)

    doc = pdf.read(tmp_path)

    assert tables(doc) == [[[*row] for row in run], [[*row] for row in masses]]
    assert lines(doc) == ["Masses:"]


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
