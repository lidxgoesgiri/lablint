"""Reads the sample folders when they exist. Nothing here prints file names or content."""

import os
from collections import Counter
from pathlib import Path

import pytest

from lablint.ingestion import RejectedFile, read_document
from lablint.ingestion.document_model import FileKind

SAMPLES = Path(__file__).resolve().parents[4] / "samples"
PRIVATE = SAMPLES / "private"
KINDS: dict[str, FileKind] = {".docx": "docx", ".pdf": "pdf", ".xlsx": "xlsx", ".csv": "csv"}


def _files(root: Path) -> list[Path]:
    if not root.is_dir():
        return []
    return sorted(p for p in root.rglob("*") if p.is_file() and p.suffix.lower() in KINDS)


SYNTHETIC = [p for p in _files(SAMPLES) if PRIVATE not in p.parents]
# Reports that give their readings in the text only.
NO_TABLE = {
    "blind/set-1/b02-vinegar-titration.docx",
    "blind/set-1/b12-viskositas-gliserin.docx",
    "other_labs/density.docx",
    "other_labs/resistivity.docx",
}


@pytest.mark.parametrize("path", SYNTHETIC, ids=lambda p: p.relative_to(SAMPLES).as_posix())
def test_synthetic_sample_is_read(path: Path) -> None:
    doc = read_document(path, KINDS[path.suffix.lower()])

    if doc.source.kind in ("docx", "pdf"):
        has_table = any(el.type == "table" for el in doc.elements)
        assert has_table is (path.relative_to(SAMPLES).as_posix() not in NO_TABLE)


@pytest.mark.local
@pytest.mark.skipif(
    not PRIVATE.is_dir() or "CI" in os.environ, reason="samples/private/ is local only, never in CI"
)
def test_private_samples_read_without_crash(capsys: pytest.CaptureFixture[str]) -> None:
    files = _files(PRIVATE)
    failures: Counter[str] = Counter()
    for path in files:
        try:
            read_document(path, KINDS[path.suffix.lower()])
        except RejectedFile as e:
            failures[e.reason] += 1
        except Exception as e:  # noqa: BLE001  count by type only: the message could quote the file
            failures[f"crash:{type(e).__name__}"] += 1

    with capsys.disabled():
        print(
            f"\nsamples/private: {len(files)} files, {sum(failures.values())} failed, "
            f"reasons: {dict(sorted(failures.items()))}"
        )
    assert not [reason for reason in failures if reason.startswith("crash:")]
