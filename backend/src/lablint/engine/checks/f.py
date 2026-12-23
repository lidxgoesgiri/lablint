"""F-01: linear regression, recomputed from the two columns."""

from lablint.engine import fingerprints as fp
from lablint.engine.checks import expected, make_flag, reported
from lablint.engine.context import Context, conversion, dimensional, incompatible, unit_or_none
from lablint.engine.flag import Flag
from lablint.engine.graph import Claim
from lablint.engine.regression import fit
from lablint.engine.rounding import consistent, written
from lablint.engine.units import Unit, ureg


def _unit_of(ctx: Context, claim: Claim) -> Unit | None:
    """Unit of slope (y/x), intercept (y) or r² (none) from the columns."""
    assert claim.x and claim.y  # run() only calls this for claims with both axes
    ux, uy = (unit_or_none(ctx.quantities[n].unit) for n in (claim.x, claim.y))
    if claim.stat == "r2" or uy is None:
        return None
    return uy if claim.stat == "intercept" else (uy / ux if ux is not None else None)


def _right_axes(ctx: Context, claim: Claim) -> Claim:
    """``claim`` with x and y exchanged when only that fits its unit: s²/m is T² over L."""
    turned = claim.model_copy(update={"x": claim.y, "y": claim.x})
    units = [_unit_of(ctx, c) for c in (claim, turned)]
    if claim.stat == "slope" and claim.unit and None not in units:
        fits = [conversion(u, claim.unit) is not None for u in units]
        if fits == [False, True]:
            return turned
    return claim


def run(ctx: Context) -> list[Flag]:
    flags = []
    for claim in ctx.graph.claims:
        if claim.stat not in ("slope", "intercept", "r2") or not (claim.x and claim.y):
            continue
        if claim.x in ctx.quantities and claim.y in ctx.quantities:
            claim = _right_axes(ctx, claim)
        assert claim.x and claim.y
        qx, qy = ctx.quantities.get(claim.x), ctx.quantities.get(claim.y)
        if not (qx and qy and qx.values and qy.values):
            continue
        try:
            result = fit(qx.values, qy.values, qy.uncertainty or None)
            # With an uncertainty on y a report may still quote the standard error from the
            # scatter of the points, as a spreadsheet gives it. Either one is accepted.
            scatter = fit(qx.values, qy.values) if result.method == "weighted" else result
        except ValueError:
            continue
        factor = (conversion(_unit_of(ctx, claim), claim.unit) if claim.unit else None) or 1.0
        if claim.stat == "r2" and unit_or_none(claim.unit) == ureg.percent:
            factor = 100.0
        value, u, u_scatter = {
            "slope": (result.slope, result.slope_u, scatter.slope_u),
            "intercept": (result.intercept, result.intercept_u, scatter.intercept_u),
            "r2": (result.r2, None, None),
        }[claim.stat]
        value, u = value * factor, (u * factor if u is not None else None)
        slack = ctx.hidden(claim.stat, claim.x, claim.y) * factor
        slack_u = ctx.hidden(f"{claim.stat}_u", claim.x, claim.y) * factor if u else 0.0
        value_ok = consistent(claim.value, value, claim.place, slack)
        if value_ok:
            ctx.confirm(claim, value)
        elif claim.stat == "slope":
            # Many labs fit a proportional law, such as F = k·x, through the origin.
            xs, ys = qx.values, qy.values
            origin = sum(a * b for a, b in zip(xs, ys, strict=True)) / sum(a * a for a in xs)
            if consistent(claim.value, origin * factor, claim.place):
                ctx.confirm(claim, origin * factor)
                continue
        u_ok = (
            claim.uncertainty is None
            or u is None
            or u_scatter is None
            or any(
                consistent(
                    claim.uncertainty,
                    each,
                    written(claim.uncertainty, claim.source_text).place,
                    slack_u,
                )
                for each in (u, u_scatter * factor)
            )
        )
        if value_ok and u_ok:
            continue
        if incompatible(_unit_of(ctx, claim), claim.unit):
            continue  # the report fitted another column, such as the weight and not the mass
        candidates = fp.regression(qx.values, qy.values, claim.stat) + fp.scaled(
            value, dimensional(claim.unit)
        )
        decision = (
            fp.unclassified() if value_ok else fp.decide(claim.value, claim.place, candidates)
        )
        trace = [
            {
                "step": "fit",
                "method": result.method,
                "x": claim.x,
                "y": claim.y,
                "n": len(qx.values),
                **({"sigma_y": qy.uncertainty} if result.method == "weighted" else {}),
            },
            {
                "step": "result",
                "stat": claim.stat,
                "value": fp.sig(value),
                "uncertainty": fp.sig(u) if u is not None else None,
                "unit": claim.unit,
            },
        ]
        flags.append(
            make_flag(
                "F-01",
                "error",
                claim,
                quantity=claim.quantity,
                reported=reported(claim),
                expected=expected(
                    value, u, claim.unit, ctx.profile.uncertainty_sig_figs, claim.place
                ),
                trace=trace,
                decision=decision,
                key=(claim.stat,),
                variant="uncertainty" if value_ok else None,
            )
        )
    return flags
