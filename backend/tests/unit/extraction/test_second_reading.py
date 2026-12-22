"""The numbers that a first reading calls wrong are read again by a model that cannot see them."""

import json
from typing import Any

import pytest

from lablint.engine import Flag, run_checks
from lablint.extraction import FallbackClient, MemoryCache, extract
from lablint.extraction.client import ModelError
from lablint.extraction.second_reading import hide
from lablint.ingestion.document_model import DocumentModel
from tests.unit.extraction.conftest import Script, make_client, ok

DILUTION = (
    "Each 1000 kg of pond water at 31.5 per mille needs 260 kg of water to reach 25 per mille."
)


def document(*lines: str, table: list[list[str]] | None = None) -> DocumentModel:
    elements: list[dict[str, Any]] = [
        {"id": f"p-{i}", "type": "paragraph", "text": text} for i, text in enumerate(lines, 1)
    ]
    if table:
        rows = [
            [{"id": f"t-1:r{r}:c{c}", "text": text} for c, text in enumerate(row)]
            for r, row in enumerate(table)
        ]
        elements.append({"id": "t-1", "type": "table", "rows": rows})
    return DocumentModel.model_validate(
        {
            "source": {"kind": "docx", "filename": "report.docx", "sha256": "0" * 64},
            "locale": "en",
            "elements": elements,
        }
    )


def first(expr: str, value: float = 260.0, **more: Any) -> dict[str, Any]:
    """A first reading with one recomputation."""
    recomputation = {
        "label": "Water to add",
        "value": value,
        "unit": "kg",
        "expr": expr,
        "anchor_id": "p-1",
        "source_text": DILUTION,
        **more,
    }
    return {
        "quantities": [],
        "formulas": [],
        "claims": [],
        "statements": [],
        "table_formulas": [],
        "recomputations": [recomputation],
    }


def second(*exprs: str | None) -> dict[str, Any]:
    return {
        "answers": [
            {"mark": i, "meaning": "how it follows", "unit": "kg", "expr": expr}
            for i, expr in enumerate(exprs, 1)
        ]
    }


def flags(script: Script, doc: DocumentModel | None = None) -> list[Flag]:
    client, _ = make_client(script)
    result = extract(doc or document(DILUTION), cache=MemoryCache(), client=client)
    return run_checks(result.graph)


def test_a_wrong_formula_of_the_first_reading_blames_nobody() -> None:
    wrong = ok(first("1000*(31.5 - 25)/31.5"))
    assert flags([wrong, ModelError("gone")])  # what the first reading says
    assert flags([wrong, ok(second("1000*(31.5 - 25)/25"))]) == []


def test_a_number_that_both_readings_call_wrong_stays_flagged() -> None:
    doc = document(DILUTION.replace("260", "290"))
    reading = first("1000*(31.5 - 25)/25", 290.0, source_text="290 kg")
    [flag] = flags([ok(reading), ok(second("1000*31.5/25 - 1000"))], doc)
    assert flag.expected and flag.expected.value == 260


def test_two_readings_that_disagree_blame_nobody() -> None:
    assert flags([ok(first("1000*(31.5 - 25)/31.5")), ok(second("1000*25/31.5"))]) == []


@pytest.mark.parametrize("answer", [None, "260", "1000*(35.1 - 25)/25", "pond - water"])
def test_an_answer_that_computes_nothing_settles_nothing(answer: str | None) -> None:
    assert len(flags([ok(first("1000*(31.5 - 25)/31.5")), ok(second(answer))])) == 1


def test_the_second_reader_does_not_see_the_number() -> None:
    client, provider = make_client([ok(first("1000*(31.5 - 25)/31.5")), ok(second(None))])
    extract(document(DILUTION), cache=MemoryCache(), client=client)
    one, two = provider.messages
    assert "260" in json.dumps(one)
    assert "260" not in json.dumps(two)
    assert "needs [?1] kg of water" in two[-1]["content"]


def test_a_report_with_nothing_wrong_costs_one_request() -> None:
    client, provider = make_client([ok(first("1000*(31.5 - 25)/25"))])
    extract(document(DILUTION), cache=MemoryCache(), client=client)
    assert provider.calls == ["model-a"]


def test_the_model_that_read_the_report_reads_it_again() -> None:
    down, first_provider = make_client([ModelError("gone")], models=("model-a",))
    up, second_provider = make_client(
        [ok(first("1000*(31.5 - 25)/31.5")), ok(second("1000*(31.5 - 25)/25"))], models=("model-b",)
    )
    extract(document(DILUTION), cache=MemoryCache(), client=FallbackClient((down, up)))
    assert first_provider.calls == ["model-a"]
    assert second_provider.calls == ["model-b", "model-b"]


def test_the_second_reading_is_stored_as_well() -> None:
    client, provider = make_client(
        [ok(first("1000*(31.5 - 25)/31.5")), ok(second("1000*(31.5 - 25)/25"))]
    )
    cache = MemoryCache()
    results = [extract(document(DILUTION), cache=cache, client=client) for _ in range(2)]
    assert provider.calls == ["model-a", "model-a"]
    assert results[0] == results[1]


def accused(value: float, anchor: str) -> Flag:
    return Flag.model_validate(
        {
            "id": "flg_1",
            "check": "A-02",
            "severity": "error",
            "anchor": {"id": anchor},
            "reported": {"value": value},
            "fingerprint": None,
            "explanation_key": "A-02",
        }
    )


@pytest.mark.parametrize(
    ("text", "value", "hidden"),
    [
        ("G = 7.89E+10 Pa = 78.9 GPa", 78.9, "G = 7.89E+10 Pa = [?1] GPa"),
        ("A = 4.54 × 10⁻⁷ m²", 4.54e-7, "A = [?1] m²"),
        ("a mean of 1.52 s, so T = 1.52 s", 1.52, "a mean of [?1] s, so T = [?1] s"),
        ("it is −0.59 MPa, not 0.592", -0.59, "it is [?1] MPa, not 0.592"),
        ("y = 0.99x − 0.64 fits", -0.64, "y = 0.99x [?1] fits"),
        ("36.74 − 34.01 = 2.73 g", 34.01, "36.74 − [?1] = 2.73 g"),
    ],
)
def test_every_copy_of_the_number_in_the_line_is_hidden(
    text: str, value: float, hidden: str
) -> None:
    data, asked = hide(document(text), [accused(value, "p-1")])
    assert data.elements[0].model_dump()["text"] == hidden
    assert len(asked) == 1


def test_a_number_of_a_table_is_hidden_in_its_cell() -> None:
    doc = document("Mean 5.0 g", table=[["m (g)", "x"], ["5.0", "7"], ["6.0", "7"]])
    data, asked = hide(doc, [accused(5.0, "t-1:r1:c0"), accused(6.0, "t-1")])
    assert [a.anchor_id for a in asked] == ["t-1:r1:c0", "t-1:r2:c0"]
    rows = data.model_dump()["elements"][1]["rows"]
    assert [[c["text"] for c in row] for row in rows] == [
        ["m (g)", "x"],
        ["[?1]", "7"],
        ["[?2]", "7"],
    ]
    assert doc.model_dump()["elements"][1]["rows"][1][0]["text"] == "5.0"  # the report itself


def test_a_number_that_stands_in_two_cells_is_not_asked_about() -> None:
    doc = document(table=[["m (g)", "x"], ["5.0", "7"], ["6.0", "7"]])
    data, asked = hide(doc, [accused(7.0, "t-1"), accused(8.0, "t-1"), accused(8.0, "p-9")])
    assert (data, asked) == (doc, [])
