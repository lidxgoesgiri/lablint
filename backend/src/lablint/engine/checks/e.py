"""E: significant figures (E-01) and value rounding (E-02), using the profile's rules."""

from lablint.engine.checks import make_flag, reported
from lablint.engine.context import Context
from lablint.engine.flag import Flag, Reading
from lablint.engine.rounding import (
    decimals_in,
    place_in,
    round_decimals,
    round_sig,
    sig_figs_ok,
    written,
)


def run(ctx: Context) -> list[Flag]:
    flags = []
    rule = ctx.profile.uncertainty_sig_figs
    for claim in ctx.graph.claims:
        if not claim.uncertainty:
            continue
        w = written(claim.uncertainty, claim.source_text)
        ok = sig_figs_ok(rule, w)
        u = (
            round_decimals(claim.uncertainty, w.decimals)
            if ok
            else round_sig(claim.uncertainty, rule)
        )
        if not ok:
            flags.append(
                make_flag(
                    "E-01",
                    "warning",
                    claim,
                    quantity=claim.quantity,
                    reported=reported(claim),
                    expected=Reading(value=claim.value, uncertainty=float(u), unit=claim.unit),
                    trace=[
                        {"step": "written", "text": claim.source_text, "sig_figs": w.sig_figs},
                        {"step": "round", "rule": rule, "result": str(u)},
                    ],
                )
            )
        decimals = decimals_in(u)  # the value follows the uncertainty as it should be written
        place = w.place if ok else place_in(u)
        # Left of the point both counts stop at 0, so 2,7 × 10^3 ± 5 (hundreds against units)
        # passed. A value that ends left of where its uncertainty ends is flagged as well; one
        # that ends right of it in a whole number, as 2684 ± 20, stays accepted.
        coarse = claim.decimals == decimals and claim.place < place
        # Without a rule of the course, 2.68 ± 0.022 ends where the first figure of 0.022 does.
        first = rule == "one_or_two" and w.sig_figs == 2 and claim.place == place - 1
        if (claim.decimals != decimals or coarse) and not first:
            target = place if coarse else decimals
            value = round_decimals(claim.value, target)
            flag = make_flag(
                "E-02",
                "warning",
                claim,
                quantity=claim.quantity,
                reported=reported(claim),
                expected=Reading(value=float(value), uncertainty=float(u), unit=claim.unit),
                trace=[
                    {
                        "step": "decimals",
                        "value": claim.place if coarse else claim.decimals,
                        "uncertainty": target,
                        "rule": ctx.profile.value_rounding,
                        # 2700 ± 5, not 2.7E+3 ± 5
                        "write": f"{value:f} ± {u:f}" if coarse else f"{value} ± {u}",
                    }
                ],
            )
            if coarse:  # "0 decimals, and 0 for the uncertainty" would explain nothing
                flag = flag.model_copy(update={"explanation_key": "E-02.place"})
            flags.append(flag)
    return flags
