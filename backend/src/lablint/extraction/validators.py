"""Validators run after extraction, in order: schema, anchor, numbers, formula, unit (PRD 11.3).

An item that fails any step is moved to ``rejected_items`` and never reaches the engine. It is
not listed there when a recomputation checks the same number: nothing is left out then. The
anchor and number checks are the main defence against hallucination and prompt injection: the
LLM cannot add a number that is not written in the document at the anchor it points to.

One fault costs a number and not the item: a data column whose uncertainty fails is listed in
``rejected_items`` and stays in the graph without it.
"""

import contextlib
import math
import re
from bisect import bisect_left, bisect_right
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from decimal import Decimal
from functools import lru_cache
from itertools import groupby, zip_longest
from operator import attrgetter
from typing import Any, get_args

from pydantic import BaseModel, ValidationError

from lablint.engine.arithmetic import compute
from lablint.engine.checks.recomputed import agrees, fitting
from lablint.engine.expr import ExprError, parse
from lablint.engine.graph import (
    MAX_DECIMALS,
    MAX_RECOMPUTATIONS,
    Claim,
    ClaimGraph,
    Formula,
    Quantity,
    Recomputation,
    Statement,
)
from lablint.engine.rounding import mantissa
from lablint.engine.units import UnitError, parse_unit
from lablint.extraction.measured import CONSTANTS, PLAIN, Measured, scaled, split_power
from lablint.extraction.schema import (
    ItemKind,
    LLMFormula,
    LLMOutput,
    LLMQuantity,
    LLMRecomputation,
    RejectedItem,
    RejectReason,
)
from lablint.extraction.table_formulas import SUMMARY, Filled, Sheet, lines
from lablint.ingestion.document_model import Cell, DocumentModel, Line, Locale, Table
from lablint.ingestion.locale_detect import number_style, split_lists

_SUPERSCRIPT = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺", "0123456789-+")
_SUPERSCRIPT_RUN = re.compile("[⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺]+")
# A model copies a line with plain characters: cm^3 for cm³, - for −, * for ×.
_COPIED = _SUPERSCRIPT | str.maketrans("−–×·⋅", "--***")
# What may not follow a quote that ends in a digit: 9.8 is not 9.81, 2.01 is not 2.01 × 10^8.
_REST_OF_NUMBER = re.compile(r"[.,]?\d|\^|\s*[*x]\s*10\s*\^")
# (1,52 ± 0,03) × 10^-3 -> 1,52 × 10^-3 ± 0,03 × 10^-3 so both value and uncertainty keep the scale.
_GROUPED_SCI = re.compile(
    r"\(\s*(?P<a>[-−]?\d+(?:[.,]\d+)*)\s*(?P<pm>±|\+/-|\+-)\s*(?P<b>\d+(?:[.,]\d+)*)\s*\)"
    r"\s*(?P<pow>(?:[eE]|[×x·*]\s*10\s*\^)\s*[-−+]?\d+)"
)
_PLUS_MINUS_BEFORE = re.compile(r"(?:±|\+/-|\+-)\D*$")
# A number such as 9,81, -0.5, 1.250.000, 1,2 × 10^-3 or 6.02e23. The 2 of m/s^2 is not, and the
# hyphen of +/-0.06 is no minus.
_NUMBER = re.compile(
    r"(?<![\w.,^])(?<!\^[-−])(?P<sign>(?:(?<!\+)(?<!\+/)[-−])?)(?P<digits>\d+(?:[.,]\d+)*)"
    r"(?:\s*(?:[eE]|[×x·*]\s*10\s*\^)\s*(?P<exp>[-−+]?\d+))?"
)
# A word processor turns the hyphen of -0.5 into a dash. The one in 15–25 or 128 –132 is no minus.
_DASH = re.compile(r"(?<![\w.,)%°])(?<!\d )–(?=\d)")
_MINUS_BEFORE = re.compile(r"[-−–]\s*$")
_DIVIDED = re.compile(r"([^\W\d_]+)- $")  # a word that goes on in the next line
# The run pipeline gives the tables of the data files the IDs d1:t-1, d2:t-1 and so on.
_DATA_FILE = re.compile(r"d\d+:")
_MIN_QUOTE = 5
MAX_FORMULAS = 100  # a formula that fits no cell costs time as well
MAX_TRIED = 6000  # cells, over all ways to fill the formulas
# A table cell that holds one number and at most its unit. No headers: 1/f, 10T (s), 5 (control).
_ONE_NUMBER = re.compile(r"[\s≈~=+]*(?!\d+\s*/)[-−]?\d(?:[^(]|(?<=/)\()*")
_STARTS_WITH_NUMBER = re.compile(r"[-−+]?\d")
# A line such as "Percent error: 2.8 %" states a number and judges nothing.
_ONLY_A_PERCENT = re.compile(r"[^:=]*[:=]\s*[-−]?\d+(?:[.,]\d+)?\s*(?:%|percent|persen)\s*\.?")
# cos theta, as it is written by hand.
_BARE_CALL = re.compile(r"\b(sin|cos|tan|ln)\s+([A-Za-z]\w*)\b(?!\s*[(^])")


