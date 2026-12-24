"""runs-api against a real Postgres, with a scripted LLM. Needs TEST_DATABASE_URL."""

import json
import os
import threading
import time
import uuid
from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import null, text, update

from lablint import extraction
from lablint.api.v1.routes import submissions
from lablint.core.config import get_settings
from lablint.db.session import get_engine
from lablint.engine import Checked, ClaimGraph, Profile, check_report
from lablint.extraction import Offered
from lablint.extraction.client import LLMClient, ModelError, Reply, TimedOut, TransientError
from lablint.ingestion import DocumentModel, FileKind, RejectedFile, read_document
from lablint.main import create_app
from lablint.models.runs import CheckRun, File
from lablint.services import rate_limit, run_pipeline
from lablint.services.settings import get_run_settings
from lablint.storage import path_for
from tests.unit.extraction.conftest import FakeProvider, Script, make_client, ok

pytestmark = pytest.mark.skipif(
    not os.getenv("TEST_DATABASE_URL"), reason="TEST_DATABASE_URL not set"
)

BACKEND = Path(__file__).parents[3]
SAMPLE = BACKEND.parent / "samples" / "synthetic" / "bandul" / "bandul-01"
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
TABLES = "flags, claim_graphs, run_documents, files, check_runs, submissions, uploads"


def llm_output(graph: dict[str, Any]) -> dict[str, Any]:
    """The sample's true claim graph in the LLM output shape, where every field is present."""
    blanks: dict[str, dict[str, None]] = {
        "quantities": dict.fromkeys(("unit", "values", "value", "uncertainty")),
        "formulas": {},
        "claims": dict.fromkeys(("uncertainty", "unit", "x", "y")),
        "statements": {"reference": None},
    }
    return {key: [blank | item for item in graph[key]] for key, blank in blanks.items()}


@pytest.fixture(scope="module")
def database() -> Iterator[None]:
    mp = pytest.MonkeyPatch()
    mp.setenv("DATABASE_URL", os.environ["TEST_DATABASE_URL"])
    get_settings.cache_clear()
    get_engine.cache_clear()
    mp.chdir(BACKEND)
    command.upgrade(Config("alembic.ini"), "head")
    yield
    mp.undo()
    get_settings.cache_clear()
    get_engine.cache_clear()


