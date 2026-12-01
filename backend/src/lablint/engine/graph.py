"""Claim graph (contracts.md section 2, PRD 7.1)."""

from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

Name = Field(pattern=r"^[A-Za-z][A-Za-z0-9_]*$", max_length=64)


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, frozen=True)


class Quantity(_Model):
    name: str = Name
    kind: Literal["data_column", "constant", "derived"]
    unit: str | None = None
    values: list[float] | None = None
    value: float | None = None
    uncertainty: float | None = Field(default=None, ge=0)
    anchor_id: str
    source_text: str

    @model_validator(mode="after")
    def _has_numbers(self) -> Self:
        if self.kind == "data_column" and not self.values:
            raise ValueError("data_column needs non-empty values")
        if self.kind == "constant" and self.value is None:
            raise ValueError("constant needs a value")
        return self


class Formula(_Model):
    target: str = Name
    expr: str = Field(max_length=200)
    anchor_id: str
    source_text: str


Stat = Literal["value", "mean", "sd", "se", "n", "slope", "intercept", "r2", "percent_error"]


class Claim(_Model):
    quantity: str = Name
    stat: Stat
    value: float
    uncertainty: float | None = Field(default=None, ge=0)
    unit: str | None = None
    decimals: int = Field(ge=0, le=15)
    anchor_id: str
    source_text: str
    # Not in contracts.md v1: regression claims need their axes (x, y column names).
    x: str | None = None
    y: str | None = None


class Statement(_Model):
    kind: Literal["agrees", "disagrees", "percent_error_only"]
    quantity: str = Name
    reference: str | None = None
    anchor_id: str
    source_text: str


class ClaimGraph(_Model):
    version: Literal[1] = 1
    quantities: list[Quantity] = []
    formulas: list[Formula] = []
    claims: list[Claim] = []
    statements: list[Statement] = []
