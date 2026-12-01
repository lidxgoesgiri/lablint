"""Contract models: shapes from docs/features/contracts.md and PRD 7.3 / 10.7."""

from typing import Any

import pytest
from pydantic import ValidationError

from lablint.engine import ClaimGraph, Flag, Profile

CONTRACT_GRAPH: dict[str, Any] = {
    "version": 1,
    "quantities": [
        {
            "name": "T",
            "kind": "data_column",
            "unit": "s",
            "values": [2.031, 2.024, 2.022],
            "uncertainty": 0.011,
            "anchor_id": "pg-2:t1",
            "source_text": "T (s)",
        },
        {
            "name": "g_ref",
            "kind": "constant",
            "unit": "m/s^2",
            "value": 9.81,
            "uncertainty": 0.0,
            "anchor_id": "pg-1:l12",
            "source_text": "g = 9,81 m/s²",
        },
    ],
    "formulas": [
        {
            "target": "g",
            "expr": "4*pi^2*L/T^2",
            "anchor_id": "eq-4",
            "source_text": "g = 4π^2 L / T^2",
        },
    ],
    "claims": [
        {
            "quantity": "g",
            "stat": "value",
            "value": 9.62,
            "uncertainty": 0.06,
            "unit": "m/s^2",
            "decimals": 2,
            "anchor_id": "pg-3:l7",
            "source_text": "g = 9,62 ± 0,06 m/s²",
        },
    ],
    "statements": [
        {
            "kind": "agrees",
            "quantity": "g",
            "reference": "g_ref",
            "anchor_id": "pg-4:l2",
            "source_text": "nilai g sesuai dengan nilai referensi",
        },
    ],
}

CONTRACT_FLAG = {
    "id": "flg_9f2c",
    "check": "B-01",
    "severity": "error",
    "anchor": {"kind": "paragraph", "id": "p-14", "span": [22, 41]},
    "quantity": "g",
    "reported": {"value": 9.62, "uncertainty": 0.06, "unit": "m/s^2"},
    "expected": {"value": 9.62, "uncertainty": 0.11, "unit": "m/s^2"},
    "trace": [
        {"step": "formula", "expr": "4*pi^2*L/T^2"},
        {"step": "inputs", "L": [1.000, 0.002, "m"], "T": [2.026, 0.011, "s"]},
        {"step": "relative_terms", "L": 0.0020, "T": 0.01086},
        {"step": "combine", "method": "quadrature", "relative": 0.01104, "absolute": 0.106},
        {"step": "round", "rule": "one_or_two_if_leading_one", "result": 0.11},
    ],
    "fingerprint": {"code": "M-01", "confidence": "likely", "reproduced": 0.06},
    "explanation_key": "B-01.M-01",
}


def test_contract_graph_round_trips() -> None:
    graph = ClaimGraph.model_validate(CONTRACT_GRAPH)
    assert graph.quantities[0].values == [2.031, 2.024, 2.022]
    assert graph.claims[0].decimals == 2
    dumped = graph.model_dump(mode="json", exclude_none=True)
    assert ClaimGraph.model_validate(dumped) == graph


def test_graph_rejects_unknown_fields_and_bad_enums() -> None:
    bad = {**CONTRACT_GRAPH, "extra": 1}
    with pytest.raises(ValidationError):
        ClaimGraph.model_validate(bad)
    claim = {**CONTRACT_GRAPH["claims"][0], "stat": "median"}
    with pytest.raises(ValidationError):
        ClaimGraph.model_validate({**CONTRACT_GRAPH, "claims": [claim]})


@pytest.mark.parametrize(
    "patch",
    [
        {"kind": "data_column", "values": []},
        {"kind": "data_column", "values": None},
        {"kind": "constant", "value": None, "values": None},
        {"uncertainty": -0.1},
        {"values": [1.0, float("nan")]},
        {"name": "__import__"},
        {"name": "a.b"},
    ],
)
def test_quantity_validation(patch: dict[str, Any]) -> None:
    q = {**CONTRACT_GRAPH["quantities"][0], **patch}
    with pytest.raises(ValidationError):
        ClaimGraph.model_validate({**CONTRACT_GRAPH, "quantities": [q]})


def test_profile_defaults_match_prd_7_3() -> None:
    assert Profile().model_dump(exclude={"lab"}) == {
        "propagation": "quadrature",
        "uncertainty_sig_figs": "one_or_two_if_leading_one",
        "value_rounding": "match_uncertainty_decimals",
        "compatibility": {"rule": "z_score", "compatible_max": 2.0, "incompatible_min": 3.0},
        "require_uncertainty_with_percent_error": True,
        "angle_unit": "rad",
        "locale": "en",
    }


def test_profile_rejects_inverted_thresholds() -> None:
    with pytest.raises(ValidationError):
        Profile.model_validate({"compatibility": {"compatible_max": 3.0, "incompatible_min": 2.0}})


def test_contract_flag_parses() -> None:
    flag = Flag.model_validate(CONTRACT_FLAG)
    assert flag.fingerprint is not None
    assert flag.fingerprint.confidence == "likely"
    assert flag.anchor.span == (22, 41)
    with pytest.raises(ValidationError):
        Flag.model_validate({**CONTRACT_FLAG, "severity": "fatal"})
