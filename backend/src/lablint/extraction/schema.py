"""What the LLM must return, and what extraction hands back (PRD 11.2, contracts.md).

The LLM models mirror the claim graph, but every field is required (nullable where the graph
has a default). That is the shape strict ``json_schema`` structured outputs accept. Constraints
such as name patterns stay out of the LLM schema; the engine models check them item by item.
"""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

from lablint.engine.graph import ClaimGraph, Stat


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LLMQuantity(_Strict):
    name: str
    kind: Literal["data_column", "constant", "derived"]
    unit: str | None
    values: list[float] | None
    value: float | None
    uncertainty: float | None
    anchor_id: str
    source_text: str


class LLMFormula(_Strict):
    target: str
    expr: str
    anchor_id: str
    source_text: str


class LLMClaim(_Strict):
    quantity: str
    stat: Stat
    value: float
    uncertainty: float | None
    unit: str | None
    decimals: int
    x: str | None
    y: str | None
    anchor_id: str
    source_text: str


class LLMStatement(_Strict):
    kind: Literal["agrees", "disagrees", "percent_error_only"]
    quantity: str
    reference: str | None
    anchor_id: str
    source_text: str


class LLMRecomputation(_Strict):
    label: str
    value: float
    unit: str | None
    expr: str
    anchor_id: str
    source_text: str


class LLMTableFormula(_Strict):
    cell: str
    expr: str


class LLMOutput(_Strict):
    quantities: list[LLMQuantity]
    formulas: list[LLMFormula]
    claims: list[LLMClaim]
    statements: list[LLMStatement]
    # Both are empty in a stored reading of an older prompt.
    table_formulas: list[LLMTableFormula] = []
    recomputations: list[LLMRecomputation] = []


class LLMAnswer(_Strict):
    mark: int
    meaning: str  # before the arithmetic, so that the model works it out first
    unit: str | None
    expr: str | None


class LLMNote(_Strict):
    """What the model works out before it names a mistake. Not stored and not shown."""

    number: str
    report: str
    definition: str
    same: bool


class LLMMistake(_Strict):
    problem: str
    label: str
    value: float
    unit: str | None
    anchor_id: str
    source_text: str
    expr: str


class MethodReading(_Strict):
    """The numbers behind which a formula, a number or a unit is wrong (method_reading.py)."""

    review: list[LLMNote]
    mistakes: list[LLMMistake]


class SecondReading(_Strict):
    """How the hidden numbers of a report are computed (second_reading.py)."""

    answers: list[LLMAnswer]


def output_schema(of: type[BaseModel] = LLMOutput) -> dict[str, Any]:
    schema = of.model_json_schema()
    # Strict structured outputs want every field listed as required, and no defaults.
    for field in schema["properties"].values():
        field.pop("default", None)
    schema["required"] = list(schema["properties"])
    return schema


ItemKind = Literal["quantity", "formula", "claim", "statement"]
RejectReason = Literal[
    "schema",  # the item breaks a claim graph rule (name pattern, missing values, ...)
    "anchor",  # anchor_id unknown, or source_text not found in that element
    "number",  # a number is not written in the document at that anchor
    "ambiguous_number",  # the number is there, but 1.250 could be read two ways
    "formula",  # outside the formula grammar, or uses an undefined variable
    "misfit",  # it does not give the numbers of the table cells it was read for
    "unit",  # not a whitelisted unit
    "duplicate",  # a second quantity with the same name
]


class RejectedItem(BaseModel):
    """An item the validators kept away from the engine. Shown for review, never computed."""

    kind: ItemKind
    reason: RejectReason
    detail: str
    item: dict[str, Any]


class ExtractionResult(BaseModel):
    graph: ClaimGraph
    rejected_items: list[RejectedItem]
    model: str
    prompt_version: str
