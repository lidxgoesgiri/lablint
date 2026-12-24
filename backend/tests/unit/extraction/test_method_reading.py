"""A reader that looks for wrong formulas, and the blind second reader that has to agree.

Reference numbers: a = 2s/t² with 0.4 % on s and 1.5 % on t has 0.4 + 2·1.5 = 3.4 %, not 1.9 %.
"""

import json
from typing import Any

import pytest

from lablint.engine import Flag, check_report, run_checks
from lablint.engine.flag import Reading
from lablint.engine.graph import Recomputation
from lablint.extraction import MemoryCache, extract
from lablint.extraction.client import ModelError
from lablint.extraction.second_reading import hide
from lablint.ingestion.document_model import DocumentModel
from tests.unit.extraction.conftest import Script, make_client, ok
from tests.unit.extraction.test_second_reading import accused, document, second

SUM = "Then a = 2s/t^2 has an uncertainty of 0.4 + 1.5 = 1.9 %."
REPORT = document("The uncertainty of s is 0.4 % and that of t is 1.5 %.", SUM)
STATED = {
    "label": "Uncertainty of a",
    "value": 1.9,
    "unit": "%",
    "anchor_id": "p-2",
    "source_text": "= 1.9 %",
}
# The first reading follows the report, so it finds the number right.
FIRST = {
    "quantities": [],
    "formulas": [],
    "claims": [],
    "statements": [],
    "table_formulas": [],
    "recomputations": [{**STATED, "expr": "0.4 + 1.5"}],
}
POWER = "0.4 + 2*1.5"


def mistakes(*exprs: str, **more: Any) -> dict[str, Any]:
    found = [{"problem": "t is squared", **STATED, "expr": expr, **more} for expr in exprs]
    return {"review": [], "mistakes": found}


def flags(method: dict[str, Any] | Exception, *script: dict[str, Any] | Exception) -> list[Flag]:
    replies: Script = [s if isinstance(s, Exception) else ok(s) for s in (FIRST, *script)]
    client, provider = make_client(
        replies, methods=[method if isinstance(method, Exception) else ok(method)]
    )
    result = extract(REPORT, cache=MemoryCache(), client=client)
    assert provider.script == []  # every scripted answer was asked for
    return run_checks(result.graph)


@pytest.mark.parametrize("answer", ["0.4 + 1.5 + 1.5", "sqrt(0.4^2 + (2*1.5)^2)"])
def test_a_wrong_formula_that_a_blind_reader_finds_too_is_flagged(answer: str) -> None:
    # Added up or combined in quadrature is a choice. The power is not.
    [flag] = flags(mistakes(POWER), second(answer))
    assert flag.anchor.id == "p-2"
    assert flag.reported and flag.reported.value == 1.9
    assert flag.expected and flag.expected.value == 3.4
    assert flag.explanation_key == "recomputed.method"


@pytest.mark.parametrize("answer", ["2", "at_max([1, 2, 3], [0.41, 0.56, 0.52])"])
def test_a_sentence_that_names_the_wrong_row_is_flagged(answer: str) -> None:
    doc = document(
        "The efficiency is highest at load 3.",
        table=[["Load", "Efficiency"], ["1", "0.41"], ["2", "0.56"], ["3", "0.52"]],
    )
    row = {"label": "Load with the highest efficiency", "value": 3.0, "unit": None}
    method = mistakes(
        "at_max([1, 2, 3], [0.41, 0.56, 0.52])", **row, anchor_id="p-1", source_text="at load 3"
    )
    client, _ = make_client(
        [ok({**FIRST, "recomputations": []}), ok(second(answer))], methods=[ok(method)]
    )
    [flag] = run_checks(extract(doc, cache=MemoryCache(), client=client).graph)
    assert flag.expected and flag.expected.value == 2
    assert flag.explanation_key == "recomputed.other"


@pytest.mark.parametrize(
    ("line", "value", "unit", "right", "expected"),
    [
        ("There are 4 classes, so I used 4 degrees of freedom.", 4.0, None, "4 - 1", 3),
        ("A = 6.0 cm × 9.0 cm = 54 cm² = 0.54 m²", 0.54, "m²", "6.0*9.0/10000", 0.0054),
    ],
)
def test_a_wrong_count_or_conversion_is_flagged_although_its_digits_are_no_data(
    line: str, value: float, unit: str | None, right: str, expected: float
) -> None:
    where = {"label": "Result", "value": value, "unit": unit, "anchor_id": "p-1"}
    for answer, found in ((right, [expected]), (f"{value}", []), (None, [])):
        client, _ = make_client(
            [ok({**FIRST, "recomputations": []}), ok(second(answer))],
            methods=[ok(mistakes(right, **where, source_text=line))],
        )
        graph = extract(document(line), cache=MemoryCache(), client=client).graph
        assert [f.expected and f.expected.value for f in run_checks(graph)] == found


