"""A: numerical consistency. A-01 descriptive statistics, A-02 derived values."""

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
from lablint.engine.flag import Flag, Reading
from lablint.engine.graph import Claim, Quantity
from lablint.engine.rounding import consistent, round_decimals

DESCRIPTIVE = {"mean", "value", "sd", "se", "n"}


def run(ctx: Context) -> list[Flag]:
    flags = []
    for claim in ctx.graph.claims:
        q = ctx.quantities.get(claim.quantity)
        if (
            claim.quantity not in ctx.formulas
            and q
            and q.kind == "data_column"
            and claim.stat in DESCRIPTIVE
        ):
            flags += _descriptive(ctx, claim, q)
    for claim, der in derived_claims(ctx):
        if der.dims_error is None and not der.unit_slip(claim):
            flags += _derived(ctx, claim, der)
    return flags


def _descriptive(ctx: Context, claim: Claim, q: Quantity) -> list[Flag]:
    if incompatible(q.unit, claim.unit):
        return []  # reported as D-01
    values = np.asarray(q.values, dtype=float)
    n = values.size
    stat = "mean" if claim.stat == "value" else claim.stat
    unit = claim.unit or q.unit
    if stat == "n":
        if claim.value == n:
            return []
        correct, factor, candidates = float(n), 1.0, []
    else:
        if stat in ("sd", "se") and n < 2:
            return []
        sd = float(np.std(values, ddof=1)) if n > 1 else 0.0
        factor = (conversion(q.unit, claim.unit) if claim.unit and q.unit else None) or 1.0
        correct = {"mean": float(np.mean(values)), "sd": sd, "se": sd / np.sqrt(n)}[stat] * factor
        if consistent(claim.value, correct, claim.decimals):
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
        compare_step(claim.value, correct, claim.decimals),
    ]
    return [
        make_flag(
            "A-01",
            "error",
            claim,
            quantity=claim.quantity,
            reported=reported(claim),
            expected=Reading(value=float(round_decimals(correct, claim.decimals)), unit=unit),
            trace=trace,
            decision=fp.decide(claim.value, claim.decimals, candidates),
            key=(claim.stat,),
        )
    ]


def _derived(ctx: Context, claim: Claim, der: Derivation) -> list[Flag]:
    if consistent(claim.value, der.value, claim.decimals):
        return []
    decision = fp.decide(
        claim.value, claim.decimals, fp.derived_value(ctx, der, dimensional(der.unit))
    )
    trace = [
        *formula_steps(ctx, der),
        {"step": "evaluate", "result": fp.sig(der.value), "unit": der.unit},
        compare_step(claim.value, der.value, claim.decimals),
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
