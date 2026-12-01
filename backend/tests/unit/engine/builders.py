"""Small builders for claim graphs in engine tests."""

from itertools import count
from typing import Any

from lablint.engine.flag import Flag
from lablint.engine.graph import Claim, ClaimGraph, Formula, Quantity, Statement

_seq = count()


def _anchor() -> str:
    return f"p-{next(_seq)}"


def column(
    name: str,
    values: list[float],
    unit: str | None = None,
    u: float | None = None,
    anchor: str | None = None,
) -> Quantity:
    return Quantity(
        name=name,
        kind="data_column",
        values=values,
        unit=unit,
        uncertainty=u,
        anchor_id=anchor or _anchor(),
        source_text=f"{name} ({unit})",
    )


def const(name: str, value: float, unit: str | None = None, u: float | None = None) -> Quantity:
    return Quantity(
        name=name,
        kind="constant",
        value=value,
        unit=unit,
        uncertainty=u,
        anchor_id=_anchor(),
        source_text=f"{name} = {value}",
    )


def formula(target: str, expr: str) -> Formula:
    return Formula(target=target, expr=expr, anchor_id=_anchor(), source_text=f"{target} = {expr}")


def claim(
    quantity: str,
    stat: str,
    value: float,
    decimals: int,
    u: float | None = None,
    unit: str | None = None,
    text: str | None = None,
    **extra: Any,
) -> Claim:
    if text is None:
        text = (
            f"{quantity} = {value}"
            + (f" ± {u}" if u is not None else "")
            + (f" {unit}" if unit else "")
        )
    return Claim(
        quantity=quantity,
        stat=stat,
        value=value,
        uncertainty=u,
        unit=unit,
        decimals=decimals,
        anchor_id=_anchor(),
        source_text=text,
        **extra,
    )


def statement(
    kind: str,
    quantity: str,
    reference: str | None = None,
) -> Statement:
    return Statement(
        kind=kind,
        quantity=quantity,
        reference=reference,
        anchor_id=_anchor(),
        source_text=f"{quantity} {kind} {reference}",
    )


def graph(*items: Quantity | Formula | Claim | Statement) -> ClaimGraph:
    buckets: dict[type, list[Any]] = {Quantity: [], Formula: [], Claim: [], Statement: []}
    for item in items:
        buckets[type(item)].append(item)
    return ClaimGraph(
        quantities=buckets[Quantity],
        formulas=buckets[Formula],
        claims=buckets[Claim],
        statements=buckets[Statement],
    )


def summary(flags: list[Flag]) -> list[tuple[str, str | None]]:
    """(check, fingerprint code or None) per flag, for compact assertions."""
    return [(f.check, f.fingerprint.code if f.fingerprint else None) for f in flags]


def pendulum(
    *extra: Quantity | Formula | Claim | Statement,
    L: Quantity | None = None,
    T: Quantity | None = None,
) -> ClaimGraph:
    """PRD 10.3: L = 1.000 ± 0.002 m, T = 2.026 ± 0.011 s (mean of three trials), g = 4π²L/T²."""
    return graph(
        L or column("L", [1.000], "m", 0.002),
        T or column("T", [2.031, 2.024, 2.023], "s", 0.011),
        formula("g", "4*pi^2*L/T^2"),
        *extra,
    )
