"""File checks that run before any parser touches the content (PRD 8.4 and 15)."""

import time
import zipfile
import zlib
from io import BytesIO
from pathlib import Path
from typing import Literal
from xml.etree.ElementTree import ParseError

import defusedxml.ElementTree as safe_et
from defusedxml import DefusedXmlException

from lablint.ingestion.document_model import FileKind

MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_UNZIPPED_BYTES = 50 * 1024 * 1024
# The XML parts of a DOCX or XLSX that the readers parse whole, together. The parsers build them
# in memory before the first paragraph or cell is counted, at 10 to 25 MB per MB of XML that
# Word or Excel wrote.
MAX_XML_BYTES = 4 * 1024 * 1024
MAX_ZIP_ENTRIES = 1000
MAX_COMPRESSION_RATIO = 100
RATIO_MIN_BYTES = 1024 * 1024  # small entries cannot do harm, whatever their ratio
# The server has a tenth of a CPU: 14 pages of dense text took it 19 s, and a PDF may have 30.
PARSE_TIMEOUT_S = 120.0
# Table cells, paragraphs, lines and equations of one file. Reading a document and building
# the prompt from it takes 1.2 to 1.5 kB of memory per item, and two runs of six files each
# must fit in 512 MB next to the 200 MB of an idle server.
MAX_ITEMS = 10_000

RejectReason = Literal[
    "too_large",
    "unsupported_type",
    "macro_enabled",
    "zip_bomb",
    "xml_unsafe",
    "pdf_encrypted",
    "pdf_scanned",
    "pdf_too_many_pages",
    "parse_timeout",
]

_MAIN_CONTENT_TYPE = {
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml",
}
_CT_NS = "{http://schemas.openxmlformats.org/package/2006/content-types}"
_OPC = "application/vnd.openxmlformats-package."
_OFFICE = "application/vnd.openxmlformats-officedocument."
# Content types of the parts that the readers parse whole. python-docx keeps any other part as
# bytes (charts, themes, stylesWithEffects.xml), and openpyxl streams the worksheets.
# shortcut: openpyxl also parses the charts of a chart sheet, which are not counted here.
_WORD_PARTS = ("document.main", "styles", "numbering", "settings", "header", "footer", "comments")
_PACKAGE_PARTS = {_OPC + "relationships+xml", _OPC + "core-properties+xml"}
_PARSED_WHOLE = {
    "docx": _PACKAGE_PARTS | {f"{_OFFICE}wordprocessingml.{part}+xml" for part in _WORD_PARTS},
    "xlsx": _PACKAGE_PARTS
    | {f"{_OFFICE}spreadsheetml.{part}+xml" for part in ("sheet.main", "styles", "sharedStrings")}
    | {f"{_OFFICE}custom-properties+xml"},
}


class RejectedFile(Exception):
    """A file LabLint refuses to read. `reason` is a stable code, also used by the API."""

    def __init__(self, reason: RejectReason, message: str):
        super().__init__(f"{reason}: {message}")
        self.reason: RejectReason = reason
        self.message = message


class Deadline:
    """Parse budget of one file: time, and the items it may hold.

    Readers call `check()` between steps, and `count()` for what they keep.

    shortcut: cooperative checks only, so one slow library call can overrun the budget.
    Move parsing to a subprocess if that shows up in practice.
    """

    def __init__(self, seconds: float):
        self._end = time.monotonic() + seconds
        self._items = 0

    def check(self) -> None:
        if time.monotonic() >= self._end:
            raise RejectedFile("parse_timeout", "Reading the file took too long.")

    def count(self, items: int = 1) -> None:
        self._items += items
        if self._items > MAX_ITEMS:
            raise RejectedFile(
                "too_large", f"The file has more than {MAX_ITEMS:,} table cells or paragraphs."
            )


def unsupported(
    message: str = "The file is not a valid DOCX, PDF, XLSX or CSV file.",
) -> RejectedFile:
    return RejectedFile("unsupported_type", message)


