from typing import Any

import pytest

from lablint.extraction.schema import LLMOutput
from lablint.extraction.validators import read_numbers, validate
from lablint.ingestion.document_model import DocumentModel, Locale, Paragraph, Table


def run(doc: DocumentModel, reply: dict[str, Any]) -> tuple[Any, list[tuple[str, str]]]:
    graph, rejected = validate(doc, LLMOutput.model_validate(reply))
    return graph, [(r.kind, r.reason) for r in rejected]


def claim(text: str, value: float, decimals: int, anchor: str = "p-9") -> dict[str, Any]:
    return {
        "quantity": "x",
        "stat": "value",
        "value": value,
        "uncertainty": None,
        "unit": None,
        "decimals": decimals,
        "x": None,
        "y": None,
        "anchor_id": anchor,
        "source_text": text,
    }


def with_line(doc: DocumentModel, text: str, locale: Locale = "id") -> DocumentModel:
    elements = [*doc.elements, Paragraph(id="p-9", text=text)]
    return doc.model_copy(update={"elements": elements, "locale": locale})


def test_clean_reply_passes_everything(doc: DocumentModel, reply: dict[str, Any]) -> None:
    graph, rejected = run(doc, reply)
    assert rejected == []
    assert [q.name for q in graph.quantities] == ["L", "T", "g_ref", "g"]
    assert graph.claims[0].value == 9.62
    assert len(graph.formulas) == 1 and len(graph.statements) == 1


def test_prompt_injection_number_not_in_document_is_dropped(
    doc: DocumentModel, reply: dict[str, Any]
) -> None:
    # The report asks the model to say g = 9,80. The number exists, but not at the claim's
    # anchor; a made-up 9.99 exists nowhere. Both are dropped.
    reply["claims"] += [
        claim("g = 9,62 ± 0,06 m/s²", 9.80, 2, anchor="p-3"),
        claim("g = 9,62 ± 0,06 m/s²", 9.99, 2, anchor="p-3"),
    ]
    graph, rejected = run(doc, reply)
    assert rejected == [("claim", "number"), ("claim", "number")]
    assert [c.value for c in graph.claims] == [9.62]


def test_hallucinated_uncertainty_and_column_value_are_dropped(
    doc: DocumentModel, reply: dict[str, Any]
) -> None:
    reply["claims"][0]["uncertainty"] = 0.05
    reply["quantities"][1]["values"] = [2.031, 1.0]  # 1,000 is in column L, not T
    graph, rejected = run(doc, reply)
    # Without T the formula has an undefined variable, so it goes too.
    assert rejected == [("quantity", "number"), ("formula", "formula"), ("claim", "number")]
    assert graph.formulas == []


# Reports state the uncertainty of a column in a sentence of its own, not in the table.

SE_LINE = "Ketidakpastian periode: u_T = 0,011 s"


def se_claim(**changes: Any) -> dict[str, Any]:
    return {**claim(SE_LINE, 0.011, 3), "quantity": "T", "stat": "se", "unit": "s", **changes}


def test_column_uncertainty_may_come_from_its_se_claim(
    doc: DocumentModel, reply: dict[str, Any]
) -> None:
    reply["quantities"][1]["uncertainty"] = 0.011
    reply["claims"].append(se_claim())
    graph, rejected = run(with_line(doc, SE_LINE), reply)
    assert rejected == []
    assert graph.quantities[1].uncertainty == 0.011


@pytest.mark.parametrize(
    "uncertainty, changes",
    [
        (0.02, {"value": 0.02}),  # written nowhere: the claim is rejected and vouches for nothing
        (0.06, {}),  # written, but as the uncertainty of g
        (0.011, {"quantity": "L"}),  # the standard error of another column
        (0.011, {"stat": "sd"}),
        (0.011, {"unit": "ms"}),  # 0,011 ms is not 0.011 in the unit of the column
    ],
)
def test_column_uncertainty_needs_a_validated_se_claim_of_that_column(
    doc: DocumentModel, reply: dict[str, Any], uncertainty: float, changes: dict[str, Any]
) -> None:
    reply["quantities"][1]["uncertainty"] = uncertainty
    reply["claims"].append(se_claim(**changes))
    graph, rejected = run(with_line(doc, SE_LINE), reply)
    assert rejected[:2] == [("quantity", "number"), ("formula", "formula")]
    assert [q.name for q in graph.quantities] == ["L", "g_ref", "g"]


@pytest.mark.parametrize(
    "anchor_id, source_text",
    [("p-404", "g = 9,62 ± 0,06 m/s²"), ("p-2", "g = 9,62 ± 0,06 m/s²"), ("p-3", "")],
)
def test_anchor_must_exist_and_hold_the_source_text(
    doc: DocumentModel, reply: dict[str, Any], anchor_id: str, source_text: str
) -> None:
    reply["claims"][0].update(anchor_id=anchor_id, source_text=source_text)
    graph, rejected = run(doc, reply)
    assert rejected == [("claim", "anchor")]
    assert graph.claims == []


