"""Exponents and tables of a PDF page, read from what was drawn.

A PDF holds characters and boxes. That a small 3 is an exponent, or that a row without borders
belongs to the table around it, only shows in where they stand on the page.
"""

import re
from collections.abc import Iterable, Iterator
from itertools import groupby, pairwise
from operator import itemgetter

from pdfplumber._typing import T_bbox, T_obj
from pdfplumber.page import Page
from pdfplumber.table import Table
from pdfplumber.utils.clustering import cluster_list, cluster_objects

# Lines this many points apart are one line, as in pdfplumber.
_NEAR = 3.0
# An index is smaller than its letter by this factor or more, and an exponent stands this much
# higher (in units of the letter). Small print on the same line stands about 0.1 higher.
_SMALL, _RAISED = 0.9, 0.2
# A gap wider than this part of the letters is a space. TeX writes none, and sets words closer
# together than the 3 pt of pdfplumber.
WORD_GAP = 0.2
# A drawing can have thousands of strokes. Tables have far fewer pieces of rules.
_MAX_PIECES = 3000
_NUMBER = re.compile(r"[±+\-−–~≈<>]?\s*\d")


def level_scripts(chars: Iterable[T_obj]) -> None:
    """Put each index and exponent on the line of its letter, an exponent after a ``^``.

    As in DOCX, 10 with a raised 3 becomes 10^3 and not 103.
    """
    base: T_obj | None = None
    end, raised = 0.0, False
    for char in chars:
        if char["text"].isspace() or not char["upright"]:
            continue
        x0, x1 = char["x0"], char["x1"]
        if base is not None and _is_script(char, base, end):
            up = base["bottom"] - char["bottom"] > _RAISED * base["size"]
            if x0 < end - _NEAR / 2:  # above or below the other script: the index goes first
                char["x0"] = char["x1"] = end if up else base["x1"] - 0.01
            if up and not raised:
                char["text"] = "^" + char["text"]
            raised = up
            for side in ("top", "bottom", "doctop"):
                char[side] = base[side]
            end = max(end, x1)
        else:
            base, end, raised = char, x1, False


def _is_script(char: T_obj, base: T_obj, end: float) -> bool:
    size = base["size"]
    middle = (char["top"] + char["bottom"]) / 2
    return bool(
        char["size"] < _SMALL * size
        and (base["text"][-1].isalnum() or base["text"] in ")]}")
        and min(abs(char["x0"] - end), abs(char["x0"] - base["x1"])) < 0.2 * size
        and base["top"] - 0.5 * size < middle < base["bottom"] + 0.3 * size
    )


def find_tables(page: Page) -> list[Table]:
    """The tables of ``page``, also those whose style leaves out borders."""
    page = _without_covered_boxes(page)
    pieces, lines = _pieces(page), _text_lines(page)
    found = page.find_tables({"explicit_vertical_lines": _open_borders(page, pieces, lines)})
    whole = [Table(table.page, _with_open_rows(table, pieces, lines)) for table in found]
    return [Table(table.page, _rows_apart(table)) for table in whole]


def _without_covered_boxes(page: Page) -> Page:
    """Word paints the shade of a cell again behind each line of its text. That is no cell."""
    covered = set()
    around: T_obj | None = None
    for box in page.rects:
        if (
            around is not None
            and box["fill"]
            and not box["stroke"]
            and box["non_stroking_color"] == around["non_stroking_color"]
            and around["x0"] <= box["x0"]
            and box["x1"] <= around["x1"]
            and around["top"] <= box["top"] + 0.1
            and box["bottom"] <= around["bottom"] + 0.1
        ):
            covered.add(id(box))
        else:
            around = box if box["fill"] else None
    return page.filter(lambda o: id(o) not in covered) if covered else page


