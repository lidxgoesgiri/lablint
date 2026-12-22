"""Error fingerprints M-01 to M-12 (PRD 10.4).

Each builder returns candidate numbers a known mistake would produce. ``decide`` keeps the
candidates that reproduce the reported number within rounding (PRD 10.1):
one code matches → ``likely``, several → ``possible``, none → ``unclassified``.
"""

import contextlib
import math
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import numpy.typing as npt
import sympy

from lablint.engine.context import DEGREE, Context, Derivation, conversion, has_angles, scale_angles
from lablint.engine.expr import ExprError
from lablint.engine.flag import Fingerprint
from lablint.engine.propagation import METHODS, Propagation, PropagationError, combine, power_of
from lablint.engine.regression import fit
from lablint.engine.rounding import consistent, round_decimals

CATALOG = {
    "M-01": "power factor dropped",
    "M-02": "absolute uncertainties added for a product or quotient",
    "M-03": "SD and SE swapped",
    "M-04": "population and sample SD swapped",
    "M-05": "wrong unit prefix",
    "M-06": "rounding in an intermediate step",
    "M-07": "relative uncertainty written as absolute",
    "M-08": "percent and fraction swapped",
    "M-09": "other propagation convention",
    "M-10": "half range used as uncertainty",
    "M-11": "degrees and radians swapped",
    "M-12": "regression axes swapped",
}
_ORDER = {code: i for i, code in enumerate(CATALOG)}


@dataclass(frozen=True)
class Candidate:
    code: str
    value: float
    detail: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class Decision:
    fingerprint: Fingerprint
    alternatives: list[Fingerprint]
    steps: list[dict[str, Any]]
    # "info" when the number is right by another accepted way: rounding on the way (M-06), or
    # another propagation convention (M-09)
    severity: str | None = None


def sig(x: float) -> float:
    """Six significant figures, for readable traces."""
    return float(f"{x:.6g}")


def _num(x: float) -> str:
    return str(int(x)) if float(x).is_integer() else f"{x:g}"


def decide(reported: float, decimals: int, candidates: Sequence[Candidate]) -> Decision:
    def matches(c: Candidate) -> bool:
        return math.isfinite(c.value) and consistent(reported, c.value, decimals)

    def fingerprint(c: Candidate, confidence: str) -> Fingerprint:
        return Fingerprint(
            code=c.code, confidence=confidence, reproduced=float(round_decimals(c.value, decimals))
        )

    def step(c: Candidate) -> dict[str, Any]:
        return {
            "step": "fingerprint",
            "code": c.code,
            "mistake": CATALOG[c.code],
            "candidate": sig(c.value),
            **c.detail,
        }

    # PRD 10.1: a mismatch explained by intermediate rounding is only an info flag.
    rounding = next((c for c in candidates if c.code == "M-06" and matches(c)), None)
    if rounding:
        return Decision(fingerprint(rounding, "likely"), [], [step(rounding)], severity="info")
    hits: dict[str, Candidate] = {}
    for c in sorted(candidates, key=lambda c: _ORDER[c.code]):
        if c.code != "M-06" and c.code not in hits and matches(c):
            hits[c.code] = c
    if not hits:
        return Decision(Fingerprint(confidence="unclassified"), [], [])
    confidence = "likely" if len(hits) == 1 else "possible"
    found = [fingerprint(c, confidence) for c in hits.values()]
    severity = "info" if list(hits) == ["M-09"] else None
    return Decision(found[0], found[1:], [step(c) for c in hits.values()], severity)


def unclassified() -> Decision:
    return Decision(Fingerprint(confidence="unclassified"), [], [])


# --- builders ---------------------------------------------------------------------------------


def scaled(correct: float, is_dimensional: bool) -> list[Candidate]:
    """M-05 (10^k for a unit with a prefix) or M-08 (×100 for a dimensionless number)."""
    if is_dimensional:
        return [
            Candidate("M-05", correct * 10.0**k, {"factor": f"10^{k}"})
            for k in (1, -1, 2, -2, 3, -3, 6, -6)
        ]
    return [
        Candidate("M-08", correct * 100, {"factor": 100}),
        Candidate("M-08", correct / 100, {"factor": 0.01}),
    ]


