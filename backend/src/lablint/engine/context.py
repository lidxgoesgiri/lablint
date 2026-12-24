"""Resolve a claim graph into the numbers, units and expanded formulas the checks use."""

import contextlib
import math
import re
from dataclasses import dataclass, field
from functools import cached_property
from graphlib import CycleError, TopologicalSorter

import numpy as np
import sympy

from lablint.engine.expr import ExprError, evaluate, parse, substitute, symbol
from lablint.engine.flag import Anchor, Match
from lablint.engine.graph import Claim, ClaimGraph, Quantity, Recomputation
from lablint.engine.hidden_digits import follows, reach
from lablint.engine.profile import Profile
from lablint.engine.propagation import Method, Propagation, PropagationError, propagate
from lablint.engine.rounding import consistent
from lablint.engine.units import Unit, UnitError, parse_unit, ureg

_TRIG = (sympy.sin, sympy.cos, sympy.tan)
_INVERSE = (sympy.asin, sympy.acos, sympy.atan)
DEGREE = sympy.pi / 180
# The numbers written in a formula, exponents aside. A small whole number or a simple fraction
# belongs to the formula itself. Any other, as 1000, 9.8 or 4186, may stand for a quantity with a
# unit or convert one, and the text does not say which.
_NUMBER = re.compile(r"(?<![\w.^])(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?")
PURE = {0.25, 0.5, 0.75, 1.5, *map(float, range(10))}


# A formula written out down to its measured inputs is not checked beyond this size. Real reports
# stay under 50 nodes and 10 levels. A chain that uses each result twice doubles at every link,
# and differentiating 500 nodes or 20 nested functions already takes 0.1 to 0.2 s.
MAX_NODES, MAX_LEVELS = 500, 20

# How many other columns are tried as the source of a column. Real tables stay under 10.
MAX_SOURCES = 20

# A column that spreads by more than this share of its mean holds another setting in every row,
# such as the masses hung on a spring. Repeats of one measurement stay within a few percent.
VARIED = 0.3


def _varies(column: list[float]) -> bool:
    return bool(np.ptp(column) > VARIED * abs(np.mean(column)))


def _shape(expr: sympy.Expr, known: dict[sympy.Expr, tuple[int, int]]) -> tuple[int, int]:
    """Nodes and depth of ``expr`` written out as a tree; ``known`` holds parts measured before."""
    if expr not in known:
        parts = [_shape(arg, known) for arg in expr.args]
        known[expr] = (1 + sum(n for n, _ in parts), 1 + max((d for _, d in parts), default=0))
    return known[expr]


def scale_angles(expr: sympy.Expr, factor: sympy.Expr) -> sympy.Expr:
    """Trig arguments × factor and inverse-trig results ÷ factor.

    Models a calculator left in another angle mode.
    """
    expr = expr.replace(lambda e: e.func in _TRIG, lambda e: e.func(e.args[0] * factor))
    return expr.replace(lambda e: e.func in _INVERSE, lambda e: e / factor)


def has_angles(expr: sympy.Expr) -> bool:
    return bool(expr.has(*_TRIG, *_INVERSE))


def unit_or_none(text: str | None) -> Unit | None:
    """Parsed unit, or None when the unit is missing or not whitelisted."""
    if text is None:
        return None
    try:
        return parse_unit(text)
    except UnitError:
        return None


def conversion(source: str | Unit | None, target_text: str | None) -> float | None:
    """Factor from unit ``source`` (text or pint unit) to ``target_text``.

    None if either unit is unknown or they are incompatible.
    """
    src = unit_or_none(source) if isinstance(source, str) or source is None else source
    dst = unit_or_none(target_text)
    if src is None or dst is None or src.dimensionality != dst.dimensionality:
        return None
    return float(ureg.Quantity(1.0, src).to(dst).magnitude)


