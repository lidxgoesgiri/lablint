"""CSV to one table. Cells keep their exact text; a decimal comma shows up as locale `id`."""

import csv
from io import StringIO

import pandas as pd

from lablint.ingestion.document_model import Cell, Element, Table
from lablint.ingestion.limits import Deadline, unsupported
from lablint.ingestion.units import header_unit

_DELIMITERS = ",;\t|"


def read_csv(data: bytes, deadline: Deadline) -> list[Element]:
    text = _decode(data)
    delimiter = detect_delimiter(text)
    try:
        # Ragged rows are common in hand-made CSV, so name enough columns for the widest row.
        width = max(
            (len(row) for row in csv.reader(StringIO(text), delimiter=delimiter)), default=0
        )
        if width == 0:
            return []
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
    try:
        return csv.Sniffer().sniff(text[:65536], delimiters=_DELIMITERS).delimiter
    except csv.Error:
        # One column, or a sample the sniffer cannot decide on: take the most frequent candidate.
        first = text.split("\n", 1)[0]
        best = max(_DELIMITERS, key=first.count)
        return best if first.count(best) else ","


def _decode(data: bytes) -> str:
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise unsupported("The CSV file is not UTF-8 or Windows-1252 text.")
