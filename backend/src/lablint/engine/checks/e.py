"""E: significant figures (E-01) and value rounding (E-02), using the profile's rules."""

from lablint.engine.checks import make_flag, reported
from lablint.engine.context import Context
from lablint.engine.flag import Flag, Reading
from lablint.engine.rounding import decimals_in, round_decimals, round_sig, sig_figs_ok, written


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
        if claim.decimals != decimals:
            flags.append(
                make_flag(
                    "E-02",
                    "warning",
                    claim,
                    quantity=claim.quantity,
                    reported=reported(claim),
                    expected=Reading(
                        value=float(round_decimals(claim.value, decimals)),
                        uncertainty=float(u),
                        unit=claim.unit,
                    ),
                    trace=[
                        {
                            "step": "decimals",
                            "value": claim.decimals,
                            "uncertainty": decimals,
                            "rule": ctx.profile.value_rounding,
                            "write": f"{round_decimals(claim.value, decimals)} ± {u}",
                        }
                    ],
                )
            )
    return flags