@pytest.mark.parametrize("answer", ["0.4 + 1.5", "sqrt(0.4^2 + 1.5^2)", "0.4 * 1.5", "a + t", None])
def test_the_method_reader_alone_blames_nobody(answer: str | None) -> None:
    assert flags(mistakes(POWER), second(answer)) == []


def test_a_formula_without_a_value_when_added_up_is_no_crash() -> None:
    # Added up and not in quadrature, 0.4 and 1.5 make 1.9, and the quotient has no value.
    assert flags(mistakes("0.4 / (sqrt(0.4^2 + 1.5^2) - 1.9)"), second("0.4 + 1.5")) == []


def test_a_number_that_follows_from_a_wrong_one_is_not_asked_about() -> None:
    line = "With a = 21.0 m/s^2 that is 1.9 % of 21.0 = 0.399 m/s^2, and twice that is 0.798 m/s^2."
    end = "The range is 0.798 m/s^2, and 1.9 % is 5.0 times the 0.38 % of the ruler."
    doc = document("The uncertainty of s is 0.4 % and that of t is 1.5 %.", SUM, line, end)
    step = {"label": "In m/s^2", "value": 0.399, "unit": "m/s^2", "anchor_id": "p-3"}
    step["source_text"] = "= 0.399 m/s^2"
    last = {**step, "label": "Range", "value": 0.798, "source_text": "is 0.798 m/s^2"}
    again = {**last, "anchor_id": "p-4"}
    times = {"label": "Ratio", "value": 5.0, "unit": None, "anchor_id": "p-4"}
    times["source_text"] = "is 5.0 times"
    first = [
        {**step, "expr": "1.9 / 100 * 21.0"},
        {**last, "expr": "2 * 0.399"},
        {**times, "expr": "1.9 / 0.38"},
    ]
    reading = {**FIRST, "recomputations": [*FIRST["recomputations"], *first]}
    right = "2 * 21.0 * (0.4 + 2*1.5) / 100"
    found = [m for each in (last, again) for m in mistakes(right, **each)["mistakes"]]
    found += mistakes("(0.4 + 2*1.5) / 0.38", **times)["mistakes"]
    method = {"review": [], "mistakes": mistakes(POWER)["mistakes"] + found}
    client, provider = make_client([ok(reading), ok(second(POWER))], methods=[ok(method)])
    graph = extract(doc, cache=MemoryCache(), client=client).graph
    question = provider.messages[-1][-1]["content"]
    assert "[?1]" in question
    assert line in question
    assert end in question
    assert [f.anchor.id for f in run_checks(graph)] == ["p-2"]
    assert [m.value for m in check_report(graph).matches] == [0.399, 0.798, 5.0]


@pytest.mark.parametrize(("stated", "wrong"), [(23.04, [4.8]), (25.04, [4.8, 25.04])])
def test_a_number_that_the_report_did_not_get_from_a_doubted_one_is_asked_about(
    stated: float, wrong: list[float]
) -> None:
    # The square of the wrong 4.8 is 23.04. Where the report has 25.04, something else is wrong too.
    line = f"The mean of 4.1 and 4.3 is 4.8 cm, so the area is 4.8^2 = {stated} cm^2."
    mean = {
        "label": "Mean",
        "value": 4.8,
        "unit": "cm",
        "anchor_id": "p-1",
        "source_text": "4.8 cm",
    }
    area = {"label": "Area", "value": stated, "unit": "cm^2", "anchor_id": "p-1"}
    area["source_text"] = f"= {stated} cm^2"
    first = [{**mean, "expr": "mean([4.1, 4.3])"}, {**area, "expr": "4.8^2"}]
    right = "mean([4.1, 4.3])^2"
    client, provider = make_client(
        [ok({**FIRST, "recomputations": first}), ok(second("mean([4.1, 4.3])", right))],
        methods=[ok(mistakes(right, **area))],
    )
    flagged = run_checks(extract(document(line), cache=MemoryCache(), client=client).graph)
    assert [f.reported and f.reported.value for f in flagged] == wrong
    assert ("[?2]" in provider.messages[-1][-1]["content"]) == (len(wrong) == 2)


