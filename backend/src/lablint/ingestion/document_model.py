"""Document model shared with extraction, runs-api and web-student (contracts.md, section 1).

Serialize with `model_dump(mode="json", exclude_none=True)` so that `page` and `bbox`
only appear for PDF elements, as the contract describes.
"""

from typing import Annotated, Literal

from pydantic import BaseModel, Field

FileKind = Literal["docx", "pdf", "xlsx", "csv"]
Locale = Literal["id", "en"]
BBox = tuple[float, float, float, float]  # x0, top, x1, bottom in PDF points


class Source(BaseModel):
    kind: FileKind
    filename: str
    sha256: str
    pages: int | None = None


class Cell(BaseModel):
    id: str
    text: str
    # Unit parsed from a header cell such as "T (s)". A hint only: the engine validates units.
    unit: str | None = None
    # XLSX only: the formula of a cell whose file stores no cached value, so `text` is empty.
    formula: str | None = None


class Paragraph(BaseModel):
    id: str
    type: Literal["paragraph"] = "paragraph"
    text: str


class Line(BaseModel):
    id: str
    type: Literal["line"] = "line"
    text: str
    page: int
    bbox: BBox


class Table(BaseModel):
    id: str
    type: Literal["table"] = "table"
    rows: list[list[Cell]]
    page: int | None = None
    bbox: BBox | None = None


class Equation(BaseModel):
    id: str
    type: Literal["equation"] = "equation"
    text: str


Element = Annotated[Paragraph | Line | Table | Equation, Field(discriminator="type")]


class DocumentModel(BaseModel):
    version: Literal[1] = 1
    source: Source
    locale: Locale
    elements: list[Element]
