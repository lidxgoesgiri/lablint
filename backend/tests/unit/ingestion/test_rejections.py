"""Files that must be refused, each with its stable reason code."""

import zipfile
from collections.abc import Callable
from pathlib import Path
from typing import cast

import openpyxl
import pytest

from lablint.ingestion import RejectedFile, limits, read_document
from lablint.ingestion.document_model import FileKind
from lablint.ingestion.limits import MAX_FILE_BYTES, MAX_ZIP_ENTRIES

XXE_DOCTYPE = b'<!DOCTYPE x [<!ENTITY xxe SYSTEM "file:///etc/passwd">]>'


def _reason(path: Path, kind: str, **kwargs: float) -> str:
    with pytest.raises(RejectedFile) as exc:
        read_document(path, cast(FileKind, kind), **kwargs)  # cast: invalid kinds are tested too
    reason: str = exc.value.reason
    return reason


def _with_doctype(xml: bytes) -> bytes:
    end = xml.index(b"?>") + 2 if xml.startswith(b"<?xml") else 0
    return xml[:end] + XXE_DOCTYPE + xml[end:]


def test_zip_bomb_by_unzipped_size(docx_path: Path, tmp_path: Path) -> None:
    bomb = tmp_path / "bomb.docx"
    with (
        zipfile.ZipFile(docx_path) as zin,
        zipfile.ZipFile(bomb, "w", zipfile.ZIP_DEFLATED) as zout,
    ):
        for info in zin.infolist():
            zout.writestr(info.filename, zin.read(info.filename))
        with zout.open("word/media/bomb.bin", "w") as f:
            chunk = bytes(1024 * 1024)
            for _ in range(51):
                f.write(chunk)
    assert bomb.stat().st_size < MAX_FILE_BYTES

    assert _reason(bomb, "docx") == "zip_bomb"


def test_zip_bomb_by_compression_ratio(docx_path: Path, rezip: Callable[..., Path]) -> None:
    path = rezip(docx_path, "ratio.docx", add={"word/media/zeros.bin": bytes(5 * 1024 * 1024)})

    assert _reason(path, "docx") == "zip_bomb"


def test_zip_bomb_by_entry_count(docx_path: Path, rezip: Callable[..., Path]) -> None:
    path = rezip(
        docx_path, "many.docx", add={f"customXml/x{i}.txt": b"" for i in range(MAX_ZIP_ENTRIES)}
    )

    assert _reason(path, "docx") == "zip_bomb"


@pytest.mark.parametrize(
    "fixture, kind, part",
    [("docx_path", "docx", "word/document.xml"), ("xlsx_path", "xlsx", "xl/workbook.xml")],
)
def test_xxe_is_rejected(
    request: pytest.FixtureRequest,
    rezip: Callable[..., Path],
    fixture: str,
    kind: FileKind,
    part: str,
) -> None:
    src = request.getfixturevalue(fixture)
    with zipfile.ZipFile(src) as zf:
        evil = _with_doctype(zf.read(part))
    path = rezip(src, f"xxe.{kind}", replace={part: evil})

    assert _reason(path, kind) == "xml_unsafe"


def test_docm_with_vba_project_is_rejected(docx_path: Path, rezip: Callable[..., Path]) -> None:
    path = rezip(docx_path, "report.docm", add={"word/vbaProject.bin": b"\xd0\xcf\x11\xe0"})

    assert _reason(path, "docx") == "macro_enabled"


def test_docm_content_type_is_rejected(docx_path: Path, rezip: Callable[..., Path]) -> None:
    with zipfile.ZipFile(docx_path) as zf:
        types = zf.read("[Content_Types].xml").replace(
            b"application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml",
            b"application/vnd.ms-word.document.macroEnabled.main+xml",
        )
    path = rezip(docx_path, "renamed.docx", replace={"[Content_Types].xml": types})

    assert _reason(path, "docx") == "macro_enabled"


def test_xlsm_is_rejected(xlsx_path: Path, rezip: Callable[..., Path]) -> None:
    path = rezip(xlsx_path, "data.xlsm", add={"xl/vbaProject.bin": b"\xd0\xcf\x11\xe0"})

    assert _reason(path, "xlsx") == "macro_enabled"


@pytest.mark.parametrize(
    "encryption", [{"owner_password": "o", "user_password": "u"}, {"owner_password": "o"}]
)
def test_encrypted_pdf_is_rejected(
    make_pdf: Callable[..., Path], encryption: dict[str, str]
) -> None:
    assert _reason(make_pdf(**encryption), "pdf") == "pdf_encrypted"


