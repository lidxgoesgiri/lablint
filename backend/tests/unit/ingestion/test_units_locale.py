import pytest

from lablint.ingestion.document_model import Locale
from lablint.ingestion.locale_detect import detect_locale, number_style
from lablint.ingestion.units import header_unit


@pytest.mark.parametrize(
    "header, unit",
    [
        ("T (s)", "s"),
        ("L / cm", "cm"),
        ("m [kg]", "kg"),
        ("g (m/s^2)", "m/s^2"),
        ("v / m/s", "m/s"),
        ("Waktu, t (s) ", "s"),
        ("Massa", None),
        ("L/cm", None),
        ("(s)", None),
    ],
)
def test_header_unit(header: str, unit: str | None) -> None:
    assert header_unit(header) == unit


@pytest.mark.parametrize(
    "token, style",
    [
        ("9,81", "id"),
        ("9.81", "en"),
        ("1.250", None),
        ("2,031", None),
        ("1,250", None),
        ("12.500", None),
        ("125.000", None),
        ("0.014", "en"),  # a group of thousands never starts with 0
        ("0,014", "id"),
        ("1234.567", "en"),  # and never follows more than three digits
        ("1234,567", "id"),
        ("1.250.000", "id"),
        ("1,250,000", "en"),
        ("1.250.000,00", "id"),
        ("1,250,000.00", "en"),
        ("29.11.2026", None),
    ],
)
def test_number_style(token: str, style: Locale | None) -> None:
    assert number_style(token) == style


@pytest.mark.parametrize(
    "texts, locale",
    [
        (["g = 9,81 m/s²", "T = 2,031 s"], "id"),
        (["g = 9.81 m/s^2"], "en"),
        (["Total Rp1.250.000,00"], "id"),
        (["2.1 Dasar Teori", "2.2 Metode", "g = 9,62"], "id"),  # section numbers do not vote
        (["1.250", "2,031"], "id"),  # only ambiguous numbers: default
        # Every decimal has three digits: 0.014 is the only one that cannot be an integer.
        (["L = 1.200 m", "T = 2.031 s", "s = 0.014 s", "g = 9.812 m/s^2"], "en"),
        (["L = 1,200 m", "T = 2,031 s", "s = 0,014 s", "g = 9,812 m/s^2"], "id"),
        (["Table 4.1", "s = 0,014 s", "u = 0,002 s"], "id"),  # two decimal commas outvote 4.1
        (["the points (0.5,2) and (1.5,7)"], "en"),  # lists without a space
        ([], "id"),
    ],
)
def test_detect_locale(texts: list[str], locale: Locale) -> None:
    assert detect_locale(texts) == locale
