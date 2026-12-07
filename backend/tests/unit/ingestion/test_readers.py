import tracemalloc
from collections.abc import Callable
from pathlib import Path

import docx
import openpyxl
import pytest
from docx.oxml import parse_xml
from fpdf import FPDF
from pdfplumber.page import Page
from pdfplumber.utils.exceptions import PdfminerException

from lablint.ingestion import read_document
from lablint.ingestion.document_model import DocumentModel, Element, FileKind, Locale, Table
from lablint.ingestion.docx_reader import omml_to_text
from lablint.ingestion.limits import PARSE_TIMEOUT_S, Deadline
from lablint.ingestion.pdf_reader import read_pdf
from lablint.ingestion.xlsx_reader import read_xlsx

M_NS = 'xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math"'


def _by_id(doc: DocumentModel) -> dict[str, Element]:
    return {el.id: el for el in doc.elements}


def _text(el: Element) -> str:
    assert not isinstance(el, Table)
    return el.text


def _table(el: Element) -> Table:
    assert isinstance(el, Table)
    return el


def _cells(table: Table) -> list[list[str]]:
    return [[cell.text for cell in row] for row in table.rows]


def test_docx_paragraphs_tables_and_equations(docx_path: Path) -> None:
    doc = read_document(docx_path, "docx")

    assert [el.id for el in doc.elements] == ["p-1", "p-2", "t-1", "p-3", "eq-1", "p-4"]
    els = _by_id(doc)
    assert _text(els["p-1"]) == "Percobaan bandul sederhana"
    assert _text(els["p-3"]) == "Percepatan gravitasi dihitung dengan "
    assert _text(els["eq-1"]) == "g=(4π^2L)/(T^2)"
    table = _table(els["t-1"])
    assert _cells(table) == [["L (m)", "T (s)"], ["1,000", "2,031"], ["0,800", "1,795"]]
    assert table.rows[2][1].id == "t-1:r2:c1"
    assert [c.unit for c in table.rows[0]] == ["m", "s"]
    assert table.page is None and table.bbox is None
    assert doc.locale == "id"
    assert doc.source.kind == "docx" and doc.source.pages is None and len(doc.source.sha256) == 64
    assert "page" not in doc.model_dump(exclude_none=True)["elements"][0]


def test_docx_superscript_runs_stay_exponents(tmp_path: Path) -> None:
    d = docx.Document()
    p = d.add_paragraph("Massa jenis: rho = 2,70 × 10")
    p.add_run("3").font.superscript = True
    p.add_run(" kg/m")
    p.add_run("3").font.superscript = True
    p = d.add_paragraph("Muatan: e = 1,6 × 10")
    p.add_run("-").font.superscript = True  # Word often splits one exponent over several runs
    p.add_run("19").font.superscript = True
    p.add_run(" C")
    cell = d.add_table(rows=1, cols=1).cell(0, 0).paragraphs[0]
    cell.add_run("V (cm")
    cell.add_run("3").font.superscript = True
    cell.add_run(")")
    path = tmp_path / "pangkat.docx"
    d.save(str(path))

    doc = read_document(path, "docx")

    assert _text(doc.elements[0]) == "Massa jenis: rho = 2,70 × 10^3 kg/m^3"
    assert _text(doc.elements[1]) == "Muatan: e = 1,6 × 10^-19 C"
    header = _table(doc.elements[2]).rows[0][0]
    assert (header.text, header.unit) == ("V (cm^3)", "cm^3")


@pytest.mark.parametrize(
    "xml, expected",
    [
        ("<m:rad><m:deg/><m:e><m:r><m:t>x</m:t></m:r></m:e></m:rad>", "sqrt(x)"),
        ("<m:d><m:e><m:r><m:t>a+b</m:t></m:r></m:e></m:d>", "(a+b)"),
        (
            "<m:func><m:fName><m:r><m:t>sin</m:t></m:r></m:fName><m:e><m:r><m:t>θ</m:t></m:r></m:e></m:func>",
            "sin(θ)",
        ),
        (
            "<m:sSub><m:e><m:r><m:t>T</m:t></m:r></m:e><m:sub><m:r><m:t>avg</m:t></m:r></m:sub></m:sSub>",
            "T_avg",
        ),
        ("<m:bar><m:e><m:r><m:t>x</m:t></m:r></m:e></m:bar>", "x̅"),
    ],
)
def test_omml_to_linear_text(xml: str, expected: str) -> None:
    assert omml_to_text(parse_xml(f"<m:oMath {M_NS}>{xml}</m:oMath>")) == expected


