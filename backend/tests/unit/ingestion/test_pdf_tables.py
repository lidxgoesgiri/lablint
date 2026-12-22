"""Tables and exponents as Word exports them to PDF, drawn in code with the shapes Word uses."""

from itertools import pairwise
from pathlib import Path

import pytest
from fpdf import FPDF

from lablint.ingestion import read_document
from lablint.ingestion.document_model import DocumentModel, Table

BLUE, PALE = (79, 129, 189), (211, 223, 238)


class WordPdf(FPDF):
    """A page in points. Word draws a rule and a shade for every cell, never for a whole table."""

    def __init__(self) -> None:
        super().__init__(unit="pt", format="A4")
        self.set_auto_page_break(False)
        self.set_font("Helvetica", size=10)
        self.add_page()

    def rule(self, y: float, *xs: float) -> None:
        self.set_fill_color(*BLUE)
        for x0, x1 in pairwise(xs):
            self.rect(x0 + 0.5, y, x1 - x0 - 1, 0.9, style="F")
        for x in xs:  # the corner of the cells that meet here
            self.rect(x - 0.5, y, 1, 0.9, style="F")

    def border(self, x: float, top: float, bottom: float) -> None:
        self.set_fill_color(*BLUE)
        self.rect(x - 0.5, top, 1, bottom - top, style="F")

    def shade(self, x0: float, top: float, x1: float, bottom: float) -> None:
        """The shade of a cell, and once more behind each line of its text."""
        self.set_fill_color(*PALE)
        self.rect(x0, top, x1 - x0, bottom - top, style="F")
        self.rect(x0 + 5.4, top, x1 - x0 - 10.8, 12, style="F")

    def row(self, y: float, xs: list[float], *texts: str) -> None:
        for x, text in zip(xs, texts, strict=False):
            self.text(x + 5.4, y + 9, text)

    def grid(self, y: float, xs: list[float], *rows: tuple[str, ...]) -> None:
        for n, row in enumerate(rows):
            self.rule(y + 14 * n, *xs)
            self.row(y + 14 * n + 1, xs, *row)
        self.rule(y + 14 * len(rows), *xs)

    def script(self, x: float, y: float, before: str, script: str, after: str, rise: float) -> None:
        """``before``, then ``script`` in small type ``rise`` points up, then ``after``."""
        self.text(x, y, before)
        x += self.get_string_width(before)
        self.set_font_size(6.5)
        self.text(x, y - rise, script)
        x += self.get_string_width(script)
        self.set_font_size(10)
        self.text(x, y, after)

    def read(self, tmp_path: Path) -> DocumentModel:
        path = tmp_path / "word.pdf"
        self.output(str(path))
        return read_document(path, "pdf")


def _tables(doc: DocumentModel) -> list[list[list[str]]]:
    return [[[c.text for c in r] for r in t.rows] for t in doc.elements if isinstance(t, Table)]


def _lines(doc: DocumentModel) -> list[str]:
    return [el.text for el in doc.elements if el.type == "line"]


@pytest.fixture
def pdf() -> WordPdf:
    return WordPdf()


def test_raised_digits_are_an_exponent(pdf: WordPdf, tmp_path: Path) -> None:
    # 10 with a raised -7 is 10^-7. As "10-7" or "105" it is another number.
    pdf.script(60, 100, "The slope is 4.54 × 10", "-7", " V/Hz.", rise=3.3)
    pdf.script(60, 120, "Cells: 1.60 × 10", "5", " per mL", rise=3.3)

    assert _lines(pdf.read(tmp_path)) == [
        "The slope is 4.54 × 10^-7 V/Hz.",
        "Cells: 1.60 × 10^5 per mL",
    ]


def test_a_lowered_index_stays_with_its_letter(pdf: WordPdf, tmp_path: Path) -> None:
    pdf.script(60, 100, "The voltage V", "p", " (V) was read twice.", rise=-1.4)

    assert _lines(pdf.read(tmp_path)) == ["The voltage Vp (V) was read twice."]


def test_an_exponent_above_an_index_comes_after_it(pdf: WordPdf, tmp_path: Path) -> None:
    # The two stand in one place, and Word may draw either one first.
    for y, scripts in ((100, [("0", -1.4), ("2", 4.5)]), (120, [("2", 4.5), ("0", -1.4)])):
        pdf.text(60, y, "v")
        for text, rise in scripts:
            pdf.script(60 + pdf.get_string_width("v"), y, "", text, "", rise)
        pdf.text(80, y, "= 2gh")

    assert _lines(pdf.read(tmp_path)) == ["v0^2 = 2gh", "v0^2 = 2gh"]


def test_small_print_on_the_same_line_is_no_exponent(pdf: WordPdf, tmp_path: Path) -> None:
    pdf.script(60, 100, "Lab 3", "draft 2", "", rise=0)

    assert _lines(pdf.read(tmp_path)) == ["Lab 3draft 2"]