@pytest.fixture
def client(database: None, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv("STORAGE_DIR", str(tmp_path))
    get_run_settings.cache_clear()
    rate_limit.reset()
    with get_engine().begin() as conn:
        conn.execute(text(f"TRUNCATE {TABLES}, extraction_cache"))
    # No lifespan: the executor is not started, so runs are processed inline and tests are
    # deterministic. test_restart_recovers_stuck_run starts it.
    yield TestClient(create_app())
    get_run_settings.cache_clear()


def fake_llm(monkeypatch: pytest.MonkeyPatch, script: Script) -> FakeProvider:
    llm, provider = make_client(script)

    def client(model: str | None = None) -> LLMClient:
        # A run that picked a model gets the same fake, limited to that model.
        return llm.only(model) if model else llm

    monkeypatch.setattr(run_pipeline, "llm_client", client)
    return provider


def sample_reply() -> dict[str, Any]:
    reply = llm_output(json.loads(SAMPLE.with_suffix(".json").read_text("utf-8"))["graph"])
    for quantity in reply["quantities"]:
        if quantity["kind"] == "data_column":
            quantity["uncertainty"] = None  # computed by the generator, not written in the report
    return reply


def upload(client: TestClient, path: Path, mime: str) -> str:
    data = path.read_bytes()
    slot = client.post(
        "/api/v1/uploads", json={"filename": path.name, "size": len(data), "content_type": mime}
    )
    assert slot.status_code == 201, slot.text
    put = client.put(slot.json()["upload_url"], content=data, headers={"Content-Type": mime})
    assert put.status_code == 200, put.text
    upload_id: str = slot.json()["id"]
    return upload_id


def submit(
    client: TestClient, upload_ids: list[str], lab: str = "pendulum", **more: str
) -> dict[str, Any]:
    response = client.post(
        "/api/v1/submissions",
        json={"upload_ids": upload_ids, "lab": lab, "privacy_consent": True, **more},
    )
    assert response.status_code == 202, response.text
    body: dict[str, Any] = response.json()
    return body


def test_full_run_with_fake_llm(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    provider = fake_llm(monkeypatch, [ok(sample_reply())])
    report = upload(client, SAMPLE.with_suffix(".docx"), DOCX)
    data = upload(client, SAMPLE.with_suffix(".csv"), "text/csv")

    created = submit(client, [data, report])
    run_url = f"/api/v1/runs/{created['run_id']}"

    run = client.get(run_url).json()
    assert run["status"] == "awaiting_confirmation", run
    assert run["editable"] and run["extractor_model"] == "model-a"
    assert len(provider.calls) == 1
    doc = client.get(f"{run_url}/document").json()
    assert doc["source"]["filename"] == "bandul-01.docx"
    assert any(el["id"].startswith("d1:") for el in doc["elements"])
    claims = client.get(f"{run_url}/claims").json()
    assert claims["version"] == 1 and claims["graph"]["claims"]
    assert client.get(f"{run_url}/flags").status_code == 409
    assert client.get(f"{run_url}/matches").status_code == 409

    edited = client.put(f"{run_url}/claims", json={"graph": claims["graph"]})
    assert edited.status_code == 200 and edited.json()["version"] == 2

    confirmed = client.post(f"{run_url}/confirm")
    assert confirmed.status_code == 202
    run = client.get(run_url).json()
    assert run["status"] == "completed" and run["engine_version"]
    flags = client.get(f"{run_url}/flags").json()
    assert "H-01" in {f["check"] for f in flags}  # resolution from the pendulum lab profile
    assert all(f["explanation"] for f in flags)
    matches = client.get(f"{run_url}/matches").json()
    assert {(m["quantity"], m["stat"]) for m in matches} >= {("T", "mean"), ("T", "sd")}
    assert all(m["exact"] and m["computed"] and m["anchor"]["id"] for m in matches)
    assert client.post(f"{run_url}/confirm").status_code == 409

    submission = client.get(f"/api/v1/submissions/{created['submission_id']}").json()
    assert [f["role"] for f in submission["files"]] == ["report", "data"]
    assert submission["runs"][0]["id"] == created["run_id"]


def test_a_run_from_before_matches_were_stored_has_none_to_show(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    claims_url, _ = extracted(client, monkeypatch)
    run_url = claims_url.removesuffix("/claims")
    assert client.post(f"{run_url}/confirm").status_code == 202
    assert client.get(f"{run_url}/matches").json()
    with run_pipeline.session() as s:
        s.execute(update(CheckRun).values(matches=null()))
        s.commit()

    old = client.get(f"{run_url}/matches")

    assert old.status_code == 200 and old.json() is None  # not an empty list: nothing is known


OFFERED = [Offered("model-a", "a", True), Offered("vendor/model-b:free", "model-b", False)]


def test_models_to_pick_from_are_listed_by_name(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(submissions, "offered", lambda: OFFERED)
    assert client.get("/api/v1/models").json() == [
        {"id": "model-a", "name": "a", "recommended": True},
        {"id": "vendor/model-b:free", "name": "model-b", "recommended": False},
    ]


def test_a_run_reads_the_report_with_the_model_that_was_picked(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(submissions, "offered", lambda: OFFERED)
    provider = fake_llm(monkeypatch, [ok(sample_reply())])
    report = upload(client, SAMPLE.with_suffix(".docx"), DOCX)

    created = submit(client, [report], model="vendor/model-b:free")

    run = client.get(f"/api/v1/runs/{created['run_id']}").json()
    assert run["status"] == "awaiting_confirmation", run
    assert run["extractor_model"] == "vendor/model-b:free"
    # The first model of the list was not asked instead, nor after it.
    assert provider.calls == ["vendor/model-b:free"]


# The two tests below go through the real choice of models (client_for), over a provider whose
# first model, the recommended one, is gone. The upload form names a model only when the visitor
# picked one.
def test_a_run_that_named_no_model_goes_on_to_the_next_when_the_first_cannot_serve(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    gone = ModelError("HTTP 404: This model is unavailable for free.")
    llm, provider = make_client([gone, ok(sample_reply())])
    monkeypatch.setattr(extraction, "clients", lambda: (llm,))
    report = upload(client, SAMPLE.with_suffix(".docx"), DOCX)

    created = submit(client, [report])

    run = client.get(f"/api/v1/runs/{created['run_id']}").json()
    assert run["status"] == "awaiting_confirmation", run
    assert provider.calls == ["model-a", "model-b"]
    assert run["extractor_model"] == "model-b"  # the model that answered


def test_a_picked_model_that_cannot_serve_fails_the_run_and_no_other_is_asked(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    gone = ModelError("HTTP 404: This model is unavailable for free.")
    llm, provider = make_client([gone, ok(sample_reply())])  # model-b would answer, if asked
    monkeypatch.setattr(extraction, "clients", lambda: (llm,))
    report = upload(client, SAMPLE.with_suffix(".docx"), DOCX)

    created = submit(client, [report], model="model-a")

    run = client.get(f"/api/v1/runs/{created['run_id']}").json()
    assert run["status"] == "failed", run
    assert run["error"]["code"] == "extraction_failed"
    assert provider.calls == ["model-a"]


def test_a_model_that_is_not_offered_is_refused(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(submissions, "offered", lambda: OFFERED)
    report = upload(client, SAMPLE.with_suffix(".docx"), DOCX)
    response = client.post(
        "/api/v1/submissions",
        json={"upload_ids": [report], "lab": "pendulum", "privacy_consent": True, "model": "x"},
    )
    assert response.status_code == 422 and response.json()["code"] == "unknown_model"


def test_same_document_uses_extraction_cache(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    reply = sample_reply()
    reply["claims"][0]["value"] = 123456.789  # not written in the report
    provider = fake_llm(monkeypatch, [ok(reply)])
    claims = []
    for _ in range(2):
        run_id = submit(client, [upload(client, SAMPLE.with_suffix(".docx"), DOCX)])["run_id"]
        assert client.get(f"/api/v1/runs/{run_id}").json()["status"] == "awaiting_confirmation"
        claims.append(client.get(f"/api/v1/runs/{run_id}/claims").json())
    assert len(provider.calls) == 1
    first, again = claims
    assert [item["reason"] for item in first["rejected_items"]] == ["number"]
    assert again == first  # the second upload lists the rejected claim too


def test_extraction_failure_allows_manual_entry(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_llm(monkeypatch, [TransientError("429")] * 4)
    run_id = submit(client, [upload(client, SAMPLE.with_suffix(".docx"), DOCX)])["run_id"]

    run = client.get(f"/api/v1/runs/{run_id}").json()
    assert run["status"] == "failed"
    assert run["error"]["code"] == "extraction_failed"
    assert run["editable"]
    assert client.post(f"/api/v1/runs/{run_id}/confirm").json()["code"] == "no_claims"

    graph: dict[str, list[Any]] = {"quantities": [], "formulas": [], "claims": [], "statements": []}
    assert client.put(f"/api/v1/runs/{run_id}/claims", json={"graph": graph}).status_code == 200
    assert client.post(f"/api/v1/runs/{run_id}/confirm").status_code == 202
    assert client.get(f"/api/v1/runs/{run_id}").json()["status"] == "completed"


def test_a_failed_extraction_logs_what_each_attempt_ran_into(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level("INFO")  # whatever LOG_LEVEL a local .env sets
    # A provider words its own errors and can quote the request there: the request is the report.
    quoted = "input flagged: 'Panjang tali: L = 0,700 ± 0,002 m'"
    fake_llm(
        monkeypatch,
        [
            TimedOut("Request timed out."),
            TransientError(f"Error code: 429 - {quoted}"),
            ModelError(f"HTTP 403: Error code: 403 - {quoted}"),
        ],
    )
    run_id = submit(client, [upload(client, SAMPLE.with_suffix(".docx"), DOCX)])["run_id"]

    assert client.get(f"/api/v1/runs/{run_id}").json()["error"]["code"] == "extraction_failed"
    events = [r.msg for r in caplog.records if isinstance(r.msg, dict)]
    [failed] = [e for e in events if e["event"] == "run_failed"]
    assert failed["reason"] == [
        "model-a: Request timed out",
        "model-b: Error code: 429",
        "model-b: HTTP 403",
    ]
    assert "Panjang tali" not in str(failed)


def extracted(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> tuple[str, dict[str, Any]]:
    """A run that awaits confirmation: the URL of its claims, and the graph that was extracted."""
    fake_llm(monkeypatch, [ok(sample_reply())])
    run_id = submit(client, [upload(client, SAMPLE.with_suffix(".docx"), DOCX)])["run_id"]
    url = f"/api/v1/runs/{run_id}/claims"
    graph: dict[str, Any] = client.get(url).json()["graph"]
    return url, graph


def test_a_report_can_be_confirmed_as_it_was_read(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The formula of h uses an angle that was not read, so it is left out. E starts from h.
    reply = sample_reply()
    [h] = [f for f in reply["formulas"] if f["target"] == "h"]
    h["expr"] = "L*(1-cos(phi))"
    reply["formulas"].append({**h, "target": "E", "expr": "g*h"})
    fake_llm(monkeypatch, [ok(reply)])
    run_id = submit(client, [upload(client, SAMPLE.with_suffix(".docx"), DOCX)])["run_id"]
    url = f"/api/v1/runs/{run_id}"
    graph = client.get(f"{url}/claims").json()["graph"]
    assert [f["target"] for f in graph["formulas"]] == ["g", "E"]

    # What the visitor breaks is still refused: E rewritten, and g without its L.
    rewritten = [{**f, "expr": "2*h"} if f["target"] == "E" else f for f in graph["formulas"]]
    without_l = [q for q in graph["quantities"] if q["name"] != "L"]
    for change, detail in (
        ({"formulas": rewritten}, "Formula E: undefined: h"),
        ({"quantities": without_l}, "Formula g: undefined: L"),
    ):
        refused = client.put(f"{url}/claims", json={"graph": {**graph, **change}})
        assert (refused.status_code, refused.json()["detail"]) == (422, detail)

    saved = client.put(f"{url}/claims", json={"graph": graph})
    assert saved.status_code == 200, saved.text
    assert client.post(f"{url}/confirm").status_code == 202


@pytest.mark.parametrize(
    ("expr", "reason"),
    [
        ("4*pi**2*L/T**2", "invalid expression: '4*pi**2*L/T**2'"),
        ("4 pi^2 L / T^2", "invalid expression: '4 pi^2 L / T^2'"),
        ("4×π²×L/T²", "invalid expression: '4×π²×L/T²'"),
        ("4*pi^2*l/t^2", "undefined: l, t"),  # the report's quantities are L and T
    ],
)
def test_an_edited_formula_the_engine_cannot_use_is_refused(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, expr: str, reason: str
) -> None:
    url, graph = extracted(client, monkeypatch)
    formulas = {f["target"]: f for f in graph["formulas"]}
    formulas["g"]["expr"] = expr

    response = client.put(url, json={"graph": graph})

    assert response.status_code == 422, response.text
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["code"] == "invalid_formula"
    assert response.json()["detail"] == f"Formula g: {reason}"
    assert client.get(url).json()["version"] == 1  # nothing was saved


def test_every_edited_formula_the_engine_cannot_use_is_named(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    url, graph = extracted(client, monkeypatch)
    formulas = {f["target"]: f for f in graph["formulas"]}
    formulas["g"]["expr"] = "4*pi**2*L/T**2"
    formulas["h"]["expr"] = "L*(1-cos(Theta))"

    response = client.put(url, json={"graph": graph})

    assert response.status_code == 422, response.text
    assert response.json()["detail"] == (
        "Formula g: invalid expression: '4*pi**2*L/T**2'; Formula h: undefined: Theta"
    )


def test_a_graph_with_more_formulas_than_a_report_needs_is_refused_unread(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Every formula is parsed on save, so their number bounds what one request costs.
    url, graph = extracted(client, monkeypatch)
    g = graph["formulas"][0]
    graph["formulas"] = [g | {"target": f"f{i}", "expr": f"L*{i}"} for i in range(50)]
    assert client.put(url, json={"graph": graph}).status_code == 200

    # Unread: this formula would be named if it were parsed.
    graph["formulas"].append(g | {"target": "f50", "expr": "4*pi**2*L/T**2"})
    response = client.put(url, json={"graph": graph})

    assert response.status_code == 422, response.text
    assert response.json()["code"] == "too_many_formulas"
    assert response.json()["detail"] == "At most 50 formulas can be saved."
    assert client.get(url).json()["version"] == 2  # the refused save was not stored


def test_a_run_keeps_at_most_100_versions_of_its_claims(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Every save stores the whole graph, so their number bounds what one run holds.
    url, graph = extracted(client, monkeypatch)
    assert client.put(url, json={"graph": graph}).json()["version"] == 2
    with get_engine().begin() as conn:  # versions 3 to 100, as 98 more saves would store them
        conn.execute(
            text(
                "INSERT INTO claim_graphs (run_id, version, graph, source, rejected)"
                " SELECT run_id, v, graph, source, rejected"
                " FROM claim_graphs, generate_series(3, 100) AS v"
                " WHERE run_id = :run AND version = 2"
            ),
            {"run": uuid.UUID(url.split("/")[-2])},
        )

    response = client.put(url, json={"graph": graph})

    assert response.status_code == 422, response.text
    assert response.json()["code"] == "too_many_edits"
    assert client.get(url).json()["version"] == 100
    assert client.post(url.removesuffix("/claims") + "/confirm").status_code == 202


def test_a_graph_edited_by_hand_is_saved_when_the_engine_can_use_its_formulas(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    url, graph = extracted(client, monkeypatch)
    quantities = {q["name"]: q for q in graph["quantities"]}
    quantities["L"]["value"] = 0.705  # typed by hand: the report says 0,700
    formulas = {f["target"]: f for f in graph["formulas"]}
    # T2 is no quantity: another formula defines it.
    graph["formulas"].append(formulas["g"] | {"target": "T2", "expr": "T^2"})
    formulas["g"]["expr"] = "4*pi^2*L/T2"

    response = client.put(url, json={"graph": graph})

    assert response.status_code == 200, response.text
    assert response.json()["version"] == 2
    assert response.json()["graph"] == graph


def test_an_edited_number_is_not_held_against_the_reading_it_corrects(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A recomputation is not on the review screen, so nobody could correct its numbers there.
    def check(value: float, expr: str, anchor: str, source: str) -> dict[str, Any]:
        item = {"label": source, "value": value, "unit": None, "expr": expr}
        return item | {"anchor_id": anchor, "source_text": source}

    period = "mean([1.71, 1.7, 1.685, 1.7, 1.7, 1.72, 1.698])"
    checks = [
        check(1.702, period, "p-9", "Mean period: T = 1.702 s"),
        check(9.54, "4*pi^2*0.700/1.702^2", "p-13", "Result: g = 9.54"),
        check(2.8, "abs(9.54 - 9.81)/9.81*100", "p-17", "Percent error relative to g_ref: 2.8 %"),
    ]
    fake_llm(monkeypatch, [ok(sample_reply() | {"recomputations": checks})])
    run_id = submit(client, [upload(client, SAMPLE.with_suffix(".docx"), DOCX)])["run_id"]
    url = f"/api/v1/runs/{run_id}/claims"
    graph = client.get(url).json()["graph"]

    def saved() -> list[float]:
        response = client.put(url, json={"graph": graph})
        assert response.status_code == 200, response.text
        return [r["value"] for r in response.json()["graph"]["recomputations"]]

    assert saved() == [1.702, 9.54, 2.8]
    next(q for q in graph["quantities"] if q["name"] == "L")["value"] = 0.705
    assert saved() == [1.702, 2.8]
    graph["claims"] = [c for c in graph["claims"] if c["value"] != 9.54]
    assert saved() == [1.702]  # the client still sends all three


def stored_files(submission_id: str) -> list[Path]:
    with get_engine().connect() as conn:
        keys = conn.execute(
            text("SELECT storage_key FROM files WHERE submission_id = :id"),
            {"id": uuid.UUID(submission_id)},
        ).scalars()
        return [path_for(key) for key in keys]


def rows_of(created: dict[str, Any]) -> list[int]:
    """Rows left of the run, its document, claims and flags, its submission and its files."""
    with get_engine().connect() as conn:
        counts = conn.execute(
            text(
                "SELECT (SELECT count(*) FROM check_runs WHERE id = :run),"
                " (SELECT count(*) FROM run_documents WHERE run_id = :run),"
                " (SELECT count(*) FROM claim_graphs WHERE run_id = :run),"
                " (SELECT count(*) FROM flags WHERE run_id = :run),"
                " (SELECT count(*) FROM submissions WHERE id = :submission),"
                " (SELECT count(*) FROM files WHERE submission_id = :submission)"
            ),
            {
                "run": uuid.UUID(created["run_id"]),
                "submission": uuid.UUID(created["submission_id"]),
            },
        ).one()
        return list(counts)


def uploads_left(upload_ids: list[str]) -> int:
    with get_engine().connect() as conn:
        count: int = conn.execute(
            text("SELECT count(*) FROM uploads WHERE id = ANY(:ids)"),
            {"ids": [uuid.UUID(i) for i in upload_ids]},
        ).scalar_one()
        return count


def test_deleting_a_run_deletes_its_submission_and_files_too(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_llm(monkeypatch, [ok(sample_reply())])
    report = upload(client, SAMPLE.with_suffix(".docx"), DOCX)
    data = upload(client, SAMPLE.with_suffix(".csv"), "text/csv")
    created = submit(client, [report, data])
    run_url = f"/api/v1/runs/{created['run_id']}"
    graph = client.get(f"{run_url}/claims").json()["graph"]
    assert client.put(f"{run_url}/claims", json={"graph": graph}).status_code == 200
    assert client.post(f"{run_url}/confirm").status_code == 202
    files = stored_files(created["submission_id"])
    assert all(rows_of(created)) and len(files) == 2 and all(f.exists() for f in files)
    assert uploads_left([report, data]) == 2

    response = client.delete(run_url)

    assert response.status_code == 204 and response.content == b""
    assert rows_of(created) == [0] * 6
    assert not any(f.exists() for f in files)
    assert uploads_left([report, data]) == 0  # they hold the file names too
    assert client.get(run_url).json()["code"] == "run_not_found"
    assert client.get(f"/api/v1/submissions/{created['submission_id']}").status_code == 404
    assert client.delete(run_url).json()["code"] == "run_not_found"


def test_a_submission_stays_while_another_of_its_runs_is_left(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_llm(monkeypatch, [ok(sample_reply())])
    created = submit(client, [upload(client, SAMPLE.with_suffix(".docx"), DOCX)])
    submission_url = f"/api/v1/submissions/{created['submission_id']}"
    again = str(run_pipeline.submit_run(uuid.UUID(created["submission_id"])))
    files = stored_files(created["submission_id"])

    assert client.delete(f"/api/v1/runs/{created['run_id']}").status_code == 204

    assert [run["id"] for run in client.get(submission_url).json()["runs"]] == [again]
    assert all(f.exists() for f in files)
    assert client.delete(f"/api/v1/runs/{again}").status_code == 204
    assert client.get(submission_url).status_code == 404
    assert not any(f.exists() for f in files)


def test_deleting_an_unknown_run_is_refused_like_reading_it(client: TestClient) -> None:
    unknown = client.delete(f"/api/v1/runs/{uuid.uuid4()}")
    assert unknown.status_code == 404 and unknown.json()["code"] == "run_not_found"
    # An address that is no run ID at all gets the same answer as on the other run routes.
    malformed = client.delete("/api/v1/runs/not-a-run")
    assert malformed.status_code == client.get("/api/v1/runs/not-a-run").status_code == 422


def test_a_worker_drops_a_run_deleted_while_it_computes(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level("INFO")  # whatever LOG_LEVEL a local .env sets
    url, _ = extracted(client, monkeypatch)
    run_url = url.removesuffix("/claims")

    def deleted_meanwhile(graph: ClaimGraph, profile: Profile) -> Checked:
        assert client.delete(run_url).status_code == 204
        return check_report(graph, profile)

    monkeypatch.setattr(run_pipeline, "check_report", deleted_meanwhile)

    assert client.post(f"{run_url}/confirm").status_code == 202  # computed inline

    events = [r.msg["event"] for r in caplog.records if isinstance(r.msg, dict)]
    assert "run_claim_lost" in events and "job_failed" not in events
    assert client.get(run_url).status_code == 404


def test_rejected_file_fails_run_with_reason(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    fake = tmp_path / "report.pdf"
    fake.write_bytes(b"not a pdf at all")
    run_id = submit(client, [upload(client, fake, "application/pdf")])["run_id"]

    run = client.get(f"/api/v1/runs/{run_id}").json()
    assert run["status"] == "failed"
    assert run["error"]["code"] == "file_rejected.unsupported_type"
    assert not run["editable"]


def test_data_file_over_the_limit_leaves_the_report_for_manual_entry(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse_data(path: Path, kind: FileKind) -> DocumentModel:
        if kind == "csv":  # a sensor log over the item limit of ingestion
            raise RejectedFile("too_large", "The file has more than 10,000 table cells.")
        return read_document(path, kind)

    monkeypatch.setattr(run_pipeline, "read_document", refuse_data)
    report = upload(client, SAMPLE.with_suffix(".docx"), DOCX)
    data = upload(client, SAMPLE.with_suffix(".csv"), "text/csv")
    run_url = f"/api/v1/runs/{submit(client, [report, data])['run_id']}"

    run = client.get(run_url).json()
    assert run["status"] == "failed"
    assert run["error"]["code"] == "data_file_too_large"
    assert "bandul-01.csv" in run["error"]["message"]
    assert run["editable"]
    doc = client.get(f"{run_url}/document").json()
    assert doc["source"]["filename"] == "bandul-01.docx"
    assert not any(el["id"].startswith("d1:") for el in doc["elements"])

    graph: dict[str, list[Any]] = {"quantities": [], "formulas": [], "claims": [], "statements": []}
    assert client.put(f"{run_url}/claims", json={"graph": graph}).status_code == 200
    assert client.post(f"{run_url}/confirm").status_code == 202


def test_restart_recovers_stuck_run_once(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    provider = fake_llm(monkeypatch, [ok(sample_reply())])
    with monkeypatch.context() as m:
        m.setattr(run_pipeline, "enqueue", lambda *_: None)  # queued, never processed
        run_id = submit(client, [upload(client, SAMPLE.with_suffix(".docx"), DOCX)])["run_id"]
    # The process died while extracting: the run still holds a claim.
    with get_engine().begin() as conn:
        conn.execute(
            update(CheckRun)
            .where(CheckRun.id == uuid.UUID(run_id))
            .values(status="extracting", claim_id=uuid.uuid4(), attempts=1)
        )

    with TestClient(create_app()) as restarted:  # lifespan: executor plus recovery
        deadline = time.monotonic() + 30
        while restarted.get(f"/api/v1/runs/{run_id}").json()["status"] != "awaiting_confirmation":
            assert time.monotonic() < deadline, "run was not recovered"
            time.sleep(0.1)
        run_pipeline.process(uuid.UUID(run_id))  # a second worker finds nothing to do

    assert len(provider.calls) == 1


def test_a_check_that_crashes_is_tried_again_by_the_workers_for_quick_work(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    run_url = extracted(client, monkeypatch)[0].removesuffix("/claims")
    crashes, queued = [RuntimeError("connection lost")], []

    def check(graph: ClaimGraph, profile: Profile) -> Checked:
        if crashes:
            raise crashes.pop()
        return check_report(graph, profile)

    def enqueue(fn: Callable[..., None], *args: Any, quick: bool = False) -> None:
        queued.append(quick)
        fn(*args)

    monkeypatch.setattr(run_pipeline, "check_report", check)
    monkeypatch.setattr(run_pipeline, "enqueue", enqueue)
    assert client.post(f"{run_url}/confirm").status_code == 202

    assert client.get(run_url).json()["status"] == "completed"
    assert queued == [True]


def test_a_confirmed_run_does_not_wait_for_reports_that_wait_for_the_model(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def awaiting_confirmation() -> str:
        return extracted(client, monkeypatch)[0].split("/")[-2]

    def wait_for(run_id: str, wanted: str) -> None:
        deadline = time.monotonic() + 20
        while (status := client.get(f"/api/v1/runs/{run_id}").json()["status"]) != wanted:
            assert time.monotonic() < deadline, f"still {status}, not {wanted}"
            time.sleep(0.05)

    asked, answer = threading.Semaphore(0), threading.Event()

    def hang(*_: object) -> Reply:
        asked.release()
        answer.wait(60)
        return ok(sample_reply())

    confirmed_now = awaiting_confirmation()
    with monkeypatch.context() as m:
        m.setattr(run_pipeline, "enqueue", lambda *_: None)  # queued, never processed
        reports = [
            submit(client, [upload(client, SAMPLE.with_name(f"bandul-0{i}.docx"), DOCX)])["run_id"]
            for i in range(2, 2 + get_run_settings().run_workers)
        ]
    confirmed_before = awaiting_confirmation()  # the last in the queue after a restart
    with get_engine().begin() as conn:
        conn.execute(
            update(CheckRun)
            .where(CheckRun.id == uuid.UUID(confirmed_before))
            .values(status="computing")
        )
    monkeypatch.setattr(fake_llm(monkeypatch, []), "complete", hang)

    with TestClient(create_app()):  # lifespan: executor plus recovery
        try:
            for _ in reports:
                assert asked.acquire(timeout=20)  # every reader waits for the model
            wait_for(confirmed_before, "completed")
            assert client.post(f"/api/v1/runs/{confirmed_now}/confirm").status_code == 202
            wait_for(confirmed_now, "completed")
        finally:
            answer.set()
        for run_id in reports:
            wait_for(run_id, "awaiting_confirmation")


def test_upload_token_is_single_use_and_expires(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    body = {"filename": "data.csv", "size": 3, "content_type": "text/csv"}
    slot = client.post("/api/v1/uploads", json=body).json()
    headers = {"Content-Type": "text/csv"}

    assert client.put(slot["upload_url"], content=b"a,b", headers=headers).status_code == 200
    again = client.put(slot["upload_url"], content=b"a,b", headers=headers)
    assert again.status_code == 409 and again.json()["code"] == "upload_token_used"

    forged = slot["upload_url"].replace("token=", "token=1")
    assert client.put(forged, content=b"a,b", headers=headers).status_code == 403

    monkeypatch.setenv("UPLOAD_TOKEN_TTL_S", "-1")
    get_run_settings.cache_clear()
    expired = client.post("/api/v1/uploads", json=body).json()
    response = client.put(expired["upload_url"], content=b"a,b", headers=headers)
    assert response.status_code == 410 and response.json()["code"] == "upload_token_expired"


def test_upload_larger_than_declared_is_stopped(client: TestClient) -> None:
    body = {"filename": "data.csv", "size": 4, "content_type": "text/csv"}
    slot = client.post("/api/v1/uploads", json=body).json()

    def chunks() -> Iterator[bytes]:
        yield b"a,b\n"
        yield b"1,2\n"

    response = client.put(
        slot["upload_url"], content=chunks(), headers={"Content-Type": "text/csv"}
    )
    assert response.status_code == 413
    assert response.json()["code"] == "file_rejected.too_large"
    assert not path_for(uuid.UUID(slot["id"]).hex).exists()


def test_upload_and_submission_rules(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    def slot(filename: str, size: int = 10) -> Any:
        body = {"filename": filename, "size": size, "content_type": "x/y"}
        return client.post("/api/v1/uploads", json=body).json()

    assert slot("report.docm")["code"] == "file_rejected.macro_enabled"
    assert slot("notes.txt")["code"] == "file_rejected.unsupported_type"
    assert slot("big.pdf", 11 * 1024 * 1024)["code"] == "file_rejected.too_large"

    data = upload(client, SAMPLE.with_suffix(".csv"), "text/csv")
    no_consent = {"upload_ids": [data], "lab": "pendulum", "privacy_consent": False}
    assert client.post("/api/v1/submissions", json=no_consent).json()["code"] == (
        "consent_required"
    )
    unknown_lab = no_consent | {"privacy_consent": True, "lab": "chemistry"}
    assert client.post("/api/v1/submissions", json=unknown_lab).json()["code"] == "unknown_lab"
    only_data = no_consent | {"privacy_consent": True}
    assert client.post("/api/v1/submissions", json=only_data).json()["code"] == (
        "one_report_required"
    )
    missing = only_data | {"upload_ids": [str(uuid.uuid4())]}
    assert client.post("/api/v1/submissions", json=missing).json()["code"] == "upload_not_ready"
    assert client.get(f"/api/v1/runs/{uuid.uuid4()}").json()["code"] == "run_not_found"
    assert {lab["id"] for lab in client.get("/api/v1/labs").json()} >= {
        "pendulum",
        "ohms_law",
        "density",
        "general",
    }


def test_submissions_are_rate_limited_per_ip(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SUBMISSIONS_PER_HOUR", "2")
    get_run_settings.cache_clear()
    body = {"upload_ids": [str(uuid.uuid4())], "lab": "pendulum", "privacy_consent": True}
    codes = [client.post("/api/v1/submissions", json=body).status_code for _ in range(3)]
    other_ip = client.post(
        "/api/v1/submissions", json=body, headers={"X-Forwarded-For": "203.0.113.9"}
    )

    assert codes == [409, 409, 429]
    assert other_ip.status_code == 409


def test_claim_saves_confirmations_and_deletions_share_a_rate_limit(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("RUN_EDITS_PER_HOUR", "2")
    get_run_settings.cache_clear()
    run_url = f"/api/v1/runs/{uuid.uuid4()}"
    graph: dict[str, list[Any]] = {"quantities": [], "formulas": [], "claims": [], "statements": []}

    codes = [
        client.put(f"{run_url}/claims", json={"graph": graph}).status_code,
        client.post(f"{run_url}/confirm").status_code,
        client.delete(run_url).status_code,
    ]

    assert codes == [404, 404, 429]


def test_cleanup_deletes_old_files_and_unused_uploads(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from lablint.jobs.cleanup import cleanup

    fake_llm(monkeypatch, [ok(sample_reply())])
    created = submit(client, [upload(client, SAMPLE.with_suffix(".docx"), DOCX)])
    unused = client.post(
        "/api/v1/uploads", json={"filename": "d.csv", "size": 3, "content_type": "text/csv"}
    ).json()
    client.put(unused["upload_url"], content=b"a,b", headers={"Content-Type": "text/csv"})
    old = datetime.now(UTC) - timedelta(hours=25)
    with get_engine().begin() as conn:
        conn.execute(update(File).values(created_at=old))
        conn.execute(text("UPDATE uploads SET expires_at = :old"), {"old": old})

    cleanup()

    submission = client.get(f"/api/v1/submissions/{created['submission_id']}").json()
    assert all(f["deleted"] for f in submission["files"])
    assert list(get_run_settings().storage_dir.iterdir()) == []


def count(table: str) -> int:
    with get_engine().connect() as conn:
        rows: int = conn.execute(text(f"SELECT count(*) FROM {table}")).scalar_one()
        return rows


def test_cleanup_deletes_submissions_and_unread_extractions_past_their_retention(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from lablint.jobs.cleanup import cleanup

    fake_llm(monkeypatch, [ok(sample_reply())])
    old = submit(client, [upload(client, SAMPLE.with_suffix(".docx"), DOCX)])
    # Past the default retention of 90 days, which lasts beyond the hackathon's judging.
    long_ago = datetime.now(UTC) - timedelta(days=91)
    month_ago = datetime.now(UTC) - timedelta(days=31)
    with get_engine().begin() as conn:
        conn.execute(text("UPDATE extraction_cache SET created_at = :at"), {"at": long_ago})
    # The same report again: its extraction is read from the cache, which counts as a use.
    new = submit(client, [upload(client, SAMPLE.with_suffix(".docx"), DOCX)])
    old_files, new_files = stored_files(old["submission_id"]), stored_files(new["submission_id"])
    with get_engine().begin() as conn:
        conn.execute(
            text("UPDATE submissions SET created_at = :at WHERE id = :id"),
            {"at": long_ago, "id": uuid.UUID(old["submission_id"])},
        )
        conn.execute(
            text(
                "UPDATE uploads SET created_at = :at WHERE storage_key IN"
                " (SELECT storage_key FROM files WHERE submission_id = :id)"
            ),
            {"at": long_ago, "id": uuid.UUID(old["submission_id"])},
        )
        conn.execute(
            text(
                "INSERT INTO extraction_cache (key, graph, created_at)"
                " VALUES ('x', '{}', :at), ('y', '{}', :month)"
            ),
            {"at": long_ago, "month": month_ago},
        )

    cleanup()

    assert rows_of(old) == [0] * 6
    assert not any(f.exists() for f in old_files)
    assert client.get(f"/api/v1/runs/{new['run_id']}").status_code == 200
    assert all(f.exists() for f in new_files)
    assert count("uploads") == 1
    # Kept: both readings of the report that came again, and "y", last read a month ago.
    # Nobody read "x" for three months.
    assert count("extraction_cache") == 3


def test_cleanup_keeps_old_submissions_and_extractions_when_retention_is_off(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from lablint.jobs.cleanup import cleanup

    monkeypatch.setenv("RUN_RETENTION_DAYS", "0")
    monkeypatch.setenv("CACHE_RETENTION_DAYS", "0")
    get_run_settings.cache_clear()
    fake_llm(monkeypatch, [ok(sample_reply())])
    created = submit(client, [upload(client, SAMPLE.with_suffix(".docx"), DOCX)])
    files = stored_files(created["submission_id"])
    year_ago = datetime.now(UTC) - timedelta(days=365)
    with get_engine().begin() as conn:
        for table in ("submissions", "uploads", "extraction_cache"):
            conn.execute(text(f"UPDATE {table} SET created_at = :at"), {"at": year_ago})

    cleanup()

    assert client.get(f"/api/v1/runs/{created['run_id']}").status_code == 200
    assert all(f.exists() for f in files)
    assert (count("uploads"), count("extraction_cache")) == (1, 2)
