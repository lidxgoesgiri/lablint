"""XLSX to tables: one per block of adjacent columns of a sheet. Values come from the cached
results (`data_only=True`)."""

import zipfile
from datetime import date, datetime, time
from io import BytesIO
from xml.etree.ElementTree import ParseError

import openpyxl
from openpyxl.utils.exceptions import InvalidFileException

from lablint.ingestion.document_model import Cell, Element, Table
from lablint.ingestion.limits import Deadline, unsupported
from lablint.ingestion.units import header_unit

_EMPTY: tuple[str, str | None] = ("", None)


def read_xlsx(data: bytes, deadline: Deadline) -> list[Element]:
    try:
        values = openpyxl.load_workbook(BytesIO(data), read_only=True, data_only=True)
        # Second pass only to spot formulas whose file has no cached value.
        formulas = openpyxl.load_workbook(BytesIO(data), read_only=True, data_only=False)
    except (InvalidFileException, KeyError, ValueError, zipfile.BadZipFile):
        raise unsupported() from None

    elements: list[Element] = []
    try:
        for ws_values, ws_formulas in zip(values.worksheets, formulas.worksheets, strict=False):
            # The range a file declares may span a stray far-away cell, or be wrong. Without
            # it, a row ends at its last stored cell.
            ws_values.reset_dimensions()
            ws_formulas.reset_dimensions()
            filled: dict[tuple[int, int], tuple[str, str | None]] = {}
            for r, (row_values, row_formulas) in enumerate(
                zip(
                    ws_values.iter_rows(values_only=True),
                    ws_formulas.iter_rows(values_only=True),
                    strict=False,
                )
            ):
                deadline.check()
                row = {
                    c: content
                    for c, (v, f) in enumerate(zip(row_values, row_formulas, strict=False))
                    if (content := _cell(v, f)) != _EMPTY
                }
                # A row of formulas without a value is a template filled down below the data.
                if any(text for text, _ in row.values()):
                    deadline.count(len(row))
                    filled.update(((r, c), content) for c, content in row.items())
            # An empty column splits the sheet into tables, so a block of results next to the
            # data does not pad every data row. Rows and columns without a value are left out,
            # so a stray cell far away adds one row or column, not the empty ones in between.
            start: dict[int, int] = {}
            for c in sorted({c for _, c in filled}):
                start[c] = start.get(c - 1, c)
            blocks: dict[int, dict[tuple[int, int], tuple[str, str | None]]] = {}
            for (r, c), content in filled.items():
                blocks.setdefault(start[c], {})[r, c] = content
            for first in sorted(blocks):
                elements.append(_table(f"t-{len(elements) + 1}", blocks[first], deadline))
    except (ParseError, KeyError):  # sheets are parsed lazily while iterating
        raise unsupported() from None
    finally:
        values.close()
        formulas.close()
    return elements


def _table(
    table_id: str, filled: dict[tuple[int, int], tuple[str, str | None]], deadline: Deadline
) -> Table:
    rows = sorted({r for r, _ in filled})
    columns = sorted({c for _, c in filled})
    deadline.count(len(rows) * len(columns) - len(filled))  # the gaps are padded
    cells = [
        [
            Cell(id=f"{table_id}:r{r}:c{c}", text=text, formula=formula)
            for c, (text, formula) in enumerate(
                filled.get((row, column), _EMPTY) for column in columns
            )
        ]
        for r, row in enumerate(rows)
    ]
    for cell in cells[0]:
        cell.unit = header_unit(cell.text)
    return Table(id=table_id, rows=cells)


def _cell(value: object, formula: object) -> tuple[str, str | None]:
    formula = getattr(formula, "text", formula)  # ArrayFormula keeps its text in .text
    if value is None and isinstance(formula, str) and formula.startswith("="):
        return "", formula
    return _text(value), None


def _text(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if isinstance(value, float):
        return f"{value:.15g}"  # Excel shows at most 15 significant digits
    if isinstance(value, (datetime, date, time)):
        return value.isoformat()
    return str(value)
