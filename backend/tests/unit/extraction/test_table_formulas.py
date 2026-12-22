"""Formulas of calculated table cells, filled down a column or along a row."""

from typing import Any

import pytest

from lablint.engine import ClaimGraph, Profile, run_checks
from lablint.engine.graph import MAX_RECOMPUTATIONS, Recomputation
from lablint.extraction import validators
from lablint.extraction.schema import LLMOutput, RejectedItem
from lablint.extraction.validators import validate
from lablint.ingestion.document_model import DocumentModel, Locale

NO_ITEMS: dict[str, Any] = {"quantities": [], "formulas": [], "claims": [], "statements": []}
Rows = list[list[str]]


def table(rows: Rows, table_id: str = "t-1") -> dict[str, Any]:
    cells = [
        [{"id": f"{table_id}:r{r}:c{c}", "text": text} for c, text in enumerate(row)]
        for r, row in enumerate(rows)
    ]
    return {"id": table_id, "type": "table", "rows": cells}


def filled(*tables: Rows, **options: Any) -> list[Recomputation]:
    found, notes = checked(*tables, **options)
    assert notes == []
    return found


def checked(
    *tables: Rows,
    text: str = "Results 9.81",
    locale: Locale = "en",
    recomputations: list[dict[str, Any]] | None = None,
    **formulas: str,
) -> tuple[list[Recomputation], list[RejectedItem]]:
    """What is recomputed in ``tables`` t-1, t-2, …, and what is listed as not checked.

    ``formulas`` maps ``r1c2`` or ``t2_r1c2``.
    """
    elements = [{"id": "p-1", "type": "paragraph", "text": text}]
    elements += [table(rows, f"t-{i}") for i, rows in enumerate(tables, 1)]
    source = {"kind": "docx", "sha256": "0" * 64, "filename": "x.docx"}
    doc = DocumentModel.model_validate({"source": source, "locale": locale, "elements": elements})
    items = []
    for name, expr in formulas.items():
        number, _, cell = name.rpartition("_")
        place = cell.replace("c", ":c")
        items.append({"cell": f"t-{number[1:] or 1}:{place}", "expr": expr})
    output = {**NO_ITEMS, "table_formulas": items, "recomputations": recomputations or []}
    graph, rejected = validate(doc, LLMOutput.model_validate(output))
    return graph.recomputations, rejected


def shown(found: list[Recomputation]) -> list[tuple[str, float, str]]:
    return [(r.anchor_id, r.value, r.expr) for r in found]


OHM = [["V (V)", "I (mA)", "R (ohm)"], ["2.00", "10.5", "190"], ["4.00", "20.9", "191"]]


def test_a_formula_is_filled_down_its_column() -> None:
    found = filled(OHM, r1c2="r1c0/(r1c1/1000)")
    assert shown(found) == [
        ("t-1:r1:c2", 190.0, "2.00/(10.5/1000)"),
        ("t-1:r2:c2", 191.0, "4.00/(20.9/1000)"),
    ]
    assert [(r.label, r.unit, r.decimals, r.source_text) for r in found] == [
        ("R, row 1", "ohm", 0, "190"),
        ("R, row 2", "ohm", 0, "191"),
    ]


# A title, a column that numbers the lines, and one trial per column.
CALORIMETRY = [
    ["Data and calculations"],
    ["Line", "Quantity", "Trial 1", "Trial 2"],
    ["1", "Mass of cup (g)", "3.2", "3.2"],
    ["2", "Mass of cup and water (g)", "103.9", "108.3"],
    ["3", "Mass of water (2 - 1) (g)", "100.7", "105.1"],
]


def test_a_formula_is_filled_along_its_row_but_not_into_the_line_numbers() -> None:
    found = filled(CALORIMETRY, r4c2="r3c2 - r2c2")
    assert shown(found) == [
        ("t-1:r4:c2", 100.7, "103.9 - 3.2"),
        ("t-1:r4:c3", 105.1, "108.3 - 3.2"),
    ]
    assert found[1].label == "Mass of water (2 - 1), Trial 2"


def test_runs_that_are_only_numbered_are_counted() -> None:
    rows = [["Trial", "1", "2"], ["m (kg)", "0.50", "0.75"], ["2m (kg)", "1.00", "1.50"]]
    assert [r.label for r in filled(rows, r2c1="2*r1c1")] == ["2m, column 1", "2m, column 2"]


