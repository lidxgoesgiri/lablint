import json
from typing import Any

import pytest

from lablint.engine import run_checks
from lablint.extraction.schema import LLMOutput
from lablint.extraction.validators import read_numbers, validate
from lablint.ingestion.document_model import DocumentModel, Locale, Paragraph, Table
from tests.unit.extraction.conftest import FIXTURES

NO_ITEMS: dict[str, Any] = {"quantities": [], "formulas": [], "claims": [], "statements": []}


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
    graph, rejected = validate(with_line(doc, SE_LINE), LLMOutput.model_validate(reply))
    # Only the number is left out. The values are in the table, and without the column the
    # formula could not be recomputed at all.
    assert (rejected[0].kind, rejected[0].reason) == ("quantity", "number")
    assert rejected[0].item["uncertainty"] == uncertainty  # the item as the model gave it
    assert [q.name for q in graph.quantities] == ["L", "T", "g_ref", "g"]
    assert graph.quantities[1].uncertainty is None
    assert len(graph.formulas) == 1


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
    "text, locale, value, given, decimals",
    [
        ("I = 6 × 10^-3 A", "id", 6e-3, 0, 3),
        ("k = 1,2 × 10⁻³ N/m", "id", 1.2e-3, 1, 4),
        ("I = 6.0e-3 A", "en", 6e-3, 1, 4),
        ("x = 5,00 × 10^1", "id", 50.0, 2, 1),
        ("rho = 2,70 × 10^3 kg/m^3", "id", 2700.0, 2, 0),  # -1: the claim graph starts at 0
        ("e = 1,602 × 10^-19 C", "id", 1.602e-19, 3, 15),  # 22: the claim graph stops at 15
    ],
)
def test_decimals_of_scientific_notation_come_from_the_text(
    doc: DocumentModel, text: str, locale: Locale, value: float, given: int, decimals: int
) -> None:
    # `given` is what a model counts after the decimal separator of the mantissa.
    claims = [claim(text, value, given)]
    graph, rejected = run(with_line(doc, text, locale), {**NO_ITEMS, "claims": claims})
    assert rejected == []
    assert graph.claims[0].decimals == decimals


def test_wrong_claim_in_scientific_notation_is_flagged() -> None:
    # The data give I = 2 × 10^-3 A. With the 0 decimals of the mantissa, 6 × 10^-3 and
    # 2 × 10^-3 both round to 0, and the claim passed.
    doc = DocumentModel.model_validate_json((FIXTURES / "arus_doc.json").read_text("utf-8"))
    graph, rejected = run(doc, json.loads((FIXTURES / "arus_reply.json").read_text("utf-8")))
    assert rejected == []
    assert [(f.check, f.quantity) for f in run_checks(graph)] == [("A-02", "I")]


# Both numbers have the claim's value: 6,0 × 10^-3 has four decimals, 6 × 10^-3 three.
TWO_CAPACITIES = "Hasil: C teori = 6,0 × 10^-3 F, C ukur = 6 × 10^-3 F"


@pytest.mark.parametrize("given, decimals", [(0, 3), (1, 4), (3, 3), (4, 4)])
def test_claim_takes_the_decimals_of_the_number_its_count_points_at(
    doc: DocumentModel, given: int, decimals: int
) -> None:
    # A model counts the digits after the separator, the mantissa's here: 0 is C ukur's.
    # Taking four from C teori would flag a C ukur of 0,00625 F as A-02.
    claims = [claim(TWO_CAPACITIES, 6e-3, given)]
    graph, rejected = run(with_line(doc, TWO_CAPACITIES), {**NO_ITEMS, "claims": claims})
    assert rejected == []
    assert graph.claims[0].decimals == decimals


def test_claim_written_twice_to_different_places_needs_a_count_that_picks_one(
    doc: DocumentModel,
) -> None:
    claims = [claim(TWO_CAPACITIES, 6e-3, 2)]
    assert run(with_line(doc, TWO_CAPACITIES), {**NO_ITEMS, "claims": claims})[1] == [
        ("claim", "ambiguous_number")
    ]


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


def paragraphs(doc: DocumentModel, *texts: str) -> DocumentModel:
    """An English document with these paragraphs, numbered from p-1."""
    elements = [Paragraph(id=f"p-{i}", text=text) for i, text in enumerate(texts, 1)]
    return doc.model_copy(update={"elements": elements, "locale": "en"})


