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
    other_estimate,
    reported,
)
from lablint.engine.context import Context, Derivation, conversion, dimensional, incompatible
from lablint.engine.expr import ExprError
from lablint.engine.flag import Flag, Reading
from lablint.engine.graph import Claim, Quantity
from lablint.engine.rounding import MARGIN, consistent, decimals_of, is_round, round_decimals

DESCRIPTIVE = {"mean", "value", "sd", "se", "n"}


def run(ctx: Context) -> list[Flag]:
    flags = []
    for claim in ctx.graph.claims:
        q = ctx.quantities.get(claim.quantity)
        if (
            q
            and q.kind == "data_column"
            and claim.stat in DESCRIPTIVE
            and not claim.of_line
            and not _quotes_a_cell(claim, q)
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
            ctx.confirm(claim, n)
            return []
        if claim.value in values:
            return []  # a column of counts: this one is of the samples behind one row
        correct, factor, candidates = float(n), 1.0, []
    else:
        if stat in ("sd", "se") and n < 2:
            return []
        sd = float(np.std(values, ddof=1)) if n > 1 else 0.0
        factor = (conversion(q.unit, claim.unit) if claim.unit and q.unit else None) or 1.0
        correct = {"mean": float(np.mean(values)), "sd": sd, "se": sd / np.sqrt(n)}[stat] * factor
        if consistent(claim.value, correct, claim.place, ctx.hidden(stat, q.name) * factor):
            ctx.confirm(claim, correct)
            return []
        total, reach = float(np.sum(values)) * factor, n * ctx.hidden("mean", q.name) * factor
        if claim.stat == "value" and consistent(claim.value, total, claim.place, reach):
            ctx.confirm(claim, total)
            return []
        if stat in ("sd", "se") and other_estimate(claim.source_text):
            return []
        if any(
            (c.quantity, c.stat, c.unit) == (claim.quantity, claim.stat, claim.unit)
            and not consistent(c.value, claim.value, min(c.place, claim.place))
            and not consistent(c.value, correct, c.place)
            for c in ctx.graph.claims
        ):
            return []  # several different numbers: each is the statistic of a part of the column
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
        if not der.any_prefix:
            ctx.confirm(claim, der.value)
        return []
    decision = fp.decide(
        claim.value, claim.place, fp.derived_value(ctx, der, dimensional(der.unit))
    )
    if not decision.fingerprint.code and abs(claim.value - der.value) <= MARGIN * abs(der.value):
        return []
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
        if is_round(x):
            continue
        half = 0.5 * 10.0 ** -max(map(decimals_of, column))
        slack += abs(der.at({**row, name: x + half}) - value)
    return slack


def _misfits(
    der: Derivation, cells: list[float], place: int
) -> tuple[int, list[tuple[int, dict[str, float], float, float]]]:
    """How many cells the formula gives from their own row, and row, inputs, cell and value of
    those it does not."""
    fits, wrong = 0, []
    for n, (row, cell, value) in enumerate(
        zip(der.rows, cells, der.row_values(), strict=True), start=1
    ):
        if value is None:
            continue
        try:
            slack = _rounding(der, row, value, place)
        except ExprError:
            continue
        fits += abs(cell - value) <= slack
        if abs(cell - value) > 2 * slack:
            wrong.append((n, row, cell, value))
    return fits, wrong


def _other_setting(wrong: list[tuple[int, dict[str, float], float, float]]) -> bool:
    """Several rows are off by one factor: they were taken at a setting that the reading missed.

    A power of ten is a slip of the unit, in however many rows.
    """
    factors = sorted(cell / value if value else 0.0 for _, _, cell, value in wrong)
    if len(factors) < 2 or factors[0] <= 0 or factors[-1] / factors[0] > 1.01:
        return False
    power = math.log10(factors[0])
    return abs(power - round(power)) > 0.005


def _cells(ctx: Context, q: Quantity) -> list[Flag]:
    """Cells of a computed column that the formula does not give from their own row.

    Only a formula that fits at least half of the rows says anything about the others: one that
    fits none was read wrong, or uses an input the table does not show.
    """
    cells = q.values or []
    place = max(map(decimals_of, cells))
    readings = [
        (*_misfits(der, cells, place), der)
        for der in ctx.readings(q.name, q.unit)
        if not der.dims_error
        and len(der.rows) == len(cells)
        and all(ctx.quantities[n].anchor_id == q.anchor_id for n in der.columns)
    ]
    fits, wrong, der = max(readings, key=lambda r: r[0], default=(0, [], None))
    if der is None or fits < 2 or fits < len(cells) / 2 or _other_setting(wrong):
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
