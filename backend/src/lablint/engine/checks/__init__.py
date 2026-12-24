"""Check groups A, B, D, E, F, G, H (PRD 10.2). Each module has ``run(ctx) -> list[Flag]``."""

import hashlib
import re
from collections.abc import Iterable, Iterator
from typing import Any

from lablint.engine.context import PURE, Context, Derivation
from lablint.engine.fingerprints import Decision, sig
from lablint.engine.flag import Anchor, Flag, Match, Reading
from lablint.engine.graph import Claim, Formula, Quantity, Recomputation, Statement
from lablint.engine.rounding import place_in, round_decimals, round_sig

ASSUMPTION = {"step": "assumption", "text": "inputs are independent (no covariance)"}
# Checks that say a stated number is wrong. The others judge uncertainties and conclusions.
VALUE_CHECKS = {"A-01", "A-02", "D-02", "F-01", "G-04"}
# Flags of these checks on a number that is right: only its uncertainty or its place is not.
_RIGHT_VALUE = {"F-01.uncertainty", "recomputed.other"}
_OTHER_ESTIMATE = re.compile(
    r"\brange\b|rentang|jangkauan|(?:average|mean|largest|maximum|absolute) deviation"
    r"|(?:simpangan|deviasi) (?:rata|maks|terbesar)|least count|smallest division|skala terkecil",
    re.I,
)
_SD_OR_SE = re.compile(r"[Ss]tandar|[Bb]aku|\bS\.?[DE]\b|\bSEM\b")


def other_estimate(text: str) -> bool:
    """``text`` calls an uncertainty something else than an SD or SE, such as half the range."""
    return bool(_OTHER_ESTIMATE.search(text)) and not _SD_OR_SE.search(text)


def make_flag(
    check: str,
    severity: str,
    source: Claim | Quantity | Formula | Statement | Recomputation,
    *,
    quantity: str | None = None,
    reported: Reading | None = None,
    expected: Reading | None = None,
    trace: Iterable[dict[str, Any]] = (),
    decision: Decision | None = None,
    key: Iterable[object] = (),
    variant: str | None = None,
) -> Flag:
    """``variant`` picks another explanation of the same check, as in ``A-02.row``."""
    fingerprint = decision.fingerprint if decision else None
    if decision and decision.severity:
        severity = decision.severity
    likely = fingerprint is not None and fingerprint.code and fingerprint.confidence == "likely"
    digest = hashlib.sha1(
        "|".join(map(str, (check, source.anchor_id, quantity, *key))).encode()
    ).hexdigest()
    return Flag(
        id=f"flg_{digest[:8]}",
        check=check,
        severity=severity,
        anchor=Anchor(id=source.anchor_id),
        quantity=quantity,
        reported=reported,
        expected=expected,
        trace=[*trace, *(decision.steps if decision else [])],
        fingerprint=fingerprint,
        alternatives=decision.alternatives if decision else [],
        explanation_key=f"{check}.{fingerprint.code}"
        if fingerprint and likely
        else f"{check}.{variant}"
        if variant
        else check,
    )


def reported(claim: Claim) -> Reading:
    return Reading(value=claim.value, uncertainty=claim.uncertainty, unit=claim.unit)


def expected(
    value: float, uncertainty: float | None, unit: str | None, rule: str, decimals: int
) -> Reading:
    """Recomputed numbers written the way the profile asks.

    u is rounded to its sig figs and the value to the last digit of u (2680 ± 20).
    """
    if not uncertainty:  # none, or 0 from exact inputs: no digit for the value to follow
        return Reading(value=float(round_decimals(value, decimals)), unit=unit)
    u = round_sig(uncertainty, rule)
    return Reading(value=float(round_decimals(value, place_in(u))), uncertainty=float(u), unit=unit)


def derived_expected(ctx: Context, der: Derivation, claim: Claim) -> Reading:
    prop = der.recomputed(ctx.profile.propagation)
    return expected(
        der.value,
        prop.uncertainty if prop else None,
        der.unit,
        ctx.profile.uncertainty_sig_figs,
        claim.place,
    )


def formula_steps(ctx: Context, der: Derivation) -> list[dict[str, Any]]:
    return [
        # every derivation has its text; printing der.expr instead would sort its terms in SymPy
        {"step": "formula", "target": der.target, "expr": ctx.formula_text[der.target]},
        {"step": "inputs", **{n: [der.raw[n], der.raw_u[n], der.units[n]] for n in der.raw}},
        *([{"step": "rows", "n": len(der.rows), "use": "average"}] if der.varied else []),
    ]


def compare_step(reported_value: float, computed: float, decimals: int) -> dict[str, Any]:
    return {
        "step": "compare",
        "reported": reported_value,
        "computed": sig(computed),
        "decimals": decimals,
        "tolerance": 0.5 * 10.0**-decimals,
    }


def derived_claims(ctx: Context) -> Iterator[tuple[Claim, Derivation]]:
    """Claims of a value for a quantity that has a formula, with its derivation.

    A computed column is left out: its claims are statistics of its own cells (A-01).
    """
    for claim in ctx.graph.claims:
        if (
            claim.stat in ("value", "mean")
            and claim.quantity in ctx.formulas
            and not ctx.computed_column(claim.quantity)
        ):
            der = ctx.derivation(claim.quantity, claim.unit)
            if der is not None:
                yield claim, der


def near(a: str, b: str) -> bool:
    """Two anchors of the same place, or of a table and one of its cells."""
    return a == b or a.startswith(b + ":") or b.startswith(a + ":")


def matches(ctx: Context, flags: list[Flag]) -> list[Match]:
    """The results that come out as stated, without those that a flag is about."""
    return [m for m in ctx.confirmed.values() if not any(_is_about(f, m) for f in flags)]


def _is_about(flag: Flag, m: Match) -> bool:
    """``flag`` is on the number of ``m``, or calls it wrong where the report repeats it.

    One reading may repeat the arithmetic of the student and so confirm a number that another one
    calls wrong. Equal cells of one table are two results, and a number such as 5 is in many places.
    """
    if flag.reported is None or flag.reported.value != m.value:
        return False
    if near(m.anchor.id, flag.anchor.id):
        return True
    return (
        flag.check in VALUE_CHECKS
        and flag.severity != "info"
        and flag.explanation_key not in _RIGHT_VALUE
        and abs(m.value) not in PURE
        and m.anchor.id.split(":")[0] != flag.anchor.id.split(":")[0]
    )


def run_all(ctx: Context) -> list[Flag]:
    from lablint.engine.checks import a, b, d, e, f, g, h, recomputed

    flags = [flag for module in (a, b, d, e, f, g, h) for flag in module.run(ctx)]
    flags = recomputed.merge(ctx, flags)
    seen: dict[str, int] = {}
    for flag in flags:  # ids stay unique and stable when one source raises the same check twice
        seen[flag.id] = seen.get(flag.id, 0) + 1
        if seen[flag.id] > 1:
            flag.id = f"{flag.id}-{seen[flag.id]}"
    return flags