def test_a_wrong_row_number_makes_no_other_number_follow_from_it() -> None:
    # The 5 of "5 swings" is not the 5 of "load 5".
    doc = document(
        "The efficiency is highest at load 5.",
        "For 5 swings it took 9.05 s, so one takes 9.05 / 5 = 1.81 s.",
        table=[["Load", "Efficiency"], ["4", "0.56"], ["5", "0.52"]],
    )
    row = {"label": "Best load", "value": 5.0, "unit": None, "anchor_id": "p-1"}
    row["source_text"] = "at load 5"
    period = {"label": "T", "value": 1.81, "unit": "s", "anchor_id": "p-2"}
    period["source_text"] = "= 1.81 s"
    found = mistakes("at_max([4, 5], [0.56, 0.52])", **row)["mistakes"]
    found += mistakes("9.05 / 4", **period)["mistakes"]
    client, provider = make_client(
        [ok({**FIRST, "recomputations": [{**period, "expr": "9.05 / 5"}]}), ok(second("4", None))],
        methods=[ok({"review": [], "mistakes": found})],
    )
    extract(doc, cache=MemoryCache(), client=client)
    assert "one takes [?2] s" in provider.messages[-1][-1]["content"]


def test_two_wrong_formulas_in_one_row_are_two_mistakes() -> None:
    table = [["d (mm)", "A (mm^2)", "U (mm)"], ["2.01", "12.69", "12.63"]]
    doc = document("A = pi d^2 and U = 2 pi d.", table=table)
    right = ["pi * 2.01^2 / 4", "pi * 2.01"]
    found = [
        mistakes(expr, label=label, value=float(text), unit=unit, anchor_id=at, source_text=text)
        for expr, label, text, unit, at in [
            (right[0], "Area", "12.69", "mm^2", "t-1:r1:c1"),
            (right[1], "Circumference", "12.63", "mm", "t-1:r1:c2"),
        ]
    ]
    method = {"review": [], "mistakes": [m for each in found for m in each["mistakes"]]}
    client, _ = make_client(
        [ok({**FIRST, "recomputations": []}), ok(second(*right))], methods=[ok(method)]
    )
    flagged = run_checks(extract(doc, cache=MemoryCache(), client=client).graph)
    assert [f.anchor.id for f in flagged] == ["t-1:r1:c1", "t-1:r1:c2"]


WIRES = [["Wire", "d (mm)", "A (mm^2)"], ["1", "2.01", "12.69"], ["2", "2.98", "27.90"]]
WIRES.append(["3", "4.03", "51.02"])


@pytest.mark.parametrize(
    ("table_formula", "key"), [("pi * r1c1^2", "recomputed.method"), ("pi * (r1c1/2)^2", "4")]
)
def test_one_wrong_formula_for_a_whole_column_is_one_mistake(table_formula: str, key: str) -> None:
    """Whether the first reading takes over the formula of the report or puts it right."""
    doc = document("The area of a wire is pi times d squared.", table=WIRES)
    right = [f"pi * {row[1]}^2 / 4" for row in WIRES[1:]]
    cells = [
        {"label": f"Area {n}", "value": float(row[2]), "unit": "mm^2", "source_text": row[2]}
        for n, row in enumerate(WIRES[1:], 1)
    ]
    found = [
        mistakes(expr, **cell, anchor_id=f"t-1:r{n}:c2")["mistakes"][0]
        for n, (expr, cell) in enumerate(zip(right, cells, strict=True), 1)
    ]
    reading = {
        **FIRST,
        "recomputations": [],
        "table_formulas": [{"cell": "t-1:r1:c2", "expr": table_formula}],
    }
    client, _ = make_client(
        [ok(reading), ok(second(*right))], methods=[ok({"review": [], "mistakes": found})]
    )
    graph = extract(doc, cache=MemoryCache(), client=client).graph
    [flag] = run_checks(graph)
    assert flag.anchor.id == "t-1:r1:c2"
    assert {"step": "line", "n": 3} in flag.trace
    assert check_report(graph).matches == []
    if key == "recomputed.method":
        assert (flag.explanation_key, flag.severity) == (key, "error")


def test_without_a_second_answer_the_method_reader_blames_nobody() -> None:
    assert flags(mistakes(POWER), ModelError("gone")) == []


@pytest.mark.parametrize(
    "method",
    [
        mistakes(),
        mistakes("0.4 + 1.5"),  # it gives the number of the report
        mistakes("0.4 + 2*1.7"),  # 1.7 is not in the report
        mistakes(POWER, source_text="= 2.9 %"),
        ModelError("gone"),
    ],
)
def test_nothing_is_asked_when_nothing_is_left_to_check(method: dict[str, Any]) -> None:
    assert flags(method) == []


