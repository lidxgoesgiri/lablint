"""Formulas of calculated table cells.

The model writes the arithmetic of one cell. It is repeated down the column or along the row, as a
spreadsheet does, and the numbers come from the cells: the model copies none of them.
"""

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

from lablint.engine.graph import MAX_RECOMPUTATIONS
from lablint.extraction.schema import LLMTableFormula
from lablint.ingestion.document_model import Cell
from lablint.ingestion.units import header_unit

if TYPE_CHECKING:
    from lablint.extraction.validators import Number

# The label of a row that sums up the ones above it.
SUMMARY = re.compile(
    r"\b(?:mean|average|avg|rata|rataan|rerata|sd|se|sem|std\w*|dev|deviation|deviasi|simpangan"
    r"|uncertainty|ketidakpastian|total|jumlah|sum)\b|x̄",
    re.I,
)


@dataclass(frozen=True)
class Sheet:
    """A table by row and column. The number is None in a label, a header and an unclear cell."""

    cells: Sequence[Sequence[Cell | None]]  # None where a row is shorter than the others
    numbers: Sequence[Sequence["Number | None"]]

    def turned(self) -> "Sheet":
        return Sheet(list(zip(*self.cells, strict=True)), list(zip(*self.numbers, strict=True)))

    def number(self, row: int, col: int) -> "Number | None":
        inside = 0 <= row < len(self.numbers) and col < len(self.numbers[row])
        return self.numbers[row][col] if inside else None

    def source(self, row: int, col: int) -> int:
        """The row whose number stands for a cell. A blank cell goes on with the one above it: it
        is merged with that one, or the value was not written again."""
        while 0 < row < len(self.cells) and col < len(self.cells[row]):
            cell = self.cells[row][col]
            if cell is None or cell.formula or cell.text.strip():
                break
            row -= 1
        return row

    def id_of(self, row: int, col: int) -> str:
        cell = self.cells[row][col]
        return cell.id if cell else ""

    def label(self, row: int, col: int) -> str:
        cell = self.cells[row][col]
        return " ".join(cell.text.split()) if cell and self.numbers[row][col] is None else ""

    def over(self, row: int, col: int) -> str:
        """The first label above a cell."""
        return next(filter(None, (self.label(r, col) for r in range(row))), "")


@dataclass(frozen=True)
class Filled:
    """A calculated cell and its own arithmetic."""

    cell: Cell
    value: float
    decimals: int
    expr: str
    label: str
    unit: str | None


def lines(
    formulas: Sequence[LLMTableFormula], sheets: Mapping[str, Sheet]
) -> list[list[list[Filled]]]:
    """The cells that each formula gives, once for each way to fill it.

    A cell of another row stays the same, as the first reading in a ratio to it, or it moves along,
    as the row above in a step. So does a cell of another table: it is one setting for all results,
    or one of the readings behind them. Only the numbers of the table tell which one is meant.
    A cell keeps the formula that was written for it.
    """
    calculated = {
        f.cell.id for raw in formulas for way in _WAYS for f in _fill(raw, sheets, set(), *way)
    }
    filled = [[_fill(raw, sheets, calculated, *way) for way in _WAYS] for raw in formulas]
    own = {
        f.cell.id: f.expr
        for raw, ways in zip(formulas, filled, strict=True)
        for f in ways[0]
        if f.cell.id == raw.cell
    }
    return [
        [
            [f for f in line if own.get(f.cell.id, f.expr) == f.expr]
            for i, line in enumerate(ways)
            if line not in ways[:i]
        ]
        for ways in filled
    ]


# Whether the cells of other rows move along, whether those of other tables do, and then along a
# row (True) or down a column.
_WAYS: list[tuple[bool, bool | None]] = [(False, None), (True, None)]
_WAYS += [(all_move, along) for along in (True, False) for all_move in (False, True)]


