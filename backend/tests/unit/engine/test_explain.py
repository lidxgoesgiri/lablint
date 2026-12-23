"""Template explanations (PRD 10.8): filled only from the flag, never from an LLM."""

import json
import re

import pytest

from lablint.engine import ClaimGraph, Flag, Profile, run_checks
from lablint.engine.graph import Recomputation
from lablint.engine.profile import LabProfile
from lablint.explain import TEMPLATES, render
from tests.unit.engine.builders import claim, column, const, formula, graph, pendulum, statement

T_COL = [2.031, 2.024, 2.023]
I_COL, V_COL = [0.1, 0.2, 0.3, 0.4, 0.5], [0.52, 0.98, 1.55, 2.03, 2.49]
DENSITY = (const("m", 50.0, "g", 0.2), const("V", 20.0, "cm^3", 0.2), formula("rho", "m/V"))


def _recomputed(value: float, decimals: int, unit: str, expr: str) -> Recomputation:
    return Recomputation(
        label="x",
        value=value,
        decimals=decimals,
        unit=unit,
        expr=expr,
        anchor_id="p-1",
        source_text=f"x = {value} {unit}",
    )


def _wrong_method(value: float, decimals: int, unit: str, expr: str) -> Recomputation:
    return _recomputed(value, decimals, unit, expr).model_copy(update={"method": True})


