"""Tables of a PDF page, read from what was drawn.

A PDF holds characters and boxes. That a row without borders belongs to the table around it only
shows in where they stand on the page.
"""

import re
from collections.abc import Iterator
from itertools import groupby, pairwise
from operator import itemgetter

from pdfplumber._typing import T_bbox, T_obj
from pdfplumber.page import Page
from pdfplumber.table import Table
from pdfplumber.utils.clustering import cluster_list, cluster_objects

# Lines this many points apart are one line, as in pdfplumber.
_NEAR = 3.0
# A gap wider than this part of the letters is a space. TeX writes none, and sets words closer
# together than the 3 pt of pdfplumber.
WORD_GAP = 0.2
# A drawing can have thousands of strokes. Tables have far fewer pieces of rules.
_MAX_PIECES = 3000
_NUMBER = re.compile(r"[±+\-−–~≈<>]?\s*\d|[✓✗]")  # or a tick
_CAPTION = re.compile(r"(?i:table|tabel)(\s+[\dA-Z]|$)")
_DECIMAL = re.compile(r"[-−+]?\d*[.,]\d*([eE][-−+]?\d+)?")
_GOES_ON = re.compile(r"([±×]|\d[-−–])$")  # 28.4 ±, 3.0 × or 128 –
# Word leaves 5.4 pt free at both sides of the text in a cell.
_PADDING = 12.0


def find_tables(page: Page) -> list[Table]:
    """The tables of ``page``, also those whose style leaves out borders."""
    page = _without_covered_boxes(page)
    pieces, lines = _pieces(page), _text_lines(page)
    borders = _open_borders(page, pieces, lines)  # pdfplumber tells the directions apart
    found = page.find_tables(
        {"explicit_vertical_lines": borders, "explicit_horizontal_lines": borders}
    )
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
    """The borders that a table style leaves out."""
    if len(pieces) > _MAX_PIECES:
        return []
    borders: list[T_obj] = []
    for rules, rows in _tables_in_one_piece(pieces, lines):
        borders += _borders_in_text(page, rules, rows, lines)
        width = max(p["x1"] - p["x0"] for p in rules)
        short = [p for p in rules if p["x1"] - p["x0"] < width - _NEAR]
        pieces = [p for p in pieces if p not in short]
    for ends in cluster_list([p[side] for p in pieces for side in ("x0", "x1")], _NEAR):
        borders += _borders_at(sum(ends) / len(ends), pieces, lines)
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
        run_on = [p for p in sides if p["x0"] + _NEAR < x < p["x1"] - _NEAR]
        if run_on and not in_one_piece:
            continue
        top, bottom = above[0]["y"], below[0]["y"]
        between = [[w for w in line if top < _middle(w) < bottom] for line in lines]
        between = [line for line in between if line]
        if any(_is_below_heading(p, between) for p in run_on):
            continue
        if any(w["x0"] + 1 < x < w["x1"] - 1 for line in between for w in line):
            continue
        if any(len(line) == 1 and _CAPTION.match(line[0]["text"]) for line in between):
            continue
        one_line = len(between) == 1 and (
            in_one_piece or bottom - top < 1.7 * _height(between[0][0])
        )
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


def _is_below_heading(rule: T_obj, lines: list[list[T_obj]]) -> bool:
    """Whether one text stands above ``rule``, and not the cells of several columns."""
    over = [
        [w for w in line if rule["x0"] < (w["x0"] + w["x1"]) / 2 < rule["x1"]] for line in lines
    ]
    return all(len(line) < 2 for line in over)


def _tables_in_one_piece(
    pieces: list[T_obj], lines: list[list[T_obj]]
) -> Iterator[tuple[list[T_obj], list[list[T_obj]]]]:
    """The rules and the lines of each table whose rules run on over all of its columns."""
    rules = [p for p in pieces if p["ends_row"] and p["starts_row"]]
    alike = [
        same
        for left in cluster_objects(rules, itemgetter("x0"), _NEAR)
        for same in cluster_objects(left, itemgetter("x1"), _NEAR)
    ]
    found: list[T_obj] = []
    for same in sorted(alike, key=lambda same: same[0]["x0"] - same[0]["x1"]):  # widest first
        if same[0] in found:  # the short rules of a wider table
            continue
        x0, x1 = same[0]["x0"] - _NEAR, same[0]["x1"] + _NEAR
        inside = [[w for w in line if x0 < w["x0"] and w["x1"] < x1] for line in lines]
        own = [p for p in pieces if x0 < p["x0"] and p["x1"] < x1]
        # A short rule up to the last column is one between the rows of a group.
        others = [p for p in own if x1 - p["x1"] > _PADDING]
        strips = []
        for top, bottom in pairwise(sorted(p["y"] for p in same)):
            rows = [line for line in inside if line and top < _middle(line[0]) < bottom]
            strips.append((top, bottom, rows, _is_open_table(top, bottom, rows, others)))
        for n, (before, row, after) in enumerate(zip(strips, strips[1:], strips[2:], strict=False)):
            if before[3] and after[3] and _is_name(*row[:3]):
                strips[n + 1] = (*row[:3], True)
        for columns, table in groupby(strips, itemgetter(3)):
            if not columns or any(_touch(p, rule) for rule in same for p in rules):
                continue
            tops, bottoms, texts, _ = zip(*table, strict=True)
            parts = [p for p in own if tops[0] - _NEAR < p["y"] < bottoms[-1] + _NEAR]
            found += parts
            yield parts, [line for rows in texts for line in rows]