def test_a_result_that_rounding_explains_is_no_wrong_method() -> None:
    # 0.45 °C was written as 0.5 °C, and the student went on with 0.45: 0.9 % of 49.9 °C.
    doc = document("It is 0.5 °C, or 0.9 % of 49.9 °C.")
    stated = {"label": "Difference", "value": 0.9, "anchor_id": "p-1", "source_text": "0.9 %"}
    method = mistakes("0.5 / 49.9 * 100", **stated)
    client, provider = make_client([ok({**FIRST, "recomputations": []})], methods=[ok(method)])
    extract(doc, cache=MemoryCache(), client=client)
    assert len(provider.calls) == 1


def test_the_blind_reader_sees_neither_the_number_nor_its_arithmetic() -> None:
    client, provider = make_client([ok(FIRST), ok(second(None))], methods=[ok(mistakes(POWER))])
    extract(REPORT, cache=MemoryCache(), client=client)
    question = provider.messages[-1][-1]["content"]
    assert "Then a = 2s/t^2 has an uncertainty of [?1] %." in question
    assert "The uncertainty of s is 0.4 % and that of t is 1.5 %." in question
    method, _ = provider.methods_asked
    assert SUM in json.dumps(method, ensure_ascii=False)


def test_one_question_covers_the_doubts_of_both_readers() -> None:
    # The first reading is wrong about 3.0, and the blind reader takes its flag back.
    doc = document(
        "The uncertainty of s is 0.4 % and that of t is 1.5 %.", SUM, "Twice 1.5 % is 3.0 %."
    )
    twice = {**STATED, "label": "Twice", "value": 3.0, "anchor_id": "p-3", "source_text": "3.0 %"}
    reading = {**FIRST, "recomputations": [{**twice, "expr": "1.5^2"}]}
    client, provider = make_client(
        [ok(reading), ok(second("2*1.5", POWER))], methods=[ok(mistakes(POWER))]
    )
    graph = extract(doc, cache=MemoryCache(), client=client).graph
    [flag] = run_checks(graph)
    assert flag.anchor.id == "p-2"
    assert [m.value for m in check_report(graph).matches] == [3.0]
    assert len(provider.calls) == 2


@pytest.mark.parametrize("other", [mistakes(), mistakes("0.4 * 1.5"), mistakes(POWER)])
def test_a_wrong_formula_that_one_of_two_answers_names_is_enough(other: dict[str, Any]) -> None:
    # The same question gets a different answer now and then.
    for method, again in [(other, mistakes(POWER)), (mistakes(POWER), other)]:
        client, provider = make_client(
            [ok(FIRST), ok(second(POWER))], methods=[ok(method), ok(again)]
        )
        [flag] = run_checks(extract(REPORT, cache=MemoryCache(), client=client).graph)
        assert flag.expected and flag.expected.value == 3.4
        assert len(provider.methods_asked) == 2
        assert "[?2]" not in provider.messages[-1][-1]["content"]


def test_the_method_reading_is_stored_when_both_answers_came() -> None:
    cache, gone, found = MemoryCache(), ModelError("gone"), ok(mistakes(POWER))
    client, provider = make_client(
        [ok(FIRST), ok(second(POWER))], methods=[gone, gone, gone, found, found, found]
    )
    results = [extract(REPORT, cache=cache, client=client) for _ in range(4)]
    assert [len(run_checks(r.graph)) for r in results] == [0, 1, 1, 1]
    assert len(provider.methods_asked) == 6
    assert len(provider.calls) == 2


def proposed(value: float, anchor: str = "p-1", unit: str | None = None) -> Recomputation:
    return Recomputation(
        label="x",
        value=value,
        decimals=2,
        unit=unit,
        expr="1 + 1",
        anchor_id=anchor,
        source_text=str(value),
        method=True,
    )