def incompatible(a: str | Unit | None, b: str | None) -> bool:
    """Both units are known and measure different dimensions."""
    ua, ub = unit_or_none(a) if isinstance(a, str) else a, unit_or_none(b)
    return ua is not None and ub is not None and ua.dimensionality != ub.dimensionality


def dimensional(unit_text: str | None) -> bool:
    unit = unit_or_none(unit_text)
    return unit is not None and not unit.dimensionless


_TRIG = (sympy.sin, sympy.cos, sympy.tan)


def _is_angle_unit(unit_text: str | None) -> bool:
    unit = unit_or_none(unit_text)
    return unit is not None and unit in (ureg.degree, ureg.radian)


def _to_base(unit: Unit | None) -> float:
    assert unit is not None  # only asked for units that were parsed
    return float(ureg.Quantity(1.0, unit).to_base_units().magnitude)


@dataclass
class Derivation:
    """A derived quantity: its formula expanded down to measured inputs, ready to evaluate."""

    target: str
    # evaluation form: SI base units, or written numbers with the profile's angle unit
    expr: sympy.Expr
    raw: dict[str, float]  # input values as written (column means)
    raw_u: dict[str, float | None]  # input uncertainties as written, None when unknown
    units: dict[str, str | None]
    columns: dict[str, list[float]]  # inputs with two or more measurements
    one_table: bool  # the columns are the rows of one table
    factor: dict[str, float]  # written unit → evaluation unit
    out_factor: float  # evaluation result ÷ out_factor = claim unit
    unit: str | None
    si: bool
    dims_error: dict[str, str] | None = None
    certain: bool = True  # it may call a claim wrong, and not only confirm one
    any_prefix: bool = False  # it says nothing about the power of ten of a claim
    _props: dict[Method, Propagation | None] = field(default_factory=dict, repr=False)

    def env(self, raw: dict[str, float] | None = None) -> dict[str, float]:
        return {k: v * self.factor[k] for k, v in (raw or self.raw).items()}

    def at(self, raw: dict[str, float], expr: sympy.Expr | None = None) -> float:
        return float(evaluate(self.expr if expr is None else expr, self.env(raw))) / self.out_factor

    @cached_property
    def rows(self) -> list[dict[str, float]]:
        """The inputs of every table row, as written. Empty when the columns are not one table."""
        if not (self.columns and self.one_table):
            return []
        cells = zip(*self.columns.values(), strict=True)
        return [{**self.raw, **dict(zip(self.columns, row, strict=True))} for row in cells]

    def row_values(self, expr: sympy.Expr | None = None) -> list[float | None]:
        """The formula applied to each row; None for a row it cannot be applied to (0 V / 0 A)."""
        values: list[float | None] = []
        for row in self.rows:
            try:
                values.append(self.at(row, expr))
            except ExprError:
                values.append(None)
        return values

    @cached_property
    def varied(self) -> bool:
        """Every row is another setting, so the formula belongs to the rows, not to their means."""
        spread = any(map(_varies, self.columns.values()))
        return spread and sum(v is not None for v in self.row_values()) > 1

    def _average(self, expr: sympy.Expr | None = None) -> float:
        return float(np.mean([v for v in self.row_values(expr) if v is not None]))

    def value_of(
        self, expr: sympy.Expr | None = None, raw: dict[str, float] | None = None
    ) -> float:
        if raw is None and self.varied:
            return self._average(expr)
        return self.at(raw or self.raw, expr)

    def agrees(self, claim: Claim) -> bool:
        """The claim is what the formula gives, in any of the ways a correct report uses it.

        The formula may be applied to the column means or to every row and then averaged, and π
        may be taken as 3.14. Where every row is another setting, a report may also quote one row.
        """
        readings = [self.value]
        with contextlib.suppress(ExprError):
            readings.append(self.at(self.raw))
        rows = [v for v in self.row_values() if v is not None]
        if rows:
            readings.append(self._average())
        if self.varied and claim.stat == "value":
            readings += rows
        if self.expr.has(sympy.pi):
            readings.append(self.value_of(self.expr.subs(sympy.pi, sympy.Float("3.14"))))
        return any(consistent(claim.value, r, claim.place) for r in readings)

    @cached_property
    def value(self) -> float:
        return self.value_of()

    @cached_property
    def naive(self) -> float | None:
        """Result when written numbers are used without unit conversion (D-02, M-05).

        Angles inside sin, cos and tan keep their degree/radian conversion, so a calculator
        angle-mode slip is classified as A-02 / M-11 rather than a unit-prefix error (D-02 / M-05).
        An angle used outside them, as in an arc length s = r·θ, is a unit like any other.
        """
        if not self.si:
            return None
        in_trig = {str(s) for f in self.expr.atoms(*_TRIG) for s in f.free_symbols}
        try:
            results = [
                float(
                    evaluate(
                        self.expr,
                        {
                            k: v * self.factor[k]
                            if k in in_trig and _is_angle_unit(self.units[k])
                            else v
                            for k, v in raw.items()
                        },
                    )
                )
                for raw in (self.rows if self.varied else [self.raw])
            ]
        except ExprError:
            return None
        return float(np.mean(results))

    @property
    def has_uncertainty(self) -> bool:
        return all(u is not None for u in self.raw_u.values())

    def propagate(
        self,
        method: Method,
        expr: sympy.Expr | None = None,
        raw: dict[str, float] | None = None,
        raw_u: dict[str, float | None] | None = None,
    ) -> Propagation:
        raw_u = self.raw_u if raw_u is None else raw_u
        uncs = {k: (u or 0.0) * self.factor[k] for k, u in raw_u.items()}
        p = propagate(self.expr if expr is None else expr, self.env(raw), uncs, method)
        k = self.out_factor
        return Propagation(
            p.value / k, p.uncertainty / k, method, {n: c / k for n, c in p.contributions.items()}
        )

    def recomputed(self, method: Method) -> Propagation | None:
        """Propagated uncertainty with the profile's convention.

        None when an input uncertainty is unknown, and for an average over different settings,
        whose uncertainty may as well come from the scatter of the rows.
        """
        if method not in self._props:
            try:
                known = self.has_uncertainty and not self.varied
                self._props[method] = self.propagate(method) if known else None
            except (ExprError, PropagationError):
                self._props[method] = None
        return self._props[method]

    def unit_slip(self, claim: Claim) -> bool:
        """The reported number matches the formula only when the units are not converted."""
        return (
            self.naive is not None
            and not self.agrees(claim)
            and consistent(claim.value, self.naive, claim.place)
        )


