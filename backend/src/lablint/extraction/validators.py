"""Validators run after extraction, in order: schema, anchor, numbers, formula, unit (PRD 11.3).

An item that fails any step is moved to ``rejected_items`` and never reaches the engine. The
anchor and number checks are the main defence against hallucination and prompt injection: the
LLM cannot add a number that is not written in the document at the anchor it points to.
"""

import math
import re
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
# A number such as 9,81, -0.5, 1.250.000, 1,2 × 10^-3 or 6.02e23. The 2 of m/s^2 is not.
_NUMBER = re.compile(
    r"(?<![\w.,^])(?<!\^[-−])(?P<sign>[-−]?)(?P<digits>\d+(?:[.,]\d+)*)"
    r"(?:\s*(?:[eE]|[×x·*]\s*10\s*\^)\s*(?P<exp>[-−+]?\d+))?"
)


@dataclass(frozen=True)
class Number:
    value: float
    decimals: int
    ambiguous: bool  # 1.250 in an English report, or in a table that mixes both styles
    scientific: bool


class Rejected(Exception):
    def __init__(self, reason: RejectReason, detail: str) -> None:
        super().__init__(detail)
        self.reason, self.detail = reason, detail


def _collapse(text: str) -> str:
    return " ".join(text.split())


def _prep(text: str) -> str:
    # 10⁻³ becomes 10^-3, so the exponent cannot run into the digits before it.
    return _SUPERSCRIPT_RUN.sub(lambda m: "^" + m[0].translate(_SUPERSCRIPT), text)


def _mixed(texts: list[str]) -> bool:
    """True when the texts use both 9,81 and 9.81 styles, as a table pasted from two sources."""
    styles = {
        number_style(m["digits"])
        for t in texts
        for m in _NUMBER.finditer(_prep(t))
        if "." in m["digits"] or "," in m["digits"]
    }
    return {"id", "en"} <= styles


def read_numbers(text: str, locale: Locale, *, mixed: bool = False) -> list[Number]:
    """Every number written in ``text``, read with the document's decimal style."""
    numbers = []
    for m in _NUMBER.finditer(_prep(text)):
        digits = m["digits"]
        exp = int(m["exp"].replace("−", "-")) if m["exp"] else 0
        if abs(exp) > 300:
            continue
        styles: list[Locale] = [locale]
        ambiguous = False
        if "." in digits or "," in digits:
            style = number_style(digits)
            if style is not None:
                styles = [style]
            elif len(re.split(r"[.,]", digits)) > 2:
                continue  # a date or version such as 29.11.2026
            elif locale == "en" or mixed:
                # Offer both readings, so 1250 and 1.25 are both flagged, not silently dropped.
                ambiguous, styles = True, ["en", "id"]
        for style in styles:
            decimal_sep, group_sep = (",", ".") if style == "id" else (".", ",")
            whole, _, frac = digits.replace(group_sep, "").partition(decimal_sep)
            value = float(f"{whole}.{frac or 0}") * 10.0**exp
            sign = -1 if m["sign"] else 1
            numbers.append(Number(sign * value, len(frac), ambiguous, bool(m["exp"])))
    return numbers


def _close(a: float, b: float) -> bool:
    return math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-12)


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

    def check(self, anchor_id: str, source_text: str) -> None:
        texts = self.texts.get(anchor_id)
        if texts is None:
            raise Rejected("anchor", f"unknown anchor_id {anchor_id!r}")
        needle = _collapse(source_text)
        if not needle or not any(needle in _collapse(t) for t in texts):
            raise Rejected("anchor", f"source_text not found at {anchor_id!r}")

    def numbers(self, anchor_id: str) -> list[Number]:
        texts = self.texts[anchor_id]
        return [n for t in texts for n in read_numbers(t, self.locale, mixed=_mixed(texts))]

    def column_numbers(self, anchor_id: str, source_text: str) -> list[Number]:
        """Numbers of the table column whose header holds ``source_text``."""
        table = self.tables.get(anchor_id)
        if table is None:
            return self.numbers(anchor_id)
        needle = _collapse(source_text)
        mixed = _mixed(self.texts[anchor_id])
        for row in table.rows:
            for col, cell in enumerate(row):
                if needle in _collapse(cell.text):
                    cells = [r[col].text for r in table.rows if col < len(r)]
                    return [n for t in cells for n in read_numbers(t, self.locale, mixed=mixed)]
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


def _quantity(q: Quantity, anchors: _Anchors, claims: list[Claim]) -> None:
    anchors.check(q.anchor_id, q.source_text)
    if q.values:
        numbers = anchors.column_numbers(q.anchor_id, q.source_text)
        for v in q.values:
            _check_number(v, numbers, f"{q.name} value")
    if q.value is not None:
        _check_number(q.value, anchors.numbers(q.anchor_id), q.name)
    if q.uncertainty and not any(_close(q.uncertainty, se) for se in _stated_se(q, claims)):
        _check_number(q.uncertainty, anchors.numbers(q.anchor_id), "uncertainty")
    _unit(q.unit)


def _claim(c: Claim, anchors: _Anchors) -> None:
    anchors.check(c.anchor_id, c.source_text)
    numbers = read_numbers(c.source_text, anchors.locale)
    found = _check_number(c.value, numbers, f"{c.quantity} {c.stat}")
    if not any(n.decimals == c.decimals or n.scientific for n in found):
        raise Rejected("number", f"decimals {c.decimals} do not match the text")
    if c.uncertainty:
        _check_number(c.uncertainty, numbers, "uncertainty")
    _unit(c.unit)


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
            c = _model(Claim, raw_c)
            _claim(c, anchors)
            claims.append(c)
        except Rejected as exc:
            reject("claim", raw_c, exc)

    quantities: list[Quantity] = []
    for raw_q in output.quantities:
        try:
            q = _model(Quantity, raw_q)
            if any(q.name == other.name for other in quantities):
                raise Rejected("duplicate", f"quantity {q.name!r} defined twice")
            _quantity(q, anchors, claims)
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
