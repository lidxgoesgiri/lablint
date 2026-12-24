"""The columns of a PDF page, in the order in which they are read.

Programs draw the text of a page in reading order. After the last line of a column the next line is
higher up and beside it.
"""

from collections.abc import Iterable
from functools import partial
from itertools import accumulate, chain, takewhile
from operator import itemgetter
from typing import NamedTuple

from pdfplumber._typing import T_obj
from pdfplumber.page import Page
from pdfplumber.utils.clustering import cluster_objects

# Rules this many points apart are one rule. A rule belongs to the text up to three times as far.
_NEAR = 3.0
_BESIDE = 9.0
# A cell of a table is seldom higher than this many letters.
_CELL = 6
# A column of text has this many letters beside the next one. The labels of a chart have fewer.
_LETTERS = 60
# This part of them is in lines that end before the next column. A long formula can reach into it.
_MOST = 0.8
# shortcut: a page whose text goes up more often than this is not cut, for each time costs a look at
# the whole page. Pages in columns stay below 20. Raise it if one full of formulas goes above it.
_MOST_RUNS = 100


class _Break(NamedTuple):
    """Where a column begins: right of ``x``, below ``top``. The one before it ends at ``end``."""

    x: float
    top: float
    end: float


def columns(page: Page) -> list[Page]:
    """``page`` in parts to be read one after the other, each of them from top to bottom."""
    runs = _runs(page)
    if len(runs) > _MOST_RUNS:
        return [page]
    parts, runs = runs[:1], runs[1:]
    breaks: list[_Break] = []
    while runs:
        run = runs.pop(0)
        found = _break(parts[-1], run, chain(*runs), page)
        if found:
            breaks.append(found)
            # A footer drawn first is in no part, and goes where it stands: to the last one.
            parts[-1] = [c for c in parts[-1] if c["top"] <= found.end]
            column = [*takewhile(partial(_is_right_of, found.x), run)]
            parts.append(column)
            runs[:0] = [run[len(column) :]] if len(column) < len(run) else []
        else:
            breaks = _with_chart(run, breaks, chain(*parts, *runs))
            parts[-1] = parts[-1] + run
    if not breaks:
        return [page]
    own = {id(c): _column_of(c, n, breaks) for n, part in enumerate(parts) for c in part}

    def is_in(n: int, o: T_obj) -> bool:
        return own.get(id(o), _part_of(o, breaks)) == n

    return [page.filter(partial(is_in, n)) for n in range(len(parts))]


def _runs(page: Page) -> list[list[T_obj]]:
    """The characters in the order they were drawn, cut where the text goes up a line or more."""
    runs: list[list[T_obj]] = []
    for char in page.chars:
        if char["text"].isspace() or not char["upright"]:
            continue
        if not runs or char["bottom"] < runs[-1][-1]["top"] - _height(runs[-1][-1]):
            runs.append([])
        runs[-1].append(char)
    return runs


def _break(
    before: list[T_obj], after: list[T_obj], later: Iterable[T_obj], page: Page
) -> _Break | None:
    """Where the column ``after`` begins, if it stands beside a column drawn ``before`` it."""
    top, size = min(c["top"] for c in after), _height(after[0])
    end = _end(before, size)
    beside = [c for c in before if top <= _middle(c) <= end + _CELL * size]
    lines = sorted(
        (max(c["x1"] for c in line), sum(c["text"].isalpha() for c in line))
        for line in cluster_objects(beside, _bottom, _NEAR)
    )
    letters = sum(n for _, n in lines)
    if letters < _LETTERS:
        return None
    so_far = accumulate(n for _, n in lines)
    x0 = next(x for (x, _), n in zip(lines, so_far, strict=True) if n >= _MOST * letters)
    column = takewhile(partial(_is_right_of, x0), after)
    x1 = min((c["x0"] for c in column if _middle(c) <= end), default=x0)
    if x1 <= x0:
        return None
    x0 = max(x for x, _ in lines if x < x1)
    # Below the cells of a table the next row begins at the left. Its rules run on over the cells.
    if end - top < _CELL * size and any(
        c["x1"] < x0 and end < _middle(c) < end + 2 * size for c in chain(after, later)
    ):
        return None
    rules = [
        shape
        for shape in [*page.rects, *page.lines]
        if shape["height"] < _NEAR and top - _BESIDE < shape["top"] < end + _BESIDE
    ]
    for same in cluster_objects(rules, _bottom, _NEAR):
        stops = [rule["x1"] for rule in same if rule["x0"] < x0]
        starts = [rule["x0"] for rule in same if rule["x1"] > x1]
        if stops and starts and max(stops) + _NEAR > min(starts):
            return None
    return _Break((x0 + x1) / 2, top, end)


def _end(column: list[T_obj], size: float) -> float:
    """Where ``column`` ends: at its last character, or at the end of a higher cell beside it."""
    end = float(column[-1]["bottom"])
    for char in sorted((c for c in column if c["bottom"] > end), key=itemgetter("top")):
        if char["top"] < end + size:
            end = max(end, char["bottom"])
    return end


def _with_chart(run: list[T_obj], breaks: list[_Break], others: Iterable[T_obj]) -> list[_Break]:
    """``breaks``, where a column ends only below ``run`` if that stands in it.

    Word draws the labels of all charts last. But a line below all ``others`` is a footer.
    """
    top, end = min(c["top"] for c in run), max(c["bottom"] for c in run)
    for n, found in enumerate(breaks):
        if all(c["x1"] < found.x for c in run) and any(c["bottom"] > top for c in others):
            return [*breaks[:n], found._replace(end=max(end, found.end)), *breaks[n + 1 :]]
    return breaks


def _column_of(char: T_obj, part: int, breaks: list[_Break]) -> int:
    """The part of ``char``, drawn in ``part``: a label of a chart can stand in a column before."""
    for n, (x, top, end) in enumerate(breaks[:part]):
        if char["x1"] < x and top < _middle(char) < end:
            return n
    return part


def _part_of(o: T_obj, breaks: list[_Break]) -> int:
    """The part in which ``o`` stands."""
    for n, (x, top, end) in enumerate(breaks):
        if _middle(o) < (top - _BESIDE if o["x0"] + o["x1"] > 2 * x else end + _BESIDE):
            return n
    return len(breaks)


_bottom = itemgetter("bottom")


def _is_right_of(x: float, char: T_obj) -> bool:
    return bool(char["x1"] > x)


def _middle(o: T_obj) -> float:
    return float(o["top"] + o["bottom"]) / 2


def _height(o: T_obj) -> float:
    return float(o["bottom"] - o["top"])