@dataclass(frozen=True)
class Number:
    value: float
    decimals: int  # of the value as written: 3 for 6 × 10^-3, -1 for 2,70 × 10^3
    ambiguous: bool  # 1.250 where neither the document nor the table settles the decimal style
    scientific: bool
    mantissa_decimals: int  # digits after the separator: 0 for 6 × 10^-3, 2 for 2,70 × 10^3
    after: str = ""  # the text that follows it and may start with its unit
    subtracted: bool = False  # the 0.64 of y = 0.99x − 0.64, where the intercept is -0.64
    uncertainty: bool = False  # the 0.06 of 9.62 ± 0.06

    def says(self, value: float) -> bool:
        return _close(value, self.value) or (self.subtracted and _close(value, -self.value))


class Rejected(Exception):
    def __init__(self, reason: RejectReason, detail: str) -> None:
        super().__init__(detail)
        self.reason, self.detail = reason, detail


def _collapse(text: str) -> str:
    return " ".join(text.split())


def _folded(text: str) -> tuple[str, list[int]]:
    """``text`` in plain characters, and where in ``text`` each of them stands."""
    out: list[str] = []
    at: list[int] = []
    raised = False
    for i, char in enumerate(text):
        was_raised, raised = raised, _SUPERSCRIPT_RUN.match(char) is not None
        plain = " " if char.isspace() else char.translate(_COPIED)
        if plain == " " and out and out[-1] == " ":
            continue
        for c in f"^{plain}" if raised and not was_raised else plain:
            out.append(c)
            at.append(i)
    return "".join(out), at


@lru_cache(maxsize=1024)
def _quote(source_text: str) -> re.Pattern[str]:
    needle = re.escape(_folded(source_text)[0].strip())
    # A model that quotes the intercept of y = 0.99x − 0.64 writes -0.64. An empty quote is nowhere.
    needle = needle.replace(r"\-", r"\- ?") or "(?!)"
    # The hyphen of half-life is gone in the running text when a line ended there.
    return re.compile(re.sub(r"(?<=[^\W\d_])\\- \?(?=[^\W\d_])", r"(?:\\- ?)?", needle))


def _found(source_text: str, folded: tuple[str, list[int]]) -> Iterator[tuple[int, int]]:
    """Start and end of ``source_text`` in the text behind ``folded``, wherever it stands there."""
    plain, at = folded
    for m in _quote(source_text).finditer(plain):
        start, end = m.span()
        before = plain[max(start - 2, 0) : start]
        cut = (plain[start].isdigit() and re.search(r"\d[.,]?$", before)) or (
            plain[end - 1].isdigit() and _REST_OF_NUMBER.match(plain, end)
        )
        if not cut:
            yield at[start], at[end - 1] + 1


def _prep(text: str) -> str:
    # 10⁻³ becomes 10^-3, so the exponent cannot run into the digits before it.
    normalized = _SUPERSCRIPT_RUN.sub(lambda m: "^" + m[0].translate(_SUPERSCRIPT), text)
    scaled = _GROUPED_SCI.sub(
        lambda m: f"{m['a']} {m['pow']} {m['pm']} {m['b']} {m['pow']}", _DASH.sub("−", normalized)
    )
    return split_lists(scaled)


def _style(digits: str) -> Locale | None:
    """Decimal style of one number token, or None when it could be either, as 1.250."""
    style = number_style(digits)
    lead, *rest = re.split(r"[.,]", digits)
    # 0.014 and 1234.567 cannot be grouped integers, so their separator is the decimal mark.
    if style is None and len(rest) == 1 and (lead[0] == "0" or len(lead) > 3):
        return "en" if "." in digits else "id"
    return style


def _styles(texts: Iterable[str]) -> set[Locale]:
    """The decimal styles the texts show beyond doubt: `id` in 9,81, `en` in 9.81 and 0.014."""
    return {
        style
        for t in texts
        for m in _NUMBER.finditer(_prep(t))
        if ("." in m["digits"] or "," in m["digits"]) and (style := _style(m["digits"]))
    }


def _mixed(texts: list[str]) -> bool:
    """True when the texts use both 9,81 and 9.81 styles, as a table pasted from two sources."""
    return {"id", "en"} <= _styles(texts)


