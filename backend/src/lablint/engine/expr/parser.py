"""Lark grammar for formulas. The transformer builds SymPy objects directly.

Input text is never passed to ``sympify``, ``parse_expr``, ``eval`` or ``exec``.
"""

import re
from collections.abc import Mapping

import sympy
from lark import Lark, Token, Transformer, Tree, v_args
from lark.exceptions import LarkError, VisitError

MAX_LENGTH = 200
MAX_DEPTH = 40
MAX_PARENS = 20
MAX_EXPONENT = 64
MAX_INT_BITS = 4096


class ExprError(ValueError):
    """Expression is outside the grammar, too large, or cannot be evaluated."""


GRAMMAR = r"""
?start: sum
?sum: product
    | sum "+" product   -> add
    | sum "-" product   -> sub
?product: unary
    | product "*" unary -> mul
    | product "/" unary -> div
?unary: power
    | "-" unary         -> neg
    | "+" unary
?power: atom
    | atom "^" unary    -> pow
?atom: NUMBER           -> number
    | NAME              -> name
    | NAME "(" sum ")"  -> call
    | "(" sum ")"
NUMBER: /(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?/
NAME: /[A-Za-z][A-Za-z0-9_]*/
%ignore /[ \t]+/
"""

_PARSER = Lark(GRAMMAR, parser="lalr", maybe_placeholders=False)

FUNCTIONS = {
    "sqrt": sympy.sqrt,
    "sin": sympy.sin,
    "cos": sympy.cos,
    "tan": sympy.tan,
    "asin": sympy.asin,
    "acos": sympy.acos,
    "atan": sympy.atan,
    "ln": sympy.log,
    "log10": lambda x: sympy.log(x, 10),
    "exp": sympy.exp,
    "abs": sympy.Abs,
}
CONSTANTS = {"pi": sympy.pi}
_EXPONENT = re.compile(r"[eE]([+-]?\d+)$")


def symbol(name: str) -> sympy.Symbol:
    """The one way to make a formula variable, so assumptions always match."""
    return sympy.Symbol(name, real=True)


def _checked(node: sympy.Expr) -> sympy.Expr:
    if node.is_number and not node.is_Atom:
        # A constant outside the float range is refused before SymPy reasons about it:
        # anything built on exp(300000) costs seconds of arbitrary-precision arithmetic.
        from lablint.engine.expr.evaluate import evaluate  # evaluate imports this module

        try:
            evaluate(node, {})
        except ExprError:
            raise ExprError("constant is not a finite real number") from None
    if node.is_number and node.is_real is False:
        raise ExprError("expression is not a real number")
    for atom in node.atoms(sympy.Rational):
        if max(abs(atom.p), atom.q).bit_length() > MAX_INT_BITS:
            raise ExprError("number too large")
    return node


def _power(base: sympy.Expr, exponent: sympy.Expr) -> sympy.Expr:
    if exponent.is_number and abs(exponent) > MAX_EXPONENT:
        raise ExprError("exponent too large")
    return _checked(base**exponent)


@v_args(inline=True)
class _ToSympy(Transformer[Token, sympy.Expr]):
    def number(self, token: Token) -> sympy.Expr:
        match = _EXPONENT.search(token)
        if match and abs(int(match.group(1))) > 300:
            raise ExprError(f"number out of range: {token}")
        return sympy.Rational(str(token))

    def name(self, token: Token) -> sympy.Expr:
        if token in CONSTANTS:
            return CONSTANTS[token]
        if token in FUNCTIONS:
            raise ExprError(f"function used without an argument: {token}")
        return symbol(str(token))

    def call(self, token: Token, arg: sympy.Expr) -> sympy.Expr:
        if token not in FUNCTIONS:
            raise ExprError(f"function not allowed: {token}")
        return _checked(FUNCTIONS[token](arg))

    def add(self, a: sympy.Expr, b: sympy.Expr) -> sympy.Expr:
        return _checked(a + b)

    def sub(self, a: sympy.Expr, b: sympy.Expr) -> sympy.Expr:
        return _checked(a - b)

    def mul(self, a: sympy.Expr, b: sympy.Expr) -> sympy.Expr:
        return _checked(a * b)

    def div(self, a: sympy.Expr, b: sympy.Expr) -> sympy.Expr:
        return _checked(a / b)

    def neg(self, a: sympy.Expr) -> sympy.Expr:
        return -a

    def pow(self, base: sympy.Expr, exponent: sympy.Expr) -> sympy.Expr:
        return _power(base, exponent)


def _depth(tree: Tree[Token]) -> int:
    deepest, stack = 0, [(tree, 1)]
    while stack:
        node, depth = stack.pop()
        deepest = max(deepest, depth)
        stack.extend((child, depth + 1) for child in node.children if isinstance(child, Tree))
    return deepest


def _paren_depth(text: str) -> int:
    depth = deepest = 0
    for char in text:
        depth += (char == "(") - (char == ")")
        deepest = max(deepest, depth)
    return deepest


def parse(text: str) -> sympy.Expr:
    """Parse a formula into a SymPy expression.

    Raises ExprError for anything outside the grammar.
    """
    if not isinstance(text, str) or not text.strip():
        raise ExprError("empty expression")
    if len(text) > MAX_LENGTH:
        raise ExprError(f"expression longer than {MAX_LENGTH} characters")
    if _paren_depth(text) > MAX_PARENS:
        raise ExprError("expression nested too deeply")
    try:
        tree = _PARSER.parse(text)
    except LarkError as exc:
        raise ExprError(f"invalid expression: {text!r}") from exc
    if isinstance(tree, Token):  # a bare number or name
        tree = Tree("start", [tree])
    if _depth(tree) > MAX_DEPTH:
        raise ExprError("expression nested too deeply")
    try:
        result = _ToSympy().transform(tree)
    except VisitError as exc:
        if isinstance(exc.orig_exc, ExprError):
            raise exc.orig_exc from None
        raise ExprError(f"invalid expression: {text!r}") from exc
    if isinstance(result, Tree):
        result = result.children[0]
    return _checked(result)


def substitute(expr: sympy.Expr, values: Mapping[sympy.Symbol, sympy.Expr]) -> sympy.Expr:
    """``expr`` with symbols replaced by other formulas, under the limits ``parse`` applies.

    Two formulas that each parse can still add up to exp(exp(exp(700))) or 2^(10^12), so every
    node is checked as it is rebuilt. Raises ExprError when one is refused.
    """
    if expr in values:
        return values[expr]
    args = [substitute(arg, values) for arg in expr.args]
    if all(new is old for new, old in zip(args, expr.args, strict=True)):
        return expr
    return _power(*args) if expr.is_Pow else _checked(expr.func(*args))
