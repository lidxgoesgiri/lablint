"""Safe formula grammar (ADR-7, PRD 15)."""

import math
import time
from typing import NoReturn

import pytest
import sympy

from lablint.engine.expr import ExprError, evaluate, parse, substitute


def S(name: str) -> sympy.Symbol:
    return sympy.Symbol(name, real=True)


@pytest.mark.parametrize(
    "text, expected",
    [
        ("4*pi^2*L/T^2", 4 * sympy.pi**2 * S("L") / S("T") ** 2),
        ("a + b - c", S("a") + S("b") - S("c")),
        ("-x^2", -(S("x") ** 2)),
        ("2^-1", sympy.Rational(1, 2)),
        ("x^2^3", S("x") ** 8),  # right associative: x^(2^3)
        ("(a+b)*c", (S("a") + S("b")) * S("c")),
        ("sqrt(x)", sympy.sqrt(S("x"))),
        ("ln(x) + log10(y)", sympy.log(S("x")) + sympy.log(S("y"), 10)),
        ("exp(x)*abs(y)", sympy.exp(S("x")) * sympy.Abs(S("y"))),
        ("sin(a)+cos(a)+tan(a)", sympy.sin(S("a")) + sympy.cos(S("a")) + sympy.tan(S("a"))),
        ("asin(a)+acos(a)+atan(a)", sympy.asin(S("a")) + sympy.acos(S("a")) + sympy.atan(S("a"))),
        ("1.5e-3 * m_1", sympy.Rational(3, 2000) * S("m_1")),
        (".5*x", S("x") / 2),
        ("  g_ref  ", S("g_ref")),
        ("I + E", S("I") + S("E")),  # plain symbols, not sympy's imaginary unit or Euler's number
    ],
)
def test_valid_expressions(text: str, expected: sympy.Expr) -> None:
    assert parse(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "__import__('os')",
        "__import__",
        "x.__class__",
        "a.b",
        "lambda x: x",
        "'abc'",
        '"abc"',
        "x[0]",
        "x**2",
        "f(x)",
        "eval(x)",
        "exec(x)",
        "sin",
        "sin(x, y)",
        "x = 1",
        "x; y",
        "x if y else z",
        "2 x",
        "",
        "   ",
        "x +",
        "(" * 30 + "x" + ")" * 30,
        "-" * 60 + "x",
        "x" + "+x" * 150,  # longer than 200 characters
        "1e999",
        "10^1000",
        "((9^64)^64)^64",
        "((x*9^64)^64)^64",
        "sqrt(-4)",
        "_x",
    ],
)
def test_rejected_expressions(text: str) -> None:
    with pytest.raises(ExprError):
        parse(text)


@pytest.mark.parametrize(
    "text",
    [
        "x + exp(-exp(300000))",
        "x + exp(exp(300000))",
        "x^exp(-exp(300000))",
        "2^exp(-exp(300000))",
        "cos(exp(-exp(300000)))",
        "ln(sin(exp(300000)) + 2)",
        "abs(exp(-exp(300000)) - exp(-exp(300001)))",
        "exp(700)*exp(700)",
    ],
)
def test_a_constant_outside_the_float_range_is_rejected_at_once(text: str) -> None:
    # SymPy would reason about these at arbitrary precision: up to 8 s for one formula.
    start = time.perf_counter()
    with pytest.raises(ExprError):
        parse(text)
    assert time.perf_counter() - start < 0.5


@pytest.mark.parametrize("text", ["exp(700)*x", "x*exp(-700)", "sqrt(2)*ln(10)^3/exp(-3)"])
def test_constants_inside_the_float_range_are_kept(text: str) -> None:
    assert parse(text).is_real


def test_never_calls_sympify(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(*args: object, **kwargs: object) -> NoReturn:
        raise AssertionError("sympify/parse_expr must not be used on input")

    monkeypatch.setattr(sympy, "sympify", boom)
    monkeypatch.setattr(sympy.parsing.sympy_parser, "parse_expr", boom)
    assert parse("4*pi^2*L/T^2") == 4 * sympy.pi**2 * S("L") / S("T") ** 2


def test_evaluate_floats() -> None:
    expr = parse("4*pi^2*L/T^2")
    value = evaluate(expr, {"L": 1.0, "T": 2.026})
    assert value == pytest.approx(4 * math.pi**2 * 1.0 / 2.026**2, rel=1e-12)
    assert evaluate(parse("log10(x) + abs(y)"), {"x": 100.0, "y": -2.0}) == pytest.approx(4.0)


def test_a_constant_term_is_evaluated_in_floating_point() -> None:
    # SymPy takes over a second to work out exp(-exp(300000)) at full precision; it is just 0.
    # parse() refuses such a constant, so it is put in behind its back.
    expr = parse("x + exp(-exp(y))").xreplace({S("y"): sympy.Integer(300000)})
    start = time.perf_counter()
    assert float(evaluate(expr, {"x": 2.5})) == 2.5
    assert time.perf_counter() - start < 0.5


def test_substitute_puts_formulas_into_each_other() -> None:
    period = {S("T"): parse("t/n")}
    assert substitute(parse("4*pi^2*L/T^2"), period) == parse("4*pi^2*L/(t/n)^2")
    assert substitute(parse("L + 1"), period) == parse("L + 1")


@pytest.mark.parametrize(
    "text, inner",
    [
        ("x + exp(-exp(exp(c)))", "exp(700)"),  # each formula alone is in range
        ("x + abs(sin(exp(exp(exp(c)))) - 1/3)", "exp(700)"),
        ("x + exp(-exp(exp(c/x)))", "exp(700)*x"),  # x cancels and leaves the constant
    ],
)
def test_substitute_refuses_a_constant_outside_the_float_range(text: str, inner: str) -> None:
    start = time.perf_counter()
    with pytest.raises(ExprError):
        substitute(parse(text), {S("c"): parse(inner)})
    assert time.perf_counter() - start < 0.5


@pytest.mark.parametrize(
    "text, env",
    [
        ("x/y", {"x": 1.0, "y": 0.0}),
        ("x", {}),
        ("sqrt(x)", {"x": -1.0}),
        ("exp(x)", {"x": 1e6}),
    ],
)
def test_evaluate_errors(text: str, env: dict[str, float]) -> None:
    with pytest.raises(ExprError):
        evaluate(parse(text), env)
