"""DOCX to document elements: paragraphs, tables, cells and OMML equations. Images are ignored."""

import re
import zipfile
from collections.abc import Iterator
from io import BytesIO

import docx
from docx.opc.exceptions import PackageNotFoundError
from docx.oxml.ns import qn
from lxml import etree

from lablint.ingestion.document_model import Cell, Element, Equation, Paragraph, Table
from lablint.ingestion.limits import Deadline, unsupported
from lablint.ingestion.units import header_unit

_P, _TBL, _TR, _TC = qn("w:p"), qn("w:tbl"), qn("w:tr"), qn("w:tc")
_R = qn("w:r")
_VERT_ALIGN, _VAL = f"{qn('w:rPr')}/{qn('w:vertAlign')}", qn("w:val")
_OMATH, _OMATH_PARA = qn("m:oMath"), qn("m:oMathPara")
_SPAN, _BEFORE = f"{qn('w:tcPr')}/{qn('w:gridSpan')}", f"{qn('w:trPr')}/{qn('w:gridBefore')}"
_MAX_COLUMNS = 63  # of a table in Word
# Inline wrappers whose runs are part of the visible text. w:del and w:moveFrom are not.
_INLINE_CONTAINERS = {
    qn(t)
    for t in (
        "w:hyperlink",
        "w:ins",
        "w:moveTo",
        "w:smartTag",
        "w:sdt",
        "w:sdtContent",
        "w:fldSimple",
        "w:customXml",
    )
}
_BLOCK_CONTAINERS = {qn(t) for t in ("w:sdt", "w:sdtContent", "w:customXml")}
_M = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"


def read_docx(data: bytes, deadline: Deadline) -> list[Element]:
    try:
        body = docx.Document(BytesIO(data)).element.body
    except (PackageNotFoundError, KeyError, ValueError, zipfile.BadZipFile, etree.XMLSyntaxError):
        raise unsupported() from None

    elements: list[Element] = []
    n_par = n_tbl = n_eq = 0
    for block in _blocks(body):
        deadline.check()
        if block.tag == _TBL:
            n_tbl += 1
            elements.append(_table(block, f"t-{n_tbl}", deadline))
            continue
        equations: list[str] = []
        text = _inline_text(block, equations)
        if text.strip():
            n_par += 1
            deadline.count()
            elements.append(Paragraph(id=f"p-{n_par}", text=text))
        for eq in equations:
            if eq.strip():
                n_eq += 1
                deadline.count()
                elements.append(Equation(id=f"eq-{n_eq}", text=eq.strip()))
    return elements


def _blocks(parent: etree._Element) -> Iterator[etree._Element]:
    for child in parent:
        if child.tag in (_P, _TBL):
            yield child
        elif child.tag in _BLOCK_CONTAINERS:
            yield from _blocks(child)


def _table(tbl: etree._Element, table_id: str, deadline: Deadline) -> Table:
    # Direct children only: a nested table stays inside its cell's text.
    rows = []
    for r, tr in enumerate(tbl.iterchildren(_TR)):
        # The text of a merged cell stands in the first column that it covers. The others stay
        # empty, so that the cells after it are still below their own header.
        texts = [""] * _columns(tr, _BEFORE)
        for tc in tr.iterchildren(_TC):
            texts.append("\n".join(_inline_text(p) for p in tc.iter(_P)))
            texts += [""] * (_columns(tc, _SPAN) - 1)
        deadline.count(len(texts))
        rows.append([Cell(id=f"{table_id}:r{r}:c{c}", text=t) for c, t in enumerate(texts)])
    if rows:
        for cell in rows[0]:
            cell.unit = header_unit(cell.text)
    return Table(id=table_id, rows=rows)


def _columns(el: etree._Element, path: str) -> int:
    """A number of columns that Word wrote for a row or a cell, 0 when there is none."""
    node = el.find(path)
    count = node.get(_VAL, "") if node is not None else ""
    return min(int(count), _MAX_COLUMNS) if count.isdecimal() else 0


