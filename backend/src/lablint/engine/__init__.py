"""LabLint check engine: pure, deterministic, no I/O (PRD 10)."""

from lablint.engine.checks import run_all
from lablint.engine.context import Context
from lablint.engine.flag import Flag
from lablint.engine.graph import ClaimGraph
from lablint.engine.profile import Profile
from lablint.explain import render

__all__ = ["ClaimGraph", "Flag", "Profile", "run_checks"]


def run_checks(graph: ClaimGraph, profile: Profile | None = None) -> list[Flag]:
    """Recompute every claim in ``graph`` and return the flags, in a stable order."""
    profile = profile or Profile()
    flags = run_all(Context(graph, profile))
    for flag in flags:
        flag.explanation = render(flag, profile.locale)
    return flags
