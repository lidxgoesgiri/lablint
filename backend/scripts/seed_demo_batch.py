"""Check the demo batch ahead of time and ship the result with the web app (ADR-14 point 3).

The batch is the ``demo_batch`` of ``samples/synthetic/manifest.json``: 20 synthetic pendulum
reports. Each DOCX is read by ingestion and the engine runs on the report's ground-truth claim
graph, so no model is called: not here, and not when the dashboard is opened. What is written:

- the batch with its class summary, for the dashboard page,
- one file per report with its document, claim graph, flags and matches, for the result view,
- the CSV export.

Run from ``backend/``:

    uv run python -m scripts.seed_demo_batch
"""

import json
from importlib.metadata import version
from pathlib import Path
from typing import Any

from lablint.engine import Flag
from lablint.services.batch import named_mistake, summarize
from lablint.services.export import batch_csv
from lablint.services.labs import labs
from scripts.export_demo_fixtures import export

ROOT = Path(__file__).resolve().parents[2]
SYNTHETIC = ROOT / "samples" / "synthetic"
FRONTEND = ROOT / "frontend"
# Where the files go, relative to the frontend folder.
FIXTURES = Path("src/features/batch-dashboard/fixtures")
BATCH = FIXTURES / "demo-batch.json"
RUNS = FIXTURES / "runs"
EXPORT = Path("public/batches/demo/export.csv")


def build() -> tuple[dict[str, Any], dict[str, dict[str, Any]], str]:
    """The batch, the result view of every report by report ID, and the CSV text."""
    manifest = json.loads((SYNTHETIC / "manifest.json").read_text(encoding="utf-8"))
    folders = {report["id"]: report["folder"] for report in manifest["reports"]}
    runs = {rid: export(rid, SYNTHETIC / folders[rid]) for rid in manifest["demo_batch"]}
    flags = {
        f"{rid}.docx": [Flag.model_validate(flag) for flag in run["flags"]]
        for rid, run in runs.items()
    }
    batch = {
        "id": "demo",
        "synthetic": True,
        "lab": labs()["pendulum"].title,
        "engine_version": version("lablint"),
        "reports": [
            {
                "id": rid,
                "file": file,
                "flags": [
                    {"check": f.check, "severity": f.severity, "fingerprint": named_mistake(f)}
                    for f in flags[file]
                ],
            }
            for rid, file in zip(runs, flags, strict=True)
        ],
        "summary": summarize(dict(zip(runs, flags.values(), strict=True))).model_dump(mode="json"),
    }
    return batch, runs, batch_csv(flags)


def _dump(data: object) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def write(frontend: Path = FRONTEND) -> list[Path]:
    batch, runs, export_csv = build()
    files = {
        BATCH: _dump(batch),
        **{RUNS / f"{rid}.json": _dump(run) for rid, run in runs.items()},
        # A byte order mark, or Excel reads the file as ANSI and garbles ± and σ.
        EXPORT: "\ufeff" + export_csv,
    }
    for rel, text in files.items():
        target = frontend / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8", newline="\n")
    return [frontend / rel for rel in files]


if __name__ == "__main__":
    for path in write():
        print(path.relative_to(ROOT).as_posix())
