"""Pages in columns: one column is read after the other, each from top to bottom."""

from pathlib import Path

import pytest

from tests.unit.ingestion.word_pdf import WordPdf, lines, tables

LEFT = [f"Line {n} of the left column goes on up to here" for n in range(1, 8)]
RIGHT = [f"Line {n} of the right column goes on up to here" for n in range(1, 8)]


def write(pdf: WordPdf, x: float, y: float, texts: list[str]) -> None:
    for n, text in enumerate(texts):
        pdf.text(x, y + 13 * n, text)


@pytest.mark.parametrize("footer", [60, 292])
def test_the_right_column_follows_the_left_one(pdf: WordPdf, tmp_path: Path, footer: int) -> None:
    pdf.text(180, 60, "Collisions of two carts on an air track")
    write(pdf, 60, 100, LEFT)
    write(pdf, 310, 100, RIGHT)
    pdf.text(footer, 800, "Page 1")

    doc = pdf.read(tmp_path)

    assert lines(doc) == ["Collisions of two carts on an air track", *LEFT, *RIGHT, "Page 1"]
    assert [el.id for el in doc.elements] == [f"pg-1:l{n}" for n in range(1, 17)]


def test_a_long_formula_can_reach_into_the_next_column(pdf: WordPdf, tmp_path: Path) -> None:
    left = [*LEFT[:3], "k = 4 x 3.14 x 3.14 x 0.200 kg / (0.569 s x 0.569 s) = 24.4 N/m", *LEFT[3:]]
    write(pdf, 60, 100, left)
    write(pdf, 310, 100, RIGHT[:3])
    write(pdf, 330, 139, RIGHT[3:4])
    write(pdf, 310, 152, RIGHT[4:])

    assert lines(pdf.read(tmp_path)) == [*left, *RIGHT]


@pytest.mark.parametrize("height", [7, 4])
def test_a_last_line_beside_the_left_column_ends_the_text(
    pdf: WordPdf, tmp_path: Path, height: int
) -> None:
    write(pdf, 60, 100, LEFT[:height])
    pdf.text(310, 100, "as we expected.")
    pdf.text(303, 800, "1")

    assert lines(pdf.read(tmp_path)) == [*LEFT[:height], "as we expected.", "1"]


def test_a_table_belongs_to_its_column(pdf: WordPdf, tmp_path: Path) -> None:
    # Both tables have rules at the same height, and so do the header and the footer of the page.
    pdf.rect(60, 50, 470, 0.5, style="F")
    rows = [("Run", "t (s)"), ("1", "5.32"), ("2", "5.43")]
    for x, texts in ((60, LEFT), (310, RIGHT)):
        for y in (100, 114, 142):
            pdf.rect(x, y, 220, 0.5, style="F")
        for n, row in enumerate(rows):
            pdf.row(101 + 14 * n, [x, x + 120], *row)
        write(pdf, x, 160, texts)
    pdf.rect(60, 780, 470, 0.5, style="F")

    doc = pdf.read(tmp_path)

    assert tables(doc) == [[[*row] for row in rows]] * 2
    assert [el.id for el in doc.elements if el.type == "table"] == ["pg-1:t1", "pg-1:t2"]
    assert lines(doc) == [*LEFT, *RIGHT]
    assert doc.elements[8].type == "table"


def test_a_table_runs_on_in_the_next_column(pdf: WordPdf, tmp_path: Path) -> None:
    rows = [("Run", "t (s)"), *((str(n), f"5.3{n}") for n in range(1, 7))]
    write(pdf, 60, 100, LEFT)
    pdf.grid(200, [60.0, 160.0, 280.0], *rows[:4])
    pdf.grid(92, [310.0, 410.0, 530.0], *rows[4:])
    write(pdf, 310, 150, RIGHT)

    doc = pdf.read(tmp_path)

    assert tables(doc) == [[[*row] for row in rows]]
    assert lines(doc) == [*LEFT, *RIGHT]


def test_long_cells_side_by_side_are_no_columns(pdf: WordPdf, tmp_path: Path) -> None:
    pdf.row(101, [60.0, 310.0], "Left", "Right")
    for y in (100, 114, 210):
        pdf.rect(60, y, 470, 0.5, style="F")
    write(pdf, 65, 124, LEFT)
    write(pdf, 315, 124, RIGHT)

    doc = pdf.read(tmp_path)

    assert tables(doc) == [[["Left", "Right"], ["\n".join(LEFT), "\n".join(RIGHT)]]]
    assert lines(doc) == []


