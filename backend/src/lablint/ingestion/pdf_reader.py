"""PDF to lines and tables with page coordinates, using pdfplumber. No OCR."""

import re
from collections.abc import Iterable
from io import BytesIO

import pdfplumber
from pdfminer.pdfdocument import PDFPasswordIncorrect
from pdfminer.psparser import PSException
from pdfplumber.page import Page
from pdfplumber.pdf import PDF
from pdfplumber.utils.exceptions import MalformedPDFException, PdfminerException
from pdfplumber.utils.geometry import get_bbox_overlap

from lablint.ingestion.document_model import BBox, Cell, Element, Line, Table
from lablint.ingestion.limits import Deadline, RejectedFile, unsupported
from lablint.ingestion.pdf_columns import columns
from lablint.ingestion.pdf_formulas import write_formulas
from lablint.ingestion.pdf_layout import WORD_GAP, find_tables, is_number
from lablint.ingestion.pdf_tex import TexFonts, read_tex
from lablint.ingestion.units import header_unit

MAX_PDF_PAGES = 30


def read_pdf(data: bytes, deadline: Deadline) -> tuple[list[Element], int]:
    # pdfminer parses lazily, so a broken stream can fail on any page, not only at open.
    try:
        with pdfplumber.open(BytesIO(data)) as pdf:
            return _read(pdf, deadline)
    except PdfminerException as e:
        cause = e.args[0] if e.args else None
        if isinstance(cause, PDFPasswordIncorrect):
            raise _encrypted() from None
        if isinstance(cause, MemoryError):  # not a damaged file: child.py rejects it as too_large
            raise cause from None
        raise unsupported() from None
    except (PSException, MalformedPDFException):
        raise unsupported() from None


def _read(pdf: PDF, deadline: Deadline) -> tuple[list[Element], int]:
    if pdf.doc.encryption is not None:
        raise _encrypted()
    pdf.rsrcmgr = TexFonts()
    pages = pdf.pages
    if len(pages) > MAX_PDF_PAGES:
        raise RejectedFile("pdf_too_many_pages", f"The PDF has more than {MAX_PDF_PAGES} pages.")
    if not any(_has_chars(page, deadline) for page in pages):
        raise RejectedFile(
            "pdf_scanned",
            "This PDF is a scan. Upload a DOCX, or a PDF exported directly from the editor.",
        )
    elements: list[Element] = []
    for page in pages:
        deadline.check()
        counts = [0, 0]
        for part in columns(write_formulas(read_tex(page))):
            found = _part_elements(part, counts, deadline)
            _join_cut_table(elements, found)
            elements.extend(found)
        page.close()  # or pdfplumber keeps the characters of every page until the file is closed
    return elements, len(pages)


def _has_chars(page: Page, deadline: Deadline) -> bool:
    deadline.check()
    return bool(page.chars)


def _part_elements(page: Page, counts: list[int], deadline: Deadline) -> list[Element]:
    """What stands in one part of a page. ``counts`` holds the tables and lines of the page."""
    p = page.page_number
    tables: list[Table] = []
    rest = page
    for found in find_tables(page):
        deadline.check()
        texts = found.extract(x_tolerance_ratio=WORD_GAP)
        if not any(any(row) for row in texts):
            continue  # the gridlines of a chart, read as a table of empty cells
        table_id = f"pg-{p}:t{counts[0] + len(tables) + 1}"
        rows = [
            [Cell(id=f"{table_id}:r{r}:c{c}", text=text or "") for c, text in enumerate(row)]
            for r, row in enumerate(texts)
        ]
        deadline.count(sum(map(len, rows)))
        if rows:
            for cell in rows[0]:
                cell.unit = header_unit(cell.text)
        # A table may run past the page edge: its text is kept, its box is clipped to the page.
        box = get_bbox_overlap(found.bbox, page.bbox) or found.bbox
        tables.append(Table(id=table_id, page=p, bbox=_bbox(box), rows=rows))
        # Words inside a table are not repeated as lines.
        rest = rest.outside_bbox(found.bbox, strict=False)

    deadline.check()
    lines = [
        Line(
            id=f"pg-{p}:l{n}",
            text=line["text"],
            page=p,
            bbox=_bbox((line["x0"], line["top"], line["x1"], line["bottom"])),
        )
        for n, line in enumerate(
            rest.extract_text_lines(return_chars=False, x_tolerance_ratio=WORD_GAP), counts[1] + 1
        )
    ]
    deadline.count(len(lines))
    counts[0] += len(tables)
    counts[1] += len(lines)
    # Reading order: top to bottom, tables placed where they start.
    placed: list[Line | Table] = [*lines, *tables]
    ordered = sorted(placed, key=lambda el: _box(el)[1])
    return [*ordered]


def _join_cut_table(before: list[Element], page: list[Element]) -> None:
    """Move the first table of ``page``, or of a column, to the table that it was cut from."""
    last = max((n for n, el in enumerate(before) if isinstance(el, Table)), default=None)
    first = next((n for n, el in enumerate(page) if isinstance(el, Table)), None)
    if last is None or first is None:
        return
    table, rest = before[last], page[first]
    assert isinstance(table, Table) and isinstance(rest, Table)
    if (
        len(table.rows[0]) != len(rest.rows[0])
        or abs(_width(table) - _width(rest)) > 3
        or not _running(before[last + 1 :]) <= _running(page)
        or not _running(page[:first]) <= _running(before)
    ):
        return
    old, new = ([[cell.text for cell in row] for row in t.rows] for t in (table, rest))
    repeated = 0  # rows of the header, printed again on the new page
    while repeated < min(len(old), len(new)) and old[repeated] == new[repeated]:
        repeated += 1
    new = new[repeated:]
    if new and not all(new[0]) and all(t == "" or t[0].islower() or t[0] == "(" for t in new[0]):
        for cell, text in zip(table.rows[-1], new.pop(0), strict=True):
            cell.text = f"{cell.text}\n{text}".strip()
    elif new and not repeated and not any(map(is_number, new[0])):
        return  # the header of another table
    for r, texts in enumerate(new, start=len(old)):
        ids = (f"{table.id}:r{r}:c{c}" for c in range(len(texts)))
        table.rows.append([Cell(id=i, text=text) for i, text in zip(ids, texts, strict=True)])
    del page[first]


def _running(elements: list[Element]) -> set[tuple[str, int]]:
    """Text and height of each line, numbers aside: the same on two pages is a header or footer."""
    return {
        (re.sub(r"\d+", "#", el.text), round(el.bbox[1])) for el in elements if isinstance(el, Line)
    }


def _box(el: Line | Table) -> BBox:
    assert el.bbox is not None  # every PDF table gets a bbox above
    return el.bbox


def _width(el: Table) -> float:
    return _box(el)[2] - _box(el)[0]


def _bbox(box: Iterable[float]) -> BBox:
    x0, top, x1, bottom = (round(float(v), 2) for v in box)
    return (x0, top, x1, bottom)


def _encrypted() -> RejectedFile:
    return RejectedFile("pdf_encrypted", "The PDF is encrypted. Save it again without a password.")