def test_a_header_that_starts_with_a_number_is_no_cell() -> None:
    rows = [
        ["1/s (1/cm)", "1/s' (1/cm)", "1/f (1/cm)"],
        ["0.0500", "0.0169", "0.0669"],
        ["0.0400", "0.0262", "0.0662"],
    ]
    found = filled(rows, r1c2="r1c0 + r1c1")
    assert [r.anchor_id for r in found] == ["t-1:r1:c2", "t-1:r2:c2"]


def test_the_row_of_means_is_not_filled_by_the_formula_of_a_column() -> None:
    rows = [
        ["Run", "a", "b", "a/b"],
        ["1", "1.00", "2.00", "0.500"],
        ["2", "9.00", "3.00", "3.000"],
        ["Mean", "5.00", "2.50", "1.750"],
    ]
    down = filled(rows, r1c3="r1c1/r1c2")
    assert [r.anchor_id for r in down] == ["t-1:r1:c3", "t-1:r2:c3"]
    along = filled(rows, r3c1="mean([r1c1, r2c1])")
    assert shown(along) == [
        ("t-1:r3:c1", 5.0, "mean([1.00, 9.00])"),
        ("t-1:r3:c2", 2.5, "mean([2.00, 3.00])"),
        ("t-1:r3:c3", 1.75, "mean([0.500, 3.000])"),
    ]


def test_the_column_of_means_is_not_filled_by_the_formula_of_a_row() -> None:
    rows = [
        ["Trial", "1", "2", "Average"],
        ["a", "1.00", "9.00", "5.00"],
        ["b", "2.00", "3.00", "2.50"],
        ["a/b", "0.500", "3.000", "1.750"],
    ]
    found = filled(rows, r3c1="r1c1/r2c1")
    assert [r.anchor_id for r in found] == ["t-1:r3:c1", "t-1:r3:c2"]


def test_a_cell_with_a_formula_of_its_own_is_not_filled_further() -> None:
    cores = [["Core", "Change (%)"], ["A", "+2.1"], ["B", "-1.4"], ["C", "+1.0"], ["D", "-8.3"]]
    means = [["Sucrose (M)", "0.30", "0.45"], ["Mean change (%)", "+0.6", "-8.3"]]
    found = filled(cores, means, t2_r1c1="mean([t-1:r1:c1, t-1:r2:c1, t-1:r3:c1])")
    assert shown(found) == [("t-2:r1:c1", 0.6, "mean([2.1, -1.4, 1.0])")]
    assert (found[0].label, found[0].unit) == ("Mean change, column 1", "%")


def test_a_cell_outside_the_row_and_the_column_stays_the_same() -> None:
    rows = [["x (cm)", "from the start (cm)"], ["2.0", "0.0"], ["3.5", "1.5"], ["5.0", "3.0"]]
    found = filled(rows, r2c1="r2c0 - r1c0")
    assert [r.expr for r in found] == ["2.0 - 2.0", "3.5 - 2.0", "5.0 - 2.0"]


def test_numbers_are_filled_in_as_they_are_written() -> None:
    rows = [["q (C)", "n", "2q (C)"], ["-1.60 × 10⁻¹⁹ C", "1.20 × 10³ ± 10", "-3.20e-19"]]
    [r] = filled(rows, r1c2="r1c0*2 + 0*r1c1")
    assert r.expr == "(-1.60e-19)*2 + 0*1.20e+03"
    assert (r.value, r.decimals) == (-3.2e-19, 15)


def test_a_zero_with_a_power_of_ten_is_a_number() -> None:
    rows = [["V (V)", "N"], ["0", "0 × 10^3"], ["2", "8 × 10^3"]]
    found = filled(rows, r2c1="r2c0*4000", text="Results 4000")
    assert shown(found) == [("t-1:r1:c1", 0, "0*4000"), ("t-1:r2:c1", 8000, "2*4000")]


def test_a_decimal_comma_is_read_as_the_report_writes_it() -> None:
    rows = [["d (mm)", "r (mm)"], ["0,38", "0,19"], ["0,40", "0,20"]]
    found = filled(rows, r1c1="r1c0/2", locale="id", text="g = 9,81")
    assert [r.expr for r in found] == ["0.38/2", "0.40/2"]


