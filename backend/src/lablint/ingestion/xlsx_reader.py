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
            grid = []
            for row_values, row_formulas in zip(
                ws_values.iter_rows(values_only=True),
                ws_formulas.iter_rows(values_only=True),
                strict=False,
            ):
                deadline.check()
                grid.append([_cell(v, f) for v, f in zip(row_values, row_formulas, strict=False)])
            grid = _trim(grid)
            if not grid:
                continue
            table_id = f"t-{len(elements) + 1}"
            rows = [
                [
                    Cell(id=f"{table_id}:r{r}:c{c}", text=text, formula=formula)
                    for c, (text, formula) in enumerate(row)
                ]
                for r, row in enumerate(grid)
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


def _trim(grid: list[list[tuple[str, str | None]]]) -> list[list[tuple[str, str | None]]]:
    """Drop trailing empty rows and columns. Read-only sheets often report a larger range."""

    def filled(cell: tuple[str, str | None]) -> bool:
        return bool(cell[0]) or cell[1] is not None

    while grid and not any(map(filled, grid[-1])):
        grid.pop()
    width = max((i + 1 for row in grid for i, cell in enumerate(row) if filled(cell)), default=0)
    return [row[:width] + [("", None)] * (width - len(row)) for row in grid]
