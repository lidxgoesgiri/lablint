import json
from random import Random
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
        (0.011, {"unit": None, "x": "L", "y": "T"}),  # the standard error of a slope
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
    [("p-404", "g = 9,63 ± 0,06 m/s²"), ("p-3", "g = 9,63 ± 0,06 m/s²"), ("p-3", "")],
)
def test_the_source_text_must_be_written_in_the_report(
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
        ("e = 1,602 × 10^-19 C", "id", 1.602e-19, 3, 22),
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
    reply["quantities"][2]["value"] = None  # a constant needs a value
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
        # Lists that are typed without a space.
        ("the points (0.20,0.81) and (1,4.03)", "en", [0.2, 0.81, 1, 4.03]),
        ("t = 0.5,1.0,1.5 s", "id", [0.5, 1, 1.5]),
        ("(1.125,0.250), chi^2 = 8.23,3 degrees", "en", [1.125, 0.25, 8.23, 3]),
        ("1,250,000.5 or 1.250.000,5 in all", "en", [1250000.5, 1250000.5]),  # no lists
    ],
)
def test_read_numbers(text: str, locale: Locale, expected: list[float]) -> None:
    assert [n.value for n in read_numbers(text, locale)] == pytest.approx(expected)


def test_no_text_stops_the_reading_of_numbers() -> None:
    random = Random(1)
    pieces = [*"0123456789", *"0123456789", *".,.,-−–±()/ ^eE", "×10^", "⁻³", " × 10", "e-", "10^"]
    for _ in range(3000):
        text = "".join(random.choices(pieces, k=30))
        for locale in ("id", "en"):
            read_numbers(text, locale, mixed=True)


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


def test_a_constant_of_nature_keeps_all_its_decimals() -> None:
    line = "h = 3.85 x 10^-15 x 1.602 x 10^-19 = 6.17 x 10^-34 J s"
    doc = report(line, "The experiment gave h = (6.17 ± 0.13) x 10^-34 J s.")
    stated = {
        **claim("h = (6.17 ± 0.13) x 10^-34 J s", 6.17e-34, 2, anchor="p-2"),
        "quantity": "h", "unit": "J*s", "uncertainty": 1.3e-35,
    }  # fmt: skip
    graph, rejected = run(doc, {**NO_ITEMS, "claims": [stated]})
    assert rejected == []
    assert graph.claims[0].decimals == 36
    assert run_checks(graph) == []

    def checks(expr: str) -> list[str]:
        product = {
            "label": "h", "value": 6.17e-34, "unit": "J*s", "expr": expr,
            "anchor_id": "p-1", "source_text": line,
        }  # fmt: skip
        graph, _ = run(doc, {**NO_ITEMS, "recomputations": [product]})
        return [f.check for f in run_checks(graph)]

    assert checks("3.85e-15 * 1.602e-19") == []
    assert checks("3.85e-15 * 1.602e-19 / 2") == ["A-02"]


# --- results recomputed from the numbers of the report -------------------------------------------


def report(*lines: str, rows: list[list[str]] | None = None) -> DocumentModel:
    """An English report: lines p-1, p-2, … and one table t-1."""
    elements: list[dict[str, Any]] = [
        {"id": f"p-{i}", "type": "paragraph", "text": text} for i, text in enumerate(lines, 1)
    ]
    if rows:
        cells = [
            [{"id": f"t-1:r{r}:c{c}", "text": text} for c, text in enumerate(row)]
            for r, row in enumerate(rows)
        ]
        elements.append({"id": "t-1", "type": "table", "rows": cells})
    source = {"kind": "docx", "sha256": "0" * 64, "filename": "x.docx"}
    return DocumentModel.model_validate({"source": source, "locale": "en", "elements": elements})


MOLES = {
    "label": "Moles",
    "value": 0.0235,
    "unit": "mol",
    "expr": "0.100 * 23.47 / 1000",
    "anchor_id": "p-2",
    "source_text": "= 2.35 × 10⁻² mol",
}


def recomputed(doc: DocumentModel, **changes: Any) -> list[Any]:
    graph, rejected = validate(
        doc, LLMOutput.model_validate({**NO_ITEMS, "recomputations": [{**MOLES, **changes}]})
    )
    assert rejected == []  # it is no part of the report, so nothing is "left out" of it
    return graph.recomputations


TITRATION = report(
    "The titre was 23.47 mL of 0.100 mol/L NaOH at 23.0 °C.",
    "Moles of NaOH = 0.100 mol/L × 0.02347 L = 2.35 × 10⁻² mol",
    "c = 0.0939 ± 0.0004 mol/L",
)


def test_a_recomputation_from_written_numbers_is_kept() -> None:
    [r] = recomputed(TITRATION)
    assert (r.label, r.value, r.expr) == ("Moles", 0.0235, "0.100 * 23.47 / 1000")
    assert (r.decimals, r.anchor_id) == (4, "p-2")  # read from the text, 2.35 × 10^-2


