"""CSV to one table. Cells keep their exact text; a decimal comma shows up as locale `id`."""

import csv
import re
from io import StringIO

import pandas as pd

from lablint.ingestion.document_model import Cell, Element, Table
from lablint.ingestion.limits import Deadline, unsupported
from lablint.ingestion.units import header_unit

_DELIMITERS = ";\t|,"


def read_csv(data: bytes, deadline: Deadline) -> list[Element]:
    text = _decode(data)
    try:
        delimiter = detect_delimiter(text)
        widths = []
        for row in csv.reader(StringIO(text), delimiter=delimiter):
            if row:
                deadline.count(len(row))
                widths.append(len(row))
        if not widths:
            return []
        # Ragged rows are common in hand-made CSV, so name enough columns for the widest row.
        width = max(widths)
        deadline.count(width * len(widths) - sum(widths))  # short rows are padded
        frame = pd.read_csv(
            StringIO(text),
            sep=delimiter,
            header=None,
            names=range(width),
            dtype=str,
            keep_default_na=False,
            skip_blank_lines=True,
        ).fillna("")
    except (pd.errors.ParserError, csv.Error):
        raise unsupported("The CSV file could not be parsed.") from None

    rows = []
    for r, values in enumerate(frame.itertuples(index=False)):
        deadline.check()
        rows.append([Cell(id=f"t-1:r{r}:c{c}", text=v) for c, v in enumerate(values)])
    if not rows:
        return []
    for cell in rows[0]:
        cell.unit = header_unit(cell.text)
    return [Table(id="t-1", rows=rows)]


def detect_delimiter(text: str) -> str:
    lines = text[:65536].splitlines()
    if len(text) > 65536 and len(lines) > 1:
        lines.pop()  # the sample may end in the middle of a row
    # The comma is tried last, because it may be a decimal mark: "1;2,03" is two cells.
    for delimiter in _DELIMITERS:
        widths = {len(row) for row in csv.reader(lines, delimiter=delimiter) if row}
        if len(widths) == 1 and widths != {1}:
            return delimiter
    # Ragged rows, or one column: take the most frequent candidate. A comma between two
    # digits is a decimal mark, unless the file writes its decimals with a point.
    sample = "\n".join(lines)
    if not re.search(r"\d\.\d", sample):
        sample = re.sub(r"(?<=\d),(?=\d)", "", sample)
    best = max(_DELIMITERS, key=sample.count)
    return best if sample.count(best) else ";"  # no separator: one column


def _decode(data: bytes) -> str:
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise unsupported("The CSV file is not UTF-8 or Windows-1252 text.")
