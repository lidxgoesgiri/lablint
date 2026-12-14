"""Extraction benchmark on the synthetic samples (PRD 17.2).

A stratified sample of ``samples/synthetic/`` (the first N reports of each experiment, and as many
of the reports without errors) is read as DOCX and as PDF, extracted by the configured LLM models
(``LLM_MODELS``) through a file cache, and checked by the engine. The flags are compared with the
ground truth of the report. The output is Markdown: precision and recall per check and per
fingerprint, for DOCX and PDF separately. Run from ``backend/``, or with ``make bench``:

    uv run python scripts/bench.py [--reports N] [--skip K]

The free tier allows 50 requests a day for the whole account, so a run asks for at most
``DAILY_BUDGET`` extractions of its sample per UTC day, however often it is started. Extractions
are cached: when the budget is spent the tables cover the documents extracted so far, and a run
on a later day continues with the rest. ``LLM_DAILY_QUOTA=0`` sends nothing and scores the cache
alone. ``--skip K`` leaves out the first K reports of each folder, to keep the reports a prompt
was developed on apart from the ones it is measured on.
"""

import argparse
import json
import sys
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from lablint.engine import ClaimGraph, Profile, run_checks
from lablint.extraction import (
    PROMPT_VERSION,
    ExtractionCache,
    ExtractionError,
    QuotaExhausted,
    default_client,
    extract,
)
from lablint.extraction.benchmark import FileCache, ensure_not_private
from lablint.extraction.benchmark import score as score_claims
from lablint.extraction.cache import cache_key
from lablint.extraction.client import LLMClient
from lablint.ingestion import read_document
from lablint.ingestion.document_model import DocumentModel, FileKind, Table

SYNTHETIC = Path(__file__).resolve().parents[2] / "samples" / "synthetic"
VARIED = Path(__file__).resolve().parents[2] / "samples" / "varied"
FOLDERS = ("bandul", "ohm", "massa_jenis", "bersih")  # demo/ holds the showcase reports
KINDS: tuple[FileKind, ...] = ("docx", "pdf")
CACHE = Path.home() / ".cache" / "lablint" / "extraction"  # same as lablint.extraction.benchmark
# 12 is the smallest sample that has every check: 41 of the 65 reports, three days of budget.
REPORTS = 12
DAILY_BUDGET = 30  # extractions per UTC day; the rest of the free tier's 50 is for the app
# Free models are often rate limited upstream for some seconds, so wait before the next document.
# When they keep refusing, the run stops asking instead.
FAILURE_PAUSE_S = 30.0
MAX_FAILURES_IN_A_ROW = 3

Key = tuple[str, str]  # check or fingerprint code, place of the flag in the report
Tally = Counter[tuple[str, str]]  # (code, "tp" | "fp" | "fn")


def _number(path: Path) -> int:
    return int(path.stem.rsplit("-", 1)[1])


def samples(per_folder: int | None = None, skip: int = 0) -> list[Path]:
    """Ground truth of reports ``skip + 1`` to ``per_folder`` of each folder (to the last if None).

    One report of each folder in turn, so a run that the budget cuts short still covers every
    experiment.
    """
    paths = [path for folder in FOLDERS for path in (SYNTHETIC / folder).glob("*.json")]
    if per_folder is not None:
        paths = [path for path in paths if _number(path) <= per_folder]
    return sorted(
        (path for path in paths if _number(path) > skip),
        key=lambda path: (_number(path), path.stem),
    )


def varied_samples() -> list[Path]:
    """Ground truth of the varied-layout out-of-distribution reports in ``samples/varied/``."""
    return sorted(p for p in VARIED.glob("*.json") if p.name != "manifest.json")


def spent_today(truths: list[Path], models: list[str], cache: Path) -> int:
    """Extractions of these reports cached since 00:00 UTC, the day the provider's limit counts.

    Other work that shares the cache folder, such as prompt development on other reports, has a
    share of the quota of its own and is not counted.
    """
    midnight = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
    spent = 0
    for path in truths:
        for kind in KINDS:
            doc = read_document(path.with_suffix(f".{kind}"), kind)
            for model in models:
                file = cache / f"{cache_key(doc, PROMPT_VERSION, model)}.json"
                spent += file.exists() and file.stat().st_mtime >= midnight
    return spent