def _scenarios() -> list[tuple[ClaimGraph, Profile | None]]:
    deg = Profile(angle_unit="deg")
    lab = Profile(lab=LabProfile(resolution={"T": 0.01}))
    ohm = (column("I", I_COL, "A"), column("V", V_COL, "V"))
    g = pendulum
    return [
        (g(claim("g", "value", 9.62, 2, u=0.06, unit="m/s^2")), None),
        (g(claim("g", "value", 9.618, 3, u=0.013, unit="m/s^2", text="g = 9.618 ± 0.013")), None),
        (g(claim("g", "value", 9.62, 2, u=0.12, unit="m/s^2")), None),
        (g(claim("g", "value", 9.62, 2, u=0.04, unit="m/s^2")), None),
        (g(claim("g", "value", 9.6, 1, u=1.1, unit="m/s^2")), None),
        (g(claim("g", "value", 9.71, 2, u=0.11, unit="m/s^2")), None),
        (
            g(
                claim("T", "mean", 2.03, 2, unit="s"),
                claim("g", "value", 9.58, 2, u=0.11, unit="m/s^2"),
            ),
            None,
        ),
        (g(claim("g", "value", 9.62, 2, unit="m/s^2")), None),
        (g(claim("g", "value", 9.62, 2, u=0.11, unit="N")), None),
        (
            pendulum(
                claim("g", "value", 962.0, 0, u=11.0, unit="m/s^2", text="g = 962 ± 11"),
                L=column("L", [100.0], "cm", 0.2),
            ),
            None,
        ),
        (
            g(
                const("g_ref", 9.81, "m/s^2"),
                claim("g", "value", 9.62, 2, u=0.06, unit="m/s^2"),
                statement("disagrees", "g", "g_ref"),
            ),
            None,
        ),
        (
            g(
                const("g_ref", 9.95, "m/s^2"),
                claim("g", "value", 9.62, 2, u=0.11, unit="m/s^2"),
                statement("agrees", "g", "g_ref"),
            ),
            None,
        ),
        (
            graph(
                *DENSITY,
                claim("rho", "value", 2.5, 3, u=0.011, unit="g/cm^3", text="rho = 2.500 ± 0.011"),
            ),
            None,
        ),
        (graph(*DENSITY, claim("rho", "value", 2.5, 1, u=0.3, unit="g/cm^3")), None),
        (
            graph(
                const("theta", 30.0),
                const("l", 2.0),
                formula("y", "l*sin(theta)"),
                claim("y", "value", -1.98, 2),
            ),
            deg,
        ),
        *[
            (graph(column("T", T_COL, "s"), claim("T", stat, v, d, unit="s")), None)
            for stat, v, d in [
                ("mean", 2.031, 3),
                ("sd", 0.0025, 4),
                ("sd", 0.0036, 4),
                ("sd", 0.0040, 4),
                ("mean", 20.26, 2),
                ("n", 4, 0),
            ]
        ],
        (graph(const("x", 9.6184), claim("x", "value", 9.6184, 4, u=0.0532)), None),
        (
            graph(
                const("R", 2700.0), claim("R", "value", 2700.0, 0, u=5.0, text="R = 2,7 × 10^3 ± 5")
            ),
            None,
        ),
        (graph(*ohm, claim("R", "slope", 4.12, 2, u=0.11, unit="ohm", x="I", y="V")), None),
        (graph(*ohm, claim("R", "slope", 4.99, 2, u=0.15, unit="ohm", x="I", y="V")), None),
        (graph(*ohm, claim("R", "slope", 0.200, 3, x="I", y="V")), None),
        (
            graph(
                const("g", 9.62, "m/s^2", 0.5),
                const("g_ref", 9.81, "m/s^2"),
                claim("g", "value", 9.62, 2, unit="m/s^2"),
                claim("g", "percent_error", 0.019, 3, unit="%"),
                statement("percent_error_only", "g"),
            ),
            None,
        ),
        (
            graph(
                const("g", 9.62, "m/s^2"),
                const("g_ref", 9.81, "m/s^2"),
                claim("g", "value", 9.62, 2, unit="m/s^2"),
                claim("g", "percent_error", 1.2, 1, unit="%"),
                statement("agrees", "g", "g_ref"),
            ),
            None,
        ),
        (
            graph(
                const("g_ref", 9.81, "m/s^2"),
                claim("g", "value", 9.62, 2, unit="m/s^2"),
                claim("g", "percent_error", 98.1, 1, unit="%", text="percent error = 98.1 %"),
            ),
            None,
        ),
        (graph(column("T", [2.0312, 2.024], "s")), lab),
        (
            graph(
                column("L", [0.5, 0.5], "m", anchor="tbl"),
                column("T", [1.42, 1.42], "s", anchor="tbl"),
            ),
            None,
        ),
        (graph(column("N", [3, 4, 4]), claim("N", "mean", 3.65, 2)), None),
        (
            graph(
                column("x", [1.0, 2.0, 3.0], "m", anchor="tbl"),
                column("A", [1.0, 4.0, 6.0], "m^2", anchor="tbl"),
                formula("A", "x^2"),
            ),
            None,
        ),
        (
            graph(
                column("V", [1.0, 2.0, 4.0], "V", anchor="tbl"),
                column("I", [0.1, 0.2, 0.5], "A", anchor="tbl"),
                formula("R", "V/I"),
                claim("R", "value", 5.0, 1, unit="ohm"),
            ),
            None,
        ),
        *[
            (ClaimGraph(recomputations=[_recomputed(value, places, unit, expr)]), None)
            for value, places, unit, expr in [
                (739.0, 0, "J", "0.150*4186*(29.6 - 22.0)/(0.0850*(98.0 - 29.6))"),
                (0.20, 2, "mL", "sd([12.4, 13.1, 12.8])"),
                (0.29, 2, "mL", "sd([12.4, 13.1, 12.8])"),
                (0.35, 2, "mL", "sd([12.4, 13.1, 12.9])"),
                (0.0235, 4, "mol", "0.100*23.47/1000"),
                (0.92, 2, "%", "46.0/50.0*100"),
                (4.0, 1, "s", "sd([1.0, 5.0, 9.0, 5.0])"),
                (-1.98, 2, "m", "2.0*sin(30*pi/180)"),
                (23.47, 2, "mL", "mean([24.10, 23.45, 23.50, 23.45])"),
            ]
        ],
        (ClaimGraph(recomputations=[_wrong_method(5.8, 1, "%", "0.5 + 2.5 + 2*2.8")]), None),
        (ClaimGraph(recomputations=[_wrong_method(2070, 0, "rpm", "1810")]), None),
    ]