def test_english_report_without_decimal_commas_reads_1_250_as_a_decimal(doc: DocumentModel) -> None:
    doc = paragraphs(doc, "L = 1.250 m, N = 12,500 counts", "g = 9.81 m/s^2")
    right = [claim("L = 1.250", 1.25, 3, "p-1"), claim("N = 12,500", 12500, 0, "p-1")]
    assert run(doc, {**NO_ITEMS, "claims": right})[1] == []
    wrong = [claim("L = 1.250", 1250, 0, "p-1"), claim("N = 12,500", 12.5, 3, "p-1")]
    assert run(doc, {**NO_ITEMS, "claims": wrong})[1] == [("claim", "number")] * 2


@pytest.mark.parametrize(
    "others", [[], ["g = 9.81 m/s^2", "m = 0,5 kg"]], ids=["no evidence", "both styles"]
)
def test_english_report_that_does_not_settle_its_style_keeps_1_250_ambiguous(
    doc: DocumentModel, others: list[str]
) -> None:
    doc = paragraphs(doc, "n = 1.250", *others)
    for value, decimals in [(1.25, 3), (1250, 0)]:
        claims = [claim("n = 1.250", value, decimals, "p-1")]
        assert run(doc, {**NO_ITEMS, "claims": claims})[1] == [("claim", "ambiguous_number")]


@pytest.mark.parametrize(
    "text, locale, value",
    [
        ("s = 0.014 s", "en", 0.014),
        ("s = 0,014 s", "en", 0.014),
        ("s = 0.014 s", "id", 0.014),  # not 14
        ("m = 1234.567 g", "id", 1234.567),
    ],
)
def test_number_that_cannot_be_a_grouped_integer_is_a_decimal(
    text: str, locale: Locale, value: float
) -> None:
    # A group of thousands never starts with 0 and never has four digits, so these are decimals
    # even where 1.250 is ambiguous.
    numbers = read_numbers(text, locale, mixed=True)
    assert [(n.value, n.decimals, n.ambiguous) for n in numbers] == [(value, 3, False)]