def read_checked(path: Path, kind: FileKind, deadline: Deadline) -> bytes:
    """Read the file and check size and type from its content. Raises RejectedFile."""
    if path.stat().st_size > MAX_FILE_BYTES:
        raise _too_large()
    with path.open("rb") as f:
        data = f.read(MAX_FILE_BYTES + 1)
    if len(data) > MAX_FILE_BYTES:
        raise _too_large()

    if kind == "pdf":
        if b"%PDF-" not in data[:1024]:
            raise unsupported()
    elif kind == "csv":
        if b"\x00" in data or data.startswith((b"PK\x03\x04", b"%PDF-")):
            raise unsupported()
    elif not data.startswith(b"PK\x03\x04"):
        raise unsupported()
    else:
        check_office_zip(data, kind, deadline)
    return data


def check_office_zip(data: bytes, kind: Literal["docx", "xlsx"], deadline: Deadline) -> None:
    try:
        with zipfile.ZipFile(BytesIO(data)) as zf:
            infos = zf.infolist()
            # Python's zipfile never inflates an entry past its declared size,
            # so checking declared sizes bounds what the parsers will see.
            if len(infos) > MAX_ZIP_ENTRIES:
                raise _zip_bomb()
            if sum(i.file_size for i in infos) > MAX_UNZIPPED_BYTES:
                raise _zip_bomb()
            for i in infos:
                if i.file_size > RATIO_MIN_BYTES and i.file_size > MAX_COMPRESSION_RATIO * max(
                    i.compress_size, 1
                ):
                    raise _zip_bomb()
            if any(i.flag_bits & 0x1 for i in infos):
                raise unsupported("Password-protected Office files are not supported.")
            if any(i.filename.lower().rsplit("/", 1)[-1] == "vbaproject.bin" for i in infos):
                raise _macro()

            for i in infos:
                if _is_xml(i):
                    deadline.check()
                    _check_xml_prolog(zf, i)

            try:
                manifest = zf.getinfo("[Content_Types].xml")
            except KeyError:
                raise unsupported() from None
            if manifest.file_size > MAX_XML_BYTES:
                raise _too_much_xml()
            content_types = safe_et.fromstring(zf.read(manifest), forbid_dtd=True)
    except (zipfile.BadZipFile, zlib.error, EOFError, NotImplementedError, ParseError):
        raise unsupported() from None

    overrides = {
        el.get("PartName", "").lstrip("/").lower(): el.get("ContentType", "")
        for el in content_types.iter(f"{_CT_NS}Override")
    }
    if any("macroEnabled" in t for t in overrides.values()):
        raise _macro()
    if _MAIN_CONTENT_TYPE[kind] not in overrides.values():
        raise unsupported()
    defaults = {
        el.get("Extension", "").lower(): el.get("ContentType", "")
        for el in content_types.iter(f"{_CT_NS}Default")
    }

    def content_type(info: zipfile.ZipInfo) -> str | None:
        name = info.filename.lower()
        return overrides.get(name, defaults.get(name.rsplit(".", 1)[-1]))

    # shortcut: sized for the files Word and Excel write, not for a hostile one.
    # Parse in a subprocess with a memory limit if those show up.
    parsed = sum(i.file_size for i in infos if content_type(i) in _PARSED_WHOLE[kind])
    if manifest.file_size + parsed > MAX_XML_BYTES:
        raise _too_much_xml()


def _is_xml(info: zipfile.ZipInfo) -> bool:
    return info.filename.lower().endswith((".xml", ".rels"))


def _check_xml_prolog(zf: zipfile.ZipFile, info: zipfile.ZipInfo) -> None:
    # OOXML parts never carry a DTD. Parsing up to the root element finds one in any encoding.
    with zf.open(info) as f:
        try:
            for _ in safe_et.iterparse(f, events=("start",), forbid_dtd=True):
                break
        except DefusedXmlException:
            raise RejectedFile(
                "xml_unsafe", "The file contains unsafe XML (DTD or entities)."
            ) from None


def _too_much_xml() -> RejectedFile:
    megabytes = MAX_XML_BYTES // (1024 * 1024)
    return RejectedFile(
        "too_large", f"The text, tables and formatting in the file take more than {megabytes} MB."
    )


def _too_large() -> RejectedFile:
    return RejectedFile(
        "too_large", f"The file is larger than {MAX_FILE_BYTES // (1024 * 1024)} MB."
    )


def _zip_bomb() -> RejectedFile:
    return RejectedFile("zip_bomb", "The file expands to more data than allowed.")


def _macro() -> RejectedFile:
    return RejectedFile("macro_enabled", "Files with macros (.docm, .xlsm) are not accepted.")
