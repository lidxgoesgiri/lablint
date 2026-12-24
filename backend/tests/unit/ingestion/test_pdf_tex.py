"""Formulas as LaTeX sets them: TeX hangs its large signs from the line, and names none of them."""

from pathlib import Path

import pytest

from lablint.ingestion import read_document
from tests.unit.ingestion.word_pdf import lines, tables

# Where LaTeX puts the parts of a formula: font, x0, x1, base line, size and text of each run of
# characters, and x0, x1 and height of each bar. A large sign is given by its place in the font.
Run = tuple[str, float, float, float, float, str]
Bar = tuple[float, float, float]
FORMULAS: list[tuple[str, list[Run], list[Bar]]] = [
    (
        "T = 2πsqrt(L/g)",
        [
            ("CMMI10", 280.7, 286.5, 162.5, 10.0, "T"),
            ("CMR10", 290.7, 298.4, 162.5, 10.0, "="),
            ("CMR10", 301.2, 306.1, 162.5, 10.0, "2"),
            ("CMMI10", 306.2, 311.8, 162.5, 10.0, "π"),
            ("CMEX10", 312.2, 322.1, 144.7, 10.0, "s"),
            ("CMMI10", 323.3, 330.1, 155.8, 10.0, "L"),
            ("CMMI10", 324.2, 328.9, 169.4, 10.0, "g"),
        ],
        [(322.1, 331.3, 144.5), (323.3, 330.1, 160.0)],
    ),
    (  # in a line of text
        "sm = 3.0/sqrt(6) = 1.2 m/s",
        [
            ("CMMI10", 254.5, 259.1, 644.0, 10.0, "s"),
            ("CMMI7", 259.1, 266.2, 645.5, 7.0, "m"),
            ("CMR10", 269.5, 277.2, 644.0, 10.0, "="),
            ("CMR10", 280.0, 285.0, 644.0, 10.0, "3"),
            ("CMMI10", 285.0, 287.7, 644.0, 10.0, "."),
            ("CMR10", 287.7, 292.7, 644.0, 10.0, "0"),
            ("CMMI10", 292.7, 297.7, 644.0, 10.0, "/"),
            ("CMSY10", 297.7, 306.0, 635.3, 10.0, "√"),
            ("CMR10", 306.0, 311.0, 644.0, 10.0, "6"),
            ("CMR10", 313.7, 321.5, 644.0, 10.0, "="),
            ("CMR10", 324.3, 329.2, 644.0, 10.0, "1"),
            ("CMMI10", 329.2, 332.0, 644.0, 10.0, "."),
            ("CMR10", 332.0, 337.0, 644.0, 10.0, "2"),
            ("CMR10", 340.3, 348.6, 644.0, 10.0, "m"),
            ("CMMI10", 348.6, 353.6, 644.0, 10.0, "/"),
            ("CMR10", 353.6, 357.5, 644.0, 10.0, "s"),
        ],
        [(306.0, 311.0, 635.1)],
    ),
    (  # V leans over, so its exponent stands further away
        "P = (V^2)/R",
        [
            ("CMMI10", 288.0, 294.4, 194.3, 10.0, "P"),
            ("CMR10", 298.6, 306.3, 194.3, 10.0, "="),
            ("CMMI10", 310.3, 316.1, 187.6, 10.0, "V"),
            ("CMR7", 318.3, 322.3, 184.0, 7.0, "2"),
            ("CMMI10", 312.7, 320.3, 201.2, 10.0, "R"),
        ],
        [(310.3, 322.8, 191.8)],
    ),
    (
        "s = sqrt((∑(xi − x̄)^2)/(N − 1))",
        [
            ("CMMI10", 266.0, 270.7, 235.2, 10.0, "s"),
            ("CMR10", 273.5, 281.2, 235.2, 10.0, "="),
            ("CMEX10", 284.0, 294.0, 219.4, 10.0, "r"),
            ("CMEX10", 295.2, 305.7, 221.0, 10.0, "P"),
            ("CMR10", 305.7, 309.5, 228.5, 10.0, "("),
            ("CMMI10", 309.5, 315.2, 228.5, 10.0, "x"),
            ("CMMI7", 315.2, 318.1, 230.0, 7.0, "i"),
            ("CMSY10", 320.8, 328.5, 228.5, 10.0, "−"),
            ("CMR10", 331.4, 336.3, 228.5, 10.0, "¯"),
            ("CMMI10", 330.7, 336.4, 228.5, 10.0, "x"),
            ("CMR10", 336.4, 340.3, 228.5, 10.0, ")"),
            ("CMR7", 340.3, 344.3, 225.6, 7.0, "2"),
            ("CMMI10", 306.8, 314.8, 242.0, 10.0, "N"),
            ("CMSY10", 318.1, 325.9, 242.0, 10.0, "−"),
            ("CMR10", 328.1, 333.1, 242.0, 10.0, "1"),
        ],
        [(294.0, 346.0, 219.2), (295.2, 344.8, 232.7)],
    ),
    (  # brackets drawn in pieces
        "δ = |(a − b)/b| × 100%",
        [
            ("CMMI10", 263.9, 268.3, 96.3, 10.0, "δ"),
            ("CMR10", 271.4, 279.2, 96.3, 10.0, "="),
            ("CMEX10", 282.0, 285.3, 81.8, 10.0, "\x0c"),
            ("CMEX10", 282.0, 285.3, 87.8, 10.0, "\x0c"),
            ("CMEX10", 282.0, 285.3, 93.8, 10.0, "\x0c"),
            ("CMEX10", 282.0, 285.3, 99.8, 10.0, "\x0c"),
            ("CMMI10", 286.5, 291.7, 89.5, 10.0, "a"),
            ("CMSY10", 294.0, 301.7, 89.5, 10.0, "−"),
            ("CMMI10", 303.9, 308.2, 89.5, 10.0, "b"),
            ("CMMI10", 295.2, 299.5, 103.1, 10.0, "b"),
            ("CMEX10", 309.4, 312.7, 81.8, 10.0, "\x0c"),
            ("CMEX10", 309.4, 312.7, 87.8, 10.0, "\x0c"),
            ("CMEX10", 309.4, 312.7, 93.8, 10.0, "\x0c"),
            ("CMEX10", 309.4, 312.7, 99.8, 10.0, "\x0c"),
            ("CMSY10", 314.9, 322.7, 96.3, 10.0, "×"),
            ("CMR10", 324.9, 348.1, 96.3, 10.0, "100%"),
        ],
        [(286.5, 308.2, 93.8)],
    ),
    (  # a root drawn in pieces
        "∆g = gsqrt(((∆L)/L)^2 + (2(∆T)/T)^2)",
        [
            ("LMRoman12", 230.9, 240.7, 408.4, 12.0, "∆"),
            ("LMMathItalic12", 240.7, 246.3, 408.4, 12.0, "g"),
            ("LMRoman12", 250.1, 259.2, 408.4, 12.0, "="),
            ("LMMathItalic12", 262.5, 268.1, 408.4, 12.0, "g"),
            ("LMMathExtension10", 268.5, 279.0, 385.8, 10.0, "v"),
            ("LMMathExtension10", 268.5, 279.0, 391.4, 10.0, "u"),
            ("LMMathExtension10", 268.5, 279.0, 397.4, 10.0, "u"),
            ("LMMathExtension10", 268.5, 279.0, 403.4, 10.0, "t"),
            ("LMMathExtension10", 279.0, 286.9, 390.9, 10.0, " "),
            ("LMRoman12", 288.1, 297.9, 400.3, 12.0, "∆"),
            ("LMMathItalic12", 297.9, 305.8, 400.3, 12.0, "L"),
            ("LMMathItalic12", 293.0, 301.0, 416.6, 12.0, "L"),
            ("LMMathExtension10", 307.0, 314.9, 390.9, 10.0, "!"),
            ("LMRoman8", 314.9, 319.1, 393.6, 8.0, "2"),
            ("LMRoman12", 322.3, 331.4, 408.4, 12.0, "+"),
            ("LMMathExtension10", 334.1, 342.0, 390.9, 10.0, " "),
            ("LMRoman12", 342.0, 347.8, 408.4, 12.0, "2"),
            ("LMRoman12", 349.0, 358.8, 400.3, 12.0, "∆"),
            ("LMMathItalic12", 358.8, 365.6, 400.3, 12.0, "T"),
            ("LMMathItalic12", 353.9, 360.7, 416.6, 12.0, "T"),
            ("LMMathExtension10", 368.4, 376.3, 390.9, 10.0, "!"),
            ("LMRoman8", 376.3, 380.6, 393.6, 8.0, "2"),
        ],
        [(279.0, 381.1, 385.7), (288.1, 305.8, 405.4), (349.0, 367.2, 405.4)],
    ),
    (  # half of the fonts say nothing of their descent
        "x = (−b ± sqrt(b^2 − 4ac))/2a",
        [
            ("NewTXMI", 255.8, 261.1, 676.5, 12.0, "𝑥"),
            ("txmiaX", 265.0, 272.0, 676.5, 12.0, "="),
            ("txsys", 276.6, 284.2, 668.4, 12.0, "−"),
            ("NewTXMI", 284.5, 290.4, 668.4, 12.0, "𝑏"),
            ("txsys", 293.5, 301.1, 668.4, 12.0, "±"),
            ("txsys", 303.8, 312.2, 657.7, 12.0, "√"),
            ("NewTXMI", 312.5, 318.5, 668.4, 12.0, "𝑏"),
            ("TeXGyreTermesX", 318.9, 323.3, 664.9, 8.8, "2"),
            ("txsys", 326.4, 334.0, 668.4, 12.0, "−"),
            ("TeXGyreTermesX", 336.7, 342.7, 668.4, 12.0, "4"),
            ("NewTXMI", 342.8, 348.8, 668.4, 12.0, "𝑎"),
            ("NewTXMI", 349.4, 354.7, 668.4, 12.0, "𝑐"),
            ("TeXGyreTermesX", 309.5, 315.5, 684.7, 12.0, "2"),
            ("NewTXMI", 315.7, 321.6, 684.7, 12.0, "𝑎"),
        ],
        [(312.2, 355.0, 657.4), (276.6, 355.0, 673.4)],
    ),
    (
        "r = (3V/4π)^(1/3)",
        [
            ("CMMI10", 284.0, 288.5, 259.8, 10.0, "r"),
            ("CMR10", 291.5, 299.3, 259.8, 10.0, "="),
            ("CMR5", 304.8, 308.2, 254.4, 5.0, "3"),
            ("CMEX10", 302.7, 312.6, 244.0, 10.0, "r"),
            ("CMR10", 313.8, 318.8, 253.1, 10.0, "3"),
            ("CMMI10", 318.8, 324.6, 253.1, 10.0, "V"),
            ("CMR10", 314.8, 319.8, 266.7, 10.0, "4"),
            ("CMMI10", 319.8, 325.5, 266.7, 10.0, "π"),
        ],
        [(312.6, 328.0, 243.8), (313.8, 326.8, 257.3)],
    ),
    (  # a degree after an exponent
        "4.186 J g^−1 °C^−1",
        [
            ("CMR10", 154.1, 178.9, 154.3, 10.9, "4.186"),
            ("CMR10", 182.6, 188.2, 154.3, 10.9, "J"),
            ("CMR10", 190.0, 195.4, 154.3, 10.9, "g"),
            ("CMSY8", 195.5, 202.0, 150.3, 8.0, "−"),
            ("CMR8", 202.0, 206.3, 150.3, 8.0, "1"),
            ("CMSY8", 208.6, 212.8, 150.3, 8.0, "◦"),
            ("CMR10", 213.3, 221.2, 154.3, 10.9, "C"),
            ("CMSY8", 221.2, 227.8, 150.3, 8.0, "−"),
            ("CMR8", 227.8, 232.0, 150.3, 8.0, "1"),
        ],
        [],
    ),
    (
        "24.5 °C and later at 98.0°C",
        [
            ("CMR10", 251.3, 269.0, 134.8, 10.0, "24.5"),
            ("CMSY7", 272.4, 276.5, 131.1, 7.0, "◦"),
            ("CMR10", 277.0, 284.2, 134.8, 10.0, "C"),
            ("CMR10", 287.5, 303.5, 134.8, 10.0, "and"),
            ("CMR10", 306.8, 326.8, 134.8, 10.0, "later"),
            ("CMR10", 330.1, 338.9, 134.8, 10.0, "at"),
            ("CMR10", 342.3, 360.0, 134.8, 10.0, "98.0"),
            ("CMSY7", 361.7, 365.8, 131.1, 7.0, "◦"),
            ("CMR10", 366.3, 373.5, 134.8, 10.0, "C"),
        ],
        [],
    ),
    (
        "^137Cs",
        [
            ("CMR7", 226.3, 238.2, 143.1, 7.0, "137"),
            ("CMR10", 238.7, 249.8, 146.7, 10.0, "Cs"),
        ],
        [],
    ),
    (
        "T̄ and t̄ = 1.42",
        [
            ("CMR10", 221.3, 226.2, 168.1, 10.0, "¯"),
            ("CMMI10", 219.3, 225.1, 170.6, 10.0, "T"),
            ("CMR10", 229.8, 245.9, 170.6, 10.0, "and"),
            ("CMR10", 249.3, 254.3, 168.8, 10.0, "¯"),
            ("CMMI10", 249.2, 252.8, 170.6, 10.0, "t"),
            ("CMR10", 255.6, 263.3, 170.6, 10.0, "="),
            ("CMR10", 266.1, 271.1, 170.6, 10.0, "1"),
            ("CMMI10", 271.1, 273.8, 170.6, 10.0, "."),
            ("CMR10", 273.8, 283.8, 170.6, 10.0, "42"),
        ],
        [],
    ),
    (  # the exponent is drawn first
        "D30^2/D60",
        [
            ("CMMI10", 115.7, 124.7, 659.3, 10.9, "D"),
            ("CMR8", 125.0, 129.3, 655.3, 8.0, "2"),
            ("CMR8", 124.7, 133.2, 662.2, 8.0, "30"),
            ("CMMI10", 133.7, 139.1, 659.3, 10.9, "/"),
            ("CMMI10", 139.1, 148.1, 659.3, 10.9, "D"),
            ("CMR8", 148.1, 156.6, 660.9, 8.0, "60"),
        ],
        [],
    ),
    (  # the index is drawn first
        "k1^−12x",
        [
            ("CMMI10", 100.0, 105.2, 659.3, 10.0, "k"),
            ("CMR7", 105.2, 109.2, 660.9, 7.0, "1"),
            ("CMSY7", 105.4, 111.6, 655.3, 7.0, "−"),
            ("CMR7", 111.6, 119.6, 655.3, 7.0, "12"),
            ("CMMI10", 120.1, 125.8, 659.3, 10.0, "x"),
        ],
        [],
    ),
    (  # the space before a unit is thin
        "a = 9.81 m s^−2",
        [
            ("CMMI10", 274.7, 280.0, 596.6, 10.0, "a"),
            ("CMR10", 282.8, 290.5, 596.6, 10.0, "="),
            ("CMR10", 293.3, 298.3, 596.6, 10.0, "9"),
            ("CMMI10", 298.3, 301.0, 596.6, 10.0, "."),
            ("CMR10", 301.0, 311.0, 596.6, 10.0, "81"),
            ("CMR10", 312.7, 321.0, 596.6, 10.0, "m"),
            ("CMR10", 322.6, 326.5, 596.6, 10.0, "s"),
            ("CMSY7", 326.6, 332.8, 592.5, 7.0, "−"),
            ("CMR7", 332.8, 336.8, 592.5, 7.0, "2"),
        ],
        [],
    ),
    (  # Times has a thinner one, and may set two words as close
        "with G in N m^2",
        [
            ("NimbusRomNo9L-Regu", 139.3, 157.1, 688.2, 10.0, "with"),
            ("NimbusRomNo9L-ReguItal", 159.0, 166.2, 688.2, 10.0, "G"),
            ("NimbusRomNo9L-Regu", 168.7, 176.5, 688.2, 10.0, "in"),
            ("NimbusRomNo9L-Regu", 179.0, 186.2, 688.2, 10.0, "N"),
            ("NimbusRomNo9L-Regu", 187.3, 195.1, 688.2, 10.0, "m"),
            ("NimbusRomNo9L-Regu", 195.1, 198.8, 684.1, 7.4, "2"),
        ],
        [],
    ),
    (
        "T1/2 = (ln 2)/λ",
        [
            ("CMMI10", 281.5, 287.3, 607.8, 10.0, "T"),
            ("CMR7", 287.3, 291.3, 609.6, 7.0, "1"),
            ("CMMI7", 291.3, 295.4, 609.6, 7.0, "/"),
            ("CMR7", 295.4, 299.4, 609.6, 7.0, "2"),
            ("CMR10", 302.6, 310.4, 607.8, 10.0, "="),
            ("CMR10", 314.3, 322.6, 601.1, 10.0, "ln"),
            ("CMR10", 324.3, 329.3, 601.1, 10.0, "2"),
            ("CMMI10", 318.9, 324.7, 614.6, 10.0, "λ"),
        ],
        [(314.3, 329.3, 605.3)],
    ),
    (  # a thin space inside a number, and the italic correction of a letter, are no spaces
        "N = 12345 and VI = 0,38",
        [
            ("CMMI10", 100.0, 108.0, 300.0, 10.0, "N"),
            ("CMR10", 110.8, 118.6, 300.0, 10.0, "="),
            ("CMR10", 121.4, 131.4, 300.0, 10.0, "12"),
            ("CMR10", 133.1, 148.1, 300.0, 10.0, "345"),
            ("CMR10", 151.4, 167.4, 300.0, 10.0, "and"),
            ("CMMI10", 170.7, 176.5, 300.0, 10.0, "V"),
            ("CMMI10", 178.3, 182.7, 300.0, 10.0, "I"),
            ("CMR10", 186.0, 193.8, 300.0, 10.0, "="),
            ("CMR10", 196.6, 201.6, 300.0, 10.0, "0"),
            ("CMMI10", 201.6, 204.4, 300.0, 10.0, ","),
            ("CMR10", 206.0, 216.0, 300.0, 10.0, "38"),
        ],
        [],
    ),
    (  # an exponent that holds the whole unit
        "7°C/m",
        [
            ("CMR10", 203.3, 208.3, 100.0, 10.0, "7"),
            ("CMSY7", 208.3, 212.4, 96.4, 7.0, "◦"),
            ("CMR7", 212.4, 217.7, 96.4, 7.0, "C"),
            ("CMMI7", 217.7, 221.8, 96.4, 7.0, "/"),
            ("CMR7", 221.8, 228.5, 96.4, 7.0, "m"),
        ],
        [],
    ),
]
LARGE_SIGNS = {"CMEX10", "LMMathExtension10"}
# Half of the programs that write a PDF for LaTeX say nothing of the descent of these.
NO_DESCENT = {*LARGE_SIGNS, "CMSY10", "CMSY7", "NewTXMI", "txsys"}


