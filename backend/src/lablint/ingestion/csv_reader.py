"""CSV to one table. Cells keep their exact text; a decimal comma shows up as locale `id`."""

import csv
import re
from collections import Counter
from io import StringIO

from lablint.ingestion.document_model import Cell, Element, Table
from lablint.ingestion.limits import Deadline, unsupported
from lablint.ingestion.units import header_unit

_DELIMITERS = ";\t|,"
# One number with a decimal comma ("2,03"), or two whole numbers ("1023,512").
_COMMA_NUMBER = re.compile(r"-?\d+,\d+")


def read_csv(data: bytes, deadline: Deadline) -> list[Element]:
    text = _decode(data)
    rows: list[list[str]] = []
    try:
        delimiter = detect_delimiter(text)
        for row in csv.reader(StringIO(text), delimiter=delimiter):
            deadline.check()
            if not row or (len(row) == 1 and not row[0].strip()):
                continue  # a blank line or a line of spaces
            while len(row) > 1 and not row[-1]:
                row.pop()  # Excel ends each row with the empty cells of its whole range
            deadline.count(len(row))
            rows.append(row)
    except csv.Error:
        raise unsupported("The CSV file could not be parsed.") from None
    if not rows:
        return []
    # The table is as wide as most of its rows. A shorter row (a title) is padded to that width;
    # a longer one (a note) keeps its extra cells instead of widening every other row.
    width = Counter(map(len, rows)).most_common(1)[0][0]
    deadline.count(sum(width - len(row) for row in rows if len(row) < width))
    cells = [
        [
            Cell(id=f"t-1:r{r}:c{c}", text=value)
            for c, value in enumerate(row + [""] * (width - len(row)))
        ]
        for r, row in enumerate(rows)
    ]
    for cell in cells[0]:
        cell.unit = header_unit(cell.text)
    return [Table(id="t-1", rows=cells)]


def detect_delimiter(text: str) -> str:
    lines = text[:65536].splitlines()
    if len(text) > 65536 and len(lines) > 1:
        lines.pop()  # the sample may end in the middle of a row
    lines = [line for line in lines if line.strip()]
    # The delimiter is the candidate that splits the most rows into one width of two cells or
    # more, so a title or a note line does not decide. The comma loses ties, because it may be
    # a decimal mark: "1;2,03" is two cells.
    best, most = ";", 0
    for delimiter in _DELIMITERS:
        widths = Counter(len(row) for row in csv.reader(lines, delimiter=delimiter))
        rows = max((n for width, n in widths.items() if width > 1), default=0)
        if rows > most:
            best, most = delimiter, rows
    if best == "," and _decimal_commas(lines):
        return ";"  # one column: there is nothing to split on
    return best


def _decimal_commas(lines: list[str]) -> bool:
    """Whether the commas are decimal marks: every line that has one holds a single number."""
    numbers = [line.strip() for line in lines if "," in line]
    if not all(_COMMA_NUMBER.fullmatch(number) for number in numbers):
        return False
    # "1023,512" may also be two whole numbers, and is read so unless something says otherwise:
    # a header with a unit ("T (s)"), a zero right after a comma ("2,03"), or values below one.
    head = lines[0]
    return (
        ("," not in head and header_unit(head) is not None)
        or any(re.search(r",0\d", number) for number in numbers)
        or all(number.lstrip("-").startswith("0,") for number in numbers)
    )


def _decode(data: bytes) -> str:
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise unsupported("The CSV file is not UTF-8 or Windows-1252 text.")
