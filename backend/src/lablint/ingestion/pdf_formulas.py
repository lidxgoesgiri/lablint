"""Formulas of a PDF page, written on one line as in DOCX: ``g = (4π^2L)/(T^2)``.

A PDF holds characters and bars. That a small 3 is an exponent, or that a number belongs under the
bar of a fraction, only shows in where they stand on the page.
"""

import re
import unicodedata
from bisect import bisect
from collections.abc import Iterable
from itertools import pairwise
from operator import itemgetter
from typing import NamedTuple

from pdfplumber._typing import T_obj
from pdfplumber.page import Page

from lablint.ingestion.pdf_layout import WORD_GAP

# Lengths are in units of the letters beside them.
# An index is this much smaller than its letter, and an exponent stands this much higher. Small
# print on the same line stands about 0.1 higher.
_SMALL, _RAISED = 0.9, 0.2
# An exponent starts this close to its letter. LaTeX leaves 0.22 after a V, which leans over.
_NEXT = 0.25
# The bar of a fraction is this close to the letters over and under it, and about as far from both.
# An underline is at least 0.27 closer to its own letters than to the next line.
_CLOSE, _UNEVEN = 0.4, 0.22
# Both texts stand in the middle of the bar, and one of them is about as wide as the bar. Before the
# small 3 of a cube root there is 0.32 of space.
_MARGIN = 0.35
# shortcut: no formulas on a page with more bars, 20,000 would take 10 s. Such a page is a drawing.
_MAX_BARS = 3000
_MATH_LETTER = re.compile("[\U0001d400-\U0001d7ffℎ]")


class _Formula(NamedTuple):
    """A bar with the characters over and under it.

    For a root, ``over`` is its sign, and the small 3 of a cube root.
    """

    bar: T_obj
    over: list[T_obj]
    under: list[T_obj]


class _Part(NamedTuple):
    """The characters over or under a bar, how far they are from it, and from its ends."""

    chars: list[T_obj]
    gap: float
    margin: float


def write_formulas(page: Page) -> Page:
    """``page`` with each exponent, fraction and root written on the line of its formula."""
    before = ""
    for char in page.chars:
        letter = char["text"]
        if _MATH_LETTER.match(letter):
            # Word leaves less than a space between a name, in plain letters, and its variable.
            name = before.isascii() and before.isalpha()
            char["text"] = " " * name + unicodedata.normalize("NFKC", letter)
        before = letter
    shapes = [*page.rects, *page.lines]
    bars = [s for s in shapes if s["bottom"] - s["top"] < 1.5]
    if len(bars) > _MAX_BARS:
        bars = []
    chars = [c for c in page.chars if c["upright"] and not c["text"].isspace()]
    chars.sort(key=itemgetter("top"))
    tops = [c["top"] for c in chars]

    def around(bar: T_obj) -> list[T_obj]:
        return chars[bisect(tops, bar["top"] - 40) : bisect(tops, bar["top"] + 30)]

    signs = {}
    for char in chars:
        if char["text"] == "√" and (bar := _bar_of(char, bars)):
            signs[id(bar)] = char

    found: list[_Formula] = []
    # One inside another comes first. The bar of a root can be as long as that of its fraction.
    for bar in sorted(bars, key=lambda b: b["x1"] - b["x0"] + 2 * (id(b) in signs)):
        if sign := signs.get(id(bar)):
            formula = _root(sign, bar, around(bar), found, bars)
        else:
            formula = _fraction(bar, around(bar), found, shapes)
        if formula:
            found.append(formula)

    drawn = {id(c): n for n, c in enumerate(page.chars)}
    for formula in found:
        for part in (formula.over, formula.under):
            part.sort(key=lambda c: drawn[id(c)])
            _level_signs(part)
            _level_scripts(part)
        if id(formula.bar) in signs:
            _write_root(formula)
        else:
            _write_fraction(formula, around(formula.bar))
    _level_signs(chars)
    _level_scripts(page.chars)
    written = {id(f.bar) for f in found}
    return page.filter(lambda o: id(o) not in written) if written else page