def read_numbers(
    text: str, locale: Locale, *, mixed: bool = False, decimal_point: bool = False
) -> list[Number]:
    """Every number written in ``text``, read with the document's decimal style.

    ``mixed`` says that the style is not settled: 1.250 is then read both ways and is ambiguous.
    ``decimal_point`` says that the text is a cell of a data file, where 1.250 is 1.25.
    """
    numbers = []
    text = _prep(text)
    for m in _NUMBER.finditer(text):
        digits, after = m["digits"], text[m.end() : m.end() + 60]
        subtracted = not m["sign"] and _minus_before(text, m.start()) is not None
        before = max(m.start() - 20, 0)
        uncertainty = _PLUS_MINUS_BEFORE.search(text, before, m.start()) is not None
        exp = int(m["exp"].replace("−", "-")) if m["exp"] else 0
        if abs(exp) > 300:
            continue
        styles: list[Locale] = [locale]
        ambiguous = False
        if "." in digits or "," in digits:
            style = _style(digits)
            if style is not None:
                styles = [style]
            elif len(re.split(r"[.,]", digits)) > 2:
                continue  # a date or version such as 29.11.2026
            elif decimal_point and "." in digits:
                styles = ["en"]
            elif mixed:
                # Offer both readings, so 1250 and 1.25 are both flagged, not silently dropped.
                ambiguous, styles = True, ["en", "id"]
        for style in styles:
            decimal_sep, group_sep = (",", ".") if style == "id" else (".", ",")
            whole, _, frac = digits.replace(group_sep, "").partition(decimal_sep)
            value = float(f"{whole}.{frac or 0}") * 10.0**exp
            sign, decimals = -1 if m["sign"] else 1, len(frac)
            numbers.append(
                Number(
                    sign * value,
                    decimals - exp,
                    ambiguous,
                    bool(m["exp"]),
                    decimals,
                    after,
                    subtracted,
                    uncertainty,
                )
            )
    return numbers


def _minus_before(text: str, start: int) -> re.Match[str] | None:
    return _MINUS_BEFORE.search(text, max(start - 3, 0), start)


def _close(a: float, b: float) -> bool:
    return math.isclose(a, b, rel_tol=1e-9, abs_tol=0.0)


def _check_number(value: float, numbers: list[Number], what: str) -> list[Number]:
    found = [n for n in numbers if n.says(value)]
    if not found:
        raise Rejected("number", f"{what} {value} is not written at the anchor")
    if all(n.ambiguous for n in found):
        raise Rejected("ambiguous_number", f"{what} {value} can be read two ways")
    return [n for n in found if not n.ambiguous]


def _without_margins(lines: list[Line]) -> list[Line]:
    """``lines`` without the header, footer and page number, which cut a text in two."""
    pages = [list(page) for _, page in groupby(lines, attrgetter("page"))]
    for end in (0, -1):
        while True:
            texts = [re.sub(r"\d+", "#", page[end].text) if page else "" for page in pages]
            repeated = [n for n, text in enumerate(texts) if text and texts.count(text) > 1]
            if not repeated:
                break
            for n in repeated:
                del pages[n][end]
    return [line for page in pages for line in page]