def test_an_exponent_in_a_table_cell(pdf: WordPdf, tmp_path: Path) -> None:
    xs = [60.0, 200.0, 340.0]
    for y in (100, 114, 128):
        pdf.rule(y, *xs)
    for x in xs:
        pdf.border(x, 100, 128)
    pdf.row(101, xs, "t (h)")
    pdf.script(205.4, 110, "V (cm", "3", ")", rise=3.3)
    pdf.row(115, xs, "2")
    pdf.script(205.4, 124, "1.60 × 10", "5", "", rise=3.3)

    assert _tables(pdf.read(tmp_path)) == [[["t (h)", "V (cm^3)"], ["2", "1.60 × 10^5"]]]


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

    assert _tables(pdf.read(tmp_path)) == [
        [["f (Hz)", "L1 (cm)"], ["288", "29.2"], ["320", "26.0"]]
    ]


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

    assert _tables(doc) == [
        [
            ["t (s)", "V (V)", "ln V"],
            ["0", "9.00", "2.1972"],
            ["10", "7.49", "2.0136"],
            ["20", "6.21", "1.8262"],
            ["Mean", "", "2.0123"],
        ]
    ]
    assert _lines(doc) == []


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

    assert _tables(pdf.read(tmp_path)) == [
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

    assert _tables(pdf.read(tmp_path)) == [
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

    assert _tables(pdf.read(tmp_path)) == [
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

    assert _tables(doc) == [
        [["Trial", "m\n(kg)", "Loss (%)"], ["1", "0.503", "1.1"], ["Mean", "", "1.1"]]
    ]
    assert _lines(doc) == ["Table 1", "The loss is small in every trial."]


def test_a_last_row_with_a_box_around_its_first_cell_is_whole(pdf: WordPdf, tmp_path: Path) -> None:
    # "Plain Table 5" shades the first column white, also in the last row.
    xs = [60.0, 160.0, 260.0]
    for n, row in enumerate([("t (s)", "V (V)"), ("0", "9.00"), ("10", "7.49")]):
        pdf.shade(60, 100 + 13 * n, 160, 113 + 13 * n)
        if n < 2:
            pdf.shade(160, 100 + 13 * n, 260, 113 + 13 * n)
        pdf.row(100 + 13 * n, xs, *row)

    assert _tables(pdf.read(tmp_path)) == [[["t (s)", "V (V)"], ["0", "9.00"], ["10", "7.49"]]]


def test_text_below_a_closed_table_stays_outside(pdf: WordPdf, tmp_path: Path) -> None:
    pdf.grid(100, [60.0, 200.0, 340.0], ("V (V)", "I (A)"), ("2.0", "0.31"))
    pdf.row(129, [60.0, 200.0], "V = IR", "(1)")

    doc = pdf.read(tmp_path)

    assert _tables(doc) == [[["V (V)", "I (A)"], ["2.0", "0.31"]]]
    assert _lines(doc) == ["V = IR (1)"]


def test_words_set_close_together_are_told_apart(pdf: WordPdf, tmp_path: Path) -> None:
    # TeX writes no space characters, and leaves as little as 2.2 pt between words of 10 pt.
    x = 60.0
    for word in ("The", "slope", "is", "4.54", "V/Hz."):
        pdf.text(x, 100, word)
        x += pdf.get_string_width(word) + 2.4

    assert _lines(pdf.read(tmp_path)) == ["The slope is 4.54 V/Hz."]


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

    assert _tables(doc) == [
        [
            ["t (s)", "Discharge, both runs", ""],
            ["", "V (V)", "ln (V / 1 volt)"],
            ["0", "9.00", "2.1972"],
            ["10", "7.49", ""],
            ["Mean", "", "2.0123"],
        ]
    ]
    assert _lines(doc) == ["The rule below ends the page."]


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

    assert _tables(doc) == [[["t (s)", "V (V)"], ["0", "9.00"]]]
    assert _lines(doc) == [
        "Physics 1",
        "Discharge of a capacitor",
        "The voltage of the capacitor falls with the time constant of the circuit:",
        "V = V0 exp(-t / RC) (1)",
        "Page 1",
    ]


def test_a_gap_in_the_text_of_a_cell_is_no_border(pdf: WordPdf, tmp_path: Path) -> None:
    pdf.grid(100, [60.0, 200.0, 340.0], ("t (s)", "V (V)"), ("0", "9.00     (twice)"))

    assert _tables(pdf.read(tmp_path)) == [[["t (s)", "V (V)"], ["0", "9.00 (twice)"]]]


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

    assert _tables(doc) == [[["V (V)", "I (A)"], ["2.0", "0.31"]]] * 2
    assert _lines(doc) == ["Table 2"]


def test_text_between_two_rules_is_no_table(pdf: WordPdf, tmp_path: Path) -> None:
    pdf.rule(80, 60, 300, 500)
    pdf.text(65, 100, "The period was measured with a stopwatch, ten swings at a time.")
    pdf.text(65, 114, "The string was 0.70 m long and the angle stayed below 10 degrees.")
    pdf.rule(130, 60, 300, 500)

    doc = pdf.read(tmp_path)

    assert _tables(doc) == []
    assert len(_lines(doc)) == 2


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
    assert "The voltage falls by half in 18 s." in _lines(doc)


def test_a_header_repeated_on_the_next_page_is_left_out(pdf: WordPdf, tmp_path: Path) -> None:
    pdf.grid(700, COLUMNS, HEADER, *ROWS[:2])
    pdf.add_page()
    pdf.grid(72, COLUMNS, HEADER, ROWS[2])

    assert _tables(pdf.read(tmp_path)) == [[list(row) for row in (HEADER, *ROWS)]]


def test_a_row_cut_by_a_page_break_is_one_row(pdf: WordPdf, tmp_path: Path) -> None:
    pdf.grid(700, COLUMNS, ("Trial", "1"), ("Speed after", "0.272"))
    pdf.add_page()
    pdf.grid(72, COLUMNS, ("(m/s)", ""), ("Lost (%)", "1.1"))

    assert _tables(pdf.read(tmp_path)) == [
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

    assert _tables(pdf.read(tmp_path)) == [
        [list(HEADER), list(ROWS[0])],
        [list(row) for row in second],
    ]