def _all_flags() -> list[Flag]:
    flags: list[Flag] = []
    for g, profile in _scenarios():
        flags += run_checks(g, profile)
    return flags


FLAGS = _all_flags()


def test_pendulum_explanation_en_and_id() -> None:
    flag = run_checks(pendulum(claim("g", "value", 9.62, 2, u=0.06, unit="m/s^2")))[0]
    assert flag.explanation == (
        "The uncertainty of g you wrote (0.06) does not match the propagated result (0.11). "
        "Your number is reproduced if the power factor 2 on T is dropped. "
        "For T^2, the relative uncertainty is 2 × δT/T."
    )
    assert render(flag, "id") == (
        "Ketidakpastian g yang kamu tulis (0,06) tidak cocok dengan hasil rambatan (0,11). "
        "Angkamu bisa direproduksi kalau faktor pangkat 2 pada T terlewat. "
        "Untuk T^2, ketidakpastian relatifnya adalah 2 × δT/T."
    )


def test_profile_locale_selects_template() -> None:
    flag = run_checks(
        pendulum(claim("g", "value", 9.62, 2, u=0.06, unit="m/s^2")), Profile(locale="id")
    )[0]
    assert flag.explanation is not None
    assert flag.explanation.startswith("Ketidakpastian g")


def test_locales_have_the_same_keys() -> None:
    assert TEMPLATES["en"].keys() == TEMPLATES["id"].keys()
    for group in ("mistakes", "labels"):
        assert TEMPLATES["en"][group].keys() == TEMPLATES["id"][group].keys()


def test_scenarios_cover_every_check_template() -> None:
    keys = {f.explanation_key for f in FLAGS}
    groups = {"mistakes", "labels"}
    template_keys = {k for k in TEMPLATES["en"] if not k.startswith("_")} - groups
    missing = template_keys - keys
    # Templates kept for fingerprints that the scenarios above do not trigger directly.
    assert missing <= {
        "A-01.M-08",
        "A-02.M-05",
        "A-02.M-08",
        "B-01.M-06",
        "B-01.M-08",
        "B-01.M-11",
        "F-01.M-05",
        "F-01.M-08",
        "D-02",
    }, missing
    assert keys <= template_keys | {f.check for f in FLAGS}


@pytest.mark.parametrize("locale", ["en", "id"])
def test_every_flag_renders_completely(locale: str) -> None:
    for flag in FLAGS:
        text = render(flag, locale)
        assert text and "{" not in text and "}" not in text, (flag.explanation_key, text)


@pytest.mark.parametrize("locale", ["en", "id"])
def test_no_explanation_shows_an_internal_name(locale: str) -> None:
    for flag in FLAGS:
        text = render(flag, locale)
        assert not re.search(r"\b[a-z]+_[a-z]", text.replace("_ref", "")), text


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+(?:[.,]\d+)?(?:e[+-]?\d+)?", text))


@pytest.mark.parametrize("locale", ["en", "id"])
def test_explanations_only_quote_numbers_from_the_flag(locale: str) -> None:
    template_digits = _numbers(json.dumps(TEMPLATES[locale], ensure_ascii=False))
    for flag in FLAGS:
        dump = json.dumps(flag.model_dump(exclude={"explanation"}), ensure_ascii=False)
        known = {
            f"{float(n):.6g}" for n in re.findall(r"-?\d+(?:\.\d+)?(?:e[+-]?\d+)?", dump)
        } | _numbers(dump)
        known |= (
            {k.replace(".", ",") for k in known} | {k.lstrip("-") for k in known} | template_digits
        )
        known |= {k.replace(".", ",") for k in known}
        unexplained = _numbers(render(flag, locale)) - known
        assert not unexplained, (flag.explanation_key, unexplained)