def test_points_of_a_graph_without_a_space_count_as_written() -> None:
    doc = report("The line goes through (0.20,0.81) and (1.00,4.03).", "The slope is 4.03 N/m.")
    line = {"value": 4.03, "unit": "N/m", "source_text": "The slope is 4.03 N/m"}
    [r] = recomputed(doc, expr="(4.03 - 0.81) / (1.00 - 0.20)", **line)
    assert r.anchor_id == "p-2"


@pytest.mark.parametrize("expr", ["0.100 * 0.02347", "0.100 * 2.347e-2", "100 * 0.02347 / 1000"])
def test_a_number_may_be_written_in_another_power_of_ten(expr: str) -> None:
    assert recomputed(TITRATION, expr=expr)


def test_celsius_may_become_kelvin() -> None:
    assert recomputed(TITRATION, expr="0.100 * 23.47 / 1000 * (23.0 + 273.15)")


@pytest.mark.parametrize("expr", ["3 + 18 / 24", "3 + 18 * 3600 / 86400"])
def test_hours_may_become_days(expr: str) -> None:
    doc = report("The spot took 3 days and 18 hours.", "So Δt = 3.18 days")
    line = {"value": 3.18, "unit": "day", "source_text": "Δt = 3.18 days"}
    [r] = recomputed(doc, expr=expr, **line)
    assert r.expr == expr


@pytest.mark.parametrize(
    "changes",
    [
        {"expr": "0.100 * 23.74 / 1000"},  # 23.74 is written nowhere
        {"expr": "c * V"},
        {"expr": "0.0235"},  # the result itself proves nothing
        {"value": 0.0999},
        {"source_text": "The moles are 2.35 × 10⁻²"},
        {"value": 0.0004, "anchor_id": "p-3", "source_text": "c = 0.0939 ± 0.0004 mol/L"},
        {"label": ""},
    ],
)
def test_a_recomputation_that_is_not_in_the_report_is_dropped(changes: dict[str, Any]) -> None:
    assert recomputed(TITRATION, **changes) == []


@pytest.mark.parametrize("sign", ["±", "+/-", "+-", "+/- "])
def test_a_plus_minus_typed_on_a_keyboard_is_no_minus(sign: str) -> None:
    quote = f"g = 9.62 {sign}0.06 m/s^2"
    item = {**claim(quote, 9.62, 2, anchor="p-1"), "uncertainty": 0.06, "unit": "m/s^2"}
    graph, rejected = run(report(quote), {**NO_ITEMS, "claims": [item]})
    assert rejected == []
    assert [c.uncertainty for c in graph.claims] == [0.06]


def test_a_result_and_its_uncertainty_may_share_a_power_of_ten() -> None:
    doc = report("I = 0.5 × 3.20 kg × (0.0700 m)² = (7.84 ± 0.45) × 10^-3 kg m^2")
    line = {"anchor_id": "p-1", "source_text": "(7.84 ± 0.45) × 10^-3 kg m^2", "unit": "kg*m^2"}
    [r] = recomputed(doc, value=0.00784, expr="0.5 * 3.20 * 0.0700 * 0.0700", **line)
    assert r.decimals == 5
    assert recomputed(doc, value=0.00045, expr="3.20 * 0.0700", **line) == []


@pytest.mark.parametrize(
    ("quote", "stat", "kept_as_p"),
    [
        ("read to ±5 W", "value", False),
        ("read to ±5 W", "mean", False),
        ("read to +/-5 W", "mean", False),
        ("read to +- 5 W", "mean", False),
        ("read to ±5 W", "se", True),
        ("the first is 5 ± 5 W", "mean", True),
    ],
)
def test_the_uncertainty_of_a_column_is_not_its_value(
    quote: str, stat: str, kept_as_p: bool
) -> None:
    rows = [["Run", "P (W)"], ["1", "400"], ["2", "471"], ["3", "540"]]
    doc = report(f"The power is {quote}.", rows=rows)
    power = {
        "name": "P", "kind": "data_column", "unit": "W", "values": [400, 471, 540], "value": None,
        "uncertainty": None, "anchor_id": "t-1", "source_text": "P (W)",
    }  # fmt: skip
    five = {**claim(quote, 5.0, 0, anchor="p-1"), "stat": stat, "unit": "W"}

    def kept(name: str) -> list[str]:
        items = {"quantities": [power], "claims": [{**five, "quantity": name}]}
        graph, rejected = run(doc, {**NO_ITEMS, **items})
        assert rejected == []
        return [c.quantity for c in graph.claims]

    assert kept("P") == ["P"] * kept_as_p
    assert kept("u_P") == ["u_P"]  # its name says what it is, and a formula may give it


def test_a_recomputation_with_the_wrong_anchor_finds_its_line() -> None:
    [r] = recomputed(TITRATION, anchor_id="p-1")
    assert r.anchor_id == "p-2"


TREND = report("The trend line is y = 0.99x − 0.64 and ln V = –0.0187t + 1.78 – 0.5 fits worse.")


