"""Units from table headers such as "T (s)", "L / cm" and "m [kg]"."""

import re

_HEADER_UNIT = re.compile(
    r"^\s*(?P<name>.*?\S)\s*(?:\((?P<paren>[^()]+)\)|\[(?P<bracket>[^\[\]]+)\]|\s/\s*(?P<slash>\S+))\s*$"
)


def header_unit(text: str) -> str | None:
    """Unit written in a column header, or None. "L/cm" without spaces is not read as a unit."""
    m = _HEADER_UNIT.match(text)
    if not m:
        return None
    unit = (m["paren"] or m["bracket"] or m["slash"]).strip()
    return unit or None