def _computable(*readings: Derivation) -> list[Derivation]:
    """The readings that give a number."""
    good = []
    for reading in readings:
        with contextlib.suppress(ExprError):
            _ = reading.value  # evaluated now, so no check meets an ExprError later
            good.append(reading)
    return good


def _any_prefix(readings: list[Derivation], stated: float | None) -> list[Derivation]:
    """The readings of a result of unknown unit, each in the prefix that is nearest to it."""
    good = _computable(*readings)
    for reading in good:
        if not (reading.value and stated):
            continue
        steps = math.log10(abs(reading.value)) - math.log10(abs(stated))
        if 0.9 < abs(steps) < 100:  # further apart than any prefix, nothing is compared
            reading.out_factor *= 10.0 ** round(steps)
            reading.any_prefix = True
            del reading.value  # cached with the factor before
    return good


class Context:
    def __init__(self, graph: ClaimGraph, profile: Profile) -> None:
        self.graph = graph
        self.profile = profile
        self.quantities: dict[str, Quantity] = {q.name: q for q in graph.quantities}
        self.formulas: dict[str, sympy.Expr] = {}
        self.formula_text: dict[str, str] = {}
        for f in graph.formulas:
            if f.target in self.formulas:
                continue
            try:
                expr = parse(f.expr)
            except ExprError:
                continue  # extraction validates formulas; an invalid one is skipped, not fatal
            if expr.free_symbols:  # else it is one row worked out in numbers, not a formula
                self.formulas[f.target] = expr
                self.formula_text[f.target] = f.expr
        for name in [n for n in self.formulas if self._is_theory(n)]:
            del self.formulas[name], self.formula_text[name]
        self._expanded = self._expand_all()
        self._derivations: dict[tuple[str, str | None], Derivation | None] = {}
        # The results that come out as stated, by value and anchor. No other reading accuses them.
        self.confirmed: dict[tuple[float, str], Match] = {}
        self._results: dict[str, bool] = {}

    def confirm(self, source: Claim | Recomputation, computed: float) -> None:
        """The data give the number that ``source`` states."""
        name, stat = (
            (source.quantity, source.stat) if isinstance(source, Claim) else (source.label, None)
        )
        self.confirmed[source.value, source.anchor_id] = Match(
            quantity=name,
            stat=stat,
            value=source.value,
            decimals=source.decimals,
            unit=source.unit,
            computed=computed,
            exact=consistent(source.value, computed, source.place),
            anchor=Anchor(id=source.anchor_id),
        )

    def computed_column(self, name: str) -> bool:
        """The table holds the results of a formula, one per row."""
        q = self.quantities.get(name)
        return name in self.formulas and q is not None and bool(q.values)

    def _holds_results(self, name: str) -> bool:
        """The cells were computed, by a formula of the report or from another column (T² of T)."""
        if name not in self._results:
            cells = self.quantities[name].values or []
            others = [
                q.values
                for q in self.graph.quantities
                if q.values and q.name != name and len(q.values) == len(cells)
            ]
            recomputed = {r.value for r in self.graph.recomputations}
            self._results[name] = (
                self.computed_column(name)
                or 2 * sum(cell in recomputed for cell in cells) > len(cells)
                or any(follows(cells, other) for other in others[:MAX_SOURCES])
            )
        return self._results[name]

    def hidden(self, stat: str, *names: str) -> float:
        """How far digits that the table does not show may move a statistic of these columns."""
        columns = [self.quantities[n].values or [] for n in names]
        return reach(stat, columns, [self._holds_results(n) for n in names])

    def column_of(self, cells: list[float]) -> str | None:
        """The column of the table that holds exactly these numbers."""
        return next((q.name for q in self.graph.quantities if q.values == cells), None)

    def is_step(self, name: str) -> bool:
        """A result with an uncertainty is, or may be, computed from this one."""
        uses = {t for t, e in self.formulas.items() if symbol(name) in e.free_symbols}
        uses |= {  # its formula was not read, so what it is computed from is not known
            c.quantity
            for c in self.graph.claims
            if c.stat == "value" and c.quantity not in self.formulas and not self.base(c.quantity)
        }
        return any(c.quantity in uses and c.uncertainty for c in self.graph.claims)

    def claimed_value(self, name: str) -> Claim | None:
        return next(
            (c for c in self.graph.claims if c.quantity == name and c.stat in ("value", "mean")),
            None,
        )

    def base(self, name: str) -> tuple[float, float | None] | None:
        """Value and uncertainty of a measured or given quantity, as written."""
        q = self.quantities.get(name)
        if q is None:
            return None
        if q.values:
            value = float(np.mean(q.values))
        elif q.value is not None:
            value = q.value
        else:
            return None
        u = q.uncertainty if q.uncertainty is not None else (0.0 if q.kind == "constant" else None)
        return value, u

    def _expand_all(self) -> dict[str, sympy.Expr]:
        """Every formula with its derived inputs replaced by their own formulas.

        A formula is left out when one it needs is missing or circular, when the result holds a
        number ``parse`` would refuse, or when it is too large or too deep to check quickly.
        The formulas are taken in dependency order, each exactly once.
        """
        needs = {
            target: {s for s in expr.free_symbols if s.name in self.formulas}
            for target, expr in self.formulas.items()
        }
        order = TopologicalSorter({t: {s.name for s in inner} for t, inner in needs.items()})
        with contextlib.suppress(CycleError):
            order.prepare()  # formulas in a cycle never come up as ready
        expanded: dict[str, sympy.Expr] = {}
        shapes: dict[sympy.Expr, tuple[int, int]] = {}
        while order.is_active():
            for target in order.get_ready():
                order.done(target)
                if any(s.name not in expanded for s in needs[target]):
                    continue
                values = {s: expanded[s.name] for s in needs[target]}
                # Measured before anything is built: a symbol counts as the formula it stands for.
                stands_for = {s: shapes[e] for s, e in values.items()}
                nodes, levels = _shape(self.formulas[target], stands_for)
                if values and (nodes > MAX_NODES or levels > MAX_LEVELS):
                    continue
                with contextlib.suppress(ExprError):
                    expanded[target] = substitute(self.formulas[target], values)
                    _shape(expanded[target], shapes)
        return expanded

    def expanded(self, target: str) -> sympy.Expr | None:
        """Formula for ``target`` with derived inputs substituted by their own formulas."""
        return self._expanded.get(target)

    def derivation(self, target: str, unit_text: str | None) -> Derivation | None:
        """The formula as a claim confirms it, or else as it may call the claim wrong."""
        key = (target, unit_text)
        if key not in self._derivations:
            readings = self.readings(target, unit_text)
            claims = self._claims(target, unit_text) if len(readings) > 1 else []
            self._derivations[key] = next(
                (r for r in readings if any(map(r.agrees, claims))),
                next((r for r in readings if r.certain), None),
            )
        return self._derivations[key]

    def _claims(self, target: str, unit_text: str | None) -> list[Claim]:
        return [
            c
            for c in self.graph.claims
            if c.quantity == target and c.unit == unit_text and c.stat in ("value", "mean")
        ]

    def _chain(self, target: str) -> set[str]:
        """The target and the quantities it builds on, as far as they have a formula."""
        todo, seen = {target} & self.formulas.keys(), set()
        while todo:
            name = todo.pop()
            seen.add(name)
            inputs = {s.name for s in self.formulas[name].free_symbols}
            todo |= (inputs & self.formulas.keys()) - seen
        return seen

    def _is_theory(self, name: str) -> bool:
        """The formula gives a measured quantity from a result that is computed from it.

        A pendulum report writes T = 2π√(L/g) next to g = 4π²L/T². Nothing but T gives g, so the
        readings of T did not come from the first formula. In a table of settings, such as V and I
        next to V = I·R, the result may as well be a slope, so there both formulas stay unused.
        """
        q = self.quantities.get(name)
        if q is None or self.base(name) is None or (q.values and _varies(q.values)):
            return False
        return any(
            self.base(s.name) is None and name in self._chain(s.name)
            for s in self.formulas[name].free_symbols
        )

    def _numbers(self, target: str) -> set[float]:
        """The numbers written in the formula and in those it builds on."""
        texts = [self.formula_text[name] for name in self._chain(target)]
        return {float(x) for text in texts for x in _NUMBER.findall(text)}

    def readings(self, target: str, unit_text: str | None) -> list[Derivation]:
        """The ways to read the formula: with its inputs converted, or with the written numbers.

        One of them where the units leave no doubt. Both when no unit is written for the result, or
        when a number in the formula may carry a unit.
        """
        expr = self.expanded(target)
        if expr is None:
            return []
        names = sorted(s.name for s in expr.free_symbols)
        raw, raw_u, units, columns = {}, {}, {}, {}
        for name in names:
            base = self.base(name)
            if base is None:
                return []
            raw[name], raw_u[name] = base
            units[name] = self.quantities[name].unit
            if len(self.quantities[name].values or []) > 1:
                columns[name] = list(self.quantities[name].values or [])
        stated = self._stated(target, unit_text)
        if unit_text is None and target in self.quantities:
            unit_text = self.quantities[target].unit
        # An input with no unit written is read as a plain number (a count, a ratio).
        unitless = [n for n in names if units[n] is None]
        in_units = {
            n: ureg.dimensionless if units[n] is None else unit_or_none(units[n]) for n in names
        }
        out_unit = unit_or_none(unit_text)
        tables = {(self.quantities[n].anchor_id, len(v)) for n, v in columns.items()}
        numbers = self._numbers(target)
        # A formula that multiplies by 100 itself gives its result in percent.
        hundred = (
            out_unit == ureg.percent and 100.0 in numbers and ureg.percent not in in_units.values()
        )

        def read(si: bool, dims_error: dict[str, str] | None = None) -> Derivation:
            factor, out_factor = dict.fromkeys(names, 1.0), 1.0
            if si:
                factor = {n: _to_base(in_units[n]) for n in names}
                out_factor = 1.0 if hundred or out_unit is None else _to_base(out_unit)
            degrees = not si and self.profile.angle_unit == "deg"
            return Derivation(
                target,
                scale_angles(expr, DEGREE) if degrees else expr,
                raw,
                raw_u,
                units,
                columns,
                len(tables) == 1,
                factor,
                out_factor,
                unit_text,
                si,
                dims_error,
            )

        plain = read(False)
        if None in in_units.values() or (out_unit is None and (unit_text or unitless == names)):
            return _computable(plain)
        target_unit = out_unit or ureg.dimensionless
        dims_error = self._dimensions(expr, raw, in_units, target_unit)
        if dims_error and "reason" in dims_error and columns:
            # The formula may only fail at the means, as 1/x does for settings around zero.
            last = {**raw, **{n: v[-1] for n, v in columns.items()}}
            dims_error = self._dimensions(expr, last, in_units, target_unit)
        if numbers - PURE - ({100.0} if hundred else set()):
            both = _computable(read(True), plain)
            for reading in both:
                reading.certain = False
            return both
        # shortcut: an angle without a unit under a degree profile keeps the written numbers,
        # so nothing else in that formula is converted; give such angles a unit if it matters.
        degrees = self.profile.angle_unit == "deg" and has_angles(expr)
        if unitless and (dims_error or degrees):
            return _any_prefix([plain], stated)  # the unit that is missing may hide a prefix
        if out_unit is None:
            broken = dims_error is not None and "reason" in dims_error
            both = [plain] if broken else [read(True), plain]
            return _any_prefix(both, stated) if dims_error else _computable(*both)
        if dims_error:
            return _any_prefix([read(True, dims_error), read(False, dims_error)], stated)
        return _computable(read(True))

    def _stated(self, target: str, unit_text: str | None) -> float | None:
        """The number the report gives for ``target``, or the average of its column."""
        q = self.quantities.get(target)
        if q is not None and q.values:
            return float(np.mean(q.values))
        return next((c.value for c in self._claims(target, unit_text)), None)

    @staticmethod
    def _dimensions(
        expr: sympy.Expr,
        raw: dict[str, float],
        in_units: dict[str, Unit | None],
        out_unit: Unit,
    ) -> dict[str, str] | None:
        try:
            result = evaluate(expr, {n: ureg.Quantity(raw[n], in_units[n]) for n in raw})
        except ExprError as exc:
            return {
                "formula": "inconsistent",
                "claim": str(out_unit.dimensionality),
                "reason": str(exc),
            }
        dims = getattr(result, "dimensionality", ureg.dimensionless.dimensionality)
        if dims != out_unit.dimensionality:
            return {"formula": str(dims), "claim": str(out_unit.dimensionality)}
        return None