def _open_borders(page: Page, pieces: list[T_obj], lines: list[list[T_obj]]) -> list[T_obj]:
    """The vertical borders that a table style leaves out."""
    if len(pieces) > _MAX_PIECES:
        return []
    borders: list[T_obj] = []
    for ends in cluster_list([p[side] for p in pieces for side in ("x0", "x1")], _NEAR):
        borders += _borders_at(sum(ends) / len(ends), pieces, lines)
    for x, rules in _gaps_in_text(page, pieces, lines):
        borders += _borders_at(x, rules, lines, in_one_piece=True)
    return [border for border in borders if border["one_line"] or _has_columns(border, borders)]


def _has_columns(border: T_obj, borders: list[T_obj]) -> bool:
    """Whether there are borders left and right of a cell and one more in between, side by side.

    The rules at the top and the bottom of a page have two borders, and no columns.
    """
    beside: dict[float, float] = {}
    for other in borders:
        shared = min(border["bottom"], other["bottom"]) - max(border["top"], other["top"])
        beside[other["x0"]] = beside.get(other["x0"], 0) + max(shared, 0)
    return [2 * height > border["height"] for height in beside.values()].count(True) > 2


def _borders_at(
    x: float, pieces: list[T_obj], lines: list[list[T_obj]], in_one_piece: bool = False
) -> Iterator[T_obj]:
    """The open borders at ``x``, one for each row that has cells on both sides of it.

    A word processor draws the rules and shades of a row cell by cell, so a column begins where
    the pieces above and below end. A piece that runs on belongs to a cell over several columns,
    if the rules are not drawn ``in_one_piece``.
    """
    near = [p for p in pieces if p["x0"] - _NEAR <= x <= p["x1"] + _NEAR]
    width = max((p["x1"] - p["x0"] for p in near), default=0)
    for above, below in pairwise(cluster_objects(near, itemgetter("y"), _NEAR)):
        if in_one_piece:  # but not the short rule below a heading over some of the columns
            sides = [p for p in below if p["x1"] - p["x0"] < width - _NEAR]
        else:
            sides = [p for p in above if p["starts_row"]] or above
            sides += [p for p in below if p["ends_row"]] or below
        if any(p["x0"] + _NEAR < x < p["x1"] - _NEAR for p in sides):
            continue
        top, bottom = above[0]["y"], below[0]["y"]
        between = [[w for w in line if top < _middle(w) < bottom] for line in lines]
        between = [line for line in between if line]
        if any(w["x0"] + 1 < x < w["x1"] - 1 for line in between for w in line):
            continue
        one_line = len(between) == 1 and bottom - top < 1.7 * _height(between[0][0])
        if one_line or any(len(line) > 1 for line in between):
            yield {
                "object_type": "open_edge",
                "orientation": "v",
                "x0": x,
                "x1": x,
                "top": top,
                "bottom": bottom,
                "height": bottom - top,
                "one_line": one_line,
            }


def _gaps_in_text(
    page: Page, pieces: list[T_obj], lines: list[list[T_obj]]
) -> Iterator[tuple[float, list[T_obj]]]:
    """Where columns meet in a table whose rules run on over all of them, and its pieces.

    TeX draws a rule once for the whole table, so only the gaps in the text show the columns.
    """
    rules = [p for p in pieces if p["ends_row"] and p["starts_row"]]
    upright = [e["x0"] for e in page.edges if e["orientation"] == "v"]
    for left in cluster_objects(rules, itemgetter("x0"), _NEAR):
        for same in cluster_objects(left, itemgetter("x1"), _NEAR):
            x0, x1 = same[0]["x0"] - _NEAR, same[0]["x1"] + _NEAR
            inside = [[w for w in line if x0 < w["x0"] and w["x1"] < x1] for line in lines]
            own = [p for p in pieces if x0 < p["x0"] and p["x1"] < x1]
            strips = []
            for top, bottom in pairwise(sorted(p["y"] for p in same)):
                rows = [line for line in inside if line and top < _middle(line[0]) < bottom]
                strips.append((top, bottom, rows, _is_open_table(top, bottom, rows, own)))
            for columns, table in groupby(strips, itemgetter(3)):
                if not columns or any(_touch(p, rule) for rule in same for p in rules):
                    continue
                tops, bottoms, texts, _ = zip(*table, strict=True)
                own = [p for p in own if tops[0] - _NEAR < p["y"] < bottoms[-1] + _NEAR]
                drawn = [*upright, *(p[side] for p in own for side in ("x0", "x1"))]
                for start, end in _gaps([line for rows in texts for line in rows]):
                    yield next((x for x in drawn if start < x < end), (start + end) / 2), own


