"""Claim graph (contracts.md section 2, PRD 7.1)."""

from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from lablint.engine.rounding import trailing_zeros, written

MAX_RECOMPUTATIONS = 300
MAX_DECIMALS = 330  # of the smallest number that a float holds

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
    decimals: int = Field(ge=0, le=MAX_DECIMALS)
    anchor_id: str
    source_text: str
    # Not in contracts.md v1: regression claims need their axes (x, y column names).
    x: str | None = None
    y: str | None = None

    @property
    def of_line(self) -> bool:
        """It belongs to a line through two columns, as the standard error of a slope does."""
        return bool(self.x and self.y)

    @property
    def place(self) -> int:
        """Decimal place the value was written to; below zero from the tens up.

        ``decimals`` stops at 0 and cannot say that 2680 ± 20 ends at the tens. Scientific
        notation says it: 2,70 × 10^3 ends at the tens and 3,40 × 10^2 at the units. Otherwise
        the zeros that end a whole number count as written digits only as far as its
        uncertainty reaches (2680 ± 5 ends at the units); without an uncertainty they may all
        hold a place. A count is exact.
        """
        if self.stat == "n":
            return self.decimals
        return _place(self.value, self.uncertainty, self.decimals, self.source_text)


def _place(value: float, uncertainty: float | None, decimals: int, text: str) -> int:
    if decimals:
        return decimals
    if (w := written(value, text)).scientific:
        return w.place
    zeros = trailing_zeros(value)
    if uncertainty:
        zeros = min(zeros, max(0, -written(uncertainty, text).place))
    return -zeros


class Recomputation(_Model):
    """A result of the report, and the arithmetic on the report's own numbers that gives it."""

    label: str = Field(min_length=1, max_length=120)
    value: float
    decimals: int = Field(ge=0, le=MAX_DECIMALS)
    unit: str | None = Field(default=None, max_length=40)
    expr: str = Field(max_length=1500)
    anchor_id: str
    source_text: str
    # Table cells computed with the same wrong formula. The first stands for all of them.
    cells: int = Field(default=1, ge=1)
    # Two readers say that the report took a wrong formula or wrong numbers for this result. Then
    # the claim graph, which repeats the formula of the report, cannot clear it.
    method: bool = False

    @property
    def place(self) -> int:
        """Decimal place the value was written to, as for a claim."""
        return _place(self.value, None, self.decimals, self.source_text)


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
    # Results recomputed without the graph, each from numbers written in the report.
    recomputations: list[Recomputation] = Field(default=[], max_length=MAX_RECOMPUTATIONS)
