"""LabLint check engine: pure, deterministic, no I/O (PRD 10)."""

from typing import NamedTuple

from lablint.engine.checks import matches, run_all
from lablint.engine.context import Context
from lablint.engine.flag import Flag, Match
from lablint.engine.graph import ClaimGraph
from lablint.engine.profile import Profile
from lablint.explain import render

__all__ = ["Checked", "ClaimGraph", "Flag", "Match", "Profile", "check_report", "run_checks"]


class Checked(NamedTuple):
    flags: list[Flag]  # in a stable order
    matches: list[Match]


def check_report(graph: ClaimGraph, profile: Profile | None = None) -> Checked:
    """Recompute every result in ``graph``: what is wrong, and what comes out as stated."""
    profile = profile or Profile()
    ctx = Context(graph, profile)
    flags = run_all(ctx)
    for flag in flags:
        flag.explanation = render(flag, profile.locale)
    return Checked(flags, matches(ctx, flags))


def run_checks(graph: ClaimGraph, profile: Profile | None = None) -> list[Flag]:
    return check_report(graph, profile).flags
