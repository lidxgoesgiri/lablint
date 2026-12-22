"""A page drawn in code with the shapes that Word uses in a PDF."""

from itertools import pairwise
from pathlib import Path

from fpdf import FPDF

from lablint.ingestion import read_document
from lablint.ingestion.document_model import DocumentModel, Table

BLUE, PALE = (79, 129, 189), (211, 223, 238)


class WordPdf(FPDF):
    """A page in points. Word draws a rule and a shade for every cell, never for a whole table."""

    def __init__(self) -> None:
        super().__init__(unit="pt", format="A4")
        self.set_auto_page_break(False)
        self.set_font("Helvetica", size=10)
        self.add_page()

    def rule(self, y: float, *xs: float) -> None:
        self.set_fill_color(*BLUE)
        for x0, x1 in pairwise(xs):
            self.rect(x0 + 0.5, y, x1 - x0 - 1, 0.9, style="F")
        for x in xs:  # the corner of the cells that meet here
            self.rect(x - 0.5, y, 1, 0.9, style="F")

    def border(self, x: float, top: float, bottom: float) -> None:
        self.set_fill_color(*BLUE)
        self.rect(x - 0.5, top, 1, bottom - top, style="F")

    def shade(self, x0: float, top: float, x1: float, bottom: float) -> None:
        """The shade of a cell, and once more behind each line of its text."""
        self.set_fill_color(*PALE)
        self.rect(x0, top, x1 - x0, bottom - top, style="F")
        self.rect(x0 + 5.4, top, x1 - x0 - 10.8, 12, style="F")

    def row(self, y: float, xs: list[float], *texts: str) -> None:
        for x, text in zip(xs, texts, strict=False):
            self.text(x + 5.4, y + 9, text)

    def grid(self, y: float, xs: list[float], *rows: tuple[str, ...]) -> None:
        for n, row in enumerate(rows):
            self.rule(y + 14 * n, *xs)
            self.row(y + 14 * n + 1, xs, *row)
        self.rule(y + 14 * len(rows), *xs)

    def script(self, x: float, y: float, before: str, script: str, after: str, rise: float) -> None:
        """``before``, then ``script`` in small type ``rise`` points up, then ``after``."""
        self.text(x, y, before)
        x += self.get_string_width(before)
        self.set_font_size(6.5)
        self.text(x, y - rise, script)
        x += self.get_string_width(script)
        self.set_font_size(10)
        self.text(x, y, after)

    def fraction(self, x: float, y: float, over: str, under: str) -> None:
        """``over`` and ``under`` a bar beside text on the line ``y``."""
        width = max(map(self.get_string_width, (over, under)))
        self.rect(x, y - 3.3, width, 0.7, style="F")
        for text, line in ((over, y - 7.6), (under, y + 6.8)):
            self.text(x + (width - self.get_string_width(text)) / 2, line, text)

    def read(self, tmp_path: Path) -> DocumentModel:
        path = tmp_path / "word.pdf"
        self.output(str(path))
        return read_document(path, "pdf")


def tables(doc: DocumentModel) -> list[list[list[str]]]:
    return [[[c.text for c in r] for r in t.rows] for t in doc.elements if isinstance(t, Table)]


def lines(doc: DocumentModel) -> list[str]:
    return [el.text for el in doc.elements if el.type == "line"]
