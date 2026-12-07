"""PDF to lines and tables with page coordinates, using pdfplumber. No OCR."""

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
        elements.extend(_page_elements(page, deadline))
        page.close()  # or pdfplumber keeps the characters of every page until the file is closed
    return elements, len(pages)


def _has_chars(page: Page, deadline: Deadline) -> bool:
    deadline.check()
    return bool(page.chars)


def _page_elements(page: Page, deadline: Deadline) -> list[Element]:
    p = page.page_number
    tables: list[Table] = []
    rest = page
    for found in page.find_tables():
        deadline.check()
        texts = found.extract()
        if not any(any(row) for row in texts):
            continue  # the gridlines of a chart, read as a table of empty cells
        table_id = f"pg-{p}:t{len(tables) + 1}"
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
        for n, line in enumerate(rest.extract_text_lines(return_chars=False), start=1)
    ]
    deadline.count(len(lines))
    # Reading order on the page: top to bottom, tables placed where they start.
    placed: list[Line | Table] = [*lines, *tables]
    ordered = sorted(placed, key=_top)
    return [*ordered]


def _top(el: Line | Table) -> float:
    assert el.bbox is not None  # every PDF table gets a bbox above
    return el.bbox[1]


def _bbox(box: Iterable[float]) -> BBox:
    x0, top, x1, bottom = (round(float(v), 2) for v in box)
    return (x0, top, x1, bottom)


def _encrypted() -> RejectedFile:
    return RejectedFile("pdf_encrypted", "The PDF is encrypted. Save it again without a password.")
