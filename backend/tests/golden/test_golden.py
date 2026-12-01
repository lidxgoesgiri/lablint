"""Golden tests on the synthetic samples (PRD 17.3), without any LLM.

Each report in samples/synthetic/ has a JSON file with the correct claim graph and the flags its
planted errors must raise. The engine runs on that graph and must raise exactly those flags.
"""

import json
import zipfile
from pathlib import Path
from typing import Any

import pytest

from lablint.engine import ClaimGraph, Flag, Profile, run_checks
from lablint.ingestion import read_document
from lablint.ingestion.document_model import Table
from scripts import generate_samples as gen

SYNTHETIC = Path(__file__).resolve().parents[3] / "samples" / "synthetic"
TRUTHS = sorted(SYNTHETIC.glob("*/*.json"))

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


def test_samples_cover_the_plan() -> None:
    manifest = _load(SYNTHETIC / "manifest.json")
    assert len(TRUTHS) == len(manifest["reports"]) == 3 * 20 + 5 + len(gen.SHOWCASE)
    assert len(manifest["demo_batch"]) == 20
    assert all((SYNTHETIC / "demo" / f"{rid}.json").is_file() for rid in manifest["showcase"])
    codes = {
        e["fingerprint"]["code"]
        for path in TRUTHS
        for e in _load(path)["expected_flags"]
        if e["fingerprint"]
    }
    assert {f"M-{i:02d}" for i in range(1, 13)} <= codes


@pytest.mark.parametrize("path", TRUTHS, ids=lambda p: p.stem)
def test_flags_match_ground_truth(path: Path) -> None:
    truth = _load(path)
    flags = run_checks(
        ClaimGraph.model_validate(truth["graph"]), Profile.model_validate(truth["profile"])
    )

    assert sorted(map(_flag_key, flags)) == sorted(map(_expected_key, truth["expected_flags"]))
    if path.parent.name == "bersih":
        assert flags == []


@pytest.mark.parametrize("path", TRUTHS, ids=lambda p: p.stem)
def test_anchors_point_at_source_text(path: Path) -> None:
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


@pytest.mark.parametrize("path", TRUTHS, ids=lambda p: p.stem)
def test_pdf_has_the_same_text(path: Path) -> None:
    graph = _load(path)["graph"]
    doc = read_document(path.with_suffix(".pdf"), "pdf")
    lines = {el.text for el in doc.elements if not isinstance(el, Table)}
    for item in [*graph["claims"], *graph["statements"], *graph["formulas"]]:
        assert item["source_text"] in lines


def _contents(path: Path) -> dict[str, bytes]:
    """Zip members for DOCX and XLSX (compressed bytes can differ between zlib builds)."""
    if path.suffix not in (".docx", ".xlsx"):
        return {"": path.read_bytes()}
    with zipfile.ZipFile(path) as z:
        return {name: z.read(name) for name in z.namelist()}


def test_committed_samples_are_what_the_generator_writes(tmp_path: Path) -> None:
    written = gen.write(gen.SEED, tmp_path)

    committed = sorted(p.relative_to(SYNTHETIC) for p in SYNTHETIC.rglob("*") if p.is_file())
    assert sorted(p.relative_to(tmp_path) for p in written) == committed
    for rel in committed:
        assert _contents(tmp_path / rel) == _contents(SYNTHETIC / rel), rel


def test_same_seed_gives_identical_bytes() -> None:
    first, second = (
        gen.build(gen.SEED, "bandul-01", "bandul", 1, ["M-01", "H-01"]) for _ in range(2)
    )
    for render in (gen.to_docx, gen.to_pdf, gen.to_xlsx, gen.to_csv):
        assert render(first) == render(second)
