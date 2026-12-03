"""Small extraction benchmark to order the candidate models (PRD 11.2, extraction.md).

    uv run python -m lablint.extraction.benchmark --model MODEL --truth DIR FILE...

Each file is read with ingestion and extracted with one model through a file cache, so a rerun
costs no quota. ``DIR/<stem>.json`` holds the true claim graph. The summary is split by file
kind (DOCX, PDF): schema pass rate, claim F1 and latency.

Files under ``samples/private/`` are refused before they are opened: real reports never go to
a free LLM (PRD 15).
"""

import argparse
import json
import math
import statistics
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import get_args

from lablint.core.config import get_settings
from lablint.engine.graph import Claim, ClaimGraph
from lablint.extraction import LimitSettings, extract
from lablint.extraction.cache import ExtractionCache
from lablint.extraction.client import (
    DailyQuota,
    ExtractionError,
    LLMClient,
    OpenRouterProvider,
    RateLimiter,
)
from lablint.extraction.schema import LLMOutput
from lablint.ingestion import read_document
from lablint.ingestion.document_model import FileKind


class PrivateSampleError(ValueError):
    pass


def ensure_not_private(path: Path) -> None:
    parts = [p.lower() for p in path.resolve().parts]
    if any(a == "samples" and b == "private" for a, b in zip(parts, parts[1:], strict=False)):
        raise PrivateSampleError(f"refusing {path}: samples/private/ never goes to an LLM")


class FileCache:
    """One JSON file per key, so benchmark runs spread over several days reuse results."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        folder.mkdir(parents=True, exist_ok=True)

    def get(self, key: str) -> LLMOutput | None:
        path = self.folder / f"{key}.json"
        return LLMOutput.model_validate_json(path.read_text("utf-8")) if path.exists() else None

    def put(self, key: str, output: LLMOutput) -> None:
        (self.folder / f"{key}.json").write_text(output.model_dump_json(), "utf-8")


@dataclass
class Row:
    file: str
    kind: str
    ok: bool
    latency_s: float
    rejected: int = 0
    tp: int = 0
    fp: int = 0
    fn: int = 0


def _match(a: Claim, b: Claim) -> bool:
    return (a.quantity, a.stat) == (b.quantity, b.stat) and math.isclose(
        a.value, b.value, rel_tol=1e-9, abs_tol=1e-12
    )


def score(found: list[Claim], truth: list[Claim]) -> tuple[int, int, int]:
    """True positives, false positives, false negatives, matching each claim once."""
    left = list(truth)
    tp = 0
    for claim in found:
        hit = next((t for t in left if _match(claim, t)), None)
        if hit is not None:
            left.remove(hit)
            tp += 1
    return tp, len(found) - tp, len(left)


def run(
    files: list[Path], client: LLMClient, cache: ExtractionCache, truth_dir: Path | None
) -> list[Row]:
    for path in files:
        ensure_not_private(path)  # all of them, before the first request
    rows = []
    for path in files:
        kind = path.suffix.lower().lstrip(".")
        if kind not in get_args(FileKind):
            raise ValueError(f"unsupported file: {path}")
        doc = read_document(path, kind)  # type: ignore[arg-type]
        start = time.perf_counter()
        try:
            result = extract(doc, cache=cache, client=client)
        except ExtractionError:
            rows.append(Row(path.name, kind, False, time.perf_counter() - start))
            continue
        row = Row(path.name, kind, True, time.perf_counter() - start, len(result.rejected_items))
        truth_file = truth_dir / f"{path.stem}.json" if truth_dir else None
        if truth_file and truth_file.exists():
            truth = ClaimGraph.model_validate_json(truth_file.read_text("utf-8"))
            row.tp, row.fp, row.fn = score(result.graph.claims, truth.claims)
        rows.append(row)
    return rows


def summary(rows: list[Row]) -> dict[str, dict[str, float]]:
    out = {}
    for kind in sorted({r.kind for r in rows}):
        group = [r for r in rows if r.kind == kind]
        ok = [r for r in group if r.ok]
        tp, fp, fn = (sum(getattr(r, f) for r in ok) for f in ("tp", "fp", "fn"))
        out[kind] = {
            "files": len(group),
            "schema_pass_rate": len(ok) / len(group),
            "claim_f1": 2 * tp / (2 * tp + fp + fn) if tp + fp + fn else 0.0,
            "median_latency_s": statistics.median(r.latency_s for r in ok) if ok else 0.0,
            "rejected_items": sum(r.rejected for r in ok),
        }
    return out


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--model", required=True, help="one model id at LLM_BASE_URL")
    parser.add_argument("--truth", type=Path, help="folder with <stem>.json true claim graphs")
    parser.add_argument(
        "--cache", type=Path, default=Path.home() / ".cache" / "lablint" / "extraction"
    )
    args = parser.parse_args(argv)
    try:
        for path in args.files:
            ensure_not_private(path)
    except PrivateSampleError as exc:
        sys.exit(str(exc))
    settings, limits = get_settings(), LimitSettings()
    if settings.llm_api_key is None:
        sys.exit("LLM_API_KEY is not set")
    client = LLMClient(
        OpenRouterProvider(
            settings.llm_base_url,
            settings.llm_api_key.get_secret_value(),
            reasoning_effort=limits.llm_reasoning_effort,
        ),
        [args.model],
        limiter=RateLimiter(limits.llm_requests_per_minute),
        quota=DailyQuota(limits.llm_daily_quota),
    )
    rows = run(args.files, client, FileCache(args.cache), args.truth)
    for row in rows:
        print(json.dumps(row.__dict__))
    print(json.dumps({"model": args.model, "by_kind": summary(rows)}, indent=2))


if __name__ == "__main__":
    main()
