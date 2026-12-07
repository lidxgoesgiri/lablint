"""XLSX to one table per sheet. Values come from the cached results (`data_only=True`)."""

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
                for c, (v, f) in enumerate(zip(row_values, row_formulas, strict=False)):
                    content = _cell(v, f)
                    if content != _EMPTY:
                        deadline.count()
                        filled[r, c] = content
            if not filled:
                continue
            # Rows and columns without a value are left out, so a stray cell far from the
            # table adds one row or column, not the thousands of empty ones in between.
            used_rows = sorted({r for r, _ in filled})
            used_columns = sorted({c for _, c in filled})
            deadline.count(len(used_rows) * len(used_columns) - len(filled))
            table_id = f"t-{len(elements) + 1}"
            rows = [
                [
                    Cell(id=f"{table_id}:r{r}:c{c}", text=text, formula=formula)
                    for c, (text, formula) in enumerate(
                        filled.get((row, column), _EMPTY) for column in used_columns
                    )
                ]
                for r, row in enumerate(used_rows)
            ]
            for cell in rows[0]:
                cell.unit = header_unit(cell.text)
            elements.append(Table(id=table_id, rows=rows))
    except (ParseError, KeyError):  # sheets are parsed lazily while iterating
        raise unsupported() from None
    finally:
        values.close()
        formulas.close()
    return elements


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
