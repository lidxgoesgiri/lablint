from pathlib import Path

import pytest
from docx.oxml import parse_xml

from lablint.ingestion import read_document
from lablint.ingestion.document_model import DocumentModel, Element, FileKind, Table
from lablint.ingestion.docx_reader import omml_to_text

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


def test_csv_semicolon_and_decimal_comma(csv_path: Path) -> None:
    doc = read_document(csv_path, "csv")

    table = _table(doc.elements[0])
    assert table.id == "t-1"
    assert _cells(table) == [["T (s)", "L / cm"], ["2,031", "100,5"], ["1,795", "80,25"]]
    assert [c.unit for c in table.rows[0]] == ["s", "cm"]
    assert doc.locale == "id"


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