def test_a_high_cell_between_other_rows_begins_no_column(pdf: WordPdf, tmp_path: Path) -> None:
    xs = [60.0, 90.0, 300.0, 510.0]
    header = ["Run", "What we changed", "What happened", "t (s)"]
    pdf.row(101, xs, *header)
    for run, y in enumerate((124, 176, 228), start=1):
        pdf.text(65.4, y, str(run))
        write(pdf, 95.4, y, LEFT[:4])
        write(pdf, 305.4, y, RIGHT[:4])
        pdf.text(515.4, y, f"5.3{run}")
    for y in (100, 114, 271):
        pdf.rect(60, y, 485, 0.5, style="F")

    doc = pdf.read(tmp_path)

    texts = ["\n".join(LEFT[:4]), "\n".join(RIGHT[:4])]
    assert tables(doc) == [[header, *([str(run), *texts, f"5.3{run}"] for run in (1, 2, 3))]]
    assert lines(doc) == []


def chart(pdf: WordPdf, x: float, y: float, width: float) -> None:
    """The labels of a chart. Word draws them after all of the text, TeX between it."""
    for n in range(4):
        pdf.text(x, y + 100 - 20 * n, str(n))
    for n in range(4):
        pdf.text(x + 20 + (width - 110) / 3 * n, y + 112, str(5 * n))
    pdf.text(x + 40, y + 124, "Time (s)")
    pdf.text(x + 0.4 * width, y + 14, "Graph 1")
    pdf.text(x + width - 60, y + 60, "First run")


@pytest.mark.parametrize("last", [True, False])
def test_a_chart_is_no_column(pdf: WordPdf, tmp_path: Path, last: bool) -> None:
    rows = [("Run", "t (s)"), ("1", "5.32"), ("2", "5.43")]
    above, below = (
        [f"{a} {b}" for a, b in zip(LEFT, texts, strict=True)] for texts in (RIGHT, LEFT)
    )
    write(pdf, 60, 100, above)
    if not last:
        chart(pdf, 70, 195, 400)
    pdf.grid(345, [60.0, 200.0, 340.0], *rows)
    write(pdf, 60, 415, below)
    if last:
        chart(pdf, 70, 195, 400)

    doc = pdf.read(tmp_path)

    assert tables(doc) == [[[*row] for row in rows]]
    labels = ["Graph 1", "3", "2 First run", "1", "0", "0 5 10 15", "Time (s)"]
    assert lines(doc) == [*above, *labels, *below]


@pytest.mark.parametrize("right", [RIGHT, [*RIGHT, *RIGHT, *RIGHT]])
@pytest.mark.parametrize("above", [3, 7])
def test_a_chart_stays_in_its_column(
    pdf: WordPdf, tmp_path: Path, above: int, right: list[str]
) -> None:
    end = 91 + 13 * above
    write(pdf, 60, 100, LEFT[:above])
    write(pdf, 60, end + 140, LEFT[above:])
    write(pdf, 310, 100, right)
    chart(pdf, 70, end, 210)

    labels = ["Graph 1", "3", "2 First run", "1", "0", "0 5 10 15", "Time (s)"]
    assert lines(pdf.read(tmp_path)) == [*LEFT[:above], *labels, *LEFT[above:], *right]


def test_a_footer_drawn_first_does_not_stand_between_the_columns(
    pdf: WordPdf, tmp_path: Path
) -> None:
    rows = [("Run", "t (s)"), *((str(n), f"5.3{n}") for n in range(1, 7))]
    pdf.text(400, 50, "Physics 1")
    pdf.text(60, 800, "Group 4, page 1")
    write(pdf, 60, 100, LEFT)
    pdf.grid(200, [60.0, 160.0, 280.0], *rows[:4])
    pdf.grid(92, [310.0, 410.0, 530.0], *rows[4:])
    write(pdf, 310, 150, RIGHT)

    doc = pdf.read(tmp_path)

    assert tables(doc) == [[[*row] for row in rows]]
    assert lines(doc) == ["Physics 1", *LEFT, *RIGHT, "Group 4, page 1"]