@pytest.mark.parametrize(
    ("quote", "value"),
    [
        ("y = 0.99x − 0.64", -0.64),
        ("−0.64", -0.64),
        ("0.99x - 0.64", 0.64),  # what is taken away may be meant as well
        ("ln V = –0.0187t", -0.0187),  # a word processor turns a hyphen into a dash
        ("1.78 – 0.5", -0.5),
    ],
)
def test_a_minus_apart_from_its_number_or_typed_as_a_dash_counts(quote: str, value: float) -> None:
    decimals = len(str(value).partition(".")[2])
    item = {**claim(quote, value, decimals, anchor="p-1"), "stat": "intercept"}
    graph, rejected = run(TREND, {**NO_ITEMS, "claims": [item]})
    assert (rejected, [c.value for c in graph.claims]) == ([], [value])
    doc = report("Points 1.0 and 2.0 give 0.35 and 1.34.", TREND.elements[0].model_dump()["text"])
    expr = "intercept([1.0, 2.0], [0.35, 1.34])"
    [r] = recomputed(doc, value=value, expr=expr, source_text=quote)
    assert (r.value, r.anchor_id) == (value, "p-2")


def test_a_dash_between_two_numbers_is_no_minus() -> None:
    assert [n.value for n in read_numbers("15–25 mL, 128 – 132 °C", "en")] == [15, 25, 128, 132]


def test_a_repeated_recomputation_is_kept_once() -> None:
    [item] = recomputed(TITRATION)
    raw = item.model_dump(exclude={"decimals", "cells", "method"})
    again = {**raw, "expr": "0.100 * 0.02347"}
    output = LLMOutput.model_validate({**NO_ITEMS, "recomputations": [raw, again]})
    graph, _ = validate(TITRATION, output)
    assert len(graph.recomputations) == 1


# --- the shapes of ordinary tables ---------------------------------------------------------------


def column_of(
    doc: DocumentModel, name: str, header: str, values: list[float], anchor: str = "t-1"
) -> list[Any]:
    item = {
        "name": name,
        "kind": "data_column",
        "unit": "s",
        "values": values,
        "value": None,
        "uncertainty": None,
        "anchor_id": anchor,
        "source_text": header,
    }
    _, rejected = run(doc, {**NO_ITEMS, "quantities": [item]})
    return rejected


SWINGS = report(
    rows=[["L (cm)", "10T (s)", "T (s)"], ["40", "12.72", "1.272"], ["50", "14.19", "1.419"]]
)
FALL = report(
    rows=[
        ["Trial", "1", "2", "3"],
        ["t (s)", "0.553", "0.551", "0.555"],
        ["h (m)", "1.50", "1.50", "1.50"],
    ]
)


def test_a_header_inside_another_header_finds_its_own_column() -> None:
    assert column_of(SWINGS, "T", "T (s)", [1.272, 1.419]) == []
    assert column_of(SWINGS, "t10", "10T (s)", [12.72, 14.19]) == []


def test_a_header_with_the_wrong_anchor_finds_its_table() -> None:
    assert column_of(SWINGS, "t10", "10T (s)", [12.72, 14.19], anchor="p-1") == []


def test_measurements_along_a_row_are_read() -> None:
    assert column_of(FALL, "t", "t (s)", [0.553, 0.551, 0.555]) == []


def test_a_value_from_another_row_or_column_is_still_dropped() -> None:
    assert column_of(FALL, "t", "t (s)", [0.553, 1.50, 0.555]) == [("quantity", "number")]
    assert column_of(SWINGS, "T", "T (s)", [1.272, 14.19]) == [("quantity", "number")]


def test_a_name_the_engine_cannot_use_is_rewritten_everywhere() -> None:
    column = {
        "kind": "data_column", "unit": "s", "value": None, "uncertainty": None, "anchor_id": "t-1",
    }  # fmt: skip
    reply = {
        **NO_ITEMS,
        "quantities": [
            {**column, "name": "10T", "values": [12.72, 14.19], "source_text": "10T (s)"},
            {**column, "name": "T", "values": [1.272, 1.419], "source_text": "T (s)"},
        ],
        "formulas": [
            {"target": "T", "expr": "10T/10", "anchor_id": "t-1", "source_text": "T (s)"},
        ],
    }
    graph, rejected = run(SWINGS, reply)
    assert rejected == []
    assert [q.name for q in graph.quantities] == ["x10T", "T"]
    assert graph.formulas[0].expr == "x10T/10"


def test_an_item_quoted_from_another_line_is_kept_with_its_own_line() -> None:
    item = {**claim("23.47 mL", 23.47, 2, anchor="p-2"), "unit": "mL"}
    graph, rejected = run(TITRATION, {**NO_ITEMS, "claims": [item]})
    assert rejected == []
    assert graph.claims[0].anchor_id == "p-1"


