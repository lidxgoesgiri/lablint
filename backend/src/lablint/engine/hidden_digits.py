"""Digits that a table does not show.

A spreadsheet goes on with every digit of a column it computed, such as T² or g per row, and the
report shows a few. A statistic of such a column may then differ from the one its cells give.
Readings are the data itself and hide nothing.
"""

from collections.abc import Callable, Mapping, Sequence
from functools import lru_cache
from typing import Any

import numpy as np

from lablint.engine.rounding import decimals_of, is_round

# In a longer column the rounding of the cells averages out.
MAX_ROWS = 200

Array = np.ndarray[Any, np.dtype[np.float64]]

# What a column of results may be of another column, apart from a factor and a shift: the period
# from ten swings, T², 1/u, √h, ln N, 1/r², sin θ.
_SHAPES: tuple[Callable[[Array], Array], ...] = (
    lambda x: x,
    np.square,
    np.reciprocal,
    np.sqrt,
    np.log,
    lambda x: 1 / np.square(x),
    lambda x: np.sin(np.radians(x)),
)


@lru_cache(maxsize=256)  # each column of a table is compared with all the others
def _half(cells: tuple[float, ...]) -> Array:
    """Half a unit of the last digit that the column shows, for each cell."""
    unit = 10.0 ** -max(map(decimals_of, cells))
    return np.array([0.0 if is_round(x) else 0.5 * unit for x in cells])


def follows(cells: Sequence[float], other: Sequence[float]) -> bool:
    """``cells`` were computed from ``other`` row by row, as far as the digits shown can tell."""
    if len(cells) != len(other) or len(cells) < 3:
        return False
    x, y = np.asarray(other, dtype=float), np.asarray(cells, dtype=float)
    half_x, half_y = _half(tuple(other)), _half(tuple(cells))
    dy = y - y.mean()
    with np.errstate(all="ignore"):
        for shape in _SHAPES:
            u = shape(x)
            du = u - u.mean()
            slope = (du * dy).sum() / (du * du).sum()
            allowed = half_y + abs(slope * (shape(x + half_x) - u))
            if (abs(dy - slope * du) <= allowed).all():  # never so for a nan
                return True
    return False


def _line(x: Array, y: Array) -> dict[str, Array]:
    dx, dy = x - x.mean(-1, keepdims=True), y - y.mean(-1, keepdims=True)
    sxx, sxy, syy = (dx * dx).sum(-1), (dx * dy).sum(-1), (dy * dy).sum(-1)
    slope = sxy / sxx
    slope_u = np.sqrt(np.maximum(syy - slope * sxy, 0) / (x.shape[-1] - 2) / sxx)
    return {
        "slope": slope,
        "slope_u": slope_u,
        "intercept": y.mean(-1) - slope * x.mean(-1),
        "intercept_u": slope_u * np.sqrt(np.square(x).mean(-1)),
        "r2": sxy * sxy / (sxx * syy),
    }


_COLUMN: Mapping[str, Callable[[Array], Array]] = {
    "mean": lambda x: x.mean(-1),
    "sum": lambda x: x.sum(-1),
    "sd": lambda x: x.std(-1, ddof=1),
    "se": lambda x: x.std(-1, ddof=1) / np.sqrt(x.shape[-1]),
}


def reach(stat: str, columns: Sequence[Sequence[float]], rounded: Sequence[bool]) -> float:
    """How far hidden digits of the ``rounded`` columns may move ``stat``.

    Three standard deviations, with every cell off by up to half a unit of its last digit.
    """
    data = [np.asarray(c, dtype=float) for c in columns]
    rows = data[0].size
    if not any(rounded) or rows > MAX_ROWS or any(c.size != rows for c in data):
        return 0.0

    def of(*arrays: Array) -> Array:
        return _COLUMN[stat](*arrays) if stat in _COLUMN else _line(*arrays)[stat]

    total = 0.0
    with np.errstate(all="ignore"):
        for i, cells in enumerate(columns):
            if rounded[i]:
                # one line per cell, with only that cell moved
                step = np.diag(_half(tuple(cells)))
                moved = of(*(c + step if i == j else c + 0 * step for j, c in enumerate(data)))
                total += float(np.square(moved - of(*data)).sum())
    return float(np.sqrt(3 * total)) if np.isfinite(total) else 0.0
