"""Scoring of the extraction benchmark (scripts/bench.py). No test calls a real LLM."""

import json
import os
import time
from collections import Counter
from pathlib import Path
from typing import Any

from lablint.engine import ClaimGraph
from lablint.extraction import PROMPT_VERSION, MemoryCache
from lablint.extraction.cache import cache_key
from lablint.extraction.client import Reply
from lablint.ingestion import read_document
from scripts import bench
from tests.unit.extraction.conftest import make_client


def test_score_matches_each_expected_flag_once() -> None:
    found = Counter({("B-01", "g = 9,54"): 2, ("A-01", "T = 1,702"): 1})
    expected = Counter({("B-01", "g = 9,54"): 1, ("G-01", "sesuai"): 1})

    assert bench.score(found, expected) == Counter(
        {("B-01", "tp"): 1, ("B-01", "fp"): 1, ("A-01", "fp"): 1, ("G-01", "fn"): 1}
    )


def test_only_likely_fingerprints_count() -> None:
    flags: list[tuple[str, str, dict[str, Any] | None]] = [
        ("B-01", "p-1", {"code": "M-01", "confidence": "likely"}),
        ("B-01", "p-2", {"code": "M-02", "confidence": "possible"}),
        ("A-01", "p-3", {"code": None, "confidence": "unclassified"}),
        ("H-02", "t-1", None),
    ]

    checks, fingerprints = bench.keys(flags, {"p-1": "g = 9,54", "t-1": "table 1"})

    assert fingerprints == Counter({("M-01", "g = 9,54"): 1})
    assert checks[("H-02", "table 1")] == 1 and sum(checks.values()) == 4


def test_the_sample_has_the_same_number_of_reports_per_folder() -> None:
    assert len(bench.samples()) == 65
    stems = [path.stem for path in bench.samples(3)]

    assert stems[:4] == ["bandul-01", "bersih-01", "massa_jenis-01", "ohm-01"]
    assert Counter(stem.rsplit("-", 1)[0] for stem in stems) == dict.fromkeys(bench.FOLDERS, 3)
    # Only 5 reports have no planted error.
    assert len(bench.samples(bench.REPORTS)) == 3 * bench.REPORTS + 5


def test_the_daily_budget_counts_extractions_cached_since_midnight_utc(tmp_path: Path) -> None:
    for name in ("today", "yesterday"):
        (tmp_path / f"{name}.json").write_text("{}", encoding="utf-8")
    day_ago = time.time() - 24 * 3600
    os.utime(tmp_path / "yesterday.json", (day_ago, day_ago))

    assert bench.spent_today(tmp_path) == 1
    assert bench.spent_today(tmp_path / "missing") == 0


def _perfect(paths: list[Path], model: str) -> MemoryCache:
    """What a perfect extraction returns: the true graph, anchored to the ids of each file."""
    cache = MemoryCache()
    for path in paths:
        truth = json.loads(path.read_text(encoding="utf-8"))
        place = bench.places(read_document(path.with_suffix(".docx"), "docx"))
        for kind in bench.KINDS:
            doc = read_document(path.with_suffix(f".{kind}"), kind)
            ids = {where: element_id for element_id, where in bench.places(doc).items()}
            graph = json.loads(json.dumps(truth["graph"]))
            for name in ("quantities", "formulas", "claims", "statements"):
                for item in graph[name]:
                    item["anchor_id"] = ids[place[item["anchor_id"]]]
            cache.put(cache_key(doc, PROMPT_VERSION, model), ClaimGraph.model_validate(graph))
    return cache


def test_a_perfect_extraction_scores_100_percent_in_both_formats() -> None:
    paths = bench.samples()
    client, provider = make_client([], models=("truth",), quota=0)

    results = bench.run(paths, client, _perfect(paths, "truth"))

    assert provider.calls == []
    for result in results.values():
        assert result.models == Counter({"truth": 65})
        assert not result.failed and not result.pending
        assert {outcome for _, outcome in result.checks + result.fingerprints} == {"tp"}
        assert sum(result.checks.values()) == 121 and sum(result.fingerprints.values()) == 55
        assert result.claims["tp"] > 0 and result.claims["fp"] == result.claims["fn"] == 0
        assert result.clean == [True] * 5
    text = bench.report(results, len(paths))
    assert "| Reports scored | 65 of 65 | 65 of 65 |" in text
    assert "| B-01 | 100% (19/19) | 100% (19/19) | 100% (19/19) | 100% (19/19) |" in text
    assert "| M-08 | 100% (10/10) | 100% (10/10) | 100% (10/10) | 100% (10/10) |" in text


def test_failed_and_unreached_documents_stay_out_of_the_scores() -> None:
    first, second = bench.samples()[:2]
    # Two attempts per document: the quota of 4 is gone after both files of the first report.
    client, provider = make_client([Reply("not json", "stop")] * 4, models=("m",), quota=4)

    pauses: list[float] = []
    client.sleep = pauses.append

    results = bench.run([first, second], client, MemoryCache())

    assert len(provider.calls) == 4
    assert pauses.count(bench.FAILURE_PAUSE_S) == 2  # one after each failed document
    for result in results.values():
        assert (result.failed, result.pending) == ([first.stem], [second.stem])
        assert not result.models and not result.checks and not result.clean
    text = bench.report(results, 65)
    assert "| Reports scored | 0 of 65 | 0 of 65 |" in text
    assert f"PDF not extracted yet: {second.stem}" in text


def test_the_run_stops_asking_when_the_provider_keeps_failing() -> None:
    paths = bench.samples()[:3]
    client, provider = make_client([Reply("not json", "stop")] * 20, models=("m",), quota=20)

    results = bench.run(paths, client, MemoryCache())

    # Three failed documents of two attempts each, and nothing after that.
    assert len(provider.calls) == 2 * bench.MAX_FAILURES_IN_A_ROW
    assert results["docx"].failed == [paths[0].stem, paths[1].stem]
    assert results["pdf"].failed == [paths[0].stem]
    assert results["pdf"].pending == [paths[1].stem, paths[2].stem]