def _borders_in_text(
    page: Page, rules: list[T_obj], rows: list[list[T_obj]], lines: list[list[T_obj]]
) -> Iterator[T_obj]:
    """The open borders of a table with ``rules`` over all of its columns.

    TeX draws a rule once for the whole table, so only the gaps in the text show the columns.
    """
    left, right = min(p["x0"] for p in rules), max(p["x1"] for p in rules)
    top, bottom = min(p["y"] for p in rules), max(p["y"] for p in rules)
    drawn = [e["x0"] for e in page.edges if e["orientation"] == "v" and top < _middle(e) < bottom]
    drawn += [p[side] for p in rules for side in ("x0", "x1")]
    gaps = _gaps(rows)
    if not gaps:
        return
    borders = []
    for start, end in gaps:
        ends = [x for x in drawn if start - _NEAR < x < end + _NEAR]
        x = min(max(ends[0], start), end) if ends else (start + end) / 2
        borders.append((start - _NEAR, end + _NEAR, x))
    # A rule that ends in the first or the last column goes up to its side.
    borders += [(left - _NEAR, gaps[0][0], left), (gaps[-1][1], right + _NEAR, right)]
    for _, _, x in borders:
        yield from _borders_at(x, rules, lines, in_one_piece=True)
    yield from _up_to(borders, rules)


def _up_to(borders: list[tuple[float, float, float]], rules: list[T_obj]) -> Iterator[T_obj]:
    """What is missing between ``rules`` and the borders in whose gap they end.

    LaTeX shortens the rule below a heading over some of the columns.
    """
    for rule in rules:
        for at in (rule["x0"], rule["x1"]):
            x = next((x for start, end, x in borders if start < at < end), at)
            yield {
                "object_type": "open_edge",
                "orientation": "h",
                "x0": min(x, at),
                "x1": max(x, at),
                "top": rule["y"],
                "bottom": rule["y"],
                "width": abs(x - at),
                "one_line": True,
            }


def _is_open_table(
    top: float, bottom: float, lines: list[list[T_obj]], pieces: list[T_obj]
) -> bool:
    """Whether most lines between two rules have columns, and not a table with rules of its own.

    One more rule can be there: the short one below a heading over some of the columns.
    """
    between = [p["y"] for p in pieces if top + _NEAR < p["y"] < bottom - _NEAR]
    wide = sum(len(line) > 1 for line in lines)
    return 0 < len(lines) <= 2 * wide and len(cluster_list(between, _NEAR)) < 2


def _is_name(top: float, bottom: float, lines: list[list[T_obj]]) -> bool:
    """Whether the row between two rules only names the rows below it, as "Run 2"."""
    if len(lines) != 1 or len(lines[0]) != 1 or _CAPTION.match(lines[0][0]["text"]):
        return False
    return bool(bottom - top < 2 * _height(lines[0][0]))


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
                text = f"{line[-1]['text']} {word['text']}"
                line[-1] = {**line[-1], "x1": max(line[-1]["x1"], word["x1"]), "text": text}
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
        row_height = min(y1 - y0 for y0, y1 in pairwise(ys))
        rules = [p["y"] for p in pieces if p["x0"] < right and left < p["x1"]]
        above = [li for li in reversed(lines) if _middle(li[0]) < top]
        ys.insert(0, _reach(xs, top, above, row_height, rules))
        if not any(
            p["ends_row"] and p["starts_row"] and abs(p["y"] - bottom) < _NEAR for p in pieces
        ):
            below = [li for li in lines if _middle(li[0]) > bottom]
            ys.append(_reach(xs, bottom, below, row_height, rules))
    cells = list(table.cells)
    for y0, y1 in pairwise(ys):
        row = [cell for cell in table.cells if cell[1] < (y0 + y1) / 2 < cell[3]]
        for x0, x1 in pairwise(xs):
            if y0 < y1 and not any(cell[0] < (x0 + x1) / 2 < cell[2] for cell in row):
                cells.append((x0, y0, x1, y1))
    return cells


