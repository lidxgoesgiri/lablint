"""Reading in a child process: the same documents, with memory and time capped."""

import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

import pytest

import lablint.ingestion
from lablint.ingestion import RejectedFile, child, read_document
from lablint.ingestion.document_model import FileKind

READER_LIBRARIES = ("pandas", "openpyxl", "docx", "pdfplumber")
KINDS = [("docx_path", "docx"), ("pdf_path", "pdf"), ("xlsx_path", "xlsx")]
linux = pytest.mark.skipif(sys.platform != "linux", reason="files are read in a child on Linux")


def _reason(path: Path, kind: FileKind, **kwargs: float) -> str:
    with pytest.raises(RejectedFile) as exc:
        read_document(path, kind, **kwargs)
    reason: str = exc.value.reason
    return reason


def test_the_package_loads_no_reader_library() -> None:
    # The API process and every child load only the readers they use.
    code = (
        f"import sys, lablint.ingestion; print([m for m in {READER_LIBRARIES} if m in sys.modules])"
    )

    loaded = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    ).stdout

    assert loaded.strip() == "[]"


@linux
@pytest.mark.parametrize("fixture, kind", KINDS)
def test_a_child_reads_the_same_document(
    request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch, fixture: str, kind: FileKind
) -> None:
    path = request.getfixturevalue(fixture)
    expected = lablint.ingestion.read_here(path, kind)

    def not_here(*_: object) -> None:
        raise AssertionError("the file was read in the test process")

    monkeypatch.setattr(lablint.ingestion, "read_here", not_here)

    assert read_document(path, kind) == expected


@linux
def test_a_rejection_in_a_child_keeps_its_reason(make_pdf: Callable[..., Path]) -> None:
    assert _reason(make_pdf(owner_password="o", user_password="u"), "pdf") == "pdf_encrypted"


@linux
@pytest.mark.parametrize("kind", ["docx", "pdf", "xlsx"])
def test_a_child_out_of_memory_rejects_the_file(
    request: pytest.FixtureRequest,
    monkeypatch: pytest.MonkeyPatch,
    make_pdf: Callable[..., Path],
    kind: FileKind,
) -> None:
    # Each parser fails in its own way when memory runs out. The fixtures need a few MB.
    path = make_pdf(pages=3, lines=30) if kind == "pdf" else request.getfixturevalue(f"{kind}_path")
    monkeypatch.setattr(child, "MEMORY_MB", 1)

    assert _reason(path, kind) == "too_large"


@linux
def test_a_child_stuck_in_one_call_is_stopped(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    stuck = tmp_path / "report.docx"
    subprocess.run(["mkfifo", stuck], check=True)  # opening it waits for a writer, forever
    monkeypatch.setattr(child, "MARGIN_S", 0.5)

    # child.read itself, so that this test can never open the pipe in the test process
    with pytest.raises(RejectedFile) as exc:
        child.read(stuck, "docx", timeout=0.5)

    assert exc.value.reason == "parse_timeout"


@linux
def test_a_child_that_fails_raises(tmp_path: Path) -> None:
    with pytest.raises(RuntimeError, match="child"):
        read_document(tmp_path, "docx")  # a folder: no rejection covers this failure
