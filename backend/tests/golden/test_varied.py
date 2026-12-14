"""Golden tests on the varied-layout out-of-distribution samples (samples/varied/).

Each report covers a distinct physics experiment and document structure under the General physics
lab profile (no LLM required).
"""

import json
import zipfile
from pathlib import Path
from typing import Any

import pytest

from lablint.engine import ClaimGraph, Flag, Profile, run_checks
from lablint.extraction.schema import LLMOutput
from lablint.extraction.validators import validate
from lablint.ingestion import read_document
from lablint.ingestion.document_model import Table
from scripts import generate_varied_samples as gen

VARIED = Path(__file__).resolve().parents[3] / "samples" / "varied"
TRUTHS = sorted(p for p in VARIED.glob("*.json") if p.name != "manifest.json")

Key = tuple[str, str, str, str, str | None, str | None]


def _load(path: Path) -> dict[str, Any]:
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return data


def _flag_key(flag: Flag) -> Key:
    fp = flag.fingerprint
    return (
        flag.check,
        flag.severity,
        flag.anchor.id,
        flag.quantity or "",
        fp.code if fp else None,
        fp.confidence if fp else None,
    )


def _expected_key(e: dict[str, Any]) -> Key:
    fp = e["fingerprint"]
    return (
        e["check"],
        e["severity"],
        e["anchor_id"],
        e["quantity"],
        fp["code"] if fp else None,
        fp["confidence"] if fp else None,
    )


def test_varied_samples_cover_six_experiments_and_layouts() -> None:
    manifest = _load(VARIED / "manifest.json")
    assert len(TRUTHS) == len(manifest["reports"]) == 6
    assert len({r["experiment"] for r in manifest["reports"]}) == 6
    assert len({r["layout"] for r in manifest["reports"]}) == 6


@pytest.mark.parametrize("path", TRUTHS, ids=lambda p: p.stem)
def test_varied_flags_match_ground_truth(path: Path) -> None:
    truth = _load(path)
    flags = run_checks(
        ClaimGraph.model_validate(truth["graph"]), Profile.model_validate(truth["profile"])
    )
    assert sorted(map(_flag_key, flags)) == sorted(map(_expected_key, truth["expected_flags"]))
    if path.stem.startswith("clean-"):
        assert flags == []


@pytest.mark.parametrize("path", TRUTHS, ids=lambda p: p.stem)
def test_varied_anchors_and_validators_accept_ground_truth(path: Path) -> None:
    truth = _load(path)
    doc = read_document(path.with_suffix(".docx"), "docx")
    elements = {el.id: el for el in doc.elements}
    graph = truth["graph"]
    for item in [*graph["quantities"], *graph["formulas"], *graph["claims"], *graph["statements"]]:
        el = elements[item["anchor_id"]]
        if isinstance(el, Table):
            assert item["source_text"] in [cell.text for cell in el.rows[0]]
        else:
            assert el.text == item["source_text"]

    complete = ClaimGraph.model_validate(graph).model_dump(exclude={"version"})
    validated, rejected = validate(doc, LLMOutput.model_validate(complete))
    assert rejected == []
    assert len(validated.claims) == len(graph["claims"])


@pytest.mark.parametrize("path", TRUTHS, ids=lambda p: p.stem)
def test_varied_pdf_has_the_same_text(path: Path) -> None:
    graph = _load(path)["graph"]
    doc = read_document(path.with_suffix(".pdf"), "pdf")
    lines = {el.text for el in doc.elements if not isinstance(el, Table)}
    for item in [*graph["claims"], *graph["statements"], *graph["formulas"]]:
        assert item["source_text"] in lines


def _contents(path: Path) -> dict[str, bytes]:
    if path.suffix != ".docx":
        return {"": path.read_bytes()}
    with zipfile.ZipFile(path) as z:
        return {name: z.read(name) for name in z.namelist()}


def test_committed_varied_samples_match_generator(tmp_path: Path) -> None:
    written = gen.write(tmp_path)
    committed = sorted(p.relative_to(VARIED) for p in VARIED.rglob("*") if p.is_file())
    assert sorted(p.relative_to(tmp_path) for p in written) == committed
    for rel in committed:
        assert _contents(tmp_path / rel) == _contents(VARIED / rel), rel
