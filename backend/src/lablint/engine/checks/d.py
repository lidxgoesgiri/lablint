"""D: units and dimensions. D-01 dimension mismatch, D-02 units not converted."""

from lablint.engine import fingerprints as fp
from lablint.engine.checks import compare_step, derived_claims, derived_expected, formula_steps, make_flag, reported
from lablint.engine.context import Context, unit_or_none


def run(ctx: Context) -> list:
    flags = []
    for claim, der in derived_claims(ctx):
        if der.dims_error:
            flags.append(make_flag("D-01", "error", claim, quantity=claim.quantity, reported=reported(claim),
                                   trace=[*formula_steps(ctx, der), {"step": "dimensions", **der.dims_error}]))
        elif der.unit_slip(claim):
            decision = fp.decide(claim.value, claim.decimals,
                                 [fp.Candidate("M-05", der.naive, {"cause": "input units not converted"})])
            trace = [*formula_steps(ctx, der),
                     {"step": "evaluate", "converted": fp.sig(der.value), "unconverted": fp.sig(der.naive),
                      "unit": der.unit},
                     compare_step(claim.value, der.value, claim.decimals)]
            flags.append(make_flag("D-02", "error", claim, quantity=claim.quantity, reported=reported(claim),
                                   expected=derived_expected(ctx, der, claim), trace=trace, decision=decision))
    for claim in ctx.graph.claims:  # a statistic of a column reported in a unit of another dimension
        q = ctx.quantities.get(claim.quantity)
        if claim.quantity in ctx.formulas or not q or q.kind != "data_column" or claim.stat not in ("mean", "value", "sd", "se"):
            continue
        src, dst = unit_or_none(q.unit), unit_or_none(claim.unit)
        if src is not None and dst is not None and src.dimensionality != dst.dimensionality:
            flags.append(make_flag("D-01", "error", claim, quantity=claim.quantity, reported=reported(claim),
                                   trace=[{"step": "dimensions", "formula": str(src.dimensionality),
                                           "claim": str(dst.dimensionality), "column": q.name}]))
    return flags
