"""Characters of a PDF made with LaTeX, with the text and the place that they have on paper.

TeX hangs roots, sums and tall brackets from the line, out of a font that gives them no usable
names: a PDF reader finds an "s" high above the formula instead of a root around it.
"""

import re
import unicodedata
from collections.abc import Mapping
from contextlib import suppress
from itertools import pairwise

from pdfminer.pdffont import PDFFont, PDFSimpleFont, PDFType3Font, PDFUnicodeNotDefined
from pdfminer.pdfinterp import PDFResourceManager
from pdfplumber._typing import T_obj
from pdfplumber.page import Page

from lablint.ingestion.pdf_layout import WORD_GAP

# CMEX10, LMMathExtension10, txexs, Kp--M-Ex-Regular. A tag of six letters stands before the name.
_LARGE_SIGNS = re.compile(r"(^|\+)(\w+EX\d+$|txex|.*(Extension|-Ex-))")
# The signs by their place in these fonts, 16 on a line. Before each run of signs stands how far
# they reach down from the line, in letters. Tall brackets and roots are made of pieces.
_RUNS = r"""
1.16 ()[]⌊⌋⌈⌉{}⟨⟩ 0.6 |‖ 1.16 /\
1.76 () 2.36 ()[]⌊⌋⌈⌉{}⟨⟩/\
2.96 ()[]⌊⌋⌈⌉{}⟨⟩/\ 1.76 /\
1.76 ()[][] 0.6 [] 0.9 {}{} 1.8 {} 0.3 { 0.6 |
1.76 () 0.6 () 1.76 ⟨⟩ 1.0 ⊔ 1.4 ⊔ 1.11 ∮ 2.22 ∮ 1.0 ⊙ 1.4 ⊙ 1.0 ⊕ 1.4 ⊕ 1.0 ⊗ 1.4 ⊗
1.0 ∑∏ 1.11 ∫ 1.0 ∪∩⊎∧∨ 1.4 ∑∏ 2.22 ∫ 1.4 ∪∩⊎∧∨
1.0 ∐ 1.4 ∐ 0 ˆˆˆ˜˜˜ 1.76 []⌊⌋⌈⌉{}
1.16 √ 1.76 √ 2.36 √ 2.96 √ 1.76 √ 0.6 √√‖↑↓ 0 ⏞⏞⏟⏟ 0.6 ⇑⇓
"""
_SIGNS = dict(
    enumerate(
        (sign, float(depth))
        for depth, signs in re.findall(r"([\d.]+) (\S+)", _RUNS)
        for sign in signs
    )
)
_SIGNS |= {185: ("∫", 2.22), 205: ("∑", 0.88), 213: ("∑", 1.54)}  # newtxmath
_PLACE = re.compile(r"\(cid:(\d{1,3})\)")
_ACCENTS = dict(
    zip("¯ˆ˜˙¨´`ˇ⃗", "\u0304\u0302\u0303\u0307\u0308\u0301\u0300\u030c\u20d7", strict=True)
)

_SLANTED = re.compile(r"MI|TI\d|SL\d|Ital|Obli")  # CMMI10, CMTI10, CMSL10, LMMathItalic10


class TexFonts(PDFResourceManager):
    """The fonts of a PDF. Those with the signs of LaTeX are called OMX and OMS, as TeX does."""

    def get_font(self, objid: object, spec: Mapping[str, object]) -> PDFFont:
        font = super().get_font(objid, spec)
        if not font.descent and not isinstance(font, PDFType3Font):
            font.descent = -200  # or its letters stand higher than those of the other fonts
        if isinstance(font, PDFSimpleFont):
            if _LARGE_SIGNS.search(str(font.fontname)):
                # Each sign becomes "(cid:<place>)": its name would not tell the four sizes apart.
                font.unicode_map, font.cid2unicode, font.fontname = None, {}, "OMX"
            with suppress(PDFUnicodeNotDefined):
                if font.to_unichr(112) == "√":
                    font.fontname = "OMS"
        return font


def read_tex(page: Page) -> Page:
    """``page`` with the large signs and the accents of LaTeX as they look on paper.

    A sign gets the box that it fills, and ``hangs`` until it is moved to the line of its formula.
    """
    chars = [c for c in page.chars if c["upright"]]
    covered = set()
    above: T_obj = {}  # the sign before this one, which can be the next piece of it
    for char in chars:
        depth = 0.0
        if char["fontname"] == "OMX" and (place := _PLACE.fullmatch(char["text"])):
            char["text"], depth = _SIGNS.get(int(place[1]), (char["text"], 0.0))
        elif char["fontname"] == "OMS" and char["text"] == "√":
            depth = 0.96
        elif char["text"] in ("∑", "∏"):
            char["hangs"] = True  # mathptmx takes a larger one from another font
        if not depth:
            above = {}
            continue
        size = char["size"]
        base = char["bottom"] + char["y0"] - char["matrix"][5]
        bottom = base + depth * size
        if (
            above
            and abs(char["x0"] - above["x0"]) < 0.1
            and abs(base - above["bottom"]) < 0.1 * size
        ):
            above["bottom"] = bottom
            covered.add(id(char))
            continue
        top = base - 0.04 * size
        char["doctop"] += top - char["top"]
        char["top"], char["bottom"], char["hangs"] = top, bottom, True
        above = char
    for accent, letter in pairwise(chars):
        middle = (accent["x0"] + accent["x1"]) / 2
        if accent["text"] in _ACCENTS and letter["x0"] < middle < letter["x1"]:
            letter["text"] = unicodedata.normalize("NFC", letter["text"] + _ACCENTS[accent["text"]])
            covered.add(id(accent))
    if not any(c["text"].isspace() for c in chars):  # TeX writes none
        for a, b in pairwise(chars):
            if _thin_space(a, b):
                b["x0"] = a["x1"] + 1.01 * WORD_GAP * a["size"]
    return page.filter(lambda o: id(o) not in covered) if covered else page


def _thin_space(a: T_obj, b: T_obj) -> bool:
    """TeX puts less room between a number and its unit than between two words.

    The same room inside a number groups its digits, and after a slanted letter it is no space.
    """
    size = a["size"]
    return (
        0.1 * size < b["x0"] - a["x1"] <= WORD_GAP * size
        and abs(a["matrix"][5] - b["matrix"][5]) < 0.1 * size
        and (a["text"] in ")]%" or a["text"].isalnum())
        and b["text"].isalnum()
        and max(a["text"], b["text"]) < "\U0001d400"  # write_formulas takes care of these letters
        and _SLANTED.search(a["fontname"]) is None
        and not (a["text"].isdigit() and b["text"].isdigit())
    )