def places(doc: DocumentModel) -> dict[str, str]:
    """Element id to a place that is the same in DOCX and PDF: the text, or the table number.

    Element ids differ between the two files of a report, and the ground truth uses DOCX ids.
    """
    tables = [el.id for el in doc.elements if isinstance(el, Table)]
    return {
        el.id: f"table {tables.index(el.id) + 1}" if isinstance(el, Table) else el.text
        for el in doc.elements
    }


def keys(
    flags: Iterable[tuple[str, str, dict[str, Any] | None]], place: dict[str, str]
) -> tuple[Counter[Key], Counter[Key]]:
    """Check keys and fingerprint keys of flags given as (check, anchor id, fingerprint).

    A fingerprint counts only when it is "likely", the confidence of every planted one.
    """
    checks: Counter[Key] = Counter()
    fingerprints: Counter[Key] = Counter()
    for check, anchor_id, fingerprint in flags:
        where = place.get(anchor_id, anchor_id)
        checks[check, where] += 1
        if fingerprint and fingerprint["confidence"] == "likely":
            fingerprints[fingerprint["code"], where] += 1
    return checks, fingerprints


def score(found: Counter[Key], expected: Counter[Key]) -> Tally:
    """True positives, false positives and false negatives per code.

    A raised flag is a true positive when the ground truth expects the same code at the same
    place. Each expected flag matches at most one raised flag.
    """
    tally: Tally = Counter()
    outcomes = (("tp", found & expected), ("fp", found - expected), ("fn", expected - found))
    for outcome, matched in outcomes:
        for (code, _), count in matched.items():
            tally[code, outcome] += count
    return tally


@dataclass
class Result:
    """Scores of one file kind over the documents extracted so far."""

    models: Counter[str] = field(default_factory=Counter)  # documents extracted, per model
    failed: list[str] = field(default_factory=list)  # every model failed, retried on a rerun
    pending: list[str] = field(default_factory=list)  # not cached and no quota left
    checks: Tally = field(default_factory=Counter)
    fingerprints: Tally = field(default_factory=Counter)
    claims: Counter[str] = field(default_factory=Counter)  # tp, fp, fn of the extracted claims
    clean: list[bool] = field(default_factory=list)  # reports without planted errors: no flag?


def run(truths: list[Path], client: LLMClient, cache: ExtractionCache) -> dict[str, Result]:
    """Extract and check every report as DOCX and as PDF, asking the LLM only on a cache miss."""
    for path in truths:
        ensure_not_private(path)  # all of them, before the first request
    results: dict[str, Result] = {kind: Result() for kind in KINDS}
    failures = 0
    for path in truths:
        truth = json.loads(path.read_text(encoding="utf-8"))
        profile = Profile.model_validate(truth["profile"])
        claims = ClaimGraph.model_validate(truth["graph"]).claims
        docs = {kind: read_document(path.with_suffix(f".{kind}"), kind) for kind in KINDS}
        expected = keys(
            ((e["check"], e["anchor_id"], e["fingerprint"]) for e in truth["expected_flags"]),
            places(docs["docx"]),
        )
        for kind, doc in docs.items():
            result = results[kind]
            try:
                extraction = extract(doc, cache=cache, client=client)
            except QuotaExhausted:
                result.pending.append(path.stem)
                continue
            except ExtractionError as exc:
                result.failed.append(path.stem)
                print(f"{path.stem}.{kind}: {exc}", file=sys.stderr)
                failures += 1
                if failures == MAX_FAILURES_IN_A_ROW:
                    client.quota.spend()
                else:
                    client.sleep(FAILURE_PAUSE_S)
                continue
            failures = 0
            flags = run_checks(extraction.graph, profile)
            found = keys(
                (
                    (f.check, f.anchor.id, f.fingerprint.model_dump() if f.fingerprint else None)
                    for f in flags
                ),
                places(doc),
            )
            result.models[extraction.model] += 1
            result.checks += score(found[0], expected[0])
            result.fingerprints += score(found[1], expected[1])
            tp, fp, fn = score_claims(extraction.graph.claims, claims)
            result.claims += Counter(tp=tp, fp=fp, fn=fn)
            if not truth["expected_flags"]:
                result.clean.append(not flags)
            print(
                f"{path.stem}.{kind}: {len(flags)} flags, {len(truth['expected_flags'])} expected",
                file=sys.stderr,
            )
    return results