def test_text_that_is_written_nowhere_is_still_dropped() -> None:
    # The last quote is written on another line, but is too short to be sure of that.
    for item in (claim("23.47 litres", 23.47, 2, anchor="p-2"), claim("23.0", 23, 1, anchor="p-2")):
        assert run(TITRATION, {**NO_ITEMS, "claims": [item]})[1] == [("claim", "anchor")]


def test_a_column_without_its_values_is_read_from_the_table() -> None:
    item = {
        "name": "T", "kind": "data_column", "unit": "s", "values": None, "value": None,
        "uncertainty": None, "anchor_id": "t-1", "source_text": "T (s)",
    }  # fmt: skip
    graph, rejected = run(SWINGS, {**NO_ITEMS, "quantities": [item]})
    assert rejected == []
    assert graph.quantities[0].values == [1.272, 1.419]
    along = {**item, "name": "t", "source_text": "t (s)"}
    graph, rejected = run(FALL, {**NO_ITEMS, "quantities": [along]})
    assert (rejected, graph.quantities[0].values) == ([], [0.553, 0.551, 0.555])


def test_a_recovered_column_holds_every_run_and_no_summary_row() -> None:
    item = {
        "name": "T", "kind": "data_column", "unit": "s", "values": None, "value": None,
        "uncertainty": None, "anchor_id": "t-1", "source_text": "T (s)",
    }  # fmt: skip

    def runs(*labels: str) -> int:
        rows = [["Run", "T (s)"], *([label, f"1.{i}0"] for i, label in enumerate(labels, 1))]
        graph, _ = run(report(rows=rows), {**NO_ITEMS, "quantities": [item]})
        return len(graph.quantities[0].values or [])

    assert runs("Set 1", "Seri 2", "Sumbu 3") == 3
    assert runs("Run 1", "Run 2", "Nilai rata-rata", "STDEV", "Simpangan baku") == 2
    assert runs("1", "2", "3", "Best", "Rerata") == 3


def test_a_function_written_without_parentheses_is_read() -> None:
    doc = report("Bob height: h = L·(1 - cos theta) with L = 0.800 m and theta = 5°")
    at = {"anchor_id": "p-1"}
    constant = {"kind": "constant", "values": None, "uncertainty": None, **at}
    angle = {"name": "theta", "unit": "degree", "value": 5, "source_text": "theta = 5°"}
    reply = {
        **NO_ITEMS,
        "quantities": [
            {**constant, "name": "L", "unit": "m", "value": 0.8, "source_text": "L = 0.800 m"},
            {**constant, **angle},
        ],
        "formulas": [{"target": "h", "expr": "L*(1 - cos theta)", "source_text": "h = L", **at}],
    }
    graph, rejected = run(doc, reply)
    assert rejected == []
    assert graph.formulas[0].expr == "L*(1 - cos(theta))"


def test_a_percent_error_with_a_name_of_its_own_goes_to_the_measured_result() -> None:
    doc = report("g = 9.62 m/s² against 9.81 m/s²", "The percent error is 47 %.")
    constant = {"values": None, "uncertainty": None, "unit": "m/s^2", "anchor_id": "p-1"}
    measured = {**claim("g = 9.62 m/s²", 9.62, 2, anchor="p-1"), "quantity": "g", "unit": "m/s^2"}
    percent = {
        **claim("percent error is 47 %", 47, 0, anchor="p-2"),
        "quantity": "percent_error", "stat": "percent_error", "unit": "percent",
    }  # fmt: skip
    reply = {
        **NO_ITEMS,
        "quantities": [
            {**constant, "name": "g", "kind": "derived", "value": None, "source_text": "g = 9.62"},
            {**constant, "name": "g_ref", "kind": "constant", "value": 9.81, "source_text": "9.81"},
        ],
        "claims": [measured, percent],
    }
    graph, _ = run(doc, reply)
    assert [c.quantity for c in graph.claims] == ["g", "g"]
    assert [f.check for f in run_checks(graph)] == ["G-04"]


def test_a_percent_error_of_another_result_is_not_moved() -> None:
    doc = report("g = 9.62 m/s² against 9.81 m/s²", "k = 24.1 N/m", "Errors: 3.6 % and 47 %.")
    constant = {"values": None, "uncertainty": None, "unit": "m/s^2", "anchor_id": "p-1"}
    results = [
        {**claim("g = 9.62 m/s²", 9.62, 2, anchor="p-1"), "quantity": "g", "unit": "m/s^2"},
        {**claim("k = 24.1 N/m", 24.1, 1, anchor="p-2"), "quantity": "k", "unit": "N/m"},
    ]

    def percent(quantity: str, text: str, value: float, decimals: int) -> dict[str, Any]:
        item = claim(text, value, decimals, anchor="p-3")
        return {**item, "quantity": quantity, "stat": "percent_error", "unit": "percent"}

    given = {
        **NO_ITEMS,
        "quantities": [
            {**constant, "name": "g", "kind": "derived", "value": None, "source_text": "g = 9.62"},
            {**constant, "name": "g_ref", "kind": "constant", "value": 9.81, "source_text": "9.81"},
        ],
    }
    for errors in (
        [percent("k", "3.6 %", 3.6, 1)],
        [percent("error_g", "47 %", 47, 0), percent("error_k", "3.6 %", 3.6, 1)],
    ):
        graph, _ = run(doc, {**given, "claims": [*results, *errors]})
        assert [c.quantity for c in graph.claims[2:]] == [e["quantity"] for e in errors]


