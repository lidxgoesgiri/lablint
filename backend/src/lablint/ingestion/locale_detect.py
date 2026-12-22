"""Guess the number style of a document: `id` (1.250,5) or `en` (1,250.5). PRD 11.3."""

import re
from collections.abc import Iterable

from lablint.ingestion.document_model import Locale

_NUMBER = re.compile(r"(?<![\d.,])\d+(?:[.,]\d+)+")
_GROUPED = re.compile(r"[1-9]\d{0,2}(?:(?:,\d{3})+\.\d+|(?:\.\d{3})+,\d+)")
_HEADING = re.compile(r"\s+[A-Z]")  # "2.1 Dasar Teori" is a section number, not a decimal


def split_lists(text: str) -> str:
    """``text`` with a space after each comma of a list such as 1.5,2.3, which is no number."""

    def split(m: re.Match[str]) -> str:
        listed = "." in m[0] and "," in m[0] and not _GROUPED.fullmatch(m[0])
        return m[0].replace(",", ", ") if listed else m[0]

    return _NUMBER.sub(split, text)


def number_style(token: str) -> Locale | None:
    """Style of one number token, or None when it could be either (e.g. "1.250")."""
    dot, comma = token.rfind("."), token.rfind(",")
    if dot >= 0 and comma >= 0:
        return "id" if comma > dot else "en"
    sep = "." if dot >= 0 else ","
    groups = token.split(sep)
    if len(groups) > 2:
        # Repeated separators are thousands groups ("1.250.000"), or a date or version.
        if all(len(g) == 3 for g in groups[1:]):
            return "id" if sep == "." else "en"
        return None
    whole, frac = groups
    # "1.250" may be 1250 or 1.25. A group of thousands never starts with 0 ("0.014") and never
    # follows more than three digits ("1234.567"), so there the separator is the decimal mark.
    if len(frac) == 3 and len(whole) <= 3 and not whole.startswith("0"):
        return None
    return "en" if sep == "." else "id"


def detect_locale(texts: Iterable[str]) -> Locale:
    votes = {"id": 0, "en": 0}
    for text in map(split_lists, texts):
        for m in _NUMBER.finditer(text):
            if not text[: m.start()].strip() and _HEADING.match(text, m.end()):
                continue
            style = number_style(m[0])
            if style:
                votes[style] += 1
    # Ties and documents without decimals default to Indonesian, the main audience.
    return "en" if votes["en"] > votes["id"] else "id"
