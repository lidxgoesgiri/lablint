"""Course profile (PRD 7.3) plus the optional lab profile."""

from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, frozen=True)


class Compatibility(_Model):
    rule: Literal["z_score", "range_overlap"] = "z_score"
    compatible_max: float = Field(default=2.0, gt=0)
    incompatible_min: float = Field(default=3.0, gt=0)

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        if self.compatible_max > self.incompatible_min:
            raise ValueError("compatible_max must not exceed incompatible_min")
        return self


class LabProfile(_Model):
    """Per-lab settings (PRD 7.3, "profil praktikum"). Not in contracts.md v1."""

    resolution: dict[str, float] = {}  # instrument resolution per data column, e.g. {"T": 0.01}


class Profile(_Model):
    propagation: Literal["quadrature", "linear_sum", "max_min"] = "quadrature"
    uncertainty_sig_figs: Literal["one", "one_or_two_if_leading_one", "one_or_two", "two"] = (
        "one_or_two_if_leading_one"
    )
    value_rounding: Literal["match_uncertainty_decimals"] = "match_uncertainty_decimals"
    compatibility: Compatibility = Compatibility()
    require_uncertainty_with_percent_error: bool = True
    angle_unit: Literal["rad", "deg"] = "rad"
    locale: Literal["en", "id"] = "en"
    lab: LabProfile | None = None