def test_a_quote_with_plain_characters_is_the_text_of_the_report() -> None:
    doc = report("The density is 7.87 g/cm³ against 7.8 × 10⁰ g/cm³.", "Δm = 1.20 − 0.50 g")
    item = {**claim("7.87 g/cm^3", 7.87, 2, anchor="p-1"), "unit": "g/cm^3"}
    minus = claim("1.20 - 0.50 g", 1.2, 2, anchor="p-2")
    graph, rejected = run(doc, {**NO_ITEMS, "claims": [item, minus]})
    assert rejected == []
    # Kept as the report writes it, so the page can still highlight it.
    assert [c.source_text for c in graph.claims] == ["7.87 g/cm³", "1.20 − 0.50 g"]


def test_a_quote_that_cuts_a_number_short_is_dropped() -> None:
    doc = report("We found g = 9.81 m/s² in run 12.")
    for text, value, decimals in (
        ("g = 9.8", 9.8, 1),
        ("g = 9", 9, 0),
        ("run 1", 1, 0),
        ("81 m/s²", 81, 0),
        ("2.", 2, 0),
    ):
        _, rejected = run(doc, {**NO_ITEMS, "claims": [claim(text, value, decimals, anchor="p-1")]})
        assert rejected == [("claim", "anchor")], text
    graph, _ = run(doc, {**NO_ITEMS, "claims": [claim("g = 9.81", 9.81, 2, anchor="p-1")]})
    assert len(graph.claims) == 1


def test_what_a_recomputation_checks_is_not_listed_as_left_out() -> None:
    doc = report(
        "Moles of NaOH = 0.100 mol/L × 0.02347 L = 2.35 × 10⁻² mol at 23.0 °C",
        "The room was at 21.5 °C.",
    )
    given = {"kind": "constant", "unit": "°C", "values": None, "uncertainty": None}
    moles = claim("2.35 × 10⁻² mol", 0.0235, 2, anchor="p-1")
    formula = {"target": "n", "expr": "C*V", "anchor_id": "p-1", "source_text": "0.100 mol/L"}
    items = {
        "quantities": [
            {**given, "name": "c", "value": 0.1, "anchor_id": "p-1", "source_text": "0.100 mol/L"},
            {**given, "name": "room", "value": 21.5, "anchor_id": "p-2", "source_text": "21.5 °C"},
        ],
        "formulas": [formula],
        "claims": [{**moles, "unit": "°C"}],
    }
    left_out = [("quantity", "unit"), ("quantity", "unit"), ("formula", "formula")]
    assert run(doc, {**NO_ITEMS, **items})[1] == [*left_out, ("claim", "unit")]
    check = {
        "label": "Moles", "value": 0.0235, "unit": "mol", "expr": "0.100 * 0.02347",
        "anchor_id": "p-1", "source_text": "2.35 × 10⁻² mol",
    }  # fmt: skip
    graph, rejected = validate(
        doc, LLMOutput.model_validate({**NO_ITEMS, **items, "recomputations": [check]})
    )
    assert len(graph.recomputations) == 1
    assert rejected == []  # no result of the report needs the temperature of the room


def test_an_input_is_left_out_as_long_as_a_result_needs_it() -> None:
    doc = report("The mean of T is 21.5.", "k = T/2 = 10.75", rows=[["T (°C)"], ["21.4"], ["21.6"]])
    column = {"kind": "data_column", "unit": "°C", "value": None, "uncertainty": None}
    here = {"anchor_id": "t-1", "source_text": "T (°C)"}
    items = {
        "quantities": [{**column, **here, "name": "T", "values": [21.4, 21.6]}],
        "formulas": [{"target": "k", "expr": "T/2", "anchor_id": "p-2", "source_text": "k = T/2"}],
        "claims": [
            {**claim("T is 21.5", 21.5, 1, anchor="p-1"), "quantity": "T", "stat": "mean"},
            {**claim("10.75", 10.75, 2, anchor="p-2"), "quantity": "k"},
        ],
    }
    mean = {**MOLES, "value": 21.5, "expr": "mean([21.4, 21.6])", "anchor_id": "p-1"}
    half = {**MOLES, "value": 10.75, "expr": "21.5/2", "anchor_id": "p-2"}
    mean["source_text"], half["source_text"] = "T is 21.5", "10.75"

    def left_out(*recomputations: dict[str, Any]) -> list[str]:
        output = {**NO_ITEMS, **items, "recomputations": list(recomputations)}
        _, rejected = validate(doc, LLMOutput.model_validate(output))
        return [r.item["name"] if r.kind == "quantity" else r.item["target"] for r in rejected]

    assert left_out(half) == ["T"]  # the mean is not checked, and T is why
    assert left_out(mean) == ["k"]  # T is, but k = T/2 cannot use it
    assert left_out(mean, half) == []


