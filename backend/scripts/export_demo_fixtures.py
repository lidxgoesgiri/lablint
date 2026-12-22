"""Export engine output for the showcase reports as frontend fixtures (docs/ui-ux.md section 4).

For each report in ``samples/synthetic/demo/`` this reads the DOCX with ingestion, runs the engine
on the ground-truth claim graph with English explanations, and writes the document model, claim
graph, profile, flags and matches to one JSON file. The landing page and the mock API use these
files, so no number on screen is typed by hand. Run from ``backend/``:

    uv run python scripts/export_demo_fixtures.py
"""

import argparse
import json
from pathlib import Path
from typing import Any

from lablint.engine import ClaimGraph, Profile, check_report
from lablint.ingestion import read_document

ROOT = Path(__file__).resolve().parents[2]
DEMO = ROOT / "samples" / "synthetic" / "demo"
OUT = ROOT / "frontend" / "src" / "features" / "landing" / "fixtures"


def export(report_id: str, folder: Path = DEMO) -> dict[str, Any]:
    truth = json.loads((folder / f"{report_id}.json").read_text(encoding="utf-8"))
    document = read_document(folder / f"{report_id}.docx", "docx")
    graph = ClaimGraph.model_validate(truth["graph"])
    # The UI is in English (PRD 16), so explanations are rendered in English.
    profile = Profile.model_validate({**truth["profile"], "locale": "en"})
    flags, matches = check_report(graph, profile)
    return {
        "id": report_id,
        "synthetic": True,
        "document": document.model_dump(mode="json", exclude_none=True),
        "graph": graph.model_dump(mode="json"),
        "profile": profile.model_dump(mode="json"),
        "flags": [flag.model_dump(mode="json") for flag in flags],
        "matches": [match.model_dump(mode="json") for match in matches],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    for path in sorted(DEMO.glob("demo-*.json")):
        data = export(path.stem)
        target = args.out / f"{path.stem}.json"
        text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
        target.write_text(text, encoding="utf-8", newline="\n")
        print(f"{target.relative_to(ROOT)}: {len(data['flags'])} flags")


if __name__ == "__main__":
    main()