def descriptive(stat: str, values: npt.ArrayLike, factor: float = 1.0) -> list[Candidate]:
    """M-03, M-04, M-10 for a reported SD or SE."""
    v = np.asarray(values, dtype=float)
    if v.size < 2 or stat not in ("sd", "se"):
        return []
    n = v.size
    sd1, sd0 = float(np.std(v, ddof=1)), float(np.std(v, ddof=0))
    half = float(np.ptp(v)) / 2
    swapped, other_ddof = (sd1 / math.sqrt(n), sd0) if stat == "sd" else (sd1, sd0 / math.sqrt(n))
    return [
        Candidate("M-03", swapped * factor, {"used": "se" if stat == "sd" else "sd"}),
        Candidate("M-04", other_ddof * factor, {"ddof": 0}),
        Candidate("M-10", half * factor),
    ]


def _claimed_inputs(ctx: Context, der: Derivation) -> dict[str, float] | None:
    """Inputs replaced by the rounded values the student reported for them (M-06)."""
    raw, changed = dict(der.raw), False
    for name in raw:
        claim = ctx.claimed_value(name)
        if claim is None:
            continue
        factor = conversion(claim.unit, der.units[name]) if claim.unit and der.units[name] else 1.0
        value = claim.value * (factor or 1.0)
        changed |= value != raw[name]
        raw[name] = value
    return raw if changed else None


def _angle_variants(der: Derivation) -> list[tuple[sympy.Expr, str]]:
    if not has_angles(der.expr):
        return []
    return [
        (scale_angles(der.expr, DEGREE), "radians read as degrees"),
        (scale_angles(der.expr, 1 / DEGREE), "degrees read as radians"),
    ]


def derived_value(ctx: Context, der: Derivation, is_dimensional: bool) -> list[Candidate]:
    """Candidates for a wrong derived value (A-02)."""
    out = scaled(der.value, is_dimensional)
    if (claimed := _claimed_inputs(ctx, der)) is not None:
        with contextlib.suppress(ExprError):
            out.append(Candidate("M-06", der.value_of(raw=claimed), {"inputs": claimed}))
    for expr, how in _angle_variants(der):
        with contextlib.suppress(ExprError):
            out.append(Candidate("M-11", der.value_of(expr=expr), {"angles": how}))
    return out


def derived_uncertainty(
    ctx: Context, der: Derivation, prop: Propagation, is_dimensional: bool
) -> list[Candidate]:
    """Candidates for a wrong propagated uncertainty (B-01)."""
    method = prop.method
    out = scaled(prop.uncertainty, is_dimensional)

    powers = {n: power_of(der.expr, n) for n in der.raw}
    dropped = {n: abs(p) for n, p in powers.items() if p is not None and abs(p) != 1}
    if dropped:  # M-01: uₓ/x instead of n·uₓ/x for each xⁿ
        terms = [c / dropped.get(n, 1) for n, c in prop.contributions.items()]
        out.append(
            Candidate(
                "M-01",
                combine(terms, "linear_sum" if method == "max_min" else method),
                {"var": ", ".join(dropped), "n": ", ".join(_num(p) for p in dropped.values())},
            )
        )

    if not der.expr.is_Add:  # M-02: absolute uncertainties summed for × and ÷
        out.append(Candidate("M-02", sum(u or 0.0 for u in der.raw_u.values())))

    if prop.value:
        relative = prop.uncertainty / abs(prop.value)
        out += [Candidate("M-07", relative), Candidate("M-08", 100 * relative, {"as": "percent"})]

    variants: list[tuple[str, dict[str, Any], dict[str, Any]]] = [
        ("M-09", {"method": other}, {}) for other in METHODS if other != method
    ]
    if der.columns:  # M-10: half range of the repeated measurements as their uncertainty
        halves = {n: float(np.ptp(v)) / 2 for n, v in der.columns.items()}
        variants.append(("M-10", {"half_range": halves}, {"raw_u": {**der.raw_u, **halves}}))
    if (claimed := _claimed_inputs(ctx, der)) is not None:
        variants.append(("M-06", {"inputs": claimed}, {"raw": claimed}))
    variants += [("M-11", {"angles": how}, {"expr": expr}) for expr, how in _angle_variants(der)]
    for code, detail, kwargs in variants:
        m = detail.get("method", method)
        with contextlib.suppress(ExprError, PropagationError):
            out.append(Candidate(code, der.propagate(m, **kwargs).uncertainty, detail))
    return out


def regression(x: Sequence[float], y: Sequence[float], stat: str) -> list[Candidate]:
    """M-12: x regressed on y."""
    if stat not in ("slope", "intercept"):
        return []
    try:
        swapped = fit(y, x)
    except ValueError:
        return []
    return [Candidate("M-12", swapped.slope if stat == "slope" else swapped.intercept)]
