"""G: conclusions compared with the data (G-01 to G-04, PRD 10.6)."""

import math
import re

from lablint.engine import fingerprints as fp
from lablint.engine.checks import compare_step, expected, make_flag, reported
from lablint.engine.compatibility import assess
from lablint.engine.context import Context, conversion, incompatible
from lablint.engine.flag import Flag, Reading
from lablint.engine.graph import Claim
from lablint.engine.rounding import consistent, round_decimals

# 93 % may be a share of a limit. Called an error, it is the ratio that was not subtracted.
_ERROR = re.compile(r"\berror|kesalahan|galat|ralat|deviati|deviasi", re.I)


def _reference(
    ctx: Context, quantity: str, name: str | None, unit: str | None
) -> tuple[str, float, float] | None:
    """Reference value and uncertainty, converted to the claim's unit when possible."""
    q = ctx.quantities.get(name) if name else ctx.quantities.get(f"{quantity}_ref")
    if q is None:
        return None
    if incompatible(q.unit, unit):
        der = ctx.derivation(quantity, unit)
        if not (der and der.dims_error):  # else the unit is the mistake, and the numbers compare
            return None
    base = ctx.base(q.name)
    if base is None:
        return None
    factor = (conversion(q.unit, unit) if q.unit and unit else None) or 1.0
    return q.name, base[0] * factor, (base[1] or 0.0) * factor


def _recomputed(ctx: Context, claim: Claim) -> tuple[float, float] | None:
    if claim.quantity not in ctx.formulas:
        return None
    der = ctx.derivation(claim.quantity, claim.unit)
    prop = der.recomputed(ctx.profile.propagation) if der and not der.dims_error else None
    # 0 means no input has an uncertainty, not that the result is exact
    return (prop.value, prop.uncertainty) if prop and prop.uncertainty else None


def _unrounded(ctx: Context, claim: Claim) -> float | None:
    """The claimed value before it was rounded: from its formula, or the mean of its column."""
    if claim.quantity in ctx.formulas:
        der = ctx.derivation(claim.quantity, claim.unit)
        return der.value if der and not der.dims_error else None
    q, base = ctx.quantities.get(claim.quantity), ctx.base(claim.quantity)
    if q is None or base is None:
        return None
    return base[0] * ((conversion(q.unit, claim.unit) if q.unit and claim.unit else None) or 1.0)


def _uses_uncertainty(ctx: Context) -> bool:
    """Some number of the report has an uncertainty. Many first courses do not teach them yet."""
    graph = ctx.graph
    return any(q.uncertainty for q in graph.quantities) or any(c.uncertainty for c in graph.claims)


def _judged(ctx: Context, quantity: str) -> bool:
    """The report also says whether the quantity agrees with a reference."""
    return any(
        s.quantity == quantity and s.kind in ("agrees", "disagrees") for s in ctx.graph.statements
    )