@pytest.mark.parametrize(
    "expr",
    [
        "r1c0/(r1c1/1000)*7.77",  # 7.77 is written nowhere
        "r1c2",  # the cell itself
        "r1c0/r9c9",
        "r1c0/t-5:r1:c1",
        "V/I",
        "190",
    ],
)
def test_a_formula_that_does_not_belong_to_the_table_is_dropped(expr: str) -> None:
    assert filled(OHM, r1c2=expr) == []


def test_a_formula_for_no_cell_is_dropped() -> None:
    assert filled(OHM, r0c2="r0c0/r0c1", r7c7="r1c0/r1c1", t3_r1c1="r1c0") == []


def test_a_cell_keeps_the_formula_that_was_written_for_it() -> None:
    rows = [
        ["Method", "a", "b", "result"],
        ["product", "2.00", "4.00", "8.00"],
        ["ratio", "2.00", "4.00", "0.500"],
    ]
    found = filled(rows, r1c3="r1c1*r1c2", r2c3="r2c1/r2c2")
    assert [r.expr for r in found] == ["2.00*4.00", "2.00/4.00"]


def test_a_formula_written_for_each_cell_still_makes_one_line() -> None:
    # It gives neither cell, so it was misread. Alone, each cell would be called wrong.
    assert checked(CALORIMETRY, r4c2="r3c2 + r2c2", r4c3="r3c3 + r2c3")[0] == []
    assert len(filled(CALORIMETRY, r4c2="r3c2 - r2c2", r4c3="r3c3 - r2c3")) == 2


def test_a_row_without_a_number_among_numbered_runs_is_no_run() -> None:
    rows = [
        ["No", "V (V)", "I (A)", "R (ohm)"],
        ["1", "2.00", "1.00", "2.00"],
        ["2", "6.00", "2.00", "3.00"],
        ["3", "8.00", "2.00", "4.00"],
        ["Range", "6.00", "1.00", "2.00"],
    ]
    found = filled(rows, r1c3="r1c1/r1c2")
    assert [r.anchor_id for r in found] == ["t-1:r1:c3", "t-1:r2:c3", "t-1:r3:c3"]


def test_a_long_table_is_checked_from_the_top() -> None:
    rows = [["a (m)", "2a (m)"], *([f"{i}.0", f"{2 * i}.0"] for i in range(1, 1001))]
    found = filled(rows, r1c1="2*r1c0")
    assert len(found) == MAX_RECOMPUTATIONS
    assert found[0].anchor_id == "t-1:r1:c1"


# --- what a filled formula may say about the cells ------------------------------------------------


def run_flags(found: list[Recomputation]) -> list[Any]:
    return run_checks(ClaimGraph(recomputations=found), Profile())


LENGTHS = [
    ["L1 (cm)", "L2 (cm)", "L2 - L1 (cm)", "wavelength (m)"],
    ["29.2", "89.0", "59.8", "1.196"],
    ["26.0", "80.3", "54.3", "1.086"],
    ["21.7", "66.5", "45.8", "0.916"],
]


def test_one_wrong_cell_is_found_and_what_follows_from_it_is_not_blamed() -> None:
    found = filled(LENGTHS, r1c2="r1c1 - r1c0", r1c3="2*r1c2/100")
    assert len(found) == 6
    [flag] = run_flags(found)
    assert (flag.check, flag.anchor.id) == ("A-02", "t-1:r3:c2")
    assert flag.reported and flag.expected
    assert (flag.reported.value, flag.expected.value) == (45.8, 44.8)


def test_a_line_that_two_formulas_miss_is_listed_once() -> None:
    _, notes = checked(LENGTHS, r1c2="r1c1 + r1c0", r2c2="r2c1 + r2c0")
    assert len(notes) == 1


def test_a_formula_that_gives_few_of_its_cells_is_listed_as_not_checked() -> None:
    found, [note] = checked(LENGTHS, r1c2="r1c1 + r1c0")
    assert found == []
    assert (note.kind, note.reason) == ("formula", "misfit")
    assert note.detail == "89.0 + 29.2 is 118.2, but the table says 59.8"
    assert note.item["source_text"] == "L2 - L1, row 1"
    # Then the cell is free for a result that the model recomputed by itself.
    item = {
        "label": "L2 - L1, row 3",
        "value": 45.8,
        "unit": "cm",
        "expr": "66.5 - 21.7",
        "anchor_id": "t-1:r3:c2",
        "source_text": "45.8",
    }
    [kept], _ = checked(LENGTHS, r1c2="r1c1 + r1c0", recomputations=[item])
    assert kept.expr == "66.5 - 21.7"
    # With the right formula the cells are covered already.
    assert len(filled(LENGTHS, r1c2="r1c1 - r1c0", recomputations=[item])) == 3