class _Anchors:
    """Text of every element and cell, by ID, for the anchor and number checks."""

    def __init__(self, doc: DocumentModel) -> None:
        self.locale = doc.locale
        self.texts: dict[str, list[str]] = {}
        self.tables: dict[str, Table] = {}
        for el in doc.elements:
            if isinstance(el, Table):
                self.tables[el.id] = el
                self.texts[el.id] = [c.text for row in el.rows for c in row]
                for row in el.rows:
                    for cell in row:
                        self.texts[cell.id] = [cell.text]
            else:
                self.texts[el.id] = [el.text]
        self.folded = {i: [_folded(t) for t in texts] for i, texts in self.texts.items()}
        # A paragraph of a PDF is one element per printed line, so its text is joined for quotes
        # that run on into the next line.
        running, self.line_ids, self.line_starts = "", list[str](), list[int]()
        for el in _without_margins([el for el in doc.elements if isinstance(el, Line)]):
            word = _DIVIDED.search(running[-40:])
            if word and el.text[:1].islower():
                # differ- and ence are difference, but rata- and rata are rata-rata.
                twice = word[1].endswith(re.split(r"\W", el.text, maxsplit=1)[0])
                running = running[: -1 if twice else -2]
            elif re.search(r"\d[eE][-−] $", running[-4:]) and el.text[:1].isdigit():
                running = running[:-1]  # 7.5E- and 05 are 7.5E-05
            self.line_ids.append(el.id)
            self.line_starts.append(len(running))
            running += f"{el.text} "
        self.running, self.folded_running = running, _folded(running)
        # In an Indonesian report 1.250 is 1250. In an English report it is 1.25 only when the
        # report shows decimal points and never a decimal comma; otherwise it stays ambiguous.
        # shortcut: a list such as "runs 1,2" counts as a decimal comma and keeps that report
        # ambiguous, tell lists from decimals when a real report trips over it.
        styles = _styles(t for texts in self.texts.values() for t in texts)
        self.unsettled = doc.locale == "en" and styles != {"en"}

    def quoted(self, anchor_id: str, source_text: str) -> str | None:
        """``source_text`` as the report writes it at ``anchor_id``. None when it is not there."""
        for text, folded in zip(self.texts[anchor_id], self.folded[anchor_id], strict=True):
            for start, end in _found(source_text, folded):
                return text[start:end]
        return None

    def check(self, anchor_id: str, source_text: str) -> str:
        if anchor_id not in self.texts:
            raise Rejected("anchor", f"unknown anchor_id {anchor_id!r}")
        text = self.quoted(anchor_id, source_text)
        if text is None:
            raise Rejected("anchor", f"source_text not found at {anchor_id!r}")
        return text

    def placed[M: (Quantity, Claim, Formula, Statement)](self, item: M) -> M:
        """``item`` at the element that holds its quote.

        An exact quote with the address of another line is still written in the report. A quote
        of a few characters is not looked up: it could be found anywhere.
        """
        place = item.anchor_id
        try:
            text = self.check(place, item.source_text)
        except Rejected:
            short = len(_collapse(item.source_text)) < _MIN_QUOTE
            places = [] if short else self.places_of(place, item.source_text)
            if isinstance(item, Quantity) and item.values:
                # A header names a column of its own table only.
                places = [(t, s) for t in self.tables for i, s in places if i.startswith(f"{t}:")]
            value = getattr(item, "value", None)
            places = places or self.over_lines(place, item.source_text, value)
            if not places:
                raise
            place, text = places[0]
        return item.model_copy(update={"anchor_id": place, "source_text": text})

    def read(self, anchor_id: str, text: str, mixed: bool) -> list[Number]:
        """Numbers of ``text``, which is written at ``anchor_id``."""
        # Ingestion prints a number cell of a spreadsheet with a decimal point, whatever the
        # style of the report: 1.523 there is never 1523.
        # shortcut: applied to every cell of a data file, so a CSV or a text cell that groups
        # thousands (1.250 for 1250) is read as 1.25, have ingestion mark the cells it printed
        # from a number when a real file trips over it.
        data_file = _DATA_FILE.match(anchor_id) is not None
        return read_numbers(text, self.locale, mixed=mixed, decimal_point=data_file)

    def numbers(self, anchor_id: str, quote: str = "") -> list[Number]:
        """Numbers at ``anchor_id`` and in ``quote``, which can run on into the next line."""
        texts = self.texts[anchor_id]
        mixed = self.unsettled or _mixed(texts)
        return [n for t in (*texts, quote) for n in self.read(anchor_id, t, mixed)]

    def lines(self, anchor_id: str, source_text: str) -> list[list[Number]]:
        """Numbers of each column and each row that ``source_text`` may head, likeliest first.

        A header can sit inside another one (``T (s)`` in ``10T (s)``), so a cell that holds
        nothing else comes first. A table can also list its measurements along a row.
        """
        table = self.tables.get(anchor_id)
        if table is None:
            return [self.numbers(anchor_id, source_text)]
        needle = _collapse(source_text)
        mixed = self.unsettled or _mixed(self.texts[anchor_id])
        heads = [
            (_collapse(cell.text) != needle, r, col)
            for r, row in enumerate(table.rows)
            for col, cell in enumerate(row)
            if needle in _collapse(cell.text)
        ]
        found = []
        for _, r, col in sorted(heads):
            column = [row[col].text for row in table.rows if col < len(row)]
            for cells in (column, [cell.text for cell in table.rows[r]]):
                found.append([n for t in cells for n in self.read(anchor_id, t, mixed)])
        return found or [[]]

    @staticmethod
    def _runs(lines: list[list[Cell]], col: int) -> list[str]:
        """Cells of column ``col``, without the rows of its mean, its spread and the like."""
        labels = [line[0].text.strip() if col and line else "" for line in lines]
        numbered = any(map(_STARTS_WITH_NUMBER.match, labels))
        return [
            line[col].text
            for line, label in zip(lines, labels, strict=True)
            if col < len(line)
            and not SUMMARY.search(label)
            and (not numbered or not label or _STARTS_WITH_NUMBER.match(label))
        ]

    def column(self, anchor_id: str, header: str) -> list[float] | None:
        """The measurements below the cell ``header``, or beside it when they run along a row."""
        table = self.tables.get(anchor_id)
        if table is None:
            return None
        mixed = self.unsettled or _mixed(self.texts[anchor_id])
        for r, row in enumerate(table.rows):
            for col, cell in enumerate(row):
                if _folded(cell.text)[0].strip() != _folded(header)[0].strip():
                    continue
                for cells in (
                    self._runs(table.rows[r + 1 :], col),
                    [c.text for c in row[col + 1 :]],
                ):
                    found = [self.read(anchor_id, text, mixed) for text in cells if text.strip()]
                    if len(found) > 1 and all(len(n) == 1 for n in found):
                        return [n[0].value for n in found]
        return None

    def sheet(self, table: Table) -> Sheet:
        """``table`` with the number of each cell, where a cell holds one that can be read."""
        mixed = self.unsettled or _mixed(self.texts[table.id])

        def number(cell: Cell | None) -> Number | None:
            text = _AFTER_PLUS_MINUS.split(_prep(cell.text))[0] if cell else ""
            if not cell or not _ONE_NUMBER.fullmatch(text):
                return None
            found = self.read(cell.id, text, mixed)
            return found[0] if len(found) == 1 else None

        rows = list(zip(*zip_longest(*table.rows), strict=True))  # all as long as the longest
        return Sheet(rows, [[number(cell) for cell in row] for row in rows])

    def written(self) -> set[float]:
        """Every number of the document without its power of ten: 23.47 mL and 0.02347 L agree."""
        ids = {i for i in self.texts if i not in self.tables}  # a table repeats its cells
        numbers = [n for i in ids for t in self.texts[i] for n in self.read(i, t, True)]
        return {mantissa(n.value) for n in numbers if n.value}

    def places_of(self, anchor_id: str, source_text: str) -> list[tuple[str, str]]:
        """Elements and cells that hold ``source_text``, the one the model named first.

        Each comes with the quote as it is written there.
        """
        ids = [i for i in self.texts if i not in self.tables]
        near = [i for i in ids if i == anchor_id or i.startswith(f"{anchor_id}:")]
        rest = [i for i in ids if i not in set(near)]
        found = ((i, self.quoted(i, source_text)) for i in [*near, *rest])
        return [(i, text) for i, text in found if text is not None]

    def over_lines(
        self, anchor_id: str, source_text: str, value: float | None
    ) -> list[tuple[str, str]]:
        """The same for a quote that runs on from one line of a PDF into the next.

        Its place is the line on which ``value`` starts, or else the one on which the quote starts.
        """
        found = []
        for start, end in _found(source_text, self.folded_running):
            first = bisect_right(self.line_starts, start) - 1
            last = bisect_left(self.line_starts, end) - 1
            place = first
            for i in range(last, first, -1):
                rest = self.running[self.line_starts[i] : end]
                numbers = self.read(anchor_id, rest, self.unsettled)
                if value is not None and any(n.says(value) for n in numbers):
                    place = i
                    break
            named = anchor_id in self.line_ids[first : last + 1]
            if named or len(_collapse(source_text)) >= _MIN_QUOTE:
                found.append((not named, self.line_ids[place], self.running[start:end]))
        return [(place, text) for _, place, text in sorted(found, key=lambda f: f[0])]


