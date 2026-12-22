"""Fill explanation templates from a flag and its calculation trace. No LLM (ADR-6, PRD 10.8)."""

import re
from importlib.resources import files
from typing import Any

import yaml

from lablint.engine.flag import Flag

LOCALES = ("en", "id")
# Templates ship inside the package; they are read once at import, never user files.
TEMPLATES: dict[str, dict[str, Any]] = {
    loc: yaml.safe_load(
        files("lablint.explain").joinpath("templates", f"{loc}.yaml").read_text("utf-8")
    )
    for loc in LOCALES
}
_NUMERIC_TEXT = re.compile(r"^[\d.,±\s+eE-]+$")


def _fmt(value: Any, locale: str) -> str:
    if value is None:
        return "—"
    if isinstance(value, bool):
        return {"en": ("yes", "no"), "id": ("ya", "tidak")}[locale][not value]
    if isinstance(value, (int, float)):
        text = f"{value:.6g}"
    elif isinstance(value, dict):
        return ", ".join(f"{k}: {_fmt(v, locale)}" for k, v in value.items())
    elif isinstance(value, (list, tuple)):
        return ", ".join(
            " & ".join(map(str, v)) if isinstance(v, list) else _fmt(v, locale) for v in value
        )
    else:
        text = str(value)
        if not _NUMERIC_TEXT.match(text):
            return str(TEMPLATES[locale]["labels"].get(text, text))
    return text.replace(".", ",") if locale == "id" else text


class _Keep(dict[str, str]):
    """Leaves unknown placeholders visible as {name}, so a missing field never crashes a run."""

    def __missing__(self, key: str) -> str:
        return "{" + key + "}"


def _context(flag: Flag, locale: str, templates: dict[str, Any]) -> _Keep:
    ctx = _Keep(quantity=flag.quantity or "")
    for prefix, reading in (("reported", flag.reported), ("expected", flag.expected)):
        ctx[f"{prefix}_value"] = _fmt(reading.value if reading else None, locale)
        ctx[f"{prefix}_u"] = _fmt(reading.uncertainty if reading else None, locale)
        ctx[f"{prefix}_unit"] = (reading.unit or "") if reading else ""
    if flag.fingerprint:
        ctx["reproduced"] = _fmt(flag.fingerprint.reproduced, locale)
    codes = [fp.code for fp in (flag.fingerprint, *flag.alternatives) if fp and fp.code]
    ctx["mistakes"] = "; ".join(templates["mistakes"].get(code, code) for code in codes)
    for step in flag.trace:
        name = step.get("step", "")
        for key, value in step.items():
            if key != "step":
                ctx.setdefault(f"{name}_{key}", _fmt(value, locale))
    return ctx


def render(flag: Flag, locale: str = "en") -> str:
    templates = TEMPLATES.get(locale, TEMPLATES["en"])
    locale = locale if locale in TEMPLATES else "en"
    ctx = _context(flag, locale, templates)
    key = flag.explanation_key if flag.explanation_key in templates else flag.check
    parts = [templates.get(key, "")]
    if flag.fingerprint and flag.fingerprint.confidence == "possible":
        parts.append(templates["_possible"])
    if any(step.get("step") == "rows" and "use" in step for step in flag.trace):
        parts.append(templates["_rows"])
    if any(step.get("step") == "differ" and step.get("value") for step in flag.trace):
        parts.append(templates["_differ"])
    if any(step.get("step") == "line" for step in flag.trace):
        parts.append(templates["_line"])
    text = " ".join(p.format_map(ctx) for p in parts if p)
    text = re.sub(r"\s+", " ", text)
    return re.sub(r"\s+([.,;:)])", r"\1", text).strip()