def _is_open_table(
    top: float, bottom: float, lines: list[list[T_obj]], pieces: list[T_obj]
) -> bool:
    """Whether most lines between two rules have columns, and not a table with rules of its own.

    One more rule can be there: the short one below a heading over some of the columns.
    """
    between = [p["y"] for p in pieces if top + _NEAR < p["y"] < bottom - _NEAR]
    wide = sum(len(line) > 1 for line in lines)
    return 0 < len(lines) <= 2 * wide and len(cluster_list(between, _NEAR)) < 2


def _touch(piece: T_obj, other: T_obj) -> bool:
    """Whether two pieces are one rule, drawn cell by cell."""
    apart = min(abs(piece["x0"] - other["x1"]), abs(piece["x1"] - other["x0"]))
    return bool(abs(piece["y"] - other["y"]) < _NEAR and apart < _NEAR)


def _gaps(rows: list[list[T_obj]]) -> list[tuple[float, float]]:
    """The gaps that all ``rows`` leave open, but for text over several columns."""
    most = max(map(len, rows))
    texts = sorted((w["x0"], w["x1"]) for row in rows if len(row) == most for w in row)
    gaps, end = [], texts[0][1]
    for x0, x1 in texts:
        if x0 > end:
            gaps.append((end, x0))
        end = max(end, x1)
    for word in (w for row in rows for w in row):
        x0, x1 = word["x0"], word["x1"]
        gaps = [
            (x1 if x0 <= start < x1 < end else start, x0 if start < x0 < end <= x1 else end)
            for start, end in gaps
        ]
    return gaps


def _pieces(page: Page) -> list[T_obj]:
    """Each rule, and the upper and lower side of each box, with the rows it can be the edge of."""
    pieces = []
    for shape in [*page.rects, *page.lines]:
        x0, x1, top, bottom = (shape[side] for side in ("x0", "x1", "top", "bottom"))
        if x1 - x0 <= _NEAR:
            continue
        rule = bool(shape["stroke"])  # a shade is the edge of its own row only
        if bottom - top <= _NEAR:
            pieces.append({"x0": x0, "x1": x1, "y": top, "ends_row": True, "starts_row": True})
        elif shape["object_type"] == "rect":
            pieces.append({"x0": x0, "x1": x1, "y": top, "ends_row": rule, "starts_row": True})
            pieces.append({"x0": x0, "x1": x1, "y": bottom, "ends_row": True, "starts_row": rule})
    return pieces


def _text_lines(page: Page) -> list[list[T_obj]]:
    """The words of each line, joined when only a space is between them."""
    lines = []
    for words in cluster_objects(
        page.extract_words(x_tolerance_ratio=WORD_GAP), itemgetter("bottom"), _NEAR
    ):
        line: list[T_obj] = []
        for word in sorted(words, key=itemgetter("x0")):
            if line and word["x0"] - line[-1]["x1"] < 0.6 * _height(word):
                line[-1] = {**line[-1], "x1": max(line[-1]["x1"], word["x1"])}
            else:
                line.append(word)
        lines.append(line)
    return lines


def _with_open_rows(table: Table, pieces: list[T_obj], lines: list[list[T_obj]]) -> list[T_bbox]:
    """The cells of ``table``, also of a first or last row that its style draws nothing around."""
    left, top, right, bottom = table.bbox
    xs = sorted({x for cell in table.cells for x in (cell[0], cell[2])})
    ys = sorted({cell[1] for cell in table.cells} | {bottom})
    inside = (w for line in lines for w in line if left < w["x0"] < right)
    if len(xs) > 2 and any(top < _middle(word) < bottom for word in inside):
        ys.insert(0, _reach(xs, top, [li for li in reversed(lines) if _middle(li[0]) < top]))
        if not any(
            p["ends_row"] and p["starts_row"] and abs(p["y"] - bottom) < _NEAR for p in pieces
        ):
            ys.append(_reach(xs, bottom, [li for li in lines if _middle(li[0]) > bottom]))
    cells = list(table.cells)
    for y0, y1 in pairwise(ys):
        row = [cell for cell in table.cells if cell[1] < (y0 + y1) / 2 < cell[3]]
        for x0, x1 in pairwise(xs):
            if y0 < y1 and not any(cell[0] < (x0 + x1) / 2 < cell[2] for cell in row):
                cells.append((x0, y0, x1, y1))
    return cells