def _fill(
    raw: LLMTableFormula,
    sheets: Mapping[str, Sheet],
    calculated: set[str],
    all_move: bool,
    along: bool | None,
) -> list[Filled]:
    """The formula of a cell, repeated down its column or along its row.

    The cells it names in the same row move down with it, and those in the same column move along
    the row. Any other cell of the table stays the same unless ``all_move``, and a formula of such
    cells alone is not repeated. The cells of other tables stay the same, unless ``along`` says
    which way they move.
    """
    expr = raw.expr
    ids = "|".join(map(re.escape, sheets))
    name = re.compile(rf"(?<![\w:])(?:({ids}):)?r(\d+):?c(\d+)(?!\w)")
    target = name.fullmatch(raw.cell)
    if target is None or target[1] is None:
        return []
    home, row, col = target[1], int(target[2]), int(target[3])
    sheet = sheets[home]
    uses = [(m[1] or home, int(m[2]), int(m[3])) for m in name.finditer(expr)]
    if not uses or (home, row, col) in uses or sheet.number(row, col) is None:
        return []
    if along is not None and all(t == home for t, _, _ in uses):
        return []  # no other table
    beside = sum((t, r) == (home, row) for t, r, _ in uses)
    above = sum((t, c) == (home, col) for t, _, c in uses)
    turned = above > beside or not (above or beside or sheet.over(row, col))
    if along is not None:
        turned = along
    if turned:  # the formula of a row is the formula of a column in the table on its side
        sheets = {t: sheets[t].turned() for t in {home, *(t for t, _, _ in uses)}}
        sheet, row, col = sheets[home], col, row
        uses = [(t, c, r) for t, r, c in uses]
    if along is not None and not sheet.over(row, col):
        return []  # numbers without a label are the header of the lines that cross them
    moving = [(t == home or along is not None) and (all_move or r == row) for t, r, _ in uses]
    repeated = above or beside if along is None else any(moving)
    # What stands above the header counts the lines or names the table.
    header = next((r for r in range(row) if sheet.label(r, col)), -1)
    cells = [r for r in range(header + 1, len(sheet.cells)) if sheet.number(r, col)]
    numbered = any(sheet.number(r, 0) for r in cells)
    found = []
    for r in cells[:MAX_RECOMPUTATIONS] if repeated else [row]:
        labels = [text for c in range(col) if (text := sheet.label(r, c))]
        # The mean of a ratio is not the ratio of the means.
        sums_up = any(map(SUMMARY.search, labels)) or (numbered and sheet.label(r, 0))
        if r != row and sums_up:
            continue
        moved = [
            (t, i + r - row if moves else i, j)
            for (t, i, j), moves in zip(uses, moving, strict=True)
        ]
        if (home, r, col) in moved:
            continue
        numbers = []
        for t, i, j in moved:
            i = sheets[t].source(i, j)
            if n := sheets[t].number(i, j):
                numbers.append(_written(n, sheets[t].id_of(i, j) in calculated))
        stated, place = sheet.number(r, col), sheet.cells[r][col]
        if len(numbers) < len(uses) or not stated or not place:
            continue
        head, run = sheet.over(r, col), f"{'column' if turned else 'row'} {cells.index(r) + 1}"
        side = labels[0] if turned and labels else ""
        found.append(
            Filled(
                cell=place,
                value=float(_written(stated)),
                decimals=stated.decimals,
                expr=_with_numbers(expr, name, numbers),
                label=f"{_bare(head) or 'Table cell'}, {_bare(side) or run}",
                unit=header_unit(head) or header_unit(side),
            )
        )
    return found


def _bare(head: str) -> str:
    """A header without its unit."""
    unit = header_unit(head)
    return head[: head.rindex(unit)].rstrip(" ([/") if unit else head


def _with_numbers(expr: str, name: re.Pattern[str], numbers: Sequence[str]) -> str:
    left = iter(numbers)

    def put(m: re.Match[str]) -> str:
        text = next(left)
        listed = re.search(r"[\[,]\s*$", expr[: m.start()]) and re.match(
            r"\s*[\],]", expr[m.end() :]
        )
        return f"({text})" if text[0] == "-" and not listed else text

    return name.sub(put, expr)


def _written(n: "Number", calculated: bool = False) -> str:
    """``n`` to the digits of the report, as an expression takes it.

    A calculated whole number gets a point, 24., for it may have been rounded.
    """
    if n.scientific and n.value:
        power = int(f"{n.value:e}".partition("e")[2])
        text = f"{n.value:.{max(0, n.decimals + power)}e}"
    else:
        text = f"{n.value:.{max(0, n.decimals)}f}"  # 0 × 10^3 has -3
    return re.sub(r"^(-?\d+)(?!\d*\.)", r"\1.", text) if calculated else text