_AFTER_PLUS_MINUS = re.compile(r"±|\+/-|\+-")
# A constant of nature may be written in any power of ten, and 1.0 stands for each of those.
_KNOWN = {mantissa(c) for c in (1.0, *CONSTANTS)}


def _computed_from(expr: str, written: set[float]) -> list[float] | None:
    """The numbers of the report behind ``expr``. None when it holds one that is not written."""
    try:
        numbers = compute(expr).numbers
    except ExprError:
        return None
    data = [n for n in numbers if abs(n) not in PLAIN and mantissa(n) not in _KNOWN]
    return data if all(mantissa(n) in written for n in data) else None


def _line(cells: list[Filled], written: set[float]) -> list[Recomputation]:
    """The cells of one table formula that the numbers of the report can compute."""
    line = []
    for f in cells:
        if _computed_from(f.expr, written) is None:
            continue
        with contextlib.suppress(ValidationError):
            line.append(
                Recomputation(
                    label=f.label[:120],
                    value=f.value,
                    decimals=min(max(f.decimals, 0), MAX_DECIMALS),
                    unit=f.unit if f.unit and len(f.unit) <= 40 else None,
                    expr=f.expr,
                    anchor_id=f.cell.id,
                    source_text=f.cell.text,
                )
            )
    return line


def _score(line: list[Recomputation]) -> tuple[int, int]:
    """How far the cells speak for a way to fill their formula, and how many cells they are.

    No way is right when most cells speak against each, and the longest line shows that best.
    """
    return max(sum(1 if agrees(r) else -1 for r in line), -1), len(line)


def _misfit(line: list[Recomputation]) -> tuple[LLMFormula, Rejected]:
    r = next(r for r in line if not agrees(r))
    item = LLMFormula(target=r.label, expr=r.expr, anchor_id=r.anchor_id, source_text=r.label)
    detail = f"{r.expr} is {compute(r.expr).value:.4g}, but the table says {r.value:g}"
    return item, Rejected("misfit", detail)


def _recomputation(
    raw: LLMRecomputation,
    anchors: _Anchors,
    written: set[float],
    taken: set[tuple[float, str]],
    *,
    restated: bool = False,
) -> Recomputation | None:
    """``raw`` when its result and every number behind it are written in the report, else None.

    ``restated`` also takes one without any other number of the report, such as 4 - 1 for a stated
    4. It could confirm itself, so that is only for the ones that contradict the result.
    A dropped one is not listed as left out: it is the model's way to check a result, not a part
    of the report.
    """
    data = _computed_from(raw.expr, written)
    if data is None:
        return None
    if not restated and all(mantissa(n) == mantissa(raw.value) for n in data):
        return None
    at, quote = raw.anchor_id, raw.source_text
    for place, text in anchors.places_of(at, quote) or anchors.over_lines(at, quote, raw.value):
        # The claim graph propagates the uncertainties.
        results = [
            n
            for n in anchors.read(place, text, anchors.unsettled)
            if n.says(raw.value) and not n.ambiguous and not n.uncertainty
        ]
        if not results or (raw.value, place) in taken:
            continue
        with contextlib.suppress(ValidationError):
            return Recomputation(
                label=raw.label.strip()[:120],
                value=raw.value,
                decimals=min(max(results[0].decimals, 0), MAX_DECIMALS),
                unit=raw.unit if raw.unit and len(raw.unit) <= 40 else None,
                expr=raw.expr,
                anchor_id=place,
                source_text=text,
            )
        return None
    power, unit = split_power(raw.unit or "")
    if not power:
        return None
    # The report writes 3.35 × 10^-3 1/min, and the model gives 3.35 in 10^-3 1/min.
    value = float(Decimal(str(raw.value)).scaleb(power))
    whole = raw.model_copy(update={"value": value, "unit": unit})
    one = _recomputation(whole, anchors, written, taken, restated=restated)
    return one if one is None or agrees(one) else scaled(one, 10.0**power)