def _bar_of(sign: T_obj, bars: list[T_obj]) -> T_obj | None:
    """The bar that goes on from the top of a root ``sign``."""
    size = sign["size"]
    lowest = sign["top"] + (0.1 if "hangs" in sign else -0.05) * size
    above = [
        bar for bar in bars if abs(bar["x0"] - sign["x1"]) < 0.05 * size and bar["top"] < lowest
    ]
    return max(above, key=itemgetter("top"), default=None)  # others belong to the line before


def _root(
    sign: T_obj, bar: T_obj, around: list[T_obj], inner: list[_Formula], bars: list[T_obj]
) -> _Formula | None:
    top, size = bar["top"], sign["size"]
    # The box of a high sign ends early. The bar of a fraction below the sign ends the root too.
    ends = [b["top"] for b in bars if _spans(b, sign) and b["top"] > _middle(sign)]
    bottom = min([sign["bottom"] + (0 if "hangs" in sign else 0.5 * size), *ends])
    under = {id(c): c for c in around if _spans(bar, c) and top < _middle(c) < bottom}
    for f in inner:
        if _spans(bar, f.bar) and top < f.bar["top"] < bottom:
            under.update((id(c), c) for c in (*f.over, *f.under))
    degree = [
        c
        for c in around
        if _spans(sign, c) and c["size"] < _SMALL * size and top - 0.5 * size < _middle(c) < bottom
    ]
    return _Formula(bar, [sign, *degree], [*under.values()]) if under else None


def _fraction(
    bar: T_obj, around: list[T_obj], inner: list[_Formula], shapes: list[T_obj]
) -> _Formula | None:
    """The fraction of ``bar``, if text stands close over and under it and fills its width."""
    over = _part(bar, around, inner, True)
    under = _part(bar, around, inner, False) if over else None
    if not over or not under or under.gap - over.gap > _UNEVEN:
        return None
    if min(over.margin, under.margin) > _MARGIN or any(_touch(bar, shape) for shape in shapes):
        return None
    return _Formula(bar, over.chars, under.chars)


def _part(bar: T_obj, around: list[T_obj], inner: list[_Formula], over: bool) -> _Part | None:
    """The text ``over`` or under ``bar``, if it stands there as in a fraction."""

    def away(y: float) -> float:
        return float(bar["top"] - y if over else y - bar["bottom"])

    near, far = ("bottom", "top") if over else ("top", "bottom")
    inside = [c for c in around if _spans(bar, c) and away(_middle(c)) > 0]
    if not inside:
        return None
    first = min(inside, key=lambda c: away(c[near]))
    # The largest letters of its line, as the next line of the text can have larger ones.
    line = [c for c in inside if away(c[near]) < away(first[near]) + 0.65 * first["size"]]
    size = max(c["size"] for c in line)
    gap = away(first[near]) / size  # an exponent or an index can push its letter away from the bar
    if gap > _CLOSE:
        return None
    base = min(line, key=itemgetter("x0"))

    def within(reach: float) -> list[_Formula]:
        """The inner formulas with a letter closer to the bar than ``reach``."""
        return [
            f
            for f in inner
            if _spans(bar, f.bar) and any(0 < away(_middle(c)) < reach for c in (*f.over, *f.under))
        ]

    reach = away(base[far]) + 0.2 * size
    bars = [away(f.bar[near]) for f in within(reach) if f.over[0]["text"] != "√"]
    # The letters beside an inner fraction stand as high as its bar, and can have exponents.
    reach = max([reach, *(at + 0.7 * size for at in bars)])
    nested = {id(c): c for f in within(reach) for c in (*f.over, *f.under)}
    chars = {id(c): c for c in inside if away(_middle(c)) < reach} | nested

    text = sorted(chars.values(), key=itemgetter("x0"))
    end = text[0]["x1"]
    for char in text:
        if char["x0"] - end > size:
            return None  # two columns below one heading
        end = max(end, char["x1"])
    left, right = text[0]["x0"] - bar["x0"], bar["x1"] - end
    if over:  # Word sets an inner fraction closer to the bar than letters
        gap = max(gap, 0.1) if id(first) in nested else away(base[near]) / size
    goes_on = any(
        abs(_middle(c) - _middle(base)) < 0.3 * size and _gap(bar, c) < 0.15 * size
        for c in around
        if id(c) not in chars
        and c["text"] != "√"
        and _SMALL * c["size"] < size  # not the letter that has this fraction as its exponent
    )
    if goes_on or abs(left - right) > _MARGIN * size:
        return None
    return _Part(text, gap, max(left, right) / size)


