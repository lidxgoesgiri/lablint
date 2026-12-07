"""Validators run after extraction, in order: schema, anchor, numbers, formula, unit (PRD 11.3).

An item that fails any step is moved to ``rejected_items`` and never reaches the engine. The
anchor and number checks are the main defence against hallucination and prompt injection: the
LLM cannot add a number that is not written in the document at the anchor it points to.

One fault costs a number and not the item: a data column whose uncertainty fails is listed in
``rejected_items`` and stays in the graph without it.
"""

import math
import re
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any, get_args

from pydantic import BaseModel, ValidationError

from lablint.engine.expr import ExprError, parse
from lablint.engine.graph import Claim, ClaimGraph, Formula, Quantity, Statement
from lablint.engine.units import UnitError, parse_unit
from lablint.extraction.schema import ItemKind, LLMOutput, RejectedItem, RejectReason
from lablint.ingestion.document_model import DocumentModel, Locale, Table
from lablint.ingestion.locale_detect import number_style

_SUPERSCRIPT = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺", "0123456789-+")
_SUPERSCRIPT_RUN = re.compile("[⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺]+")
# (1,52 ± 0,03) × 10^-3 -> 1,52 × 10^-3 ± 0,03 × 10^-3 so both value and uncertainty keep the scale.
_GROUPED_SCI = re.compile(
    r"\(\s*(?P<a>[-−]?\d+(?:[.,]\d+)*)\s*(?P<pm>±|\+/-|\+-)\s*(?P<b>\d+(?:[.,]\d+)*)\s*\)"
    r"\s*(?P<pow>(?:[eE]|[×x·*]\s*10\s*\^)\s*[-−+]?\d+)"
)
# A number such as 9,81, -0.5, 1.250.000, 1,2 × 10^-3 or 6.02e23. The 2 of m/s^2 is not.
_NUMBER = re.compile(
    r"(?<![\w.,^])(?<!\^[-−])(?P<sign>[-−]?)(?P<digits>\d+(?:[.,]\d+)*)"
    r"(?:\s*(?:[eE]|[×x·*]\s*10\s*\^)\s*(?P<exp>[-−+]?\d+))?"
)
# The run pipeline gives the tables of the data files the IDs d1:t-1, d2:t-1 and so on.
_DATA_FILE = re.compile(r"d\d+:")


@dataclass(frozen=True)
class Number:
    value: float
    decimals: int  # of the value as written: 3 for 6 × 10^-3, -1 for 2,70 × 10^3
    ambiguous: bool  # 1.250 where neither the document nor the table settles the decimal style
    scientific: bool
    mantissa_decimals: int  # digits after the separator: 0 for 6 × 10^-3, 2 for 2,70 × 10^3


class Rejected(Exception):
    def __init__(self, reason: RejectReason, detail: str) -> None:
        super().__init__(detail)
        self.reason, self.detail = reason, detail


def _collapse(text: str) -> str:
    return " ".join(text.split())


def _prep(text: str) -> str:
    # 10⁻³ becomes 10^-3, so the exponent cannot run into the digits before it.
    normalized = _SUPERSCRIPT_RUN.sub(lambda m: "^" + m[0].translate(_SUPERSCRIPT), text)
    return _GROUPED_SCI.sub(
        lambda m: f"{m['a']} {m['pow']} {m['pm']} {m['b']} {m['pow']}", normalized
    )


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
    for m in _NUMBER.finditer(_prep(text)):
        digits = m["digits"]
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
            sign = -1 if m["sign"] else 1
            numbers.append(
                Number(sign * value, len(frac) - exp, ambiguous, bool(m["exp"]), len(frac))
            )
    return numbers


def _close(a: float, b: float) -> bool:
    return math.isclose(a, b, rel_tol=1e-9, abs_tol=0.0)