def _reach(xs: list[float], edge: float, lines: list[list[T_obj]]) -> float:
    """Where the row next to ``edge`` ends: ``lines``, nearest first, in the columns ``xs``."""
    end = at = edge
    for line in lines:
        first, last = line[0], line[-1]
        near, far = sorted((first["top"], first["bottom"]), key=lambda y: abs(y - edge))
        if (
            abs(near - at) > abs(far - near)
            or first["text"].lower() in ("table", "tabel")
            or not xs[0] - _NEAR < first["x0"] < last["x1"] < xs[-1] + _NEAR
            or any(w["x0"] + 1 < x < w["x1"] - 1 for w in line for x in xs)
        ):
            break
        at = far
        if len(line) > 1:  # one piece of text can be a caption or the rest of a wrapped cell
            end = far
    return end


def _rows_apart(table: Table) -> list[T_bbox]:
    """The cells of ``table``, cut where one of them holds the numbers of several rows."""
    words = table.page.extract_words(x_tolerance_ratio=WORD_GAP)
    tops = sorted({cell[1] for cell in table.cells})
    cells: list[T_bbox] = []
    for cell in table.cells:
        # Next to rows that only their shade tells apart, a cell reaches down over two of them.
        first, *others = _lines_in(words, cell) or [[]]
        cuts = [
            top
            for top, below in pairwise([*tops, cell[3]])
            if cell[1] < top < cell[3]
            and any(
                top < _middle(line[0]) < below and is_number(line[0]["text"]) for line in others
            )
        ]
        cells += _cut(cell, cuts)
    rows = Table(table.page, cells).rows
    apart: list[T_bbox] = []
    for row in rows:
        present = [cell for cell in row.cells if cell is not None]
        whole = len({cell[3] for cell in present}) == 1
        cuts = _row_starts(words, present, row.bbox) if whole else []
        for cell in present:
            apart += _cut(cell, cuts)
    return apart


def _row_starts(words: list[T_obj], cells: list[T_bbox], box: T_bbox) -> list[float]:
    """Where a new row begins in a row of ``cells``: at a line with numbers of its own."""
    starts = []
    for above, line in pairwise(_lines_in(words, box)):
        firsts = [next((w for w in line if c[0] <= w["x0"] < c[2]), None) for c in cells]
        numbers = [w is not None and is_number(w["text"]) for w in firsts]
        if (firsts[0] is not None and any(numbers[1:])) or 2 * sum(numbers) >= len(cells):
            starts.append((max(w["bottom"] for w in above) + min(w["top"] for w in line)) / 2)
    return starts


def _lines_in(words: list[T_obj], box: T_bbox) -> list[list[T_obj]]:
    x0, top, x1, bottom = box
    inside = [w for w in words if top < _middle(w) < bottom and x0 <= w["x0"] < x1]
    lines = cluster_objects(inside, itemgetter("bottom"), _NEAR)
    return [sorted(line, key=itemgetter("x0")) for line in lines]


def _cut(cell: T_bbox, at: list[float]) -> list[T_bbox]:
    x0, top, x1, bottom = cell
    return [(x0, a, x1, b) for a, b in pairwise([top, *at, bottom])]


def _middle(word: T_obj) -> float:
    return float(word["top"] + word["bottom"]) / 2


def _height(word: T_obj) -> float:
    return float(word["bottom"] - word["top"])


def is_number(text: str) -> bool:
    return _NUMBER.match(text) is not None