def _touch(bar: T_obj, shape: T_obj) -> bool:
    """Whether ``shape`` goes on where ``bar`` ends, as the rules around the cells of a table do."""
    return bool(
        shape["top"] < bar["bottom"] + 0.5
        and bar["top"] < shape["bottom"] + 0.5
        and _gap(bar, shape) < 1.7
    )


def _write_fraction(formula: _Formula, around: list[T_obj]) -> None:
    """Both parts side by side within the bar, on the line of the letters beside it."""
    bar, over, under = formula
    size = max(c["size"] for c in (*over, *under))
    top, bottom = _middle(bar) - size / 2, _middle(bar) + size / 2
    letters = (c for c in around if c["size"] > _SMALL * size and "hangs" not in c)
    beside = min(letters, key=lambda c: abs(_middle(c) - _middle(bar)) / c["size"])
    if abs(_middle(beside) - _middle(bar)) < 0.15 * beside["size"]:
        top, bottom = beside["top"], beside["bottom"]
    half = (bar["x0"] + bar["x1"]) / 2
    for part, x0, x1 in ((over, bar["x0"], half), (under, half, bar["x1"])):
        part.sort(key=itemgetter("x0"))
        left, right = part[0]["x0"], max(c["x1"] for c in part)
        scale = min(1, (x1 - x0) / max(right - left, 0.1))
        for char in part:
            char["x0"], char["x1"] = (x0 + scale * (char[side] - left) for side in ("x0", "x1"))
            char["size"] *= scale  # what counts as a space depends on it
            _move(char, top, bottom)
        words = any(b["x0"] - a["x1"] > WORD_GAP * a["size"] for a, b in pairwise(part))
        if words or not re.fullmatch(r"\w+", "".join(c["text"] for c in part)):
            part[0]["text"] = "(" + part[0]["text"]
            part[-1]["text"] += ")"
        part[-1]["x1"], part[-1]["size"] = x1, size
    over[-1]["text"] += "/"


def _write_root(formula: _Formula) -> None:
    sign, *degree = sorted(formula.over, key=itemgetter("size"), reverse=True)
    last = max(formula.under, key=itemgetter("x0"))
    for char in formula.over:
        _move(char, last["top"], last["bottom"])
    sign["text"] = "(" if degree else "sqrt("
    last["text"] += ")"
    if degree:
        for char in degree:
            char["x0"] = char["x1"] = formula.bar["x1"]
        degree[0]["text"] = "^(1/" + degree[0]["text"]
        degree[-1]["text"] += ")"


def _level_signs(chars: list[T_obj]) -> None:
    """Put each sign that TeX hung from the line on the line of the letters at its middle."""
    letters = sorted((c for c in chars if "hangs" not in c), key=_middle)
    middles = [_middle(c) for c in letters]
    for sign in chars:
        at, reach = _middle(sign), 0.15 * sign["size"]  # an index is 0.19 lower
        if "hangs" in sign and (
            beside := letters[bisect(middles, at - reach) : bisect(middles, at + reach)]
        ):
            letter = min(beside, key=lambda c: _gap(sign, c))
            _move(sign, letter["top"], letter["bottom"])
            sign["size"] = max(sign["size"], letter["size"])
            del sign["hangs"]