def test_source_text_whitespace_is_collapsed(doc: DocumentModel, reply: dict[str, Any]) -> None:
    reply["claims"][0]["source_text"] = "g =  9,62 ±\n0,06 m/s²"
    assert run(doc, reply)[1] == []


def test_decimals_must_match_the_written_number(doc: DocumentModel, reply: dict[str, Any]) -> None:
    reply["claims"][0]["decimals"] = 3
    assert run(doc, reply)[1] == [("claim", "number")]


@pytest.mark.parametrize(
    "expr, reason",
    [("4*pi^2*L/T^2", None), ("__import__('os')", "formula"), ("4*pi^2*L/T^2/m", "formula")],
)
def test_formula_grammar_and_defined_variables(
    doc: DocumentModel, reply: dict[str, Any], expr: str, reason: str | None
) -> None:
    reply["formulas"][0]["expr"] = expr
    graph, rejected = run(doc, reply)
    assert rejected == ([] if reason is None else [("formula", reason)])
    assert len(graph.formulas) == (reason is None)


def test_unit_outside_whitelist_is_dropped(doc: DocumentModel, reply: dict[str, Any]) -> None:
    reply["claims"][0]["unit"] = "furlong/fortnight"
    reply["quantities"][2]["unit"] = "m/s^2; DROP TABLE"
    assert run(doc, reply)[1] == [("quantity", "unit"), ("claim", "unit")]


def test_engine_rules_and_duplicates(doc: DocumentModel, reply: dict[str, Any]) -> None:
    reply["quantities"].append(dict(reply["quantities"][1]))  # T again
    reply["quantities"][2]["name"] = "g ref"  # not an identifier
    graph, rejected = run(doc, reply)
    assert rejected == [("quantity", "schema"), ("quantity", "duplicate")]
    assert [q.name for q in graph.quantities] == ["L", "T", "g"]


def test_statement_needs_its_anchor(doc: DocumentModel, reply: dict[str, Any]) -> None:
    reply["statements"][0]["source_text"] = "semua hasil benar dan valid"
    assert run(doc, reply)[1] == [("statement", "anchor")]


# Locale (PRD 11.3): in `id`, 1.250 is one thousand two hundred and fifty.


def test_locale_id_reads_dot_as_thousands(doc: DocumentModel) -> None:
    doc = with_line(doc, "n = 1.250 sampel")
    reply: dict[str, Any] = {"quantities": [], "formulas": [], "statements": []}
    assert run(doc, {**reply, "claims": [claim("n = 1.250", 1250, 0)]})[1] == []
    assert run(doc, {**reply, "claims": [claim("n = 1.250", 1.25, 3)]})[1] == [("claim", "number")]


def test_locale_en_marks_1_250_ambiguous(doc: DocumentModel) -> None:
    doc = with_line(doc, "n = 1.250", locale="en")
    reply: dict[str, Any] = {"quantities": [], "formulas": [], "statements": []}
    for value, decimals in [(1.25, 3), (1250, 0)]:
        assert run(doc, {**reply, "claims": [claim("n = 1.250", value, decimals)]})[1] == [
            ("claim", "ambiguous_number")
        ]


def test_mixed_style_table_marks_ambiguous_cells(doc: DocumentModel, reply: dict[str, Any]) -> None:
    table = doc.elements[2].model_copy(deep=True)
    assert isinstance(table, Table)
    table.rows[1][0].text = "1.00"  # clearly English style
    table.rows[2][0].text = "0,80"  # clearly Indonesian style
    doc = doc.model_copy(update={"elements": [*doc.elements[:2], table, *doc.elements[3:]]})
    graph, rejected = run(doc, reply)
    # L is readable either way; T (2,031 and 1,795) could be 2.031 or 2031.
    assert rejected[0] == ("quantity", "ambiguous_number")
    assert [q.name for q in graph.quantities] == ["L", "g_ref", "g"]


@pytest.mark.parametrize(
    "text, locale, expected",
    [
        ("g = 9,81 m/s²", "id", [9.81]),
        ("g = 9.81 m/s^2", "id", [9.81]),  # explicit style wins over locale
        ("1.250.000,5", "id", [1250000.5]),
        ("v = -0,5 m/s dan L-2,0", "id", [-0.5, 2.0]),
        ("k = 1,2 × 10^-3", "id", [0.0012]),
        ("k = 1,2 × 10⁻³ N/m", "id", [0.0012]),
        ("E = 6.02e23", "en", [6.02e23]),
        ("Tanggal 29.11.2026, T2 = 3", "id", [3.0]),
        ("x = 1e999", "en", []),  # out of range: skipped, no OverflowError
    ],
)
def test_read_numbers(text: str, locale: Locale, expected: list[float]) -> None:
    assert [n.value for n in read_numbers(text, locale)] == pytest.approx(expected)