@pytest.mark.parametrize(
    ("text", "value", "hidden"),
    [
        ("force: 0.5 + 2.5 + 2.8 = 5.8 %", 5.8, "force: [?1] %"),
        ("A = π × (1.2 mm)^2 = 4.52 mm^2.", 4.52, "A = [?1] mm^2."),
        ("ε = V − b·I = 1.332 − 0.953 × 0.229 = 1.114 V", 1.114, "ε = V − b·I = [?1] V"),
        ("T = 12 × √318.4 = 214.1 mm", 214.1, "T = [?1] mm"),
        ("so 1083 kJ, which is 1083 / 4 = 271 kJ each", 271.0, "so 1083 kJ, which is [?1] kJ each"),
        ("err = 6.17 x 10^-34 / 6.63 x 10^-34 x 100% = 93%", 93.0, "err = [?1]%"),
        ("v = s/t = 3.0 m / 2.0 s = 1.5 m/s", 1.5, "v = s/t = [?1] m/s"),
        ("p = 850 kg m⁻³ × 9.81 N/kg × 0.10 m = 834 Pa", 834.0, "p = [?1] Pa"),
        ("E = ½ m v² = 0.5 × 0.20 × 3.0² = 0.90 J", 0.90, "E = ½ m v² = [?1] J"),
        ("h = 2.0 sin(35°) = 2.0 × 0.574 = 1.15 m", 1.15, "h = [?1] m"),
        ("E = 7.95 × 10^10 Pa = 79.5 GPa", 79.5, "E = [?1] GPa"),
        ("In trial 4 it is 2.0 × 1.5 = 3.0 cm", 3.0, "In trial 4 it is [?1] cm"),
        ("The mean of 5 swings is 1.52 s", 1.52, "The mean of 5 swings is [?1] s"),
        ("R² = 0.98 = 0.98", 0.98, "R² = [?1]"),
        ("log k = −0.605, so k = e^(−0.605) = 0.546", 0.546, "log k = −0.605, so k = [?1]"),
        ("N = 512 × e^−0.92 = 204", 204.0, "N = [?1]"),
    ],
)
def test_the_arithmetic_of_the_report_is_hidden_with_its_result(
    text: str, value: float, hidden: str
) -> None:
    data, asked = hide(document(text), [], [proposed(value)])
    assert data.elements[0].model_dump()["text"] == hidden
    assert len(asked) == 1


def test_a_number_that_both_readers_doubt_is_asked_about_once() -> None:
    data, asked = hide(document("x = 2 + 3 = 6"), [accused(6.0, "p-1")], [proposed(6.0)])
    assert data.elements[0].model_dump()["text"] == "x = [?1]"
    assert len(asked) == 1


def test_a_wrong_number_that_is_only_repeated_is_asked_about_once() -> None:
    doc = document("x = 20 + 30 = 56", "So x is 56.")
    for doubts, found in [
        ([], [proposed(56.0), proposed(56.0, "p-2")]),
        ([accused(56.0, "p-1")], [proposed(56.0, "p-2")]),
    ]:
        assert [a.anchor_id for a in hide(doc, doubts, found)[1]] == ["p-1"]


def test_equal_numbers_that_are_two_results_are_asked_about_twice() -> None:
    doc = document("Load 5 is best.", "It has 5 rows.", table=[["x"], ["56"], ["56"]])
    for places in (["p-1", "p-2"], ["t-1:r1:c0", "t-1:r2:c0"]):
        found = [proposed(5.0 if place[0] == "p" else 56.0, place) for place in places]
        assert [a.anchor_id for a in hide(doc, [], found)[1]] == places


def test_a_proposal_with_the_correction_of_the_first_reading_changes_no_question() -> None:
    flag = accused(6.0, "p-1").model_copy(update={"expected": Reading(value=5.0)})
    same, other = (proposed(6.0).model_copy(update={"expr": e}) for e in ("2 + 3", "2 * 3 - 4"))
    for found, text in [
        ([same], "x = 2 + 3 = [?1]"),
        ([other, same], "x = 2 + 3 = [?1]"),
        ([other], "x = [?1]"),
    ]:
        data, [asked] = hide(document("x = 2 + 3 = 6"), [flag], found)
        assert data.elements[0].model_dump()["text"] == text
        assert asked.methods == ([] if same in found else [other])


def test_a_hidden_number_inside_hidden_arithmetic_gets_no_mark() -> None:
    text = "it is 4 + 6 = 10 kJ, and 10 / 4 = 3 kJ each"
    data, _ = hide(document(text), [], [proposed(10.0), proposed(3.0)])
    assert data.elements[0].model_dump()["text"] == "it is [?1] kJ, and [?2] kJ each"


def test_the_report_itself_is_not_changed() -> None:
    before = REPORT.model_dump_json()
    hide(REPORT, [], [proposed(1.9, "p-2")])
    assert REPORT.model_dump_json() == before


def test_a_document_without_proposals_is_hidden_as_before() -> None:
    text = "force: 0.5 + 2.5 + 2.8 = 5.8 %"
    data, _ = hide(document(text), [accused(5.8, "p-1")])
    assert data.elements[0].model_dump()["text"] == "force: 0.5 + 2.5 + 2.8 = [?1] %"
    assert isinstance(data, DocumentModel)