def test_a_reference_is_left_out_as_long_as_a_conclusion_needs_it() -> None:
    doc = report("T = (21.4 + 21.6)/2 = 21.5", "This agrees with the 21.0 °C of the label.")
    reference = {
        "name": "T_ref", "kind": "constant", "unit": "°C", "values": None, "value": 21.0,
        "uncertainty": None, "anchor_id": "p-2", "source_text": "21.0 °C",
    }  # fmt: skip
    agrees = {
        "kind": "agrees", "quantity": "T", "reference": "T_ref",
        "anchor_id": "p-2", "source_text": "This agrees with",
    }  # fmt: skip
    mean = {**MOLES, "value": 21.5, "expr": "(21.4 + 21.6)/2", "anchor_id": "p-1"}
    items = {"quantities": [reference], "recomputations": [{**mean, "source_text": "= 21.5"}]}
    assert run(doc, {**NO_ITEMS, **items, "statements": [agrees]})[1] == [("quantity", "unit")]
    assert run(doc, {**NO_ITEMS, **items})[1] == []


def test_a_result_is_left_out_until_it_and_its_uncertainty_are_recomputed() -> None:
    rows = [["Run", "T (°C)"], ["1", "21.4"], ["2", "21.6"], ["mean", "21.5"]]
    doc = report("The mean is 21.5 ± 0.2 °C, half the range of 0.2 °C.", rows=rows)
    lone = {**claim("T (°C)", 21.5, 1, anchor="t-1"), "unit": "°C"}  # quoted by its header
    both = {**claim("21.5 ± 0.2 °C", 21.5, 1, anchor="p-1"), "unit": "°C", "uncertainty": 0.2}
    slope = {
        "name": "x", "kind": "derived", "unit": "°C", "values": None, "value": 21.5,
        "uncertainty": None, "anchor_id": "p-1", "source_text": "21.5 ± 0.2 °C",
    }  # fmt: skip
    items = {"quantities": [slope], "claims": [lone, both]}

    def left_out(*recomputations: tuple[float, str, str, str]) -> list[tuple[str, str]]:
        checks = [
            {**MOLES, "value": value, "expr": expr, "anchor_id": place, "source_text": text}
            for value, expr, place, text in recomputations
        ]
        return run(doc, {**NO_ITEMS, **items, "recomputations": checks})[1]

    cell = (21.5, "mean([21.4, 21.6])", "t-1:r3:c1", "21.5")
    line = (21.5, "mean([21.4, 21.6])", "p-1", "The mean is 21.5")
    half = (0.2, "21.6 - 21.4", "p-1", "range of 0.2")
    assert left_out(cell) == [("claim", "unit")]  # the one in the text, and once
    assert left_out(cell, line) == [("claim", "unit")]
    assert left_out(cell, line, half) == []


def test_a_line_that_only_gives_the_percent_error_is_no_conclusion() -> None:
    doc = report("Percent error against the lens: 1.6 %", "It worked: the error is only 1.6 %.")
    said = {"kind": "percent_error_only", "quantity": "f", "reference": None}
    line = {**said, "anchor_id": "p-1", "source_text": "Percent error against the lens: 1.6 %"}
    judged = {**said, "anchor_id": "p-2", "source_text": "the error is only 1.6 %"}
    graph, rejected = run(doc, {**NO_ITEMS, "statements": [line, judged]})
    assert (rejected, [s.anchor_id for s in graph.statements]) == ([], ["p-2"])


# --- a paragraph of a PDF is one element per printed line ----------------------------------------


def printed(*lines: str, more: tuple[tuple[str, ...], ...] = ()) -> DocumentModel:
    """An English PDF with the lines pg-1:l1, pg-1:l2, …, and with the lines of ``more`` pages."""
    elements = [
        {"id": f"pg-{p}:l{i}", "type": "line", "text": text, "page": p, "bbox": (0, 0, 1, 1)}
        for p, page in enumerate((lines, *more), 1)
        for i, text in enumerate(page, 1)
    ]
    source = {"kind": "pdf", "sha256": "0" * 64, "filename": "x.pdf"}
    return DocumentModel.model_validate({"source": source, "locale": "en", "elements": elements})


WIRE = printed(
    "We measured how thick the wire is in 5 places (0.38, 0.37, 0.39,",
    "0.36 and 0.40 mm), so on average the diameter is",
    "0.38 mm. From Ohms law the resistance is 9.30 ohms. The area is A = pi x",
    "r² = 1.13 x 10^-7 m². The value of the resistivity agrees with the ref-",
    "erence value.",
)