def test_pdf_lines_and_tables(pdf_path: Path) -> None:
    doc = read_document(pdf_path, "pdf")

    assert doc.source.pages == 2
    page1 = [el for el in doc.elements if getattr(el, "page", None) == 1]
    assert [el.id for el in page1] == ["pg-1:l1", "pg-1:t1", "pg-1:l2"]
    assert _text(page1[0]) == "Percobaan bandul sederhana, halaman 1"
    assert _text(page1[2]) == "Hasil: g = 9,62 m/s2"
    table = _table(page1[1])
    assert _cells(table) == [["L (m)", "T (s)"], ["1,000", "2,031"], ["0,800", "1,795"]]
    assert table.rows[1][0].id == "pg-1:t1:r1:c0"
    assert [c.unit for c in table.rows[0]] == ["m", "s"]
    assert table.bbox is not None
    x0, top, x1, bottom = table.bbox
    assert x0 < x1 and top < bottom
    # Words inside the table are not repeated as lines.
    assert not any("2,031" in _text(el) for el in doc.elements if el.type == "line")
    assert doc.locale == "id"


def test_pdf_out_of_memory_is_not_a_damaged_file(
    pdf_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # pdfplumber wraps what pdfminer raises, MemoryError included.
    def out_of_memory(*_: object) -> None:
        raise PdfminerException(MemoryError())

    monkeypatch.setattr(Page, "find_tables", out_of_memory)

    with pytest.raises(MemoryError):  # a child turns it into too_large
        read_pdf(pdf_path.read_bytes(), Deadline(PARSE_TIMEOUT_S))


def test_pdf_table_running_past_the_page_edge(tmp_path: Path) -> None:
    rows = [("No", "L (m)", "T (s)"), ("1", "1,000", "2,031"), ("2", "0,800", "1,795")]
    pdf = FPDF()
    pdf.set_font("Helvetica", size=10)
    pdf.add_page()
    pdf.cell(text="Tabel 1. Data bandul")
    for r, row in enumerate(rows):
        for c, text in enumerate(row):
            # A4 is 210 mm wide: the third column ends 30 mm past the right edge.
            pdf.rect(90 + 50 * c, 30 + 8 * r, 50, 8)
            pdf.text(92 + 50 * c, 35.5 + 8 * r, text)
    path = tmp_path / "wide.pdf"
    pdf.output(str(path))

    doc = read_document(path, "pdf")

    assert [el.id for el in doc.elements] == ["pg-1:l1", "pg-1:t1"]
    assert _text(doc.elements[0]) == "Tabel 1. Data bandul"
    table = _table(doc.elements[1])
    assert _cells(table) == [list(row) for row in rows]
    assert table.bbox is not None
    assert 0 <= table.bbox[0] < table.bbox[2] <= 595.28  # clipped to the page, in points


def test_pdf_pages_are_released_one_at_a_time(make_pdf: Callable[..., Path]) -> None:
    def peak(pages: int) -> int:
        data = make_pdf(f"{pages}.pdf", pages=pages, table=False, lines=30).read_bytes()
        tracemalloc.start()
        read_pdf(data, Deadline(PARSE_TIMEOUT_S))
        traced = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
        return traced

    peak(1)  # a first read, so that lazy imports do not count as memory
    assert peak(6) < 3 * peak(1)


def test_xlsx_values_units_and_uncached_formulas(xlsx_path: Path) -> None:
    doc = read_document(xlsx_path, "xlsx")

    assert [el.id for el in doc.elements] == ["t-1"]  # the empty sheet is skipped
    table = _table(doc.elements[0])
    assert _cells(table) == [
        ["T (s)", "L / cm", "m [kg]", "2T"],
        ["2.031", "100.5", "0.25", ""],
        ["1.795", "80.25", "0.25", ""],
    ]
    assert [c.unit for c in table.rows[0]] == ["s", "cm", "kg", None]
    assert table.rows[1][3].formula == "=A2*2"
    assert table.rows[2][3].formula is None
    assert doc.locale == "en"


def _xlsx_with_stray(path: Path, row: int, column: int) -> Path:
    wb = openpyxl.Workbook()
    ws = wb.active
    assert ws is not None
    for values in (["No", "T (s)"], [1, 2.031], [2, 1.795]):
        ws.append(values)
    ws.cell(row=row, column=column, value="x")
    wb.save(path)
    return path


def test_xlsx_skips_the_empty_columns_before_a_stray_cell(tmp_path: Path) -> None:
    path = _xlsx_with_stray(tmp_path / "stray.xlsx", row=1, column=16384)  # XFD1, the last column

    table = _table(read_document(path, "xlsx").elements[0])
    data = path.read_bytes()
    read_xlsx(data, Deadline(PARSE_TIMEOUT_S))  # here too, so that lazy imports do not count
    tracemalloc.start()
    read_xlsx(data, Deadline(PARSE_TIMEOUT_S))
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()

    assert [len(row) for row in table.rows] == [3, 3, 3]
    assert _cells(table) == [["No", "T (s)", "x"], ["1", "2.031", ""], ["2", "1.795", ""]]
    assert [c.unit for c in table.rows[0]] == [None, "s", None]
    assert peak < 4 * 1024 * 1024  # the 16381 columns in between never became cells


def test_xlsx_skips_the_empty_rows_before_a_stray_cell(tmp_path: Path) -> None:
    path = _xlsx_with_stray(tmp_path / "stray.xlsx", row=5000, column=1)

    table = _table(read_document(path, "xlsx").elements[0])

    assert len(table.rows) == 4
    assert _cells(table) == [["No", "T (s)"], ["1", "2.031"], ["2", "1.795"], ["x", ""]]
    assert table.rows[3][0].id == "t-1:r3:c0"


def test_csv_semicolon_and_decimal_comma(csv_path: Path) -> None:
    doc = read_document(csv_path, "csv")

    table = _table(doc.elements[0])
    assert table.id == "t-1"
    assert _cells(table) == [["T (s)", "L / cm"], ["2,031", "100,5"], ["1,795", "80,25"]]
    assert [c.unit for c in table.rows[0]] == ["s", "cm"]
    assert doc.locale == "id"


@pytest.mark.parametrize(
    "text, cells, locale",
    [
        # One column: the comma is the decimal mark, there is nothing to separate.
        ("T (s)\n2,03\n2,05\n2,01\n", [["T (s)"], ["2,03"], ["2,05"], ["2,01"]], "id"),
        # Excel with Indonesian settings writes semicolons, here without a header row.
        ("1;2,03\n2;2,05\n3;2,01\n", [["1", "2,03"], ["2", "2,05"], ["3", "2,01"]], "id"),
        # A title line makes the rows ragged, and the commas outnumber the semicolons.
        (
            "Data bandul\nT (s);L (m)\n2,03;1,00\n2,05;0,80\n",
            [["Data bandul", ""], ["T (s)", "L (m)"], ["2,03", "1,00"], ["2,05", "0,80"]],
            "id",
        ),
        # Decimal points: here the comma does separate, with or without a header row.
        ("1.5,2.25\n3.5,4.75\n", [["1.5", "2.25"], ["3.5", "4.75"]], "en"),
        # Ambiguous without a header row: read as two columns, not as one column of decimals.
        ("1023,512\n1020,510\n", [["1023", "512"], ["1020", "510"]], "id"),
    ],
)
def test_csv_delimiter_with_decimal_commas(
    tmp_path: Path, text: str, cells: list[list[str]], locale: Locale
) -> None:
    path = tmp_path / "data.csv"
    path.write_text(text, encoding="utf-8")

    doc = read_document(path, "csv")

    assert _cells(_table(doc.elements[0])) == cells
    assert doc.locale == locale


def test_csv_row_longer_than_the_delimiter_sample(tmp_path: Path) -> None:
    path = tmp_path / "wide.csv"
    path.write_text(",".join(["1.234567"] * 9000), encoding="utf-8")  # one row of 81 kB

    table = _table(read_document(path, "csv").elements[0])

    assert [len(row) for row in table.rows] == [9000]


def test_csv_comma_and_ragged_rows(tmp_path: Path) -> None:
    path = tmp_path / "x.csv"
    path.write_text("x,y\n1.5,2.25\n3.5,4.75,extra\n", encoding="utf-8")

    doc = read_document(path, "csv")

    assert _cells(_table(doc.elements[0])) == [
        ["x", "y", ""],
        ["1.5", "2.25", ""],
        ["3.5", "4.75", "extra"],
    ]
    assert doc.locale == "en"


@pytest.mark.parametrize(
    "fixture, kind",
    [("docx_path", "docx"), ("pdf_path", "pdf"), ("xlsx_path", "xlsx"), ("csv_path", "csv")],
)
def test_reading_twice_gives_identical_ids(
    request: pytest.FixtureRequest, fixture: str, kind: FileKind
) -> None:
    path = request.getfixturevalue(fixture)

    first, second = read_document(path, kind), read_document(path, kind)

    assert first.model_dump() == second.model_dump()