def _reach(
    xs: list[float],
    edge: float,
    lines: list[list[T_obj]],
    row_height: float,
    rules: list[float],
) -> float:
    """Where the row next to ``edge`` ends: ``lines``, nearest first, in the columns ``xs``."""
    # The rule below a header can be a few points above the colour of the first row.
    rules = [y for y in rules if abs(y - edge) > 2 * _NEAR]
    end = at = edge
    for line in lines:
        first, last = line[0], line[-1]
        near, far = sorted((first["top"], first["bottom"]), key=lambda y: abs(y - edge))
        if (
            abs(far - at) > max(2 * abs(far - near), row_height + _NEAR)
            or any(min(at, far) < y < max(at, far) for y in rules)
            or _CAPTION.match(first["text"])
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
    words = table.page.extract_words(x_tolerance_ratio=WORD_GAP, return_chars=True)
    lines = {cell: _lines_in(words, cell) for cell in table.cells}
    tex = not any(c["text"].isspace() for c in table.page.chars)  # and it cuts no number
    if not tex:
        for row in table.rows:
            for cell in _with_cut_number([c for c in row.cells if c], lines, table.page):
                [first], *others = lines[cell]
                for [word] in others:
                    _write_behind(first, word)
                    words.remove(word)
                lines[cell] = [[first]]
    tops = sorted({cell[1] for cell in table.cells})
    cells: list[T_bbox] = []
    for cell in table.cells:
        # Next to rows that only their shade tells apart, a cell reaches down over two of them.
        cuts = [
            top
            for top, below in pairwise([*tops, cell[3]])
            if cell[1] < top < cell[3]
            and any(
                top < _middle(line[0]) < below and is_number(line[0]["text"])
                for line in lines[cell][1:]
            )
        ]
        cells += _cut(cell, cuts)
    rows = Table(table.page, cells).rows
    apart: list[T_bbox] = []
    for row in rows:
        present = [cell for cell in row.cells if cell is not None]
        x0, top, x1, end = row.bbox
        bottom = min(cell[3] for cell in present)  # a cell can reach down over more rows
        whole = bottom == end
        cuts = _row_starts(words, present, (x0, top, x1, bottom), whole, tex)
        for cell in present:
            apart += _cut(cell, cuts if cell[3] == bottom else [])
    return apart


def _with_cut_number(
    row: list[T_bbox], lines: dict[T_bbox, list[list[T_obj]]], page: Page
) -> list[T_bbox]:
    """The cells of ``row`` that are too narrow for their number: Word writes 0.41 above 25."""
    cut = []
    for cell in row:
        if len(lines[cell]) > 1:
            first, second, *_ = lines[cell]
            named = len(lines[row[0]]) > 1  # both lines have a name in the first column
            if _is_one_number(lines[cell], cell, page):
                cut.append(cell)
            elif named and is_number(first[0]["text"]) and _is_new(second[0], first):
                return []  # two rows, with no rule between them
    return cut


def _is_one_number(lines: list[list[T_obj]], cell: T_bbox, page: Page) -> bool:
    """Whether the ``lines`` of ``cell`` make one decimal number, and none had room for more."""
    x0, top, x1, bottom = cell
    if not all(len(line) == 1 for line in lines) or not _DECIMAL.fullmatch(
        "".join(line[0]["text"] for line in lines)
    ):
        return False
    for [above], [below] in pairwise(lines):
        # A line can also end at a hyphen. Then there was no room for all of the rest.
        rest = below["chars"] if above["text"][-1] in "-−" else below["chars"][:1]
        if above["x1"] - above["x0"] + sum(c["width"] for c in rest) < x1 - x0 - _PADDING:
            return False
    borders = [e["x0"] for e in page.edges if e["top"] < (top + bottom) / 2 < e["bottom"]]
    return all(any(abs(x - b) < _NEAR for b in borders) for x in (x0, x1))


def _write_behind(first: T_obj, word: T_obj) -> None:
    for char in word["chars"]:
        char["x0"] = char["x1"] = first["x1"]
        char["doctop"] += first["top"] - char["top"]
        char["top"], char["bottom"] = first["top"], first["bottom"]


def _row_starts(
    words: list[T_obj], cells: list[T_bbox], box: T_bbox, whole: bool, tex: bool
) -> list[float]:
    """Where a new row begins in a row of ``cells``: at a line with numbers of its own."""
    starts = []
    lasts: list[list[T_obj]] = [[] for _ in cells]
    row: list[T_obj] = []
    above: list[T_obj] = []
    for line in _lines_in(words, box):
        own = [[w for w in line if c[0] <= w["x0"] < c[2]] for c in cells]
        pairs = list(zip(own, lasts, strict=True))
        # "\multirow" puts a name in the middle of its rows, also between two of them.
        apart = row and _middle(line[0]) - _middle(row[0]) > 0.9 * _height(line[0])
        # TeX breaks no line in a cell, so what is below a number belongs to the next row.
        below = any(now and last and is_number(last[0]["text"]) for now, last in pairs)
        new = [bool(now) and _is_new(now[0], last) for now, last in pairs]
        if (tex and apart and below) or (
            whole and above and ((own[0] and any(new[1:])) or 2 * sum(new) >= len(cells))
        ):
            starts.append((max(w["bottom"] for w in above) + min(w["top"] for w in line)) / 2)
        if apart or not row:
            row = line
        lasts = [now or last for now, last in pairs]
        above = line
    return starts


def _is_new(word: T_obj, above: list[T_obj]) -> bool:
    """Whether ``word`` is a number that does not go on from the line ``above`` in its cell."""
    before = "".join(w["text"] for w in above)
    return is_number(word["text"]) and not _GOES_ON.search(before)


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