def run(ctx: Context) -> list[Flag]:
    flags = []
    profile = ctx.profile
    for st in ctx.graph.statements:
        if st.kind == "percent_error_only":
            if (
                profile.require_uncertainty_with_percent_error
                and _uses_uncertainty(ctx)
                and not _judged(ctx, st.quantity)
            ):
                flags.append(
                    make_flag(
                        "G-03",
                        "warning",
                        st,
                        quantity=st.quantity,
                        trace=[{"step": "statement", "kind": st.kind}],
                    )
                )
            continue
        claim = ctx.claimed_value(st.quantity)
        ref = (
            _reference(ctx, st.quantity, st.reference, claim.unit if claim else None)
            if st.reference
            else None
        )
        if claim is None or ref is None:
            continue
        name, ref_value, ref_u = ref
        rep = (claim.value, claim.uncertainty or 0.0)
        rec = _recomputed(ctx, claim) or rep
        if not (rec[1] or ref_u):
            continue  # no uncertainty on either side: agreement cannot be judged
        a = assess(rep, rec, (ref_value, ref_u), profile.compatibility)
        truth = a.with_recomputed.result
        # Many courses call it a disagreement as soon as the two ranges do not overlap.
        overlap = abs(rec[0] - ref_value) <= rec[1] + ref_u
        if st.kind == "agrees" and truth == "incompatible":
            check, severity = "G-01", "error"
        elif st.kind == "disagrees" and truth == "compatible" and (a.differ or overlap):
            check, severity = "G-02", "info"
        else:
            continue
        trace = [{"step": "reference", "name": name, "value": ref_value, "uncertainty": ref_u}]
        for label, value, v in (
            ("with_reported", rep, a.with_reported),
            ("with_recomputed", rec, a.with_recomputed),
        ):
            trace.append(
                {
                    "step": label,
                    "value": fp.sig(value[0]),
                    "uncertainty": fp.sig(value[1]),
                    "rule": v.rule,
                    "statistic": float(f"{v.statistic:.3g}"),
                    "result": v.result,
                }
            )
        trace.append({"step": "differ", "value": a.differ})
        flags.append(
            make_flag(
                check,
                severity,
                st,
                quantity=st.quantity,
                reported=reported(claim),
                expected=expected(
                    rec[0], rec[1] or None, claim.unit, profile.uncertainty_sig_figs, claim.place
                ),
                trace=trace,
            )
        )
    flags += _percent_errors(ctx)
    return flags


def _relative_uncertainties(ctx: Context, claim: Claim) -> list[float]:
    """Every uncertainty that the report gives for the claimed value, in percent of it."""
    given = [(claim.uncertainty, claim.unit)] + [
        (c.value, c.unit)
        for c in ctx.graph.claims
        if c.quantity == claim.quantity and c.stat in ("sd", "se")
    ]
    return [
        abs(u * (conversion(unit, claim.unit) or 1.0) / claim.value) * 100
        for u, unit in given
        if u and claim.value
    ]


def _percent_errors(ctx: Context) -> list[Flag]:
    flags = []
    for claim in ctx.graph.claims:
        if claim.stat != "percent_error":
            continue
        value_claim = ctx.claimed_value(claim.quantity)
        st = next(
            (s for s in ctx.graph.statements if s.quantity == claim.quantity and s.reference), None
        )
        unit = value_claim.unit if value_claim else None
        ref = _reference(ctx, claim.quantity, st.reference if st else None, unit)
        if value_claim is None or ref is None or ref[1] == 0:
            continue
        correct = abs(value_claim.value - ref[1]) / abs(ref[1]) * 100
        exact = _unrounded(ctx, value_claim)  # the percent error may come from the calculator
        stated = abs(claim.value)  # some courses keep the sign: -1.9 % is below the reference
        unrounded = correct if exact is None else abs(exact - ref[1]) / abs(ref[1]) * 100
        same = next((p for p in (correct, unrounded) if consistent(stated, p, claim.place)), None)
        if same is not None:
            ctx.confirm(claim, math.copysign(same, claim.value))
            continue
        spreads = _relative_uncertainties(ctx, value_claim)
        if any(consistent(stated, u, claim.place) for u in spreads):
            continue
        ratio = abs(value_claim.value / ref[1]) * 100
        undivided = _ERROR.search(claim.source_text) and consistent(stated, ratio, claim.place)
        trace = [
            {
                "step": "percent_error",
                "value": value_claim.value,
                "reference": ref[1],
                "result": fp.sig(correct),
            },
            compare_step(claim.value, correct, claim.place),
        ]
        flags.append(
            make_flag(
                "G-04",
                "error",
                claim,
                quantity=claim.quantity,
                reported=reported(claim),
                expected=Reading(
                    value=float(round_decimals(correct, claim.place)), unit=claim.unit
                ),
                trace=trace,
                decision=fp.decide(claim.value, claim.place, fp.scaled(correct, False)),
                variant="ratio" if undivided else None,
            )
        )
    return flags
