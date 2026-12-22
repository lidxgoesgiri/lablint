"""Small fixture files built in code. Nothing binary is committed."""

import zipfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

import docx
import openpyxl
import pytest
from docx.oxml import parse_xml
from fpdf import FPDF

from lablint.ingestion import child
from tests.unit.ingestion.word_pdf import WordPdf

M_NS = 'xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math"'
# g = 4π^2 L / T^2
OMML_PENDULUM = (
    f"<m:oMathPara {M_NS}><m:oMath><m:r><m:t>g=</m:t></m:r><m:f>"
    "<m:num><m:r><m:t>4</m:t></m:r><m:sSup><m:e><m:r><m:t>π</m:t></m:r></m:e>"
    "<m:sup><m:r><m:t>2</m:t></m:r></m:sup></m:sSup><m:r><m:t>L</m:t></m:r></m:num>"
    "<m:den><m:sSup><m:e><m:r><m:t>T</m:t></m:r></m:e><m:sup><m:r><m:t>2</m:t></m:r></m:sup></m:sSup></m:den>"
    "</m:f></m:oMath></m:oMathPara>"
)
TABLE_ROWS = [("L (m)", "T (s)"), ("1,000", "2,031"), ("0,800", "1,795")]


@pytest.fixture
def pdf() -> WordPdf:
    return WordPdf()


@pytest.fixture
def docx_path(tmp_path: Path) -> Path:
    d = docx.Document()
    d.add_heading("Percobaan bandul sederhana", level=1)
    d.add_paragraph("Data sintetis. Nilai referensi g = 9,81 m/s².")
    d.add_paragraph("   ")
    table = d.add_table(rows=len(TABLE_ROWS), cols=2)
    for r, row in enumerate(TABLE_ROWS):
        for c, text in enumerate(row):
            table.cell(r, c).text = text
    d.add_paragraph("Percepatan gravitasi dihitung dengan ")._p.append(parse_xml(OMML_PENDULUM))
    d.add_paragraph("Hasil: g = 9,62 ± 0,06 m/s².")
    path = tmp_path / "bandul.docx"
    d.save(str(path))
    return path


def _pdf(
    pages: int = 1, text: bool = True, table: bool = True, lines: int = 0, **encryption: Any
) -> FPDF:
    pdf = FPDF()
    pdf.set_font("Helvetica", size=12)
    if encryption:
        pdf.set_encryption(**encryption)
    for n in range(1, pages + 1):
        pdf.add_page()
        if not text:
            pdf.rect(20, 20, 80, 60, style="F")  # an image-only page has no characters
            continue
        pdf.cell(text=f"Percobaan bandul sederhana, halaman {n}")
        pdf.ln(12)
        if table:
            with pdf.table() as t:
                for row in TABLE_ROWS:
                    cells = t.row()
                    for value in row:
                        cells.cell(value)
            pdf.ln(6)
        pdf.cell(text="Hasil: g = 9,62 m/s2")
        for _ in range(lines):
            pdf.ln(6)
            pdf.cell(text="Percepatan gravitasi dihitung dari periode ayunan dan panjang tali.")
    return pdf


@pytest.fixture
def make_pdf(tmp_path: Path) -> Callable[..., Path]:
    def make(name: str = "bandul.pdf", **options: Any) -> Path:
        path = tmp_path / name
        _pdf(**options).output(str(path))
        return path

    return make


@pytest.fixture
def pdf_path(make_pdf: Callable[..., Path]) -> Path:
    return make_pdf(pages=2)


@pytest.fixture
def xlsx_path(tmp_path: Path) -> Path:
    wb = openpyxl.Workbook()
    ws = wb.active
    assert ws is not None
    ws.append(["T (s)", "L / cm", "m [kg]", "2T"])
    ws.append([2.031, 100.5, 0.25, "=A2*2"])  # openpyxl stores no cached value for formulas
    ws.append([1.795, 80.25, 0.25, None])
    wb.create_sheet("Kosong")
    path = tmp_path / "data.xlsx"
    wb.save(path)
    return path


@pytest.fixture
def csv_path(tmp_path: Path) -> Path:
    path = tmp_path / "data.csv"
    path.write_text("T (s);L / cm\n2,031;100,5\n1,795;80,25\n", encoding="utf-8")
    return path


@pytest.fixture
def in_process(monkeypatch: pytest.MonkeyPatch) -> None:
    """Read in the test process: a child would not see a limit the test lowers."""
    monkeypatch.setattr(child, "ENABLED", False)


@pytest.fixture
def rezip(tmp_path: Path) -> Callable[..., Path]:
    """Copy an Office file, replacing or adding ZIP entries."""

    def make(
        src: Path,
        name: str,
        replace: dict[str, bytes] | None = None,
        add: dict[str, bytes] | None = None,
    ) -> Path:
        replace, add = replace or {}, add or {}
        out = tmp_path / name
        with zipfile.ZipFile(src) as zin, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zout:
            for info in zin.infolist():
                zout.writestr(info.filename, replace.get(info.filename, zin.read(info.filename)))
            for entry, data in add.items():
                zout.writestr(entry, data)
        return out

    return make