def typeset(runs: list[Run], bars: list[Bar]) -> bytes:
    """A page with the fonts of LaTeX, whose letters are all half as wide as high."""
    fonts = sorted({font for font, *_ in runs})
    places: dict[str, dict[str, int]] = {font: {} for font in fonts}
    for font, *_, run in runs:
        for sign in run:
            place = 112 if sign == "√" else len(places[font])
            places[font].setdefault(sign, ord(sign) if font in LARGE_SIGNS else place)
    objects = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources"
        f" << /Font << {' '.join(f'/{font} {n} 0 R' for n, font in enumerate(fonts, 5))} >> >> >>",
    ]
    page = [f"{x0} {842 - y} {x1 - x0} 0.4 re f" for x0, x1, y in bars]
    for font, x0, x1, y, size, run in runs:
        codes = bytes(places[font][sign] for sign in run)
        stretch = 100 * (x1 - x0) / (0.5 * size * len(run))
        page.append(
            f"BT /{font} {size} Tf {stretch} Tz 1 0 0 1 {x0} {842 - y} Tm <{codes.hex()}> Tj ET"
        )
    stream = "\n".join(page)
    objects.append(f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream")
    for font in fonts:
        names = " ".join(f"{n} /u{ord(sign):04X}" for sign, n in places[font].items())
        names = "" if font in LARGE_SIGNS else names
        objects.append(
            f"<< /Type /Font /Subtype /Type1 /BaseFont /LATEXA+{font} /FirstChar 0 /LastChar 127"
            f" /Widths [{'500 ' * 128}] /Encoding << /Differences [{names}] >> /FontDescriptor <<"
            f" /Type /FontDescriptor /FontName /LATEXA+{font} /Flags 4 /Ascent 806"
            f" /Descent {0 if font in NO_DESCENT else -194} >> >>"
        )
    return "%PDF-1.5\n{}\ntrailer << /Root 1 0 R >>\n%%EOF".format(
        "\n".join(f"{n} 0 obj\n{body}\nendobj" for n, body in enumerate(objects, 1))
    ).encode()


@pytest.mark.parametrize(("text", "runs", "bars"), FORMULAS, ids=[text for text, *_ in FORMULAS])
def test_a_formula_of_latex_is_written_on_one_line(
    tmp_path: Path, text: str, runs: list[Run], bars: list[Bar]
) -> None:
    path = tmp_path / "tex.pdf"
    path.write_bytes(typeset(runs, bars))
    assert lines(read_document(path, "pdf")) == [text]


@pytest.mark.parametrize("word", ["Volt", "(cid:x)", f"(cid:{'9' * 5000})"])
def test_a_file_can_use_the_names_of_the_reader(tmp_path: Path, word: str) -> None:
    # An upload can call a font "OMX", and can give a character any text.
    page = typeset([("CMR10", 60.0, 80.0, 100.0, 10.0, "a")], [])
    cmap = f"1 beginbfchar <00> <{word.encode('utf-16-be').hex()}> endbfchar"
    page = page.replace(b"LATEXA+CMR10", b"OMX").replace(b"/Type1", b"/Type1 /ToUnicode 9 0 R")
    page = page.replace(
        b"trailer", f"9 0 obj\n<< >>\nstream\n{cmap}\nendstream\nendobj\ntrailer".encode()
    )
    path = tmp_path / "tex.pdf"
    path.write_bytes(page)
    assert lines(read_document(path, "pdf")) == [word]


def test_a_row_of_ticks_is_a_row(tmp_path: Path) -> None:
    rows = [("Run", "1", "2", "3"), ("Titre", "15.30", "15.60", "15.35"), ("Used", "✓", "", "✓")]
    runs = [
        ("CMR10", x, x + 5 * len(text), 110.0 + 14 * n, 10.0, text)
        for n, row in enumerate(rows)
        for x, text in zip((60.0, 160.0, 260.0, 360.0), row, strict=True)
        if text
    ]
    path = tmp_path / "tex.pdf"
    path.write_bytes(typeset(runs, [(55.0, 400.0, y) for y in (100.0, 114.0, 142.0)]))
    assert tables(read_document(path, "pdf")) == [[[*row] for row in rows]]
