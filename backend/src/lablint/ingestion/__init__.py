"""Ingestion: DOCX, PDF, XLSX and CSV to a document model with stable IDs.

See docs/features/ingestion.md.
"""

import hashlib
from collections.abc import Iterator
from pathlib import Path
from typing import get_args

from lablint.ingestion import child
from lablint.ingestion.document_model import DocumentModel, Element, FileKind, Source, Table
from lablint.ingestion.limits import (
    PARSE_TIMEOUT_S,
    Deadline,
    RejectedFile,
    RejectReason,
    read_checked,
)
from lablint.ingestion.locale_detect import detect_locale

__all__ = ["DocumentModel", "FileKind", "RejectReason", "RejectedFile", "read_document"]


def read_document(path: Path, kind: FileKind, *, timeout: float = PARSE_TIMEOUT_S) -> DocumentModel:
    """Read one uploaded file. Raises RejectedFile with a stable reason code.

    On Linux, DOCX, PDF and XLSX are read in a child process with capped memory (child.py).
    """
    if kind not in get_args(FileKind):
        raise RejectedFile("unsupported_type", f"Unsupported file kind: {kind!r}.")
    if child.ENABLED and kind != "csv":
        return child.read(path, kind, timeout)
    return read_here(path, kind, timeout)


def read_here(path: Path, kind: FileKind, timeout: float = PARSE_TIMEOUT_S) -> DocumentModel:
    """Read one file in this process."""
    deadline = Deadline(timeout)
    data = read_checked(path, kind, deadline)
    pages = None
    # Each reader is imported where it is used: together they take 50 MB that the API process
    # does not need.
    if kind == "docx":
        from lablint.ingestion.docx_reader import read_docx

        elements = read_docx(data, deadline)
    elif kind == "pdf":
        from lablint.ingestion.pdf_reader import read_pdf

        elements, pages = read_pdf(data, deadline)
    elif kind == "xlsx":
        from lablint.ingestion.xlsx_reader import read_xlsx

        elements = read_xlsx(data, deadline)
    else:
        from lablint.ingestion.csv_reader import read_csv

        elements = read_csv(data, deadline)
    return DocumentModel(
        source=Source(
            kind=kind, filename=path.name, sha256=hashlib.sha256(data).hexdigest(), pages=pages
        ),
        locale=detect_locale(_texts(elements)),
        elements=elements,
    )


def _texts(elements: list[Element]) -> Iterator[str]:
    for el in elements:
        if isinstance(el, Table):
            yield from (cell.text for row in el.rows for cell in row)
        elif el.type != "equation":
            yield el.text
