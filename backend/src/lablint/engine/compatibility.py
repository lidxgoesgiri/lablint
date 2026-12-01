"""Agreement with a reference value (PRD 10.6)."""

import math
from dataclasses import dataclass
from typing import Literal

from lablint.engine.profile import Compatibility

Result = Literal["compatible", "tension", "incompatible"]


@dataclass(frozen=True)
class Verdict:
    rule: str
    statistic: float  # z for z_score, |Δ| / (u_x + u_ref) for range_overlap
    result: Result


@dataclass(frozen=True)
class Assessment:
    with_reported: Verdict
    with_recomputed: Verdict

    @property
    def differ(self) -> bool:
        return self.with_reported.result != self.with_recomputed.result


def _ratio(diff: float, scale: float) -> float:
    if scale > 0:
        return diff / scale
    return 0.0 if diff == 0 else math.inf


def z_score(x: float, ux: float, ref: float, uref: float) -> float:
    return _ratio(abs(x - ref), math.hypot(ux, uref))


def verdict(x: float, ux: float, ref: float, uref: float, rule: Compatibility) -> Verdict:
    if rule.rule == "range_overlap":
        ratio = _ratio(abs(x - ref), ux + uref)
        return Verdict("range_overlap", ratio, "compatible" if ratio <= 1 else "incompatible")
    z = z_score(x, ux, ref, uref)
    result: Result = (
        "compatible"
        if z <= rule.compatible_max
        else "incompatible"
        if z >= rule.incompatible_min
        else "tension"
    )
    return Verdict("z_score", z, result)


def assess(
    reported: tuple[float, float],
    recomputed: tuple[float, float],
    reference: tuple[float, float],
    rule: Compatibility,
) -> Assessment:
    """Judge agreement twice: with the student's uncertainty and with the recomputed one."""
    return Assessment(verdict(*reported, *reference, rule), verdict(*recomputed, *reference, rule))
