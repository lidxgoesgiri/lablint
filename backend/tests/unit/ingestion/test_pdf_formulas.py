"""Exponents, fractions and roots as Word exports them to PDF."""

from pathlib import Path

import pytest
from fontTools.fontBuilder import FontBuilder  # type: ignore[import-untyped]
from fontTools.pens.ttGlyphPen import TTGlyphPen  # type: ignore[import-untyped]

from tests.unit.ingestion.word_pdf import WordPdf, lines, tables

# Where Word 16 puts the parts of a formula: x0, x1, bottom, size and text of each run of
# characters, and x0, x1 and top of each bar.
Run = tuple[float, float, float, float, str]
Bar = tuple[float, float, float]
FORMULAS: list[tuple[str, list[Run], list[Bar]]] = [
    (  # small, in a line of text
        "∆g = g((∆L)/L + 2(∆T)/T)",
        [
            (189.0, 203.6, 89.8, 12, "∆𝑔"),
            (207.1, 216.0, 89.8, 12, "="),
            (219.3, 226.6, 89.8, 12, "𝑔"),
            (228.9, 234.8, 89.8, 12, "("),
            (234.8, 244.5, 82.0, 8.5, "∆𝐿"),
            (237.3, 242.0, 95.0, 8.5, "𝐿"),
            (247.4, 256.3, 89.8, 12, "+"),
            (259.0, 265.7, 89.8, 12, "2"),
            (267.6, 277.9, 82.0, 8.5, "∆𝑇"),
            (270.2, 275.4, 95.0, 8.5, "𝑇"),
            (278.2, 284.1, 89.8, 12, ")"),
        ],
        [(234.8, 244.7, 83.3), (267.6, 278.2, 83.3)],
    ),
    (
        "k = (4π^2m)/(T^2) = 9.96",
        [
            (264.4, 270.5, 118.4, 11, "𝑘"),
            (273.9, 282.1, 118.4, 11, "="),
            (285.2, 297.8, 110.0, 11, "4𝜋"),
            (298.5, 303.1, 105.2, 8, "2"),
            (303.5, 312.8, 110.0, 11, "𝑚"),
            (292.9, 299.4, 125.8, 11, "𝑇"),
            (300.1, 304.7, 121.8, 8, "2"),
            (315.9, 324.1, 118.4, 11, "="),
            (327.2, 347.8, 118.4, 11, "9.96"),
        ],
        [(285.2, 312.9, 112.5)],
    ),
    (
        "v = (jarak tempuh)/(waktu tempuh)",
        [
            (261.5, 267.5, 180.1, 11, "𝑣"),
            (270.9, 279.1, 180.1, 11, "="),
            (284.9, 309.0, 171.7, 11, "jarak"),
            (311.6, 348.0, 171.7, 11, "tempuh"),
            (282.2, 311.7, 187.5, 11, "waktu"),
            (314.3, 350.7, 187.5, 11, "tempuh"),
        ],
        [(282.2, 350.6, 174.1)],
    ),
    (  # the bars are as close as the borders of two cells
        "ρ = (2.03)/(0.35)(0.20)/(0.60) = 1.93",
        [
            (241.6, 247.8, 259.9, 11, "𝜌"),
            (251.0, 259.2, 259.9, 11, "="),
            (292.7, 313.4, 251.5, 11, "2.03"),
            (292.7, 313.4, 267.3, 11, "0.35"),
            (315.1, 335.7, 251.5, 11, "0.20"),
            (315.1, 335.7, 267.3, 11, "0.60"),
            (338.7, 347.0, 259.9, 11, "="),
            (350.0, 370.6, 259.9, 11, "1.93"),
        ],
        [(292.7, 313.2, 254.0), (315.1, 335.6, 254.0)],
    ),
    (  # the outer bar is drawn first, as TeX does below a bar
        "a = (b/c)/d",
        [
            (291.2, 297.3, 314.3, 11, "𝑎"),
            (300.6, 308.9, 314.3, 11, "="),
            (313.4, 319.3, 297.2, 11, "𝑏"),
            (313.7, 318.8, 309.2, 11, "𝑐"),
            (313.1, 319.5, 321.7, 11, "𝑑"),
        ],
        [(311.9, 321.1, 308.3), (313.4, 319.5, 297.8)],
    ),
    (
        "Rp = 1/(1/R1 + 1/R2) = 1/(1/100 + 1/220) = 68.8 Ω",
        [
            (219.9, 226.9, 467.9, 11, "𝑅"),
            (226.7, 231.8, 469.5, 8, "𝑝"),
            (235.2, 243.5, 467.9, 11, "="),
            (261.8, 267.9, 459.5, 11, "1"),
            (249.3, 255.4, 474.0, 11, "1"),
            (246.5, 253.6, 486.0, 11, "𝑅"),
            (253.1, 257.8, 487.6, 8, "1"),
            (260.7, 268.9, 480.5, 11, "+"),
            (274.2, 280.4, 474.0, 11, "1"),
            (271.4, 278.4, 486.0, 11, "𝑅"),
            (278.2, 282.9, 487.6, 8, "2"),
            (286.2, 294.5, 467.9, 11, "="),
            (319.2, 325.4, 459.5, 11, "1"),
            (303.5, 309.6, 474.0, 11, "1"),
            (297.5, 315.9, 486.0, 11, "100"),
            (318.3, 326.5, 480.5, 11, "+"),
            (335.0, 341.1, 474.0, 11, "1"),
            (329.0, 347.3, 486.0, 11, "220"),
            (350.4, 358.6, 467.9, 11, "="),
            (361.6, 382.3, 467.9, 11, "68.8"),
            (384.7, 392.2, 467.9, 11, "Ω"),
        ],
        [
            (246.5, 258.2, 474.5),
            (271.4, 283.2, 474.5),
            (246.5, 283.2, 461.9),
            (297.5, 315.8, 474.5),
            (329.0, 347.2, 474.5),
            (297.5, 347.2, 461.9),
        ],
    ),
    (  # an exponent right after a fraction with a short number below
        "ρ = RA/L = (5.80 × 4.53 × 10^−7)/(0.6) = 4.38 × 10^−6 Ωm",
        [
            (191.7, 197.9, 409.1, 11, "𝜌"),
            (201.1, 209.3, 409.1, 11, "="),
            (212.3, 226.4, 400.7, 11, "𝑅𝐴"),
            (216.3, 222.2, 416.5, 11, "𝐿"),
            (229.5, 237.7, 409.1, 11, "="),
            (240.8, 261.4, 400.7, 11, "5.80"),
            (263.8, 271.7, 400.7, 11, "×"),
            (274.0, 294.6, 400.7, 11, "4.53"),
            (297.1, 304.9, 400.7, 11, "×"),
            (307.4, 319.6, 400.7, 11, "10"),
            (319.6, 330.2, 395.9, 8, "−7"),
            (277.9, 293.4, 416.5, 11, "0.6"),
            (333.6, 341.8, 409.1, 11, "="),
            (344.7, 365.3, 409.1, 11, "4.38"),
            (367.8, 375.6, 409.1, 11, "×"),
            (378.1, 390.3, 409.1, 11, "10"),
            (390.3, 400.8, 404.3, 8, "−6"),
            (403.6, 420.3, 409.1, 11, "Ω𝑚"),
        ],
        [(212.3, 226.4, 403.1), (240.8, 330.4, 403.1)],
    ),
    (  # an index is closest to the bar
        "η = (2r^2g(ρb − ρf))/9v = 0.98 Pa s",
        [
            (232.4, 238.2, 221.6, 11, "𝜂"),
            (241.5, 249.7, 221.6, 11, "="),
            (252.8, 264.1, 212.8, 11, "2𝑟"),
            (264.6, 269.3, 208.1, 8, "2"),
            (269.8, 287.4, 212.8, 11, "𝑔(𝜌"),
            (287.1, 291.9, 214.4, 8, "𝑏"),
            (295.0, 303.3, 212.8, 11, "−"),
            (305.7, 311.9, 212.8, 11, "𝜌"),
            (311.4, 316.3, 214.4, 8, "𝑓"),
            (317.0, 321.6, 212.8, 11, ")"),
            (280.9, 293.0, 229.0, 11, "9𝑣"),
            (324.6, 332.8, 221.6, 11, "="),
            (335.8, 356.5, 221.6, 11, "0.98"),
            (358.9, 371.9, 221.6, 11, "𝑃𝑎"),
            (374.5, 379.6, 221.6, 11, "𝑠"),
        ],
        [(252.8, 321.4, 215.7)],
    ),
    (
        "d = sqrt(x^2 + y^2) = 5.0 cm",
        [
            (250.4, 256.8, 357.0, 11, "𝑑"),
            (260.2, 268.5, 357.0, 11, "="),
            (271.5, 279.6, 356.7, 11, "√"),
            (279.6, 285.5, 357.0, 11, "𝑥"),
            (286.1, 290.8, 353.0, 8, "2"),
            (293.6, 301.8, 357.0, 11, "+"),
            (304.2, 310.4, 357.0, 11, "𝑦"),
            (311.0, 315.6, 353.0, 8, "2"),
            (319.1, 327.4, 357.0, 11, "="),
            (330.4, 344.9, 357.0, 11, "5.0"),
            (347.4, 361.6, 357.0, 11, "𝑐𝑚"),
        ],
        [(279.6, 316.1, 343.6)],
    ),
    (  # Chromium: an exponent pushes its letter away from the bar
        "g = (4π^2 L)/(T^2)",
        [
            (283.6, 290.4, 79.7, 11, "𝑔"),
            (293.5, 299.7, 79.6, 11, "="),
            (303.6, 315.6, 75.1, 11, "4𝜋"),
            (315.6, 319.5, 69.2, 7.8, "2"),
            (321.8, 327.6, 75.2, 11, "𝐿"),
            (309.2, 315.8, 89.4, 11, "𝑇"),
            (315.8, 319.7, 83.4, 7.8, "2"),
        ],
        [(303.7, 327.7, 74.2)],
    ),
    (  # Chromium: the 3 stands low
        "r = (V/π)^(1/3)",
        [
            (281.0, 288.6, 86.8, 16, "𝑟"),
            (293.0, 302.0, 86.7, 16, "="),
            (310.7, 319.5, 81.8, 16, "√"),
            (320.3, 330.3, 80.8, 16, "𝑉"),
            (320.5, 330.0, 93.6, 16, "𝜋"),
            (310.7, 314.8, 82.7, 8.1, "3"),
        ],
        [(319.5, 330.7, 63.7), (320.2, 330.0, 79.5)],
    ),
    (  # Chromium: the bars are below the middle of the line
        "v = s/t = (1.20)/(0.50) = 2.40",
        [
            (154.7, 163.4, 101.8, 16, "𝑣"),
            (167.8, 176.8, 101.7, 16, "="),
            (181.9, 187.2, 96.3, 11.4, "𝑠"),
            (182.3, 186.8, 105.3, 11.4, "𝑡"),
            (192.3, 201.3, 101.7, 16, "="),
            (206.4, 226.3, 96.2, 11.4, "1.20"),
            (206.4, 226.3, 106.0, 11.4, "0.50"),
            (231.4, 240.5, 101.7, 16, "="),
            (244.8, 272.8, 101.7, 16, "2.40"),
        ],
        [(182.2, 187.5, 95.2), (206.2, 226.5, 95.2)],
    ),
    (  # Chromium: the box of the root ends above the lower half of what it holds
        "v = sqrt(2gh/(1 + I/(mr^2)))",
        [
            (264.2, 272.9, 400.3, 16, "𝑣"),
            (277.3, 286.3, 400.2, 16, "="),
            (290.7, 299.5, 391.3, 16, "√"),
            (310.7, 336.5, 391.2, 16, "2𝑔ℎ"),
            (300.2, 308.2, 411.5, 16, "1"),
            (311.7, 320.7, 411.5, 16, "+"),
            (333.4, 337.7, 406.0, 11.4, "𝐼"),
            (325.0, 340.1, 419.5, 11.4, "𝑚𝑟"),
            (340.0, 344.0, 413.5, 8.1, "2"),
        ],
        [(299.2, 348.0, 373.5), (300.0, 347.2, 393.0), (324.7, 346.5, 404.2)],
    ),
    (  # Chromium: the 1 on the bar reaches below it
        "R = 1/(1/100 + 1/220)",
        [
            (114.1, 121.7, 191.7, 12, "𝑅"),
            (124.9, 131.7, 191.6, 12, "="),
            (148.4, 152.7, 187.1, 8.5, "1"),
            (139.5, 142.5, 193.3, 6, "1"),
            (136.5, 145.6, 198.6, 6, "100"),
            (148.1, 153.0, 196.1, 8.5, "+"),
            (158.6, 161.6, 193.3, 6, "1"),
            (155.5, 164.6, 198.6, 6, "220"),
        ],
        [(135.7, 165.0, 186.0), (136.5, 145.5, 192.0), (155.2, 164.2, 192.0)],
    ),
    (
        "f0 = 1/(2πsqrt(LC))",
        [
            (277.7, 283.8, 448.1, 11, "𝑓"),
            (282.2, 286.8, 449.7, 8, "0"),
            (290.2, 298.5, 448.1, 11, "="),
            (314.9, 321.0, 439.7, 11, "1"),
            (301.5, 314.2, 457.2, 11, "2𝜋"),
            (314.3, 321.6, 457.7, 11, "√"),
            (321.6, 334.0, 457.2, 11, "𝐿𝐶"),
        ],
        [(321.6, 334.4, 445.0), (301.5, 334.5, 442.2)],
    ),
    (  # the bar of a fraction is as long as the bar of its root
        "v = sqrt(F/μ) = sqrt((0.98)/(0.00125))",
        [
            (228.5, 234.5, 315.5, 11, "𝑣"),
            (237.9, 246.1, 315.5, 11, "="),
            (249.2, 257.6, 315.2, 11, "√"),
            (257.6, 264.3, 307.1, 11, "𝐹"),
            (257.9, 264.0, 322.9, 11, "𝜇"),
            (267.8, 276.0, 315.5, 11, "="),
            (279.1, 287.5, 314.1, 11, "√"),
            (296.6, 317.2, 307.1, 11, "0.98"),
            (287.4, 326.3, 322.9, 11, "0.00125"),
        ],
        [
            (257.6, 264.8, 309.5),
            (257.6, 264.8, 290.8),
            (287.4, 326.2, 309.5),
            (287.4, 326.2, 289.7),
        ],
    ),
    (  # the brackets are as high as the fraction, and the exponent stands on top of them
        "s = sqrt(((0.02)/(5.80))^2 + ((0.02)/(0.50))^2)",
        [
            (248.9, 254.0, 597.2, 11, "𝑠"),
            (257.3, 265.6, 597.2, 11, "="),
            (268.6, 277.1, 594.6, 11, "√"),
            (277.0, 282.5, 597.2, 11, "("),
            (282.5, 303.2, 588.8, 11, "0.02"),
            (282.5, 303.2, 604.6, 11, "5.80"),
            (303.2, 308.6, 597.2, 11, ")"),
            (308.6, 313.2, 583.2, 8, "2"),
            (316.0, 324.3, 597.2, 11, "+"),
            (326.6, 332.0, 597.2, 11, "("),
            (332.1, 352.7, 588.8, 11, "0.02"),
            (332.1, 352.7, 604.6, 11, "0.50"),
            (352.8, 358.2, 597.2, 11, ")"),
            (358.1, 362.8, 583.2, 8, "2"),
        ],
        [(282.5, 303.0, 591.2), (332.1, 352.6, 591.2), (277.0, 363.1, 570.2)],
    ),
    (
        "V = 9.0e^(−t/RC)",
        [
            (276.6, 283.5, 663.0, 11, "𝑉"),
            (287.0, 295.2, 663.0, 11, "="),
            (298.2, 318.2, 663.0, 11, "9.0𝑒"),
            (318.8, 324.6, 657.0, 8, "−"),
            (328.0, 331.6, 652.3, 8, "𝑡"),
            (324.7, 334.8, 661.0, 8, "𝑅𝐶"),
        ],
        [(324.7, 335.1, 652.7)],
    ),
    (  # the letter before it stands as high as the lower part
        "N = 800 × 0.5^(12/6) = 200",
        [
            (250.8, 258.9, 242.7, 11, "𝑁"),
            (262.2, 270.5, 242.7, 11, "="),
            (273.5, 291.9, 242.7, 11, "800"),
            (294.2, 302.1, 242.7, 11, "×"),
            (304.5, 319.0, 242.7, 11, "0.5"),
            (319.0, 328.3, 232.0, 8, "12"),
            (321.3, 326.0, 240.7, 8, "6"),
            (331.8, 340.0, 242.7, 11, "="),
            (343.0, 361.4, 242.7, 11, "200"),
        ],
        [(319.0, 328.3, 232.3)],
    ),
    (  # small: an index is as large as its letter
        "T = 2πsqrt((m+m0/3)/k) = 0.63 s",
        [
            (240.7, 247.8, 442.9, 12, "𝑇"),
            (251.4, 260.4, 442.9, 12, "="),
            (263.7, 277.4, 442.9, 12, "2𝜋"),
            (277.7, 286.7, 440.1, 12, "√"),
            (286.7, 301.1, 433.2, 8.5, "𝑚+"),
            (301.1, 308.1, 427.9, 7, "𝑚"),
            (308.1, 312.2, 429.4, 7, "0"),
            (304.7, 308.9, 437.2, 7, "3"),
            (296.9, 302.1, 448.1, 8.5, "𝑘"),
            (315.9, 324.9, 442.9, 12, "="),
            (328.1, 350.6, 442.9, 12, "0.63"),
            (353.2, 358.8, 442.9, 12, "𝑠"),
        ],
        [(301.1, 312.6, 428.6), (286.7, 312.5, 436.4), (286.7, 312.5, 420.3)],
    ),
    (  # small, one inside the other
        "= ((1.20)/(0.50))/(2.00) = 1.20",
        [
            (287.7, 296.7, 95.3, 12, "="),
            (302.4, 316.3, 80.3, 7, "1.20"),
            (302.4, 316.3, 89.6, 7, "0.50"),
            (301.2, 317.8, 100.6, 8.5, "2.00"),
            (322.3, 331.2, 95.3, 12, "="),
            (334.5, 357.0, 95.3, 12, "1.20"),
        ],
        [(302.4, 316.4, 81.0), (300.1, 318.9, 88.8)],
    ),
    (
        "x = (−b ± sqrt(b^2 − 4ac))/2a",
        [
            (257.3, 263.2, 181.8, 11, "𝑥"),
            (266.6, 274.8, 181.8, 11, "="),
            (277.9, 292.1, 173.4, 11, "−𝑏"),
            (294.8, 303.0, 173.4, 11, "±"),
            (305.4, 312.7, 173.4, 11, "√"),
            (312.7, 318.6, 173.4, 11, "𝑏"),
            (319.0, 323.7, 169.3, 8, "2"),
            (326.5, 334.7, 173.4, 11, "−"),
            (337.1, 354.5, 173.4, 11, "4𝑎𝑐"),
            (310.0, 322.3, 189.2, 11, "2𝑎"),
        ],
        [(312.6, 354.8, 160.7), (277.9, 354.7, 175.8)],
    ),
    (  # the 3 is drawn last
        "r = (3V/4π)^(1/3)",
        [
            (284.7, 289.9, 584.1, 11, "𝑟"),
            (293.2, 301.5, 584.1, 11, "="),
            (305.6, 314.0, 582.7, 11, "√"),
            (314.1, 327.1, 575.6, 11, "3𝑉"),
            (314.3, 327.0, 591.5, 11, "4𝜋"),
            (305.2, 309.1, 572.6, 6.5, "3"),
        ],
        [(314.1, 327.4, 578.1), (314.0, 327.3, 558.3)],
    ),
    (  # a name and its letter stand closer than two words
        "n = (sin i)/(sin r)",
        [
            (240.2, 246.5, 283.2, 11, "𝑛"),
            (249.8, 258.0, 283.2, 11, "="),
            (261.9, 276.0, 274.8, 11, "sin"),
            (277.6, 281.1, 274.8, 11, "𝑖"),
            (261.1, 275.1, 290.6, 11, "sin"),
            (276.8, 282.0, 290.6, 11, "𝑟"),
        ],
        [(261.1, 282.3, 277.2)],
    ),
    (
        "v = sqrt(2gh/(1+I/(mr^2)))",
        [
            (215.7, 222.2, 91.7, 12, "𝑣"),
            (225.9, 234.9, 91.7, 12, "="),
            (238.2, 247.2, 94.4, 12, "√"),
            (252.4, 268.3, 83.9, 8.5, "2𝑔ℎ"),
            (247.2, 258.4, 98.3, 8.5, "1+"),
            (264.6, 267.7, 92.9, 7, "𝐼"),
            (258.4, 269.3, 102.7, 7, "𝑚𝑟"),
            (269.3, 273.5, 100.6, 7, "2"),
        ],
        [(258.4, 273.9, 93.6), (247.2, 273.8, 85.2), (247.2, 273.8, 74.5)],
    ),
    (  # the exponent of the v is closer to the bar than any letter
        "γ = 1/(sqrt(1−(v^2)/(c^2)))",
        [
            (217.0, 223.3, 146.1, 12, "𝛾"),
            (227.0, 235.9, 146.1, 12, "="),
            (249.7, 254.6, 138.2, 8.5, "1"),
            (239.2, 245.6, 155.8, 8.5, "√"),
            (245.6, 256.8, 156.8, 8.5, "1−"),
            (256.9, 260.9, 151.4, 7, "𝑣"),
            (260.8, 265.0, 149.3, 7, "2"),
            (257.0, 260.7, 161.3, 7, "𝑐"),
            (260.7, 264.8, 159.1, 7, "2"),
        ],
        [(256.9, 265.4, 152.2), (245.6, 265.1, 141.6), (239.2, 265.1, 139.6)],
    ),
    (  # the b and the c are closer to each other than two lines
        "v = sqrt((a/b)/(c/d))",
        [
            (287.1, 293.1, 581.5, 11, "𝑣"),
            (296.4, 304.7, 581.5, 11, "="),
            (307.7, 316.2, 581.3, 11, "√"),
            (317.6, 323.7, 564.5, 11, "𝑎"),
            (317.6, 323.5, 576.6, 11, "𝑏"),
            (317.9, 323.0, 585.4, 11, "𝑐"),
            (317.3, 323.7, 597.5, 11, "𝑑"),
        ],
        [
            (317.6, 324.0, 565.0),
            (317.3, 324.1, 585.9),
            (316.2, 325.4, 575.6),
            (316.2, 325.2, 550.6),
        ],
    ),
    (  # the exponent beside the half stands higher than the first letters over the bar
        "η = (1/2mv^2)/mgh = 0.95",
        [
            (263.9, 269.7, 126.0, 11, "𝜂"),
            (273.1, 281.3, 126.0, 11, "="),
            (284.3, 290.4, 109.0, 11, "1"),
            (284.3, 290.4, 121.0, 11, "2"),
            (292.2, 307.6, 115.5, 11, "𝑚𝑣"),
            (308.3, 313.0, 110.8, 8, "2"),
            (287.7, 309.8, 133.4, 11, "𝑚𝑔ℎ"),
            (316.4, 324.6, 126.0, 11, "="),
            (327.7, 348.3, 126.0, 11, "0.95"),
        ],
        [(284.3, 290.4, 109.6), (284.3, 313.4, 120.0)],
    ),
    (
        "η = (1/2mv^2)/mgh = 0.95",
        [
            (241.4, 247.7, 94.5, 12, "𝜂"),
            (251.3, 260.3, 94.5, 12, "="),
            (263.6, 267.7, 79.4, 7, "1"),
            (263.6, 267.7, 88.8, 7, "2"),
            (267.8, 280.6, 84.8, 8.5, "𝑚𝑣"),
            (281.0, 285.1, 81.4, 7, "2"),
            (265.0, 283.9, 99.7, 8.5, "𝑚𝑔ℎ"),
            (288.9, 297.9, 94.5, 12, "="),
            (301.2, 323.6, 94.5, 12, "0.95"),
        ],
        [(263.6, 267.8, 80.2), (263.6, 285.5, 88.0)],
    ),
    (  # Chromium: the index pushes its letter away from the bar
        "B = (μ0 NI)/2R = 1.3×10^−4",
        [
            (249.8, 257.6, 106.2, 12, "𝐵"),
            (261.3, 268.1, 106.1, 12, "="),
            (272.2, 278.8, 96.4, 12, "𝜇"),
            (278.9, 283.2, 100.8, 8.5, "0"),
            (285.5, 299.0, 96.4, 12, "𝑁𝐼"),
            (278.8, 292.5, 114.3, 12, "2𝑅"),
            (303.0, 309.8, 106.1, 12, "="),
            (313.1, 328.1, 106.1, 12, "1.3"),
            (330.1, 336.9, 106.1, 12, "×"),
            (338.9, 350.9, 106.1, 12, "10"),
            (350.9, 360.0, 100.1, 8.5, "−4"),
        ],
        [(272.2, 299.2, 101.2)],
    ),
    (  # the small 3 is as high as the bar of the fraction
        "d = (6m/πρ)^(1/3) = 0.021",
        [
            (265.3, 271.7, 137.4, 11, "𝑑"),
            (274.8, 281.0, 137.4, 11, "="),
            (287.2, 293.3, 134.2, 11, "√"),
            (294.0, 308.7, 132.9, 11, "6𝑚"),
            (295.0, 307.7, 141.9, 11, "𝜋𝜌"),
            (287.2, 290.0, 136.2, 5.5, "3"),
            (312.6, 318.8, 137.4, 11, "="),
            (321.9, 346.7, 137.4, 11, "0.021"),
        ],
        [(293.2, 309.7, 121.5), (294.0, 309.0, 132.7)],
    ),
    (  # there is a space before the small 3
        "r = ((3V)^(1/3))/2 = 1.71",
        [
            (269.8, 275.0, 81.2, 11, "𝑟"),
            (278.2, 284.4, 81.1, 11, "="),
            (291.4, 297.4, 76.4, 11, "√"),
            (297.4, 309.8, 74.4, 11, "3𝑉"),
            (291.4, 294.1, 68.7, 5.5, "3"),
            (296.2, 301.7, 87.9, 11, "2"),
            (313.6, 319.8, 81.1, 11, "="),
            (323.0, 342.2, 81.1, 11, "1.71"),
        ],
        [(288.0, 309.7, 76.5), (297.7, 309.7, 63.7)],
    ),
    (  # the 2 is as close to the root as the lower half of a fraction under it
        "r = ((3V)^(1/3))/2 = 1.71",
        [
            (114.1, 119.8, 53.7, 12, "𝑟"),
            (123.4, 130.2, 53.6, 12, "="),
            (136.5, 141.2, 49.9, 8.5, "√"),
            (141.2, 150.8, 49.1, 8.5, "3𝑉"),
            (136.5, 138.7, 44.4, 4.3, "3"),
            (140.4, 144.7, 57.3, 8.5, "2"),
            (154.9, 161.7, 53.6, 12, "="),
            (165.0, 186.0, 53.6, 12, "1.71"),
        ],
        [(134.2, 150.7, 48.7), (141.0, 150.7, 40.5)],
    ),
    (
        "y = (e^(−x^2))/2π",
        [
            (284.9, 291.1, 120.8, 11, "𝑦"),
            (294.3, 302.5, 120.8, 11, "="),
            (305.6, 311.0, 112.4, 11, "𝑒"),
            (311.7, 322.3, 107.6, 8, "−𝑥"),
            (322.6, 326.5, 104.4, 6.5, "2"),
            (309.9, 322.6, 128.2, 11, "2𝜋"),
        ],
        [(305.6, 327.2, 114.9)],
    ),
    (
        "y = e^(−(0.50)^2) = 0.78",
        [
            (244.0, 250.7, 140.9, 12, "𝑦"),
            (254.2, 263.2, 140.9, 12, "="),
            (266.6, 272.5, 140.9, 12, "𝑒"),
            (273.2, 279.4, 135.7, 8.5, "−"),
            (279.4, 282.9, 135.2, 8.5, "("),
            (283.0, 299.5, 135.7, 8.5, "0.50"),
            (299.4, 303.0, 135.2, 8.5, ")"),
            (303.1, 307.2, 132.2, 7, "2"),
            (311.2, 320.2, 140.9, 12, "="),
            (323.6, 346.0, 140.9, 12, "0.78"),
        ],
        [],
    ),
]


