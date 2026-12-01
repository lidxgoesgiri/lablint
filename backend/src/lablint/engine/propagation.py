"""Uncertainty propagation with symbolic partial derivatives (PRD 10.3).

Inputs are treated as independent (no covariance); every trace states this.
"""

import itertools
import math
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Literal

import sympy

from lablint.engine.expr import evaluate

Method = Literal["quadrature", "linear_sum", "max_min"]
METHODS: tuple[Method, ...] = ("quadrature", "linear_sum", "max_min")
MAX_MIN_INPUTS = 10


class PropagationError(ValueError):
    pass


@dataclass(frozen=True)
class Propagation:
    value: float
    uncertainty: float
    method: Method
    contributions: dict[str, float]  # |∂f/∂xᵢ · uᵢ| per input, in result units


def combine(contributions: Iterable[float], method: Method) -> float:
    values = list(contributions)
    # hypot avoids the underflow of sqrt(Σc²) for tiny contributions
    return math.hypot(*values) if method == "quadrature" else sum(abs(c) for c in values)


def contributions(
    expr: sympy.Expr, values: Mapping[str, float], uncertainties: Mapping[str, float]
) -> dict[str, float]:
    terms = {}
    for sym in sorted(expr.free_symbols, key=lambda s: s.name):
        u = uncertainties.get(sym.name) or 0.0
        terms[sym.name] = abs(float(evaluate(sympy.diff(expr, sym), values)) * u) if u else 0.0
    return terms


def _max_min(
    expr: sympy.Expr, values: Mapping[str, float], uncertainties: Mapping[str, float]
) -> float:
    uncertain = sorted(s.name for s in expr.free_symbols if uncertainties.get(s.name))
    if len(uncertain) > MAX_MIN_INPUTS:
        raise PropagationError(f"max_min supports at most {MAX_MIN_INPUTS} uncertain inputs")
    results = []
    for signs in itertools.product((-1, 1), repeat=len(uncertain)):
        env = dict(values)
        for name, sign in zip(uncertain, signs, strict=True):
            env[name] = values[name] + sign * uncertainties[name]
        results.append(float(evaluate(expr, env)))
    return (max(results) - min(results)) / 2


def propagate(
    expr: sympy.Expr,
    values: Mapping[str, float],
    uncertainties: Mapping[str, float],
    method: Method,
) -> Propagation:
    value = float(evaluate(expr, values))
    terms = contributions(expr, values, uncertainties)
    u = (
        _max_min(expr, values, uncertainties)
        if method == "max_min"
        else combine(terms.values(), method)
    )
    return Propagation(value=value, uncertainty=u, method=method, contributions=terms)


def power_of(expr: sympy.Expr, name: str) -> float | None:
    """Exponent n when ``name`` only appears as one plain power xⁿ (n = 1 for a bare factor)."""
    sym = next((s for s in expr.free_symbols if s.name == name), None)
    if sym is None:
        return None
    if expr.is_Mul or expr == sym or (expr.is_Pow and expr.base == sym):
        factors = expr.args if expr.is_Mul else (expr,)
        powers = [f for f in factors if f.has(sym)]
        if len(powers) == 1:
            factor = powers[0]
            if factor == sym:
                return 1
            if factor.is_Pow and factor.base == sym and factor.exp.is_number:
                return float(factor.exp) if not factor.exp.is_Integer else int(factor.exp)
    return None