def _element(anchor_id: str) -> str:
    return anchor_id.partition(":r")[0]  # the table of a cell


def _left_out(rejected: list[RejectedItem], graph: ClaimGraph) -> list[RejectedItem]:
    """``rejected`` without the items whose loss leaves no result of the report unchecked.

    What stays is a result that is not recomputed, what the claim graph needs to check such a
    result, and the reference of a conclusion.
    """
    if not graph.recomputations:
        return rejected
    used = {mantissa(n) for r in graph.recomputations for n in compute(r.expr).numbers}
    lines = {r.anchor_id for r in graph.recomputations}
    results = {(_element(r.anchor_id), mantissa(r.value)) for r in graph.recomputations}
    numbers = {number for _, number in results}

    def unchecked(anchor_id: str, value: float, uncertainty: float | None = None) -> bool:
        return (_element(anchor_id), mantissa(value)) not in results or (
            bool(uncertainty) and mantissa(uncertainty or 0) not in numbers
        )

    missing = [c for c in graph.claims if unchecked(c.anchor_id, c.value)]
    needed = {name for c in missing for name in (c.quantity, c.x, c.y)}
    formulas = [(f.target, f.expr) for f in graph.formulas]
    formulas += [(r.item["target"], r.item["expr"]) for r in rejected if r.kind == "formula"]
    names = [(target, _NAME.findall(expr)) for target, expr in formulas]
    for _ in names:  # a formula can start from the result of another one
        needed |= {name for target, inputs in names if target in needed for name in inputs}
    needed |= {name for s in graph.statements for name in (s.reference, f"{s.quantity}_ref")}
    claimed = {(r.item["quantity"], r.item["value"]) for r in rejected if r.kind == "claim"}

    def stays(r: RejectedItem) -> bool:
        item = r.item
        if r.kind == "claim":
            return unchecked(item["anchor_id"], item["value"], item["uncertainty"])
        if r.kind == "formula":
            wanted = r.reason == "misfit" or item["target"] in needed
            return wanted and item["anchor_id"] not in lines
        if r.kind == "statement":
            return True
        if item["kind"] == "derived":
            if item["value"] is None:
                return item["name"] in needed and item["anchor_id"] not in lines
            listed = (item["name"], item["value"]) in claimed
            return not listed and unchecked(item["anchor_id"], item["value"])
        given = [mantissa(n) for n in item["values"] or [item["value"]] if n is not None]
        return item["name"] in needed and not (given and used.issuperset(given))

    return [r for r in rejected if stays(r)]


def _numbers(graph: ClaimGraph) -> set[float]:
    columns = [v for q in graph.quantities for v in q.values or []]
    single = [q.value for q in graph.quantities] + [c.value for c in graph.claims]
    return {mantissa(v) for v in [*columns, *single] if v is not None}


def still_valid(before: ClaimGraph, edited: ClaimGraph) -> list[Recomputation]:
    """The recomputations of ``before`` that use no number which the user's edit took away.

    They are not on the review screen, so there nobody could correct them as well.
    """
    gone = _numbers(before) - _numbers(edited)
    return [
        r
        for r in before.recomputations
        if gone.isdisjoint(map(mantissa, (r.value, *compute(r.expr).numbers)))
    ]


_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_]*")


def _usable_names(output: LLMOutput) -> LLMOutput:
    """``output`` with names such as ``10T`` or ``R-mean`` rewritten to ones the engine takes."""
    names = [q.name for q in output.quantities]
    names += [f.target for f in output.formulas] + [c.quantity for c in output.claims]
    names += [n for c in output.claims for n in (c.x, c.y) if n]
    names += [n for s in output.statements for n in (s.quantity, s.reference) if n]
    new: dict[str, str] = {}
    for name in dict.fromkeys(names):
        if _NAME.fullmatch(name):
            continue
        plain = re.sub(r"[^A-Za-z0-9_]+", "_", name).strip("_")[:50]
        clean = plain if _NAME.fullmatch(plain) else f"x{plain}"
        while clean in names or clean in new.values():
            clean += "_"
        new[name] = clean
    if not new:
        return output

    def expr(text: str) -> str:
        for old in sorted(new, key=len, reverse=True):
            text = re.sub(rf"(?<![A-Za-z0-9_]){re.escape(old)}(?![A-Za-z0-9_])", new[old], text)
        return text

    def use(name: str | None) -> str | None:
        return new.get(name, name) if name else name

    return output.model_copy(
        update={
            "quantities": [q.model_copy(update={"name": use(q.name)}) for q in output.quantities],
            "formulas": [
                f.model_copy(update={"target": use(f.target), "expr": expr(f.expr)})
                for f in output.formulas
            ],
            "claims": [
                c.model_copy(update={"quantity": use(c.quantity), "x": use(c.x), "y": use(c.y)})
                for c in output.claims
            ],
            "statements": [
                s.model_copy(update={"quantity": use(s.quantity), "reference": use(s.reference)})
                for s in output.statements
            ],
        }
    )