@pytest.mark.parametrize("named", ["pg-1:l3", "pg-1:l4", "pg-1:l1"])
def test_a_quote_may_run_on_into_the_next_line_of_a_pdf(named: str) -> None:
    quote, whole = "A = pi x r^2 = 1.13 x 10^-7 m^2", "A = pi x r² = 1.13 x 10^-7 m²"
    result = {"label": "Area", "value": 1.13e-7, "unit": "m^2", "expr": "pi * (0.38 / 2 / 1000)^2"}
    [r] = recomputed(WIRE, **result, anchor_id=named, source_text=quote)
    # The line that holds the number, so that the page can mark it there.
    assert (r.anchor_id, r.source_text, r.decimals) == ("pg-1:l4", whole, 9)
    item = {**claim(quote, 1.13e-7, 9, anchor=named), "unit": "m^2"}
    formula = {"target": "A", "expr": "pi*r^2", "anchor_id": named, "source_text": quote}
    graph, rejected = run(WIRE, {**NO_ITEMS, "claims": [item], "formulas": [formula]})
    assert rejected == [("formula", "formula")]  # r is not defined, but the quote was found
    assert [(c.anchor_id, c.source_text) for c in graph.claims] == [("pg-1:l4", whole)]


def test_the_number_of_a_quote_over_two_lines_can_be_on_the_first() -> None:
    quote = "The area is A = pi x r² = 1.13 x 10^-7 m². The value"
    doc = printed("Here R = 9.30 ohms and the", "area is unknown. Again we found 9.30 ohms.")
    item = claim("R = 9.30 ohms and the area", 9.3, 2, anchor="pg-1:l2")
    graph, rejected = run(doc, {**NO_ITEMS, "claims": [item]})
    assert rejected == []
    assert graph.claims[0].anchor_id == "pg-1:l1"
    assert run(WIRE, {**NO_ITEMS, "claims": [claim(quote, 9.30, 2)]})[1] == [("claim", "number")]


@pytest.mark.parametrize(
    ("value", "decimals", "place"),
    [(0.38, 2, "pg-1:l3"), (9.3, 2, "pg-1:l3"), (1.13e-7, 9, "pg-1:l4")],
)
def test_a_quote_over_three_lines_is_placed_at_its_number(
    value: float, decimals: int, place: str
) -> None:
    quote = (
        "the diameter is 0.38 mm. From Ohms law the resistance is 9.30 ohms. "
        "The area is A = pi x r² = 1.13 x 10^-7 m²"
    )
    graph, rejected = run(WIRE, {**NO_ITEMS, "claims": [claim(quote, value, decimals)]})
    assert rejected == []
    assert graph.claims[0].anchor_id == place


def test_a_number_cut_by_the_end_of_a_line_is_read_whole() -> None:
    doc = printed("The area of the wire is A = 1.13 x", "10^-7 m² and R = 9.30 ±", "0.05 ohms.")
    area = {**claim("A = 1.13 x 10^-7 m^2", 1.13e-7, 9), "unit": "m^2"}
    r = {**claim("R = 9.30 ± 0.05 ohms", 9.3, 2), "quantity": "R", "uncertainty": 0.05}
    graph, rejected = run(doc, {**NO_ITEMS, "claims": [area, r]})
    assert rejected == []
    assert [c.anchor_id for c in graph.claims] == ["pg-1:l1", "pg-1:l2"]
    constants = [
        {
            "name": item["quantity"],
            "kind": "constant",
            "values": None,
            "anchor_id": "p-9",
            **{key: item[key] for key in ("value", "uncertainty", "unit", "source_text")},
        }
        for item in ({**area, "quantity": "A"}, r)
    ]
    graph, rejected = run(doc, {**NO_ITEMS, "quantities": constants})
    assert rejected == []
    assert [q.anchor_id for q in graph.quantities] == ["pg-1:l1", "pg-1:l2"]


def test_a_number_can_be_cut_at_the_hyphen_of_its_power() -> None:
    doc = printed("The area of the wire is A = 1.13E-", "07 m^2.")
    graph, rejected = run(doc, {**NO_ITEMS, "claims": [claim("A = 1.13E-07 m^2", 1.13e-7, 9)]})
    assert rejected == []
    assert graph.claims[0].anchor_id == "pg-1:l1"


def test_measurements_over_two_lines_of_a_pdf_are_read() -> None:
    values = [0.38, 0.37, 0.39, 0.36, 0.40]
    column = {
        "name": "d",
        "kind": "data_column",
        "unit": "mm",
        "values": values,
        "value": None,
        "uncertainty": None,
        "anchor_id": "pg-1:l2",
        "source_text": "in 5 places (0.38, 0.37, 0.39, 0.36 and 0.40 mm)",
    }
    graph, rejected = run(WIRE, {**NO_ITEMS, "quantities": [column]})
    assert rejected == []
    assert (graph.quantities[0].values, graph.quantities[0].anchor_id) == (values, "pg-1:l1")
    wrong = {**column, "values": [*values, 0.35]}
    assert run(WIRE, {**NO_ITEMS, "quantities": [wrong]})[1] == [("quantity", "number")]


