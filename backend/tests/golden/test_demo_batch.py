"""The demo batch the web app ships (ADR-14 point 3): 20 synthetic reports, checked ahead of time.

The files are written by scripts/seed_demo_batch.py and committed. These tests read the committed
files, so a stale or hand-edited fixture fails here.
"""

import csv
import io
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from scripts import seed_demo_batch as seed

ROOT = Path(__file__).resolve().parents[3]
FRONTEND = ROOT / "frontend"
SYNTHETIC = ROOT / "samples" / "synthetic"
BATCH_IDS: list[str] = json.loads((SYNTHETIC / "manifest.json").read_text("utf-8"))["demo_batch"]


def _json(path: Path) -> dict[str, Any]:
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return data


def _runs() -> dict[str, list[dict[str, Any]]]:
    """Report ID to the flags of its result view, as committed."""
    return {path.stem: _json(path)["flags"] for path in sorted((FRONTEND / seed.RUNS).glob("*"))}


def _likely(fingerprint: dict[str, Any] | None) -> str | None:
    likely = fingerprint is not None and fingerprint["confidence"] == "likely"
    return fingerprint["code"] if fingerprint and likely else None


def test_the_committed_files_are_what_the_seed_step_writes(tmp_path: Path) -> None:
    written = sorted(path.relative_to(tmp_path) for path in seed.write(tmp_path))

    assert len(written) == 1 + len(BATCH_IDS) + 1  # the batch, a result view per report, the CSV
    for rel in written:
        assert (FRONTEND / rel).read_bytes() == (tmp_path / rel).read_bytes(), rel
    # No result view is left over from a report that is no longer in the batch.
    assert sorted(_runs()) == sorted(BATCH_IDS)


def test_every_report_carries_exactly_the_flags_its_planted_errors_must_raise() -> None:
    batch = _json(FRONTEND / seed.BATCH)
    runs = _runs()

    assert [report["id"] for report in batch["reports"]] == BATCH_IDS
    for report in batch["reports"]:
        truth = _json(SYNTHETIC / "bandul" / f"{report['id']}.json")
        # The generator works these out with plain Python math, not with the engine.
        expected = sorted(
            (e["check"], e["severity"], _likely(e["fingerprint"]) or "")
            for e in truth["expected_flags"]
        )
        view = runs[report["id"]]
        assert (
            sorted((f["check"], f["severity"], _likely(f["fingerprint"]) or "") for f in view)
            == expected
        )
        assert (
            sorted((f["check"], f["severity"], f["fingerprint"] or "") for f in report["flags"])
            == expected
        )
        assert all(flag["explanation"] for flag in view)


def test_every_result_view_lists_what_came_out_right_and_nothing_that_is_flagged() -> None:
    for path in (FRONTEND / seed.RUNS).glob("*"):
        view = _json(path)
        right = {(m["value"], m["anchor"]["id"]) for m in view["matches"]}
        flagged = {
            (f["reported"]["value"], f["anchor"]["id"]) for f in view["flags"] if f["reported"]
        }
        assert right and not right & flagged, path.stem


def test_the_summary_equals_a_direct_count_over_the_flags() -> None:
    summary = _json(FRONTEND / seed.BATCH)["summary"]
    severity: Counter[str] = Counter()
    counted: dict[str, defaultdict[str, list[str]]] = {
        "checks": defaultdict(list),
        "fingerprints": defaultdict(list),
    }
    for report_id, flags in _runs().items():
        for flag in flags:
            severity[flag["severity"]] += 1
            counted["checks"][flag["check"]].append(report_id)
            if code := _likely(flag["fingerprint"]):
                counted["fingerprints"][code].append(report_id)

    assert summary["reports"] == 20
    assert summary["flags"] == sum(severity.values()) > 0
    assert summary["severity"] == {level: severity[level] for level in ("error", "warning", "info")}
    assert summary["flagged"] == sum(1 for flags in _runs().values() if flags)
    for kind, by_code in counted.items():
        assert {row["code"]: (row["flags"], row["report_ids"]) for row in summary[kind]} == {
            code: (len(report_ids), sorted(set(report_ids))) for code, report_ids in by_code.items()
        }, kind


def test_the_export_has_a_row_per_report_and_no_cell_a_spreadsheet_would_run() -> None:
    # utf-8-sig: the file starts with a byte order mark, so that Excel reads it as UTF-8.
    text = (FRONTEND / seed.EXPORT).read_text(encoding="utf-8-sig")
    header, *rows = csv.reader(io.StringIO(text, newline=""))
    runs = _runs()

    assert [row[0] for row in rows] == [f"{report_id}.docx" for report_id in BATCH_IDS]
    for row in rows:
        flags = runs[row[0].removesuffix(".docx")]
        by_severity = Counter(flag["severity"] for flag in flags)
        counts = [str(by_severity[level]) for level in ("error", "warning", "info")]
        assert row[1:4] == counts
        assert all(flag["explanation"] in row[5] for flag in flags)
    cells = [cell for row in (header, *rows) for cell in row]
    assert not [cell for cell in cells if cell.startswith(("=", "+", "-", "@", "\t", "\r"))]