def _model[M: BaseModel](cls: type[M], item: BaseModel) -> M:
    try:
        return cls.model_validate(item.model_dump())
    except ValidationError as exc:
        errors = "; ".join(e["msg"] for e in exc.errors())
        raise Rejected("schema", errors) from None


def _unit(unit: str | None) -> None:
    try:
        parse_unit(unit)
    except UnitError as exc:
        raise Rejected("unit", str(exc)) from None


def _same_unit(a: str | None, b: str | None) -> bool:
    try:
        return a is None or b is None or parse_unit(a) == parse_unit(b)
    except UnitError:
        return False


def _stated_se(q: Quantity, claims: list[Claim]) -> list[float]:
    """Numbers the report gives as the standard error of column ``q``, in the unit of ``q``.

    Reports state the uncertainty of a column in a sentence of its own (``u_T = 0,004 s``), not
    in the table. The claim was validated, so the number is written in the document.
    """
    if q.kind != "data_column":
        return []
    return [
        c.value
        for c in claims
        if (c.stat, c.quantity, c.of_line) == ("se", q.name, False) and _same_unit(c.unit, q.unit)
    ]


def _quantity(q: Quantity, anchors: _Anchors, claims: list[Claim]) -> Rejected | None:
    """Check ``q``. Returns, and does not raise, what is wrong with the uncertainty of a column."""
    if q.values:
        failed: Rejected | None = None
        for numbers in anchors.lines(q.anchor_id, q.source_text):
            try:
                for v in q.values:
                    _check_number(v, numbers, f"{q.name} value")
            except Rejected as exc:
                failed = failed or exc
            else:
                break
        else:
            assert failed is not None  # lines() gives at least one
            raise failed
    if q.value is not None:
        _check_number(q.value, anchors.numbers(q.anchor_id, q.source_text), q.name)
    unvouched = None
    if q.uncertainty and not any(_close(q.uncertainty, se) for se in _stated_se(q, claims)):
        try:
            here = anchors.numbers(q.anchor_id, q.source_text)
            _check_number(q.uncertainty, here, "uncertainty")
        except Rejected as exc:
            if q.kind != "data_column":
                raise
            unvouched = exc
    _unit(q.unit)
    return unvouched


def _with_values(q: LLMQuantity, anchors: _Anchors) -> LLMQuantity:
    """``q`` with the numbers of its table when the model named the column and left them out."""
    if q.kind != "data_column" or q.values:
        return q
    return q.model_copy(update={"values": anchors.column(q.anchor_id, q.source_text)})


def _compared(claims: list[Claim], output: LLMOutput) -> list[Claim]:
    """``claims`` with a percent error given to the result it belongs to.

    The model may call it ``percent_error``, a quantity of its own that nothing compares. Two of
    them, or one that carries the name of another result, stay as they are.
    """
    references = {q.name for q in output.quantities}
    known = {c.quantity for c in output.claims if c.stat != "percent_error"}
    known |= {q.name for q in output.quantities if q.kind != "derived"}
    lone = [c for c in claims if c.stat == "percent_error" and c.quantity not in known]
    compared = {s.quantity for s in output.statements if s.reference}
    measured = {
        c.quantity
        for c in claims
        if c.stat in ("value", "mean")
        and (f"{c.quantity}_ref" in references or c.quantity in compared)
    }
    if len(measured) != 1 or len({c.value for c in lone}) != 1:
        return claims
    return [c.model_copy(update={"quantity": min(measured)}) if c in lone else c for c in claims]


def _claim(c: Claim, anchors: _Anchors) -> Claim:
    c = anchors.placed(c)
    numbers = anchors.read(c.anchor_id, c.source_text, anchors.unsettled)
    found = _check_number(c.value, numbers, f"{c.quantity} {c.stat}")
    if not any(n.decimals == c.decimals for n in found):
        # 6 × 10^-3 has three decimals, whatever the model counted in the mantissa: with 0 the
        # engine cannot tell it from 2 × 10^-3. The prompt asks for the digits written after
        # the separator, so that count tells which number is the claim's when the quote holds
        # its value twice (C teori = 6,0 × 10^-3 F, C ukur = 6 × 10^-3 F).
        scientific = [n for n in found if n.scientific]
        mine = [n for n in scientific if n.mantissa_decimals == c.decimals] or scientific
        places = sorted({n.decimals for n in mine})
        if not places:
            raise Rejected("number", f"decimals {c.decimals} do not match the text")
        if len(places) > 1:
            counts = " and ".join(map(str, places))
            raise Rejected("ambiguous_number", f"{c.value} is written to {counts} decimals")
        # With 0 for 2,70 × 10^3 (-1, rounded to the tens) the engine reads the place from the
        # text itself (Claim.place).
        c = c.model_copy(update={"decimals": min(max(places[0], 0), MAX_DECIMALS)})
    if c.uncertainty:
        _check_number(c.uncertainty, numbers, "uncertainty")
    _unit(c.unit)
    return c


def _uncertainty_only(c: Claim, anchors: _Anchors) -> bool:
    """Whether the report writes the number of ``c`` behind a ± and nowhere else in the quote."""
    numbers = anchors.read(c.anchor_id, c.source_text, anchors.unsettled)
    return all(n.uncertainty for n in numbers if n.says(c.value))


