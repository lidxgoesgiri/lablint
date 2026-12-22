"""D: units and dimensions. D-01 dimension mismatch, D-02 units not converted.

D-01 asks for the number that the formula or the column gives, in any prefix. A number that is
neither belongs to another result, or the formula was misread, and then its unit proves nothing.
"""

from lablint.engine import fingerprints as fp
from lablint.engine.arithmetic import STATS
from lablint.engine.checks import (
    compare_step,
    derived_claims,
    derived_expected,
    formula_steps,
    make_flag,
    reported,
)
from lablint.engine.context import Context, incompatible, unit_or_none
from lablint.engine.expr import ExprError
from lablint.engine.flag import Flag
from lablint.engine.graph import Claim, Quantity
from lablint.engine.rounding import consistent


def _is_statistic(ctx: Context, claim: Claim, q: Quantity) -> bool:
    stat = "mean" if claim.stat == "value" else claim.stat
    try:
        value = STATS[stat](q.values or [])
    except ExprError:  # the SD of a single reading
        return False
    return consistent(claim.value, value, claim.place, ctx.hidden(stat, q.name))


def run(ctx: Context) -> list[Flag]:
    flags = []
    for claim, der in derived_claims(ctx):
        if der.dims_error:
            if not der.agrees(claim):
                continue
            flags.append(
                make_flag(
                    "D-01",
                    "error",
                    claim,
                    quantity=claim.quantity,
                    reported=reported(claim),
                    trace=[*formula_steps(ctx, der), {"step": "dimensions", **der.dims_error}],
                )
            )
        elif der.unit_slip(claim):
            assert der.naive is not None  # unit_slip() is False without it
            decision = fp.decide(
                claim.value,
                claim.place,
                [fp.Candidate("M-05", der.naive, {"cause": "input units not converted"})],
            )
            trace = [
                *formula_steps(ctx, der),
                {
                    "step": "evaluate",
                    "converted": fp.sig(der.value),
                    "unconverted": fp.sig(der.naive),
                    "unit": der.unit,
                },
                compare_step(claim.value, der.value, claim.place),
            ]
            flags.append(
                make_flag(
                    "D-02",
                    "error",
                    claim,
                    quantity=claim.quantity,
                    reported=reported(claim),
                    expected=derived_expected(ctx, der, claim),
                    trace=trace,
                    decision=decision,
                )
            )
    # a statistic of a column reported in a unit of another dimension
    for claim in ctx.graph.claims:
        q = ctx.quantities.get(claim.quantity)
        if (
            claim.quantity in ctx.formulas
            or not q
            or q.kind != "data_column"
            or claim.stat not in ("mean", "value", "sd", "se")
        ):
            continue
        if incompatible(q.unit, claim.unit) and _is_statistic(ctx, claim, q):
            src, dst = unit_or_none(q.unit), unit_or_none(claim.unit)
            assert src is not None and dst is not None  # incompatible() parsed both
            flags.append(
                make_flag(
                    "D-01",
                    "error",
                    claim,
                    quantity=claim.quantity,
                    reported=reported(claim),
                    trace=[
                        {
                            "step": "dimensions",
                            "formula": str(src.dimensionality),
                            "claim": str(dst.dimensionality),
                            "column": q.name,
                        }
                    ],
                )
            )
    return flags