def ratio(hit: int, miss: int) -> str:
    return f"{hit / (hit + miss):.0%} ({hit}/{hit + miss})" if hit + miss else "n/a"


def f1(claims: Counter[str]) -> str:
    total = 2 * claims["tp"] + claims["fp"] + claims["fn"]
    return f"{2 * claims['tp'] / total:.0%}" if total else "n/a"


def rates(tally: Tally, code: str = "All") -> list[str]:
    """Precision and recall of one code, or of all of them together."""
    tp, fp, fn = (
        sum(n for (c, o), n in tally.items() if o == outcome and code in (c, "All"))
        for outcome in ("tp", "fp", "fn")
    )
    return [ratio(tp, fp), ratio(tp, fn)]


def table(title: str, tallies: list[Tally]) -> list[str]:
    """Markdown table of precision and recall per code, one pair of columns per file kind."""
    head = [
        title,
        *(f"{kind.upper()} {metric}" for kind in KINDS for metric in ("precision", "recall")),
    ]
    lines = [f"| {' | '.join(head)} |", "|---" * len(head) + "|"]
    for code in [*sorted({code for tally in tallies for code, _ in tally}), "All"]:
        cells = [cell for tally in tallies for cell in rates(tally, code)]
        lines.append(f"| {' | '.join([code, *cells])} |")
    return lines


def report(results: dict[str, Result], reports: int) -> str:
    """The benchmark as Markdown, for the README. ``reports`` is the size of the whole set."""
    by_kind = list(results.values())
    models = sum((r.models for r in by_kind), Counter[str]())
    summary = {
        "Reports scored": [f"{sum(r.models.values())} of {reports}" for r in by_kind],
        "Precision, all checks": [rates(r.checks)[0] for r in by_kind],
        "Recall, all checks": [rates(r.checks)[1] for r in by_kind],
        "Claim F1": [f1(r.claims) for r in by_kind],
        "Extraction failed": [str(len(r.failed)) for r in by_kind],
        "Reports without planted errors that got no flag": [
            f"{sum(r.clean)} of {len(r.clean)}" for r in by_kind
        ],
    }
    lines = [
        f"Prompt {PROMPT_VERSION}. Models: "
        + ", ".join(f"`{model}` ({n} documents)" for model, n in models.most_common()),
        "",
        f"| | {' | '.join(kind.upper() for kind in results)} |",
        "|---" * (len(results) + 1) + "|",
        *(f"| {name} | {' | '.join(cells)} |" for name, cells in summary.items()),
        "",
        *table("Check", [r.checks for r in by_kind]),
        "",
        *table("Fingerprint", [r.fingerprints for r in by_kind]),
    ]
    for kind, result in results.items():
        for label, ids in (("failed", result.failed), ("not extracted yet", result.pending)):
            if ids:
                lines += ["", f"{kind.upper()} {label}: {', '.join(ids)}"]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0] if __doc__ else None)
    parser.add_argument(
        "--reports",
        type=int,
        default=REPORTS,
        help="reports per experiment, and as many of the 5 reports without errors",
    )
    parser.add_argument(
        "--skip", type=int, default=0, help="leave out the first reports of each folder"
    )
    parser.add_argument(
        "--suite",
        choices=("synthetic", "varied", "all"),
        default="synthetic",
        help="which corpus to score (synthetic, varied, or all)",
    )
    args = parser.parse_args()
    try:
        client = default_client()
    except ExtractionError as exc:  # LLM_API_KEY or LLM_MODELS is missing
        sys.exit(str(exc))
    if args.suite == "varied":
        truths = varied_samples()
        total = len(truths)
    elif args.suite == "all":
        truths = [*samples(args.reports, args.skip), *varied_samples()]
        total = len(samples()) + len(varied_samples())
    else:
        truths = samples(args.reports, args.skip)
        total = len(samples())
    spent = spent_today(truths, client.models, CACHE)
    client.quota.limit = min(client.quota.limit, max(0, DAILY_BUDGET - spent))
    print(f"{client.quota.limit} requests left for this run", file=sys.stderr)
    print(report(run(truths, client, FileCache(CACHE)), total))


if __name__ == "__main__":
    main()