def test_a_word_divided_at_the_end_of_a_line_is_one_word() -> None:
    quote = "The value of the resistivity agrees with the reference value."
    item = {"kind": "agrees", "quantity": "rho", "reference": None, "source_text": quote}
    graph, rejected = run(WIRE, {**NO_ITEMS, "statements": [{**item, "anchor_id": "pg-1:l5"}]})
    assert rejected == []
    assert (graph.statements[0].anchor_id, graph.statements[0].source_text) == ("pg-1:l4", quote)
    # The hyphen of a name or of a range is not the sign of a divided word.
    for lines, quote in (
        (
            ("It agrees with the Newton-", "Raphson method."),
            "agrees with the Newton-Raphson method",
        ),
        (("It agrees for the runs 5-", "and 6-fold."), "agrees for the runs 5- and 6-fold"),
        # A line can also end at the hyphen of a word.
        (("Hambatan rata-", "rata sesuai dengan teori."), "Hambatan rata-rata sesuai"),
        (("It agrees with the half-", "life of the table."), "agrees with the half-life"),
    ):
        items = {**NO_ITEMS, "statements": [{**item, "anchor_id": "p-9", "source_text": quote}]}
        assert run(printed(*lines), items)[1] == []


@pytest.mark.parametrize(
    ("header", "footer"),
    [((), ("{n}",)), ((), ("Page {n} of 3",)), (("Physics lab 4", "Group {n}"), ()), ((), ())],
)
def test_a_quote_runs_on_over_the_end_of_a_page(
    header: tuple[str, ...], footer: tuple[str, ...]
) -> None:
    def page(n: int, *text: str) -> tuple[str, ...]:
        return (*(t.format(n=n) for t in header), *text, *(t.format(n=n) for t in footer))

    first, *more = (
        page(1, "The mean resistance of the", "wire in the five runs"),
        page(2, "is 9.30 ohms.", "This agrees with 9.28 ohms, a differ-"),
        page(3, "ence of 0.2 %."),
    )
    doc = printed(*first, more=tuple(more))
    quotes = ("wire in the five runs is 9.30 ohms.", "agrees with 9.28 ohms, a difference of 0.2 %")
    items = [claim(quotes[0], 9.3, 2), claim(quotes[1], 9.28, 2)]
    graph, rejected = run(doc, {**NO_ITEMS, "claims": items})
    assert rejected == []
    top = len(header)
    assert [c.anchor_id for c in graph.claims] == [f"pg-2:l{top + 1}", f"pg-2:l{top + 2}"]


def test_a_number_at_the_end_of_a_page_can_belong_to_the_text() -> None:
    doc = printed("The mean of the", "runs is", "9.30", more=(("ohms at 20 °C.",),))
    graph, rejected = run(doc, {**NO_ITEMS, "claims": [claim("runs is 9.30 ohms", 9.3, 2)]})
    assert rejected == []
    assert graph.claims[0].anchor_id == "pg-1:l3"


def test_the_same_quote_twice_is_taken_from_the_line_the_model_names() -> None:
    lines = ("Run one: the resistance is", "9.30 ohms.", "Run two: the resistance is", "9.30 ohms.")
    for named, place in (("pg-1:l2", "pg-1:l2"), ("pg-1:l3", "pg-1:l4"), ("pg-1:l4", "pg-1:l4")):
        item = claim("the resistance is 9.30 ohms", 9.3, 2, anchor=named)
        graph, _ = run(printed(*lines), {**NO_ITEMS, "claims": [item]})
        assert graph.claims[0].anchor_id == place


def test_a_short_quote_over_two_lines_is_only_found_where_the_model_names_it() -> None:
    doc = printed("The energy of 23.5 kJ/mol is 58", "% lower than this.", "It is not checked.")
    for named, kept in (("pg-1:l1", 1), ("pg-1:l2", 1), ("pg-1:l3", 0)):
        item = {**claim("58 %", 58, 0, anchor=named), "stat": "percent_error", "unit": "%"}
        graph, rejected = run(doc, {**NO_ITEMS, "claims": [item]})
        assert [c.anchor_id for c in graph.claims] == ["pg-1:l1"] * kept
        assert rejected == [("claim", "anchor")] * (1 - kept)


def test_two_paragraphs_are_not_one_text() -> None:
    doc = report("The resistance is", "9.30 ohms.")
    item = claim("The resistance is 9.30 ohms.", 9.3, 2, anchor="p-1")
    assert run(doc, {**NO_ITEMS, "claims": [item]})[1] == [("claim", "anchor")]
    gone = claim("The resistance is 9.31 ohms.", 9.31, 2, anchor="pg-1:l1")
    pdf = printed("The resistance is", "9.30 ohms.")
    assert run(pdf, {**NO_ITEMS, "claims": [gone]})[1] == [("claim", "anchor")]