def _inline_text(el: etree._Element, equations: list[str] | None = None) -> str:
    """Visible text of a paragraph in document order.

    Equations go to `equations` when it is given, and stay inline otherwise (table cells).
    """
    parts: list[str] = []
    raised = False
    for text, superscript in _pieces(el, equations):
        # 10 with a raised 3 is 10^3, not 103. Word may split one exponent over runs, also
        # over an edit or a link around some of them.
        parts.append("^" + text if superscript and not raised else text)
        raised = superscript
    return "".join(parts)


def _pieces(el: etree._Element, equations: list[str] | None) -> Iterator[tuple[str, bool]]:
    """Text of the runs and inline equations in document order, and whether it is raised."""
    for child in el:
        if child.tag == _R:
            text = child.text or ""  # CT_R.text joins the run's text nodes
            if text:
                align = child.find(_VERT_ALIGN)
                raised = align is not None and align.get(_VAL) == "superscript"
                yield text, raised and bool(text.strip())  # a raised space is no exponent
        elif child.tag in (_OMATH, _OMATH_PARA):
            maths = [child] if child.tag == _OMATH else child.iter(_OMATH)
            linear = [omml_to_text(m) for m in maths]
            if equations is None:
                yield " ".join(linear), False
            else:
                equations.extend(linear)
                yield "", False
        elif child.tag in _INLINE_CONTAINERS:
            yield from _pieces(child, equations)


def omml_to_text(el: etree._Element) -> str:
    """Linear text of an OMML element, e.g. a fraction becomes "(num)/(den)"."""
    tag = el.tag.removeprefix(_M)

    def part(name: str) -> str:
        child = el.find(_M + name)
        return omml_to_text(child) if child is not None else ""

    if tag == "r":
        return "".join(t.text or "" for t in el.iter(_M + "t"))
    if tag == "f":
        return f"{_wrap(part('num'))}/{_wrap(part('den'))}"
    if tag == "sSup":
        return f"{part('e')}^{_wrap(part('sup'))}"
    if tag == "sSub":
        return f"{part('e')}_{_wrap(part('sub'))}"
    if tag == "sSubSup":
        return f"{part('e')}_{_wrap(part('sub'))}^{_wrap(part('sup'))}"
    if tag == "rad":
        deg = part("deg")
        return f"sqrt({part('e')})" if not deg else f"({part('e')})^(1/{_wrap(deg)})"
    if tag == "d":
        pr = el.find(_M + "dPr")
        sep = _prop(pr, "sepChr", "|")
        inner = sep.join(omml_to_text(e) for e in el.findall(_M + "e"))
        return _prop(pr, "begChr", "(") + inner + _prop(pr, "endChr", ")")
    if tag == "func":
        arg = part("e")
        return part("fName") + (arg if arg.startswith("(") and arg.endswith(")") else f"({arg})")
    if tag == "nary":
        sub, sup = part("sub"), part("sup")
        return (
            _prop(el.find(_M + "naryPr"), "chr", "∫")
            + (f"_{_wrap(sub)}" if sub else "")
            + (f"^{_wrap(sup)}" if sup else "")
            + " "
            + part("e")
        )
    if tag == "acc":
        return part("e") + _prop(el.find(_M + "accPr"), "chr", "\u0302")
    if tag == "bar":
        return part("e") + "\u0305"
    if tag == "limLow":
        return f"{part('e')}_{_wrap(part('lim'))}"
    if tag == "limUpp":
        return f"{part('e')}^{_wrap(part('lim'))}"
    if tag == "eqArr":
        return "; ".join(omml_to_text(e) for e in el.findall(_M + "e"))
    return "".join(omml_to_text(c) for c in el if not c.tag.endswith("Pr"))


def _wrap(s: str) -> str:
    return s if re.fullmatch(r"\w+", s) else f"({s})"


def _prop(pr: etree._Element | None, name: str, default: str) -> str:
    node = pr.find(_M + name) if pr is not None else None
    return node.get(_M + "val", default) if node is not None else default