def test_the_same_known_mistake_in_every_cell_is_found() -> None:
    # The spread of both columns was computed with n and not with n - 1.
    rows = [
        ["Run", "t1 (s)", "t2 (s)"],
        ["1", "2.01", "3.52"],
        ["2", "2.09", "3.40"],
        ["3", "2.05", "3.49"],
        ["SD", "0.033", "0.051"],
    ]
    [flag] = run_flags(filled(rows, r4c1="sd([r1c1, r2c1, r3c1])"))
    assert flag.fingerprint and (flag.fingerprint.code, flag.severity) == ("M-04", "error")
    assert "2 cells" in flag.explanation


KINETIC = [
    ["m (kg)", "v (m/s)", "KE (J)"],
    ["0.503", "0.549", "0.0758"],
    ["0.503", "0.680", "0.116"],
    ["0.753", "0.602", "0.136"],
    ["1.003", "0.518", "0.135"],
]


@pytest.mark.parametrize(
    "energies, value, shown",
    [
        # without the ½
        (["0.152", "0.233", "0.273", "0.269"], 0.0758, "you wrote 0.152 J"),
        # with the mass in grams
        (["75.8", "116", "136", "135"], 0.0758, "off by a factor of 10^3"),
    ],
)
def test_a_wrong_formula_for_a_whole_column_is_reported_once(
    energies: list[str], value: float, shown: str
) -> None:
    rows = [KINETIC[0], *([*row[:2], e] for row, e in zip(KINETIC[1:], energies, strict=True))]
    [flag] = run_flags(filled(rows, r1c2="0.5*r1c0*r1c1^2"))
    # The formula of the model stands against every number, so it only asks to look again.
    assert (flag.severity, flag.anchor.id) == ("warning", "t-1:r1:c2")
    assert flag.expected and flag.expected.value == pytest.approx(value, abs=0.0001)
    assert shown in flag.explanation
    assert "4 cells" in flag.explanation


def test_the_same_slip_in_two_of_many_rows_is_shown_in_both() -> None:
    rows = [*KINETIC[:3], ["0.753", "0.602", "0.273"], ["1.003", "0.518", "0.269"]]
    flags = run_flags(filled(rows, r1c2="0.5*r1c0*r1c1^2"))
    assert [(f.anchor.id, f.severity) for f in flags] == [
        ("t-1:r3:c2", "error"),
        ("t-1:r4:c2", "error"),
    ]
    assert "cells" not in flags[0].explanation


# The step from the reading before, and the way since the first one.
NODES = [
    ["Node", "x (cm)", "step (cm)", "way (cm)"],
    ["1", "10.2", "", "0.0"],
    ["2", "14.9", "4.7", "4.7"],
    ["3", "19.8", "4.9", "9.6"],
]


def test_a_formula_with_another_row_is_filled_the_way_that_gives_the_cells() -> None:
    step = filled(NODES, r2c2="r2c1 - r1c1")
    assert [r.expr for r in step] == ["14.9 - 10.2", "19.8 - 14.9"]
    way = filled(NODES, r2c3="r2c1 - r1c1")
    assert [r.expr for r in way] == ["10.2 - 10.2", "14.9 - 10.2", "19.8 - 10.2"]
    total = filled(NODES, r3c3="r2c3 + r3c2")  # the number above and the step
    assert [r.expr for r in total] == ["0.0 + 4.7", "4.7 + 4.9"]
    assert run_flags([*step, *way, *total]) == []


def test_one_wrong_step_is_found() -> None:
    rows = [*NODES, ["4", "24.6", "5.8", "14.4"], ["5", "29.4", "4.8", "19.2"]]
    [flag] = run_flags(filled(rows, r2c2="r2c1 - r1c1"))
    assert flag.expected and (flag.anchor.id, flag.expected.value) == ("t-1:r4:c2", 4.8)