def validate(doc: DocumentModel, output: LLMOutput) -> tuple[ClaimGraph, list[RejectedItem]]:
    """Split the LLM output into a claim graph and the items that failed a validator."""
    output = _usable_names(output)
    anchors = _Anchors(doc)
    rejected: list[RejectedItem] = []

    def reject(kind: ItemKind, item: BaseModel, exc: Rejected) -> None:
        rejected.append(
            RejectedItem(kind=kind, reason=exc.reason, detail=exc.detail, item=_dump(item))
        )

    # Claims go first: a column may take its uncertainty from its own SE claim.
    claims = []
    columns = {q.name for q in output.quantities if q.kind == "data_column"}
    for raw_c in output.claims:
        try:
            c = _claim(_model(Claim, raw_c), anchors)
        except Rejected as exc:
            reject("claim", raw_c, exc)
            continue
        # "The power is read to ±5 W" does not say that the power is 5 W.
        if c.quantity in columns and c.stat in ("value", "mean") and _uncertainty_only(c, anchors):
            continue
        claims.append(c)
    claims = _compared(claims, output)

    quantities: list[Quantity] = []
    for raw_q in output.quantities:
        try:
            q = _model(Quantity, _with_values(raw_q, anchors))
            if any(q.name == other.name for other in quantities):
                raise Rejected("duplicate", f"quantity {q.name!r} defined twice")
            q = anchors.placed(q)
            unvouched = _quantity(q, anchors, claims)
            if unvouched:
                # The values are written in the table, so the column stays for the formulas that
                # use it: the engine skips one propagation check, not every check of the result.
                detail = f"{unvouched.detail}; {q.name} is kept without it"
                reject("quantity", raw_q, Rejected(unvouched.reason, detail))
                q = q.model_copy(update={"uncertainty": None})
            quantities.append(q)
        except Rejected as exc:
            reject("quantity", raw_q, exc)

    parsed: list[tuple[Formula, set[str]]] = []
    for raw_f in output.formulas:
        raw_f = raw_f.model_copy(update={"expr": _BARE_CALL.sub(r"\1(\2)", raw_f.expr)})
        try:
            f = anchors.placed(_model(Formula, raw_f))
            try:
                names = {s.name for s in parse(f.expr).free_symbols}
            except ExprError as exc:
                raise Rejected("formula", str(exc)) from None
            parsed.append((f, names))
        except Rejected as exc:
            reject("formula", raw_f, exc)
    defined = {q.name for q in quantities} | {f.target for f, _ in parsed}
    formulas = []
    for f, names in parsed:
        missing = sorted(names - defined)
        if missing:
            reject("formula", f, Rejected("formula", f"undefined: {', '.join(missing)}"))
        else:
            formulas.append(f)

    statements = []
    for raw_s in output.statements:
        try:
            s = anchors.placed(_model(Statement, raw_s))
            line = " ".join(anchors.texts[s.anchor_id]).strip()
            if s.kind == "percent_error_only" and _ONLY_A_PERCENT.fullmatch(line):
                continue
            statements.append(s)
        except Rejected as exc:
            reject("statement", raw_s, exc)

    recomputations: list[Recomputation] = []
    if output.table_formulas or output.recomputations:
        written = anchors.written()
        taken, noted = set[tuple[float, str]](), set[tuple[float, str]]()
        measured = Measured(anchors)
        named = [f for f in output.table_formulas if f.cell.partition(":r")[0] in anchors.tables]
        sheets = {t.id: anchors.sheet(t) for t in anchors.tables.values()} if named else {}
        tried = 0
        for ways in lines(named[:MAX_FORMULAS], sheets):
            tried += sum(map(len, ways))
            if len(recomputations) >= MAX_RECOMPUTATIONS or tried > MAX_TRIED:
                break
            filled = filter(None, (_line(cells, written) for cells in ways))
            computed = max(filled, key=_score, default=[])
            fits = fitting(measured.line(computed))
            # A cell that another formula gave before is not taken again.
            places = {(r.value, r.anchor_id) for r in computed}
            recomputations += [r for r in fits if (r.value, r.anchor_id) not in taken]
            if fits:
                taken |= places
            elif places - taken - noted:  # not checked, and the user should know, once
                reject("formula", *_misfit(computed))
                noted |= places
        for raw_r in output.recomputations[:MAX_RECOMPUTATIONS]:
            one = _recomputation(raw_r, anchors, written, taken)
            if one and (one := measured.settled(one)):
                recomputations.append(one)
                taken.add((one.value, one.anchor_id))

    graph = ClaimGraph(
        quantities=quantities,
        formulas=formulas,
        claims=claims,
        statements=statements,
        recomputations=recomputations[:MAX_RECOMPUTATIONS],
    )
    rejected = _left_out(rejected, graph)
    kinds = get_args(ItemKind)
    rejected.sort(key=lambda r: kinds.index(r.kind))  # stable: listed in the order of the graph
    return graph, rejected


def _dump(item: BaseModel) -> dict[str, Any]:
    return item.model_dump(mode="json")