@pytest.fixture(scope="session")
def math_font(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A font with the signs of these formulas, each of them a blank, half as wide as high."""
    signs = sorted({sign for _, runs, _ in FORMULAS for run in runs for sign in run[4]})
    names = {ord(sign): f"u{ord(sign):X}" for sign in signs}
    glyphs = [".notdef", *names.values()]
    font = FontBuilder(1000, isTTF=True)
    font.setupGlyphOrder(glyphs)
    font.setupCharacterMap(names)
    font.setupGlyf({glyph: TTGlyphPen(None).glyph() for glyph in glyphs})
    font.setupHorizontalMetrics({glyph: (500, 0) for glyph in glyphs})
    font.setupHorizontalHeader(ascent=778, descent=-222)
    font.setupNameTable({"familyName": "Math", "styleName": "Regular"})
    font.setupOS2()
    font.setupPost()
    path = tmp_path_factory.mktemp("font") / "math.ttf"
    font.save(path)
    return path


@pytest.mark.parametrize(("text", "runs", "bars"), FORMULAS, ids=[text for text, *_ in FORMULAS])
def test_a_formula_is_written_on_one_line(
    pdf: WordPdf, tmp_path: Path, math_font: Path, text: str, runs: list[Run], bars: list[Bar]
) -> None:
    pdf.add_font("Math", fname=math_font)
    bottoms, tops = zip(*((bottom, bottom - size) for _, _, bottom, size, _ in runs), strict=True)
    height = max(bottoms) - min(*tops, *(top for *_, top in bars))
    for down in (0, height):  # the same line twice, as in a calculation for each trial
        for x0, x1, bottom, size, run in runs:
            pdf.set_font("Math", size=size)
            pdf.set_stretching(100 * (x1 - x0) / (0.5 * size * len(run)))
            pdf.text(x0, down + bottom - 0.222 * size, run)
        for x0, x1, top in bars:
            pdf.rect(x0, down + top, x1 - x0, 0.7, style="F")

    assert lines(pdf.read(tmp_path)) == [text, text]


def test_raised_digits_are_an_exponent(pdf: WordPdf, tmp_path: Path) -> None:
    # 10 with a raised -7 is 10^-7. As "10-7" or "105" it is another number.
    pdf.script(60, 100, "The slope is 4.54 × 10", "-7", " V/Hz.", rise=3.3)
    pdf.script(60, 120, "Cells: 1.60 × 10", "5", " per mL", rise=3.3)

    assert lines(pdf.read(tmp_path)) == [
        "The slope is 4.54 × 10^-7 V/Hz.",
        "Cells: 1.60 × 10^5 per mL",
    ]


def test_an_exponent_that_is_no_plain_number_is_in_brackets(pdf: WordPdf, tmp_path: Path) -> None:
    pdf.script(60, 100, "N = 500 e", "-kt", "", rise=3.3)
    pdf.script(60, 120, "I = 5.0 e", "-(0.12)(4.0)", "", rise=3.3)

    assert lines(pdf.read(tmp_path)) == ["N = 500 e^(-kt)", "I = 5.0 e^(-(0.12)(4.0))"]


def test_a_lowered_index_stays_with_its_letter(pdf: WordPdf, tmp_path: Path) -> None:
    pdf.script(60, 100, "The voltage V", "p", " (V) was read twice.", rise=-1.4)

    assert lines(pdf.read(tmp_path)) == ["The voltage Vp (V) was read twice."]


def test_an_exponent_above_an_index_comes_after_it(pdf: WordPdf, tmp_path: Path) -> None:
    # The two stand in one place, and Word may draw either one first.
    for y, scripts in ((100, [("0", -1.4), ("2", 4.5)]), (120, [("2", 4.5), ("0", -1.4)])):
        pdf.text(60, y, "v")
        for text, rise in scripts:
            pdf.script(60 + pdf.get_string_width("v"), y, "", text, "", rise)
        pdf.text(80, y, "= 2gh")

    assert lines(pdf.read(tmp_path)) == ["v0^2 = 2gh", "v0^2 = 2gh"]


def test_small_print_on_the_same_line_is_no_exponent(pdf: WordPdf, tmp_path: Path) -> None:
    pdf.script(60, 100, "Lab 3", "draft 2", "", rise=0)

    assert lines(pdf.read(tmp_path)) == ["Lab 3draft 2"]


@pytest.mark.parametrize("rise", [24, -9])
def test_small_type_on_another_line_is_no_script(pdf: WordPdf, tmp_path: Path, rise: float) -> None:
    pdf.script(60, 100, "Length", "(small)", "", rise)

    assert sorted(lines(pdf.read(tmp_path))) == ["(small)", "Length"]


def test_smaller_type_in_the_next_cell_is_no_exponent(pdf: WordPdf, tmp_path: Path) -> None:
    xs = [60.0, 100.0, 200.0]
    for n in range(2):
        pdf.rule(100 + 14 * n, *xs)
        pdf.row(101 + 14 * n, xs, f"Run {n + 1}")
        pdf.script(105.4, 110 + 14 * n, "", "0.35", "", rise=3)
    pdf.rule(128, *xs)
    for x in xs:
        pdf.border(x, 100, 128)

    assert tables(pdf.read(tmp_path)) == [[["Run 1", "0.35"], ["Run 2", "0.35"]]]


def test_a_letter_over_a_line_is_no_exponent_of_the_one_before(
    pdf: WordPdf, tmp_path: Path
) -> None:
    # This bar is too far from its letters for a fraction.
    pdf.text(60, 100, "T = 2r")
    x = 60 + pdf.get_string_width("T = 2r")
    pdf.text(x, 93.5, "L")
    pdf.rect(x, 101, pdf.get_string_width("L"), 0.7, style="F")
    pdf.text(x, 116, "g")

    assert lines(pdf.read(tmp_path)) == ["L", "T = 2r", "g"]


def test_an_exponent_in_a_table_cell(pdf: WordPdf, tmp_path: Path) -> None:
    xs = [60.0, 200.0, 340.0]
    for y in (100, 114, 128):
        pdf.rule(y, *xs)
    for x in xs:
        pdf.border(x, 100, 128)
    pdf.row(101, xs, "t (h)")
    pdf.script(205.4, 110, "V (cm", "3", ")", rise=3.3)
    pdf.row(115, xs, "2")
    pdf.script(205.4, 124, "1.60 × 10", "5", "", rise=3.3)

    assert tables(pdf.read(tmp_path)) == [[["t (h)", "V (cm^3)"], ["2", "1.60 × 10^5"]]]


def test_a_fraction_in_a_table_cell(pdf: WordPdf, tmp_path: Path) -> None:
    xs = [60.0, 200.0, 340.0]
    for y in (100, 130, 144):
        pdf.rule(y, *xs)
    pdf.row(110, xs, "T (s)")
    pdf.fraction(205.4, 119, "1", "T")
    pdf.text(216, 119, "(1/s)")
    pdf.row(131, xs, "2.0", "0.50")

    assert tables(pdf.read(tmp_path)) == [[["T (s)", "1/T (1/s)"], ["2.0", "0.50"]]]


def test_a_fraction_as_wide_as_its_table_cell(pdf: WordPdf, tmp_path: Path) -> None:
    xs = [60.0, 64.8 + pdf.get_string_width("distance"), 160.0]  # HTML with 3 px at both sides
    for y in (100, 130, 144):
        pdf.rule(y, *xs)
    for x in xs:
        pdf.border(x, 100, 144)
    pdf.fraction(62.4, 119, "distance", "time")
    pdf.text(xs[1] + 2, 119, "v (m/s)")
    pdf.text(62, 140, "2.0")
    pdf.text(xs[1] + 2, 140, "0.50")

    assert tables(pdf.read(tmp_path)) == [[["distance/time", "v (m/s)"], ["2.0", "0.50"]]]


def test_a_root_sign_without_a_bar(pdf: WordPdf, tmp_path: Path, math_font: Path) -> None:
    pdf.add_font("Math", fname=math_font)
    pdf.set_font("Math", size=10)
    pdf.text(60, 100, "=√(2𝑔)")
    pdf.rect(60 + pdf.get_string_width("=√"), 55, 40, 0.7, style="F")

    assert lines(pdf.read(tmp_path)) == ["=√(2g)"]


def test_a_small_digit_on_the_line_below_a_root_is_no_degree(
    pdf: WordPdf, tmp_path: Path, math_font: Path
) -> None:
    pdf.add_font("Math", fname=math_font)
    pdf.set_font("Math", size=10)
    pdf.text(60, 100, "√2𝑔ℎ")
    sign = pdf.get_string_width("√")
    pdf.rect(60 + sign, 90.7, pdf.get_string_width("2𝑔ℎ"), 0.7, style="F")
    pdf.set_font("Math", size=7)
    pdf.text(60.5, 112, "3")

    assert lines(pdf.read(tmp_path)) == ["sqrt(2gh)", "3"]


def test_a_fraction_alone_on_its_line(pdf: WordPdf, tmp_path: Path) -> None:
    pdf.fraction(60, 100, "9.78 - 9.81", "9.81")

    assert lines(pdf.read(tmp_path)) == ["(9.78 - 9.81)/(9.81)"]


@pytest.mark.parametrize(
    ("over", "under", "bar"),
    [
        pytest.param((60, "Data"), (60, "2.45"), (60, 81.1, 101.1), id="underlined by Word"),
        # TeX draws the line below the letters
        pytest.param((60, "Length"), (60, "2.45"), (60, 90.6, 103.1), id="underlined by TeX"),
        pytest.param((60, "Length"), (60, "2.453217"), (60, 90.6, 103.1), id="longer line below"),
        pytest.param((79, "Data"), (80, "2.45"), (60, 120, 103.1), id="wider than both lines"),
        pytest.param((60, "5"), (60, "3"), (62, 63.5, 102.8), id="dot"),
    ],
)
def test_a_line_between_two_texts_is_no_fraction(
    pdf: WordPdf,
    tmp_path: Path,
    over: tuple[float, str],
    under: tuple[float, str],
    bar: tuple[float, float, float],
) -> None:
    x0, x1, top = bar
    pdf.text(over[0], 100, over[1])
    pdf.rect(x0, top, x1 - x0, 0.7, style="F")
    pdf.text(under[0], 112, under[1])

    assert lines(pdf.read(tmp_path)) == [over[1], under[1]]


def test_a_band_between_two_texts_is_no_fraction(pdf: WordPdf, tmp_path: Path) -> None:
    pdf.text(60, 100, "Length")
    pdf.rect(60, 102.6, pdf.get_string_width("Length"), 3, style="F")
    pdf.text(60, 114.5, "Height")

    assert lines(pdf.read(tmp_path)) == ["Length", "Height"]


def test_a_rule_far_from_two_lines_is_no_fraction(pdf: WordPdf, tmp_path: Path) -> None:
    pdf.text(60, 100, "Length")
    pdf.rect(60, 111, pdf.get_string_width("Length"), 0.7, style="F")
    pdf.text(60, 126, "Height")

    assert lines(pdf.read(tmp_path)) == ["Length", "Height"]


def test_the_rules_of_a_tight_table_are_no_fractions(pdf: WordPdf, tmp_path: Path) -> None:
    # HTML leaves 1 px between the text and the border of a cell, and 2 px between two cells.
    columns = [("9.00", "7.49", "6.21"), ("2.19", "2.01", "1.83")]
    for x, column in zip((60.0, 82.5), columns, strict=True):
        for n, text in enumerate(column):
            pdf.text(x + 0.75, 100 + 13 * n, text)
            pdf.rect(x, 103.5 + 13 * n, pdf.get_string_width(text) + 1.5, 0.7, style="F")

    text = "\n".join([*lines(doc := pdf.read(tmp_path)), *(str(t) for t in tables(doc))])

    assert "/" not in text


def test_a_rule_below_a_heading_over_two_columns_is_no_fraction(
    pdf: WordPdf, tmp_path: Path
) -> None:
    pdf.text(60, 100, "Both runs, in seconds")
    width = pdf.get_string_width("Both runs, in seconds")
    pdf.rect(60, 104, width, 0.5, style="F")
    pdf.text(60, 115, "Run 1")
    pdf.text(60 + width - pdf.get_string_width("Run 2"), 115, "Run 2")

    assert lines(pdf.read(tmp_path)) == ["Both runs, in seconds", "Run 1 Run 2"]