def test_pdf_without_text_layer_is_rejected(make_pdf: Callable[..., Path]) -> None:
    assert _reason(make_pdf(pages=2, text=False), "pdf") == "pdf_scanned"


def test_pdf_over_30_pages_is_rejected(make_pdf: Callable[..., Path]) -> None:
    assert _reason(make_pdf(pages=31, table=False), "pdf") == "pdf_too_many_pages"


def test_too_large(tmp_path: Path) -> None:
    path = tmp_path / "big.pdf"
    path.write_bytes(b"%PDF-1.7\n" + bytes(MAX_FILE_BYTES))

    assert _reason(path, "pdf") == "too_large"


@pytest.mark.parametrize(
    "fixture, kind, items",
    [
        ("docx_path", "docx", 4 + 6 + 1),  # paragraphs, table cells and the equation
        ("pdf_path", "pdf", 2 * (2 + 6)),  # on each page: lines and table cells
        ("xlsx_path", "xlsx", 3 * 4),
        ("csv_path", "csv", 3 * 2),
    ],
)
@pytest.mark.usefixtures("in_process")
def test_too_many_cells(
    request: pytest.FixtureRequest,
    monkeypatch: pytest.MonkeyPatch,
    fixture: str,
    kind: FileKind,
    items: int,
) -> None:
    path = request.getfixturevalue(fixture)

    monkeypatch.setattr(limits, "MAX_ITEMS", items)
    read_document(path, kind)  # a file exactly at the limit is still read

    monkeypatch.setattr(limits, "MAX_ITEMS", items - 1)
    assert _reason(path, kind) == "too_large"


@pytest.mark.usefixtures("in_process")
def test_cells_are_counted_across_sheets(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    wb = openpyxl.Workbook()
    for ws in (wb.active, wb.create_sheet()):
        assert ws is not None
        ws.append(["T (s)", "L (m)"])
        ws.append([2.031, 1.0])
    path = tmp_path / "two-sheets.xlsx"
    wb.save(path)

    monkeypatch.setattr(limits, "MAX_ITEMS", 2 * 4 - 1)

    assert _reason(path, "xlsx") == "too_large"


@pytest.mark.parametrize("fixture, kind", [("docx_path", "docx"), ("xlsx_path", "xlsx")])
@pytest.mark.usefixtures("in_process")
def test_too_much_xml(
    request: pytest.FixtureRequest,
    monkeypatch: pytest.MonkeyPatch,
    rezip: Callable[..., Path],
    fixture: str,
    kind: FileKind,
) -> None:
    # A picture is not parsed, so its size does not count.
    picture = {"media/image1.jpg": bytes(4096)}
    path = rezip(request.getfixturevalue(fixture), f"picture.{kind}", add=picture)
    with zipfile.ZipFile(path) as zf:
        xml = sum(i.file_size for i in zf.infolist() if i.filename.endswith((".xml", ".rels")))

    monkeypatch.setattr(limits, "MAX_XML_BYTES", xml)
    read_document(path, kind)  # a file exactly at the limit is still read

    monkeypatch.setattr(limits, "MAX_XML_BYTES", xml - 1)
    assert _reason(path, kind) == "too_large"


def test_type_is_checked_from_content(
    docx_path: Path, xlsx_path: Path, pdf_path: Path, tmp_path: Path
) -> None:
    binary = tmp_path / "data.csv"
    binary.write_bytes(b"a,b\n\x00\x01\x02")
    garbage = tmp_path / "garbage.docx"
    garbage.write_bytes(b"PK\x03\x04 not really a zip")
    broken_pdf = tmp_path / "broken.pdf"
    broken_pdf.write_bytes(b"%PDF-1.7\nnot really a pdf")

    assert _reason(pdf_path, "docx") == "unsupported_type"
    assert _reason(docx_path, "pdf") == "unsupported_type"
    assert _reason(docx_path, "xlsx") == "unsupported_type"
    assert _reason(xlsx_path, "docx") == "unsupported_type"
    assert _reason(binary, "csv") == "unsupported_type"
    assert _reason(garbage, "docx") == "unsupported_type"
    assert _reason(broken_pdf, "pdf") == "unsupported_type"
    assert _reason(docx_path, "doc") == "unsupported_type"


@pytest.mark.parametrize(
    "fixture, kind",
    [("docx_path", "docx"), ("pdf_path", "pdf"), ("xlsx_path", "xlsx"), ("csv_path", "csv")],
)
def test_parse_timeout(request: pytest.FixtureRequest, fixture: str, kind: FileKind) -> None:
    assert _reason(request.getfixturevalue(fixture), kind, timeout=0) == "parse_timeout"
