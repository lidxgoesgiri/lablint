"""Numeric evaluation of parsed formulas over floats, numpy arrays or pint quantities."""

import operator
from collections.abc import Mapping
from functools import reduce
from typing import Any

import numpy as np
import sympy

from lablint.engine.expr.parser import ExprError

_NUMPY = {
    sympy.sin: np.sin,
    sympy.cos: np.cos,
    sympy.tan: np.tan,
    sympy.asin: np.arcsin,
    sympy.acos: np.arccos,
    sympy.atan: np.arctan,
    sympy.log: np.log,
    sympy.exp: np.exp,
    sympy.Abs: np.abs,
    sympy.sign: np.sign,
}


def _plain(value: Any) -> Any:
    """Exponents must be plain numbers, also when evaluating with pint."""
    return value.to("").magnitude if hasattr(value, "to") else value


def _walk(node: sympy.Expr, env: Mapping[str, Any]) -> Any:
    if node.is_Symbol:
        if node.name not in env:
            raise ExprError(f"no value for {node.name}")
        return env[node.name]
    # Only atoms go through SymPy: float() of a compound constant such as exp(-exp(300000)) is
    # worked out at arbitrary precision and can take seconds. numpy gives 0, inf or nan at once.
    if node.is_Number or node.is_NumberSymbol:
        return np.float64(float(node))
    args = [_walk(arg, env) for arg in node.args]
    if node.is_Add:
        return reduce(operator.add, args)
    if node.is_Mul:
        return reduce(operator.mul, args)
    if node.is_Pow:
        exponent = node.args[1]
        return args[0] ** (float(exponent) if exponent.is_Number else _plain(args[1]))
    if node.func in _NUMPY:
        return _NUMPY[node.func](*args)
    raise ExprError(f"cannot evaluate {node.func.__name__}")


def evaluate(expr: sympy.Expr, env: Mapping[str, Any]) -> Any:
    """Evaluate ``expr`` with variable values from ``env``. Raises ExprError on any failure."""
    try:
        with np.errstate(all="ignore"):
            result = _walk(
                expr,
                {k: np.float64(v) if isinstance(v, (int, float)) else v for k, v in env.items()},
            )
    except ExprError:
        raise
    except (
        ArithmeticError,
        TypeError,
        ValueError,
    ) as exc:  # pint DimensionalityError is a TypeError/ValueError
        raise ExprError(str(exc)) from exc
    magnitude = getattr(result, "magnitude", result)
    if not np.all(np.isfinite(magnitude)):
        raise ExprError("result is not a finite number")
    return result