# The readings in one table and the results in the next.
CUPS = [
    ["", "Trial 1", "Trial 2", "Trial 3"],
    ["Cup and water (g)", "206.3", "203.9", "208.7"],
    ["With the melted ice (g)", "248.3", "244.8", "247.6"],
]
ICE = [["", "Trial 1", "Trial 2", "Trial 3"], ["Melted ice (g)", "42.0", "40.9", "38.9"]]


def test_a_formula_over_another_table_moves_along_in_both() -> None:
    found = filled(CUPS, ICE, t2_r1c1="t-1:r2:c1 - t-1:r1:c1")
    assert shown(found) == [
        ("t-2:r1:c1", 42.0, "248.3 - 206.3"),
        ("t-2:r1:c2", 40.9, "244.8 - 203.9"),
        ("t-2:r1:c3", 38.9, "247.6 - 208.7"),
    ]
    # Also when the formula names one cell, at the same place in both tables.
    water = [ICE[0], ["Water (g)", "201.7", "199.3", "204.1"]]
    text = "The cup weighs 4.6 g."
    assert len(filled(CUPS, water, text=text, t2_r1c1="t-1:r1:c1 - 4.6")) == 3
    # And down the columns.
    down = [list(row) for row in zip(*CUPS, strict=True)]
    melted = [list(row) for row in zip(*ICE, strict=True)]
    assert len(filled(down, melted, t2_r1c1="t-1:r1:c2 - t-1:r1:c1")) == 3


def test_one_wrong_result_beside_another_table_is_found() -> None:
    rows = [ICE[0], ["Melted ice (g)", "42.0", "40.9", "39.9"]]
    [flag] = run_flags(filled(CUPS, rows, t2_r1c1="t-1:r2:c1 - t-1:r1:c1"))
    assert flag.expected and (flag.anchor.id, flag.expected.value) == ("t-2:r1:c3", 38.9)


def test_the_tables_may_start_at_another_line() -> None:
    readings = [
        ["Table 1"],
        ["Run", "m (g)", "V (mL)"],
        ["1", "54.0", "20.0"],
        ["2", "81.6", "30.0"],
    ]
    results = [["Run", "density (g/mL)"], ["1", "2.70"], ["2", "2.72"]]
    found = filled(readings, results, t2_r1c1="t-1:r2:c1/t-1:r2:c2")
    assert [r.expr for r in found] == ["54.0/20.0", "81.6/30.0"]


def test_a_cell_of_another_table_that_all_results_share_stays_the_same() -> None:
    settings = [["", "wire"], ["length (m)", "2.00"], ["width (mm)", "0.38"]]
    rows = [["F (N)", "F/L (N/m)"], ["10.0", "5.00"], ["20.0", "10.00"]]
    found = filled(settings, rows, t2_r1c1="r1c0/t-1:r1:c1")
    assert [r.expr for r in found] == ["10.0/2.00", "20.0/2.00"]


def test_a_formula_for_every_cell_is_not_tried_on_the_cells_beside_them() -> None:
    ears = [["", "Ear 1", "Ear 2", "Both"], ["smooth", "245", "231", "476"]]
    ears += [["wrinkled", "74", "79", "153"]]
    rows = [["", "Ratio", "Observed"], ["smooth", "3", "476"], ["wrinkled", "1", "153"]]
    found = filled(ears, rows, t2_r1c2="t-1:r1:c3", t2_r2c2="t-1:r2:c3")
    assert [r.anchor_id for r in found] == ["t-2:r1:c2", "t-2:r2:c2"]


def test_a_formula_that_gives_no_cell_in_either_direction_accuses_none() -> None:
    # λ = 2ℓ/n, but the model divides by the force in the table of the results.
    strings = [["m (g)", "n", "ℓ (cm)"], ["50", "4", "154.8"], ["100", "3", "164.6"]]
    strings += [["150", "2", "134.2"]]
    waves = [["m (g)", "F (N)", "λ (m)"], ["50", "0.49", "0.774"], ["100", "0.98", "1.097"]]
    waves += [["150", "1.47", "1.342"]]
    found, [note] = checked(strings, waves, t2_r1c1="r1c0/1000*9.8", t2_r1c2="2*t-1:r1:c2/100/r1c1")
    assert ([r.unit for r in found], note.reason) == (["N", "N", "N"], "misfit")


