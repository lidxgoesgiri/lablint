"""A: numerical consistency. A-01 descriptive statistics, A-02 derived values."""

import math
from typing import Any

import numpy as np

from lablint.engine import fingerprints as fp
from lablint.engine.checks import (
    compare_step,
    derived_claims,
    derived_expected,
    formula_steps,
    make_flag,
    reported,
)
from lablint.engine.context import Context, Derivation, conversion, dimensional, incompatible
from lablint.engine.expr import ExprError
from lablint.engine.flag import Flag, Reading
from lablint.engine.graph import Claim, Quantity
from lablint.engine.rounding import consistent, decimals_of, round_decimals

DESCRIPTIVE = {"mean", "value", "sd", "se", "n"}


def run(ctx: Context) -> list[Flag]:
    flags = []
    for claim in ctx.graph.claims:
        q = ctx.quantities.get(claim.quantity)
        if (
            q
            and q.kind == "data_column"
            and claim.stat in DESCRIPTIVE
            and not (ctx.computed_column(q.name) and _quotes_a_cell(claim, q))
        ):
            flags += _descriptive(ctx, claim, q)
    for claim, der in derived_claims(ctx):
        if der.dims_error is None and not der.unit_slip(claim):
            flags += _derived(ctx, claim, der)
    for q in ctx.graph.quantities:
        if ctx.computed_column(q.name):
            flags += _cells(ctx, q)
    return flags


def _quotes_a_cell(claim: Claim, q: Quantity) -> bool:
    factor = conversion(q.unit, claim.unit) if q.unit and claim.unit else 1.0
    return claim.stat == "value" and any(
        consistent(claim.value, v * (factor or 1.0), claim.place) for v in q.values or []
    )


def _descriptive(ctx: Context, claim: Claim, q: Quantity) -> list[Flag]:
    if incompatible(q.unit, claim.unit):
        return []  # reported as D-01
    values = np.asarray(q.values, dtype=float)
    n = values.size
    stat = "mean" if claim.stat == "value" else claim.stat
    unit = claim.unit or q.unit
    if stat == "n":
        if claim.value == n:
            ctx.confirmed.add((claim.value, claim.anchor_id))
            return []
        correct, factor, candidates = float(n), 1.0, []
    else:
        if stat in ("sd", "se") and n < 2:
            return []
        sd = float(np.std(values, ddof=1)) if n > 1 else 0.0
        factor = (conversion(q.unit, claim.unit) if claim.unit and q.unit else None) or 1.0
        correct = {"mean": float(np.mean(values)), "sd": sd, "se": sd / np.sqrt(n)}[stat] * factor
        if consistent(claim.value, correct, claim.place):
            ctx.confirmed.add((claim.value, claim.anchor_id))
            return []
        candidates = fp.scaled(correct, dimensional(unit)) + fp.descriptive(stat, values, factor)
    trace: list[dict[str, Any]] = [
        {"step": "data", "quantity": q.name, "n": n, "unit": q.unit},
        {
            "step": "statistic",
            "stat": stat,
            **({"ddof": 1} if stat in ("sd", "se") else {}),
            "result": fp.sig(correct),
            "unit": unit,
        },
        compare_step(claim.value, correct, claim.place),
    ]
    return [
        make_flag(
            "A-01",
            "error",
            claim,
            quantity=claim.quantity,
            reported=reported(claim),
            expected=Reading(value=float(round_decimals(correct, claim.place)), unit=unit),
            trace=trace,
            decision=fp.decide(claim.value, claim.place, candidates),
            key=(claim.stat,),
        )
    ]


def _derived(ctx: Context, claim: Claim, der: Derivation) -> list[Flag]:
    if der.agrees(claim):
        ctx.confirmed.add((claim.value, claim.anchor_id))
        return []
    decision = fp.decide(
        claim.value, claim.place, fp.derived_value(ctx, der, dimensional(der.unit))
    )
    trace = [
        *formula_steps(ctx, der),
        {"step": "evaluate", "result": fp.sig(der.value), "unit": der.unit},
        compare_step(claim.value, der.value, claim.place),
    ]
    return [
        make_flag(
            "A-02",
            "error",
            claim,
            quantity=claim.quantity,
            reported=reported(claim),
            expected=derived_expected(ctx, der, claim),
            trace=trace,
            decision=decision,
        )
    ]


def _rounding(der: Derivation, row: dict[str, float], value: float, place: int) -> float:
    """How far a cell may be from ``value`` because it and the inputs beside it are rounded."""
    slack = 0.5 * 10.0**-place + 0.01 * abs(value)
    for name, column in der.columns.items():
        x = row[name]
        if len(f"{abs(x):.12g}".replace(".", "").strip("0")) < 2:
            continue  # a round setting such as 0.4 m: its missing zeros are not a rounding
        half = 0.5 * 10.0 ** -max(map(decimals_of, column))
        slack += abs(der.at({**row, name: x + half}) - value)
    return slack


def _cells(ctx: Context, q: Quantity) -> list[Flag]:
    """Cells of a computed column that the formula does not give from their own row.

    Only a formula that fits at least half of the rows says anything about the others: one that
    fits none was read wrong, or uses an input the table does not show.
    """
    der, cells = ctx.derivation(q.name, q.unit), q.values or []
    if der is None or der.dims_error or len(der.rows) != len(cells):
        return []
    if any(ctx.quantities[n].anchor_id != q.anchor_id for n in der.columns):
        return []
    place = max(map(decimals_of, cells))
    fits, wrong = 0, []
    for n, (row, cell, value) in enumerate(
        zip(der.rows, cells, der.row_values(), strict=True), start=1
    ):
        try:
            slack = _rounding(der, row, value, place) if value is not None else math.inf
        except ExprError:
            continue
        if value is None:
            continue
        off = abs(cell - value)
        fits += off <= slack
        if off > 2 * slack:
            wrong.append((n, row, cell, value))
    if fits < 2 or fits < len(cells) / 2:
        return []
    return [
        make_flag(
            "A-02",
            "error",
            q,
            quantity=q.name,
            reported=Reading(value=cell, unit=q.unit),
            expected=Reading(value=float(round_decimals(value, place)), unit=q.unit),
            trace=[
                {"step": "formula", "target": der.target, "expr": ctx.formula_text[der.target]},
                {"step": "row", "n": n, **{k: [row[k], der.units[k]] for k in row}},
                {"step": "evaluate", "result": fp.sig(value), "unit": der.unit},
            ],
            key=("row", n),
            variant="row",
        )
        for n, row, cell, value in wrong
    ]