def _level_scripts(chars: Iterable[T_obj]) -> None:
    """Put each index and exponent on the line of its letter, an exponent after a ``^``.

    As in DOCX, 10 with a raised 3 becomes 10^3 and not 103.
    """
    base: T_obj = {}
    end = 0.0
    raised: list[T_obj] = []
    ahead: list[T_obj] = []  # small characters in a row: raised, they can belong to the next letter
    before = exponent = base
    stacked: bool | None = None  # over the index that was drawn first, or under the exponent
    for char in chars:
        if char["text"].isspace() or not char["upright"]:
            continue
        x0, x1 = char["x0"], char["x1"]
        script = base and _is_script(char, base, end)
        up = bool(script and base["bottom"] - char["bottom"] > _RAISED * base["size"])
        if raised and (not up or char["text"] in "◦∘"):  # g^-1 °C is no g^-1°
            _write_exponent(raised, base)
            raised = []
        if not script:
            if ahead and not _goes_on(ahead[-1], char):
                if _is_ahead(ahead[-1], char):
                    _write_exponent(ahead, char)
                ahead = []
            ahead.append(char)
            base, end, stacked = char, x1, None
            continue
        ahead = []
        if end == base["x1"]:
            char["x0"] = min(x0, end)  # no space in between
        elif x0 < end - 1.5:
            stacked, exponent = up, before
        if stacked and up:
            char["x0"], char["x1"] = end, max(end, x1)
        elif stacked is False and not up:  # the index goes first
            char["x0"] = char["x1"] = base["x1"] - 0.01
            exponent["x1"] = max(exponent["x1"], x1)
        if up:
            raised.append(char)
        else:
            _move(char, base["top"], base["bottom"])
        end, before = max(end, x1), char
    if raised:
        _write_exponent(raised, base)


def _write_exponent(chars: list[T_obj], base: T_obj) -> None:
    _level_scripts(chars)  # it can have an exponent of its own
    # e^(-kt) and e^(-(0.12)(4.0)), but 10^-7 and Ca^2+
    text = "".join(c["text"] for c in chars)
    brackets = re.search(r"\w[^\w.,]+\w|^[-−–+]\d*[^\W\d]", text)
    if text[0] in "◦∘":  # LaTeX has no other degree sign in a formula
        chars[0]["text"], brackets = "°", None
    else:
        chars[0]["text"] = ("^(" if brackets else "^") + chars[0]["text"]
    if brackets:
        chars[-1]["text"] += ")"
    for char in chars:
        _move(char, base["top"], base["bottom"])


def _is_script(char: T_obj, base: T_obj, end: float) -> bool:
    size = base["size"]
    # In a fraction within a fraction, the exponents are as large as the letters.
    raised = _RAISED * size < base["bottom"] - char["bottom"] < 0.5 * size
    return bool(
        (char["size"] < _SMALL * size or raised)
        and min(abs(char["x0"] - end), abs(char["x0"] - base["x1"])) < _NEXT * size
        # A bracket can be as high as a fraction, with the exponent on top.
        and base["top"] - 1.2 * size < _middle(char) < base["bottom"] + 0.3 * size
    )


def _goes_on(char: T_obj, after: T_obj) -> bool:
    """Whether ``after`` stands right after ``char`` in the same line of small characters."""
    size = char["size"]
    return bool(
        abs(size - after["size"]) < 0.1
        and abs(char["bottom"] - after["bottom"]) < 0.1
        and abs(after["x0"] - char["x1"]) < 0.2 * size
    )


def _is_ahead(char: T_obj, letter: T_obj) -> bool:
    """Whether ``char`` is raised right before its ``letter``, as in ^137Cs and °C."""
    size = letter["size"]
    return bool(
        char["size"] < _SMALL * size
        and _RAISED * size < letter["bottom"] - char["bottom"] < 0.6 * size
        and abs(letter["x0"] - char["x1"]) < 0.2 * size
    )


def _spans(bar: T_obj, o: T_obj) -> bool:
    return bool(bar["x0"] < (o["x0"] + o["x1"]) / 2 < bar["x1"])


def _gap(bar: T_obj, o: T_obj) -> float:
    """How far ``o`` starts after the bar, or ends before it."""
    return float(min(abs(o["x0"] - bar["x1"]), abs(bar["x0"] - o["x1"])))


def _middle(o: T_obj) -> float:
    return float(o["top"] + o["bottom"]) / 2


def _move(char: T_obj, top: float, bottom: float) -> None:
    char["doctop"] += top - char["top"]
    char["top"], char["bottom"] = top, bottom