# One distance for three orders: the cell is merged, or left blank below its number.
GRATING = [
    ["L (cm)", "m", "x (cm)", "tan"],
    ["100.0", "1", "19.50", "0.1950"],
    ["", "2", "41.25", "0.4125"],
    ["75.0", "1", "14.40", "0.1920"],
    ["", "2", "30.90", "0.4120"],
]


def test_a_blank_cell_goes_on_with_the_number_above_it() -> None:
    assert [r.expr for r in filled(GRATING, r1c3="r1c2/r1c0")] == [
        "19.50/100.0",
        "41.25/100.0",
        "14.40/75.0",
        "30.90/75.0",
    ]
    along = [list(line) for line in zip(*GRATING, strict=True)]
    assert [r.expr for r in filled(along, r3c1="r2c1/r0c1")][1::2] == ["41.25/100.0", "30.90/75.0"]


def test_a_blank_cell_below_a_label_has_no_number() -> None:
    rows = [["L (cm)", "x (cm)", "tan"], ["", "19.50", "0.1950"], ["100.0", "41.25", "0.4125"]]
    assert [r.anchor_id for r in filled(rows, r2c2="r2c1/r2c0")] == ["t-1:r2:c2"]


def test_a_header_of_numbers_is_no_result() -> None:
    cores = [["c (M)", "Change (%)"], ["0.15", "8.0"], ["0.15", "7.2"], ["0.30", "2.2"]]
    cores += [["0.30", "-1.4"]]
    means = [["c (M)", "0.15", "0.30"], ["Mean change (%)", "7.6", "1.8"]]
    formulas = {
        "t2_r1c1": "mean([t-1:r1:c1, t-1:r2:c1])",
        "t2_r1c2": "mean([t-1:r3:c1, t-1:r4:c1])",
    }
    [flag] = run_flags(filled(cores, means, **formulas))
    assert flag.expected and (flag.anchor.id, flag.expected.value) == ("t-2:r1:c2", 0.4)


def test_a_formula_that_moves_up_stops_at_the_header() -> None:
    rows = [["x (cm)", "two steps (cm)"], ["10.2", "9.6"], ["14.9", "9.7"], ["19.8", "9.6"]]
    # Two rows above row 1 there is no row, not the last one of the table.
    assert [r.anchor_id for r in filled(rows, r3c1="r3c0 - r1c0")] == ["t-1:r3:c1"]


def test_only_so_many_cells_are_tried(monkeypatch: pytest.MonkeyPatch) -> None:
    formulas = {"r1c2": "r1c0/(r1c1/1000)", "r1c1": "r1c0/r1c2*1000"}
    assert len(filled(OHM, **formulas)) == 4
    monkeypatch.setattr(validators, "MAX_TRIED", 3)
    assert [r.anchor_id for r in filled(OHM, **formulas)] == ["t-1:r1:c2", "t-1:r2:c2"]


def test_a_single_cell_is_judged_without_neighbours() -> None:
    rows = [["Run", "t (s)"], ["1", "2.01"], ["2", "2.09"], ["3", "2.05"], ["Mean", "2.15"]]
    [flag] = run_flags(filled(rows, r4c1="mean([r1c1, r2c1, r3c1])"))
    assert (flag.check, flag.quantity) == ("A-01", "Mean, t")


def test_a_calculated_whole_number_may_have_been_rounded() -> None:
    # The spreadsheet goes on with 12.4 cm/s where the table shows 12.
    rows = [
        ["d (m)", "t (s)", "v (cm/s)", "KE (mJ)"],
        ["0.500", "4.03", "12", "1.54"],
        ["0.500", "2.11", "24", "5.62"],
        ["0.500", "1.37", "36", "13.3"],
    ]
    formulas = {"r1c2": "r1c0/r1c1*100", "r1c3": "0.5*0.200*(r1c2/100)^2*1000"}
    found = filled(rows, text="The cart has a mass of 0.200 kg.", **formulas)
    assert len(found) == 6
    assert run_flags(found) == []
    rows[2][3] = "6.52"
    [flag] = run_flags(filled(rows, text="The cart has a mass of 0.200 kg.", **formulas))
    assert flag.anchor.id == "t-1:r2:c3"
    assert "0.5*0.200*(24/100)^2*1000" in flag.explanation
