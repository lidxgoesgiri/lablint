"""B: uncertainty propagation. B-01 wrong propagated uncertainty, B-02 uncertainty missing."""

from lablint.engine import fingerprints as fp
from lablint.engine.checks import (
    ASSUMPTION,
    derived_claims,
    derived_expected,
    formula_steps,
    make_flag,
    reported,
)
from lablint.engine.context import Context, dimensional
from lablint.engine.flag import Flag
from lablint.engine.rounding import consistent, round_sig, written


def run(ctx: Context) -> list[Flag]:
    flags = []
    method, rule = ctx.profile.propagation, ctx.profile.uncertainty_sig_figs
    for claim, der in derived_claims(ctx):
        if der.dims_error or der.varied or der.unit_slip(claim):
            continue  # varied: the uncertainty of an average over settings is the student's choice
        prop = der.recomputed(method)
        if claim.uncertainty is None:
            # A step such as t = √(2h/g) only leads to the result that carries the uncertainty.
            if any(der.raw_u.values()) and not ctx.is_step(claim.quantity):
                flags.append(
                    make_flag(
                        "B-02",
                        "warning",
                        claim,
                        quantity=claim.quantity,
                        reported=reported(claim),
                        expected=derived_expected(ctx, der, claim),
                        trace=formula_steps(ctx, der),
                    )
                )
            continue
        if prop is None or not prop.uncertainty:
            continue  # an input, or every input, has no stated uncertainty: δ cannot be verified
        place = written(claim.uncertainty, claim.source_text).place
        # Some courses round an uncertainty up: 0.053 becomes 0.06.
        if (
            consistent(claim.uncertainty, prop.uncertainty, place)
            or 0 <= claim.uncertainty - prop.uncertainty < 10.0**-place
        ):
            continue
        relative = prop.uncertainty / abs(prop.value) if prop.value else None
        trace = [
            *formula_steps(ctx, der),
            {
                "step": "relative_terms",
                **{
                    n: fp.sig(c / abs(prop.value)) if prop.value else None
                    for n, c in prop.contributions.items()
                },
            },
            {
                "step": "combine",
                "method": method,
                "relative": fp.sig(relative) if relative else None,
                "absolute": fp.sig(prop.uncertainty),
            },
            {"step": "round", "rule": rule, "result": str(round_sig(prop.uncertainty, rule))},
            ASSUMPTION,
        ]
        candidates = fp.derived_uncertainty(ctx, der, prop, dimensional(der.unit))
        flags.append(
            make_flag(
                "B-01",
                "error",
                claim,
                quantity=claim.quantity,
                reported=reported(claim),
                expected=derived_expected(ctx, der, claim),
                trace=trace,
                decision=fp.decide(claim.uncertainty, place, candidates),
            )
        )
    return flags