def test_english_report_with_decimal_points_is_checked() -> None:
    # What a free model returned on production for a hand-written English report that states
    # g = 9.97 where its data give 9.79. L = 1.200, T = 2.200, s = 0.014 and u(T) = 0.006 were
    # rejected as ambiguous, the column and the formula went with them, and nothing was checked.
    doc = DocumentModel.model_validate_json((FIXTURES / "pendulum_en_doc.json").read_text("utf-8"))
    graph, rejected = run(doc, json.loads((FIXTURES / "pendulum_en_reply.json").read_text("utf-8")))
    assert rejected == []
    assert [(q.name, q.uncertainty) for q in graph.quantities] == [
        ("L", 0.005),
        ("T", 0.006),
        ("g", None),
    ]
    assert [(c.quantity, c.stat) for c in graph.claims] == [
        ("T", "mean"),
        ("T", "sd"),
        ("T", "se"),
        ("g", "value"),
    ]
    assert [f.target for f in graph.formulas] == ["g"]
    flags = run_checks(graph)
    assert [(f.check, f.quantity, f.reported and f.reported.value) for f in flags] == [
        ("A-02", "g", 9.97)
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


# Data files. A spreadsheet stores numbers, and ingestion prints them with a decimal point
# whatever the style of the report: the fixture is an Indonesian report merged with its XLSX.


@pytest.fixture
def data_doc() -> DocumentModel:
    text = (FIXTURES / "tegangan_xlsx_doc.json").read_text("utf-8")
    return DocumentModel.model_validate_json(text)


@pytest.fixture
def data_reply() -> dict[str, Any]:
    reply: dict[str, Any] = json.loads((FIXTURES / "tegangan_xlsx_reply.json").read_text("utf-8"))
    return reply


def test_data_file_column_is_read_with_a_decimal_point(
    data_doc: DocumentModel, data_reply: dict[str, Any]
) -> None:
    graph, rejected = run(data_doc, data_reply)
    assert rejected == []
    assert graph.quantities[0].values == [1.523, 3.046, 4.512, 6.021]
    assert run_checks(graph) == []  # the mean the report states, 3,776 V, is right


def test_data_file_column_is_not_read_as_thousands(
    data_doc: DocumentModel, data_reply: dict[str, Any]
) -> None:
    # A model that follows the style of the report returns 1523 for the cell 1.523. That passed,
    # and the right mean was flagged as off by a factor of 10^-3.
    data_reply["quantities"][0]["values"] = [1523.0, 3046.0, 4512.0, 6021.0]
    graph, rejected = run(data_doc, data_reply)
    assert rejected == [("quantity", "number")]
    assert run_checks(graph) == []


def test_data_file_cell_beside_a_typed_decimal_comma_is_not_ambiguous(
    data_doc: DocumentModel, data_reply: dict[str, Any]
) -> None:
    # A note typed into the sheet has a decimal comma, a number cell such as 0.5 has a point:
    # the table shows both styles.
    table = data_doc.elements[1]
    assert isinstance(table, Table)
    table.rows[0][0].text = "Skala 0,5 V"
    table.rows[1][0].text = "0.5"
    assert run(data_doc, data_reply)[1] == []


def test_single_value_in_a_data_file_cell_is_read_with_a_decimal_point(
    data_doc: DocumentModel,
) -> None:
    cell = {"anchor_id": "d1:t-1:r1:c1", "source_text": "1.523"}
    constant = {"name": "V1", "kind": "constant", "unit": "V", "values": None, "value": 1.523}
    reply = {
        **NO_ITEMS,
        "quantities": [{**constant, "uncertainty": None, **cell}],
        "claims": [{**claim("1.523", 1.523, 3), **cell}],
    }
    assert run(data_doc, reply)[1] == []


def test_table_of_the_report_itself_keeps_the_style_of_the_report(
    data_doc: DocumentModel, data_reply: dict[str, Any]
) -> None:
    # The same table typed into the report: in `id`, 1.523 is 1523 there.
    doc = DocumentModel.model_validate_json(data_doc.model_dump_json().replace("d1:", ""))
    data_reply["quantities"][0]["anchor_id"] = "t-1"
    assert run(doc, data_reply)[1] == [("quantity", "number")]


@pytest.mark.parametrize(
    "text, locale, expected",
    [
        ("g = 9,81 m/s²", "id", [9.81]),
        ("g = 9.81 m/s^2", "id", [9.81]),  # explicit style wins over locale
        ("1.250.000,5", "id", [1250000.5]),
        ("v = -0,5 m/s dan L-2,0", "id", [-0.5, 2.0]),
        ("k = 1,2 × 10^-3", "id", [0.0012]),
        ("k = 1,2 × 10⁻³ N/m", "id", [0.0012]),
        ("I = (1,52 ± 0,03) × 10^-3 A", "id", [0.00152, 0.00003]),
        ("I = (1.52 ± 0.03) × 10⁻³ A", "en", [0.00152, 0.00003]),
        ("q = (2.4 +/- 0.1)e-5 C", "en", [2.4e-5, 1e-6]),
        ("E = 6.02e23", "en", [6.02e23]),
        ("Tanggal 29.11.2026, T2 = 3", "id", [3.0]),
        ("x = 1e999", "en", []),  # out of range: skipped, no OverflowError
    ],
)
def test_read_numbers(text: str, locale: Locale, expected: list[float]) -> None:
    assert [n.value for n in read_numbers(text, locale)] == pytest.approx(expected)


def test_grouped_scientific_claim_and_tiny_values_are_validated(doc: DocumentModel) -> None:
    text = "I = (1.52 ± 0.03) × 10^-3 A, e = 1.6e-19 C"
    reply = {
        **NO_ITEMS,
        "claims": [
            {
                "quantity": "I",
                "stat": "value",
                "value": 0.00152,
                "uncertainty": 0.00003,
                "unit": "A",
                "decimals": 2,
                "x": None,
                "y": None,
                "anchor_id": "p-9",
                "source_text": text,
            }
        ],
    }
    graph, rejected = run(with_line(doc, text, locale="en"), reply)
    assert rejected == []
    assert graph.claims[0].value == pytest.approx(0.00152)
    assert graph.claims[0].uncertainty == pytest.approx(0.00003)

    # A wrong tiny value (3.2e-19) must not match 1.6e-19.
    wrong_tiny = {
        **NO_ITEMS,
        "claims": [
            {
                "quantity": "e",
                "stat": "value",
                "value": 3.2e-19,
                "uncertainty": None,
                "unit": "C",
                "decimals": 1,
                "x": None,
                "y": None,
                "anchor_id": "p-9",
                "source_text": text,
            }
        ],
    }
    assert run(with_line(doc, text, locale="en"), wrong_tiny)[1] == [("claim", "number")]
