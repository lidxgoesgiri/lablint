"""H: data quality. H-01 precision beyond resolution, H-02 duplicate rows, H-03 GRIM."""

import math
from collections import defaultdict

from lablint.engine.checks import make_flag, reported
from lablint.engine.context import Context, conversion
from lablint.engine.flag import Flag, Reading
from lablint.engine.graph import Claim, Quantity
from lablint.engine.rounding import decimals_of, round_decimals


def run(ctx: Context) -> list[Flag]:
    return _resolution(ctx) + _duplicates(ctx) + _grim(ctx)


def _columns(ctx: Context) -> list[Quantity]:
    return [q for q in ctx.graph.quantities if q.kind == "data_column" and q.values]


def _resolution(ctx: Context) -> list[Flag]:
    flags = []
    resolution = ctx.profile.lab.resolution if ctx.profile.lab else {}
    for q in _columns(ctx):
        if q.name not in resolution or _is_computed(ctx, q):
            continue
        allowed = decimals_of(resolution[q.name])
        too_precise = [v for v in q.values or [] if decimals_of(v) > allowed]
        if too_precise:
            flags.append(
                make_flag(
                    "H-01",
                    "warning",
                    q,
                    quantity=q.name,
                    trace=[
                        {
                            "step": "resolution",
                            "value": resolution[q.name],
                            "decimals": allowed,
                            "unit": q.unit,
                        },
                        {
                            "step": "values",
                            "too_precise": too_precise[:5],
                            "count": len(too_precise),
                        },
                    ],
                )
            )
    return flags


def _is_computed(ctx: Context, q: Quantity) -> bool:
    """The column was not read off the instrument: ten swings were timed and divided by ten."""
    if q.name in ctx.formulas:
        return True
    values = q.values or []
    half = 0.5 * 10.0 ** -max(map(decimals_of, values))
    for other in _columns(ctx):
        totals = other.values or []
        if other is q or other.anchor_id != q.anchor_id or len(totals) != len(values):
            continue
        times = round(sum(totals) / sum(values)) if sum(values) else 0
        if 2 <= times <= 100 and all(
            abs(t - times * v) <= times * half * 1.01 for t, v in zip(totals, values, strict=True)
        ):
            return True
    return False


def _duplicates(ctx: Context) -> list[Flag]:
    tables = defaultdict(list)
    for q in _columns(ctx):
        if not ctx.computed_column(q.name):  # equal readings give equal results
            tables[q.anchor_id].append(q)
    flags = []
    for cols in tables.values():
        if len(cols) < 2 or len({len(c.values or []) for c in cols}) != 1:
            continue  # one column of repeated trials is normal; ragged tables are not rows
        first_seen: dict[tuple[float, ...], int] = {}
        repeats: list[list[int]] = []
        for i, row in enumerate(zip(*(c.values for c in cols), strict=True), start=1):
            if row in first_seen:
                repeats.append([first_seen[row], i])
            else:
                first_seen[row] = i
        if repeats:
            names = ", ".join(c.name for c in cols)
            flags.append(
                make_flag(
                    "H-02",
                    "info",
                    cols[0],
                    quantity=names,
                    trace=[{"step": "rows", "columns": names, "duplicates": repeats}],
                )
            )
    return flags


def _other_unit(q: Quantity, claim: Claim) -> bool:
    """The mean is written in another unit than its column: 25 mA as 0,025 A."""
    if not (q.unit and claim.unit) or q.unit == claim.unit:
        return False
    factor = conversion(q.unit, claim.unit)
    return factor is None or not math.isclose(factor, 1.0)


def _grim(ctx: Context) -> list[Flag]:
    flags = []
    for claim in ctx.graph.claims:
        q = ctx.quantities.get(claim.quantity)
        # shortcut: a mean in another unit is skipped, not tested against the converted whole
        # numbers; convert the possible means if such reports should be tested too.
        if (
            claim.stat != "mean"
            or not q
            or not q.values
            or not all(float(v).is_integer() for v in q.values)
            or _other_unit(q, claim)
        ):
            continue
        n, d = len(q.values), claim.decimals
        if d == 0 or n >= 10**d:
            continue  # every mean is possible at this precision
        target = round_decimals(claim.value, d)
        centre = math.floor(claim.value * n)
        if any(round_decimals(k / n, d) == target for k in range(centre - 1, centre + 3)):
            continue
        flags.append(
            make_flag(
                "H-03",
                "warning",
                claim,
                quantity=claim.quantity,
                reported=reported(claim),
                expected=Reading(value=None, unit=claim.unit),
                trace=[
                    {
                        "step": "grim",
                        "n": n,
                        "decimals": d,
                        "nearest": [float(round_decimals(k / n, d)) for k in (centre, centre + 1)],
                    }
                ],
            )
        )
    return flags