def _check_number(value: float, numbers: list[Number], what: str) -> list[Number]:
    found = [n for n in numbers if _close(value, n.value)]
    if not found:
        raise Rejected("number", f"{what} {value} is not written at the anchor")
    if all(n.ambiguous for n in found):
        raise Rejected("ambiguous_number", f"{what} {value} can be read two ways")
    return [n for n in found if not n.ambiguous]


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
        # In an Indonesian report 1.250 is 1250. In an English report it is 1.25 only when the
        # report shows decimal points and never a decimal comma; otherwise it stays ambiguous.
        # shortcut: a list such as "runs 1,2" counts as a decimal comma and keeps that report
        # ambiguous, tell lists from decimals when a real report trips over it.
        styles = _styles(t for texts in self.texts.values() for t in texts)
        self.unsettled = doc.locale == "en" and styles != {"en"}

    def check(self, anchor_id: str, source_text: str) -> None:
        texts = self.texts.get(anchor_id)
        if texts is None:
            raise Rejected("anchor", f"unknown anchor_id {anchor_id!r}")
        needle = _collapse(source_text)
        if not needle or not any(needle in _collapse(t) for t in texts):
            raise Rejected("anchor", f"source_text not found at {anchor_id!r}")

    def read(self, anchor_id: str, text: str, mixed: bool) -> list[Number]:
        """Numbers of ``text``, which is written at ``anchor_id``."""
        # Ingestion prints a number cell of a spreadsheet with a decimal point, whatever the
        # style of the report: 1.523 there is never 1523.
        # shortcut: applied to every cell of a data file, so a CSV or a text cell that groups
        # thousands (1.250 for 1250) is read as 1.25, have ingestion mark the cells it printed
        # from a number when a real file trips over it.
        data_file = _DATA_FILE.match(anchor_id) is not None
        return read_numbers(text, self.locale, mixed=mixed, decimal_point=data_file)

    def numbers(self, anchor_id: str) -> list[Number]:
        texts = self.texts[anchor_id]
        mixed = self.unsettled or _mixed(texts)
        return [n for t in texts for n in self.read(anchor_id, t, mixed)]

    def column_numbers(self, anchor_id: str, source_text: str) -> list[Number]:
        """Numbers of the table column whose header holds ``source_text``."""
        table = self.tables.get(anchor_id)
        if table is None:
            return self.numbers(anchor_id)
        needle = _collapse(source_text)
        mixed = self.unsettled or _mixed(self.texts[anchor_id])
        for row in table.rows:
            for col, cell in enumerate(row):
                if needle in _collapse(cell.text):
                    cells = [r[col].text for r in table.rows if col < len(r)]
                    return [n for t in cells for n in self.read(anchor_id, t, mixed)]
        return []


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
        if c.stat == "se" and c.quantity == q.name and _same_unit(c.unit, q.unit)
    ]


def _quantity(q: Quantity, anchors: _Anchors, claims: list[Claim]) -> Rejected | None:
    """Check ``q``. Returns, and does not raise, what is wrong with the uncertainty of a column."""
    anchors.check(q.anchor_id, q.source_text)
    if q.values:
        numbers = anchors.column_numbers(q.anchor_id, q.source_text)
        for v in q.values:
            _check_number(v, numbers, f"{q.name} value")
    if q.value is not None:
        _check_number(q.value, anchors.numbers(q.anchor_id), q.name)
    unvouched = None
    if q.uncertainty and not any(_close(q.uncertainty, se) for se in _stated_se(q, claims)):
        try:
            _check_number(q.uncertainty, anchors.numbers(q.anchor_id), "uncertainty")
        except Rejected as exc:
            if q.kind != "data_column":
                raise
            unvouched = exc
    _unit(q.unit)
    return unvouched


def _claim(c: Claim, anchors: _Anchors) -> Claim:
    anchors.check(c.anchor_id, c.source_text)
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
        # The claim graph takes 0 to 15. With 0 for 2,70 × 10^3 (-1, rounded to the tens) the
        # engine reads the place from the text itself (Claim.place).
        # shortcut: a count above 15 is kept at 15, values that small sit under the engine's
        # 1e-9 margin anyway, raise both when a report needs them.
        c = c.model_copy(update={"decimals": min(max(places[0], 0), 15)})
    if c.uncertainty:
        _check_number(c.uncertainty, numbers, "uncertainty")
    _unit(c.unit)
    return c


def validate(doc: DocumentModel, output: LLMOutput) -> tuple[ClaimGraph, list[RejectedItem]]:
    """Split the LLM output into a claim graph and the items that failed a validator."""
    anchors = _Anchors(doc)
    rejected: list[RejectedItem] = []

    def reject(kind: ItemKind, item: BaseModel, exc: Rejected) -> None:
        rejected.append(
            RejectedItem(kind=kind, reason=exc.reason, detail=exc.detail, item=_dump(item))
        )

    # Claims go first: a column may take its uncertainty from its own SE claim.
    claims = []
    for raw_c in output.claims:
        try:
            claims.append(_claim(_model(Claim, raw_c), anchors))
        except Rejected as exc:
            reject("claim", raw_c, exc)

    quantities: list[Quantity] = []
    for raw_q in output.quantities:
        try:
            q = _model(Quantity, raw_q)
            if any(q.name == other.name for other in quantities):
                raise Rejected("duplicate", f"quantity {q.name!r} defined twice")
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
        try:
            f = _model(Formula, raw_f)
            anchors.check(f.anchor_id, f.source_text)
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
            s = _model(Statement, raw_s)
            anchors.check(s.anchor_id, s.source_text)
            statements.append(s)
        except Rejected as exc:
            reject("statement", raw_s, exc)

    graph = ClaimGraph(
        quantities=quantities, formulas=formulas, claims=claims, statements=statements
    )
    kinds = get_args(ItemKind)
    rejected.sort(key=lambda r: kinds.index(r.kind))  # stable: listed in the order of the graph
    return graph, rejected


def _dump(item: BaseModel) -> dict[str, Any]:
    return item.model_dump(mode="json")
