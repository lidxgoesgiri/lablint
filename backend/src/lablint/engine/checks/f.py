"""F-01: linear regression, recomputed from the two columns."""

import math
from collections.abc import Callable, Iterator, Sequence
from contextlib import suppress

from lablint.engine import fingerprints as fp
from lablint.engine.checks import expected, make_flag, reported
from lablint.engine.context import Context, conversion, dimensional, incompatible, unit_or_none
from lablint.engine.flag import Flag
from lablint.engine.graph import Claim
from lablint.engine.regression import Fit, fit
from lablint.engine.rounding import consistent, written
from lablint.engine.units import Unit, ureg

STATS = ("slope", "intercept", "r2")


def _unit_of(ctx: Context, claim: Claim) -> Unit | None:
    """Unit of slope (y/x), intercept (y) or r² (none) from the columns."""
    assert claim.x and claim.y  # run() only calls this for claims with both axes
    ux, uy = (unit_or_none(ctx.quantities[n].unit) for n in (claim.x, claim.y))
    if claim.stat == "r2" or uy is None:
        return None
    return uy if claim.stat == "intercept" else (uy / ux if ux is not None else None)


def _turned(claim: Claim) -> Claim:
    return claim.model_copy(update={"x": claim.y, "y": claim.x})


def _swapped(ctx: Context, line: list[Claim]) -> bool:
    """Whether the unit of the slope only fits with x and y exchanged: s²/m is T² over L."""
    return any(
        c.stat == "slope"
        and conversion(_unit_of(ctx, c), c.unit) is None
        and conversion(_unit_of(ctx, _turned(c)), c.unit) is not None
        for c in line
    )


def _factor(ctx: Context, claim: Claim) -> float:
    """From the units of the columns to the one the report gives the number in."""
    if claim.stat == "r2":
        return 100.0 if unit_or_none(claim.unit) == ureg.percent else 1.0
    return (conversion(_unit_of(ctx, claim), claim.unit) if claim.unit else None) or 1.0


def _other_axes(x: Sequence[float], y: Sequence[float]) -> Iterator[Fit]:
    """The lines through the points on the axes that reports use to straighten a curve.

    One axis is changed, as in T² against L or ln V against t, or both are in the same way, as in
    log F against log t.
    """
    changes: list[Callable[[float], float]] = [
        lambda v: v * v,
        math.sqrt,
        lambda v: 1 / v,
        math.log,
        math.log10,
    ]
    for change in changes:
        for on_x, on_y in ((change, float), (float, change), (change, change)):
            with suppress(ValueError, ZeroDivisionError):
                yield fit([on_x(v) for v in x], [on_y(v) for v in y])


def _of_other_numbers(
    ctx: Context, line: list[Claim], x: Sequence[float], y: Sequence[float]
) -> bool:
    """Whether the report fits other numbers than these columns: the weight and not the mass."""
    if any(incompatible(_unit_of(ctx, c), c.unit) for c in line):
        return True
    if any(c.stat == "slope" and conversion(_unit_of(ctx, c), c.unit) for c in line):
        return False
    return any(
        all(consistent(c.value, getattr(other, c.stat) * _factor(ctx, c), c.place) for c in line)
        for other in _other_axes(x, y)
    )


def run(ctx: Context) -> list[Flag]:
    flags = []
    for claim in ctx.graph.claims:
        if claim.stat not in STATS or not (claim.x and claim.y):
            continue
        qx, qy = ctx.quantities.get(claim.x), ctx.quantities.get(claim.y)
        if not (qx and qy and qx.values and qy.values):
            continue
        axes = claim.x, claim.y
        line = [c for c in ctx.graph.claims if c.stat in STATS and (c.x, c.y) == axes]
        if _swapped(ctx, line):
            claim, qx, qy = _turned(claim), qy, qx
            line = [_turned(c) for c in line]
        assert claim.x and claim.y and qx.values and qy.values
        try:
            result = fit(qx.values, qy.values, qy.uncertainty or None)
            # With an uncertainty on y a report may still quote the standard error from the
            # scatter of the points, as a spreadsheet gives it. Either one is accepted.
            scatter = fit(qx.values, qy.values) if result.method == "weighted" else result
        except ValueError:
            continue
        factor = _factor(ctx, claim)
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
        if _of_other_numbers(ctx, line, qx.values, qy.values):
            continue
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
