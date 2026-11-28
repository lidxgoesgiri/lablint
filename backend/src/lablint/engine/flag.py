"""Flag (PRD 10.7)."""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

Confidence = Literal["likely", "possible", "unclassified"]


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Anchor(_Model):
    id: str
    kind: str | None = None
    span: tuple[int, int] | None = None


class Reading(_Model):
    value: float | None = None
    uncertainty: float | None = None
    unit: str | None = None


class Fingerprint(_Model):
    code: str | None = None
    confidence: Confidence
    reproduced: float | None = None


class Flag(_Model):
    id: str
    check: str
    severity: Literal["error", "warning", "info"]
    anchor: Anchor
    quantity: str | None = None
    reported: Reading | None = None
    expected: Reading | None = None
    trace: list[dict[str, Any]] = []
    fingerprint: Fingerprint | None = None
    explanation_key: str
    # Not in contracts.md v1: other fingerprints when several match ("possible"),
    # and the rendered template text (PRD 10.8).
    alternatives: list[Fingerprint] = []
    explanation: str | None = None
