"""Deterministic synthetic lab reports with planted errors and their ground truth (PRD 17.1).

Three experiments (simple pendulum, Ohm's law, density of a cylinder) with 20 reports each, every
one with one to three planted errors, plus 5 reports without any error. Each report is written as
DOCX, PDF, XLSX (data table) and CSV (data table), next to a JSON file holding the correct claim
graph (anchored to the DOCX) and the flags the engine is expected to raise.

The expected flags follow from what was planted and are computed here with plain ``math`` and
``statistics``, not with the engine; ``tests/golden/`` compares the two. Data are re-drawn when a
planted number could also be read as a different mistake, so every label is unambiguous.

The same seed always gives byte-identical files. Run from ``backend/``:

    uv run python scripts/generate_samples.py [--seed 2026] [--out ../samples/synthetic]
"""

import argparse
import csv
import io
import json
import math
import random
import re
import statistics
import zipfile
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal
from itertools import product
from pathlib import Path
from typing import Any

import docx
import openpyxl
from fpdf import FPDF

from lablint.ingestion import read_document

SEED = 2026
OUT = Path(__file__).resolve().parents[2] / "samples" / "synthetic"
FIXED_TIME = datetime(2026, 1, 1, tzinfo=UTC)
LABEL = (
    "SYNTHETIC DATA. This report was generated automatically for testing LabLint, "
    "not a real student report."
)
REPORTS_PER_EXPERIMENT = 20
SUFFIXES = (".docx", ".pdf", ".xlsx", ".csv", ".json")

Json = dict[str, Any]
Fingerprint = tuple[str | None, str] | None  # (code, confidence), None when the check has none
UNCLASSIFIED: Fingerprint = (None, "unclassified")


def likely(code: str) -> Fingerprint:
    return (code, "likely")


# --- numbers as a student writes them --------------------------------------------------------


def rnd(x: float, places: int) -> float:
    return float(Decimal(repr(x)).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP))


def num(x: float, places: int) -> str:
    """Decimal point, as in English reports."""
    value = rnd(x, places)
    return f"{abs(value) if value == 0 else value:.{places}f}"


def parse(text: str) -> float:
    return float(text.replace(",", "."))


def udec(u: float) -> int:
    """Decimals of an uncertainty written with one significant figure, two when it starts with 1."""
    d = Decimal(repr(u))
    e = d.adjusted()
    places = (1 if int(d.scaleb(-e)) == 1 else 0) - e
    if Decimal(repr(rnd(u, places))).adjusted() > e:  # 0,096 rounds up to 0,10
        places = -e
    return places


def near(written: float, computed: float, places: int) -> bool:
    """PRD 10.1: a written number agrees with a computed one within its rounding."""
    return abs(written - computed) <= 0.5 * 10.0**-places + 1e-9 * max(1.0, abs(computed))


def scaled(x: float) -> list[float]:
    return [x * 10.0**k for k in (1, -1, 2, -2, 3, -3, 6, -6)]


def unique(written: float, places: int, own: float, rivals: Iterable[float]) -> bool:
    """The written number matches its own mistake and no other one."""
    return near(written, own, places) and not any(near(written, r, places) for r in rivals)


def half_range(values: list[float]) -> float:
    return (max(values) - min(values)) / 2


# --- report model ----------------------------------------------------------------------------


@dataclass(frozen=True)
class Heading:
    text: str
    level: int = 2


@dataclass(frozen=True)
class Table:
    header: list[str]
    rows: list[list[str]]

    def column(self, index: int) -> list[float]:
        return [parse(row[index]) for row in self.rows]


Block = str | Heading | Table


@dataclass
class Report:
    id: str
    experiment: str
    title: str
    planted: list[str]
    profile: Json = field(default_factory=dict)
    body: list[Block] = field(default_factory=list)
    quantities: list[Json] = field(default_factory=list)
    formulas: list[Json] = field(default_factory=list)
    claims: list[Json] = field(default_factory=list)
    statements: list[Json] = field(default_factory=list)
    expected: list[Json] = field(default_factory=list)

    def add(self, block: Block) -> str:
        """Append a block; the returned key becomes a document anchor once the DOCX is read."""
        self.body.append(block)
        return f"@{len(self.body) - 1}"

    def text(self, key: str) -> str:
        block = self.body[int(key[1:])]
        assert isinstance(block, str)
        return block

    def quantity(self, anchor: str, source: str, **fields: Any) -> None:
        self.quantities.append({**fields, "anchor_id": anchor, "source_text": source})

    def claim(self, anchor: str, **fields: Any) -> None:
        self.claims.append({**fields, "anchor_id": anchor, "source_text": self.text(anchor)})

    def expect(
        self, check: str, severity: str, anchor: str, quantity: str, fp: Fingerprint = None
    ) -> None:
        self.expected.append(
            {
                "check": check,
                "severity": severity,
                "anchor_id": anchor,
                "quantity": quantity,
                "fingerprint": None if fp is None else {"code": fp[0], "confidence": fp[1]},
            }
        )

    def table(self) -> Table:
        return next(b for b in self.body if isinstance(b, Table))


def start(report_id: str, experiment: str, title: str, planted: list[str], n: int) -> Report:
    r = Report(report_id, experiment, title, planted, {"locale": "en"})
    r.add(Heading(title, 1))
    r.add(LABEL)
    r.add(f"Author: Synthetic Student {n:02d} (fictional)")
    return r


def conclusion(r: Report, kind: str, quantity: str, reference: str, ref_label: str) -> str:
    text = {
        "agrees": f"The experimental value of {quantity} agrees with {ref_label} "
        "within uncertainty.",
        "disagrees": f"The experimental value of {quantity} does not agree with {ref_label}.",
        "percent_error_only": "The experiment succeeded because the percent error is small.",
    }[kind]
    anchor = r.add(text)
    r.statements.append(
        {
            "kind": kind,
            "quantity": quantity,
            "reference": None if kind == "percent_error_only" else reference,
            "anchor_id": anchor,
            "source_text": text,
        }
    )
    return anchor


def statement_kind(kinds: list[str], agree: bool) -> str:
    if "G-03" in kinds:
        return "percent_error_only"
    if "G-01" in kinds:
        return "agrees"
    if "G-02" in kinds:
        return "disagrees"
    return "agrees" if agree else "disagrees"


def expect_statement(r: Report, kinds: list[str], anchor: str, quantity: str) -> None:
    for kind, severity in (("G-01", "error"), ("G-02", "info"), ("G-03", "warning")):
        if kind in kinds:
            r.expect(kind, severity, anchor, quantity)


def data_mode(rng: random.Random, kinds: list[str]) -> bool:
    """True when the data agree with the reference (z < 1.5), False when they clearly do not."""
    if "G-01" in kinds:
        return False
    if "G-02" in kinds:
        return True
    return rng.random() < 0.75


def z_ok(value: float, u: float, reference: float, agree: bool) -> bool:
    z = abs(value - reference) / u
    return z < 1.5 if agree else z > 3.5


def propagate(
    f: Callable[[dict[str, float]], float],
    x: dict[str, float],
    u: dict[str, float],
    power: dict[str, float],
) -> dict[str, float]:
    """Uncertainty of a product of powers under each convention and each common mistake."""
    value = f(x)
    rel = {k: abs(power[k]) * u[k] / x[k] for k in x}
    corners = [
        f({k: x[k] + s * u[k] for k, s in zip(x, signs, strict=True)})
        for signs in product((-1, 1), repeat=len(x))
    ]
    quadrature = value * math.hypot(*rel.values())
    return {
        "ok": quadrature,
        "M-01": value * math.hypot(*(u[k] / x[k] for k in x)),
        "M-02": sum(u.values()),
        "M-07": quadrature / value,
        "M-08": 100 * quadrature / value,
        "M-09": value * sum(rel.values()),
        "M-09:max_min": (max(corners) - min(corners)) / 2,
    }


# --- pendulum --------------------------------------------------------------------------------

G_REF = 9.81
PENDULUM = {
    "M-01": ["g_u"],
    "M-02": ["g_u"],
    "M-07": ["g_u"],
    "M-09": ["g_u"],
    "M-10": ["g_u"],
    "E-01": ["g_u"],
    "B-02": ["g_u"],
    "M-06": ["g_val", "T_mean"],
    "E-02": ["g_val", "g_u"],
    "A-02": ["g_val"],
    "D-02": ["g_val", "g_u", "pct", "h"],
    "M-03": ["T_sd"],
    "M-04": ["T_sd"],
    "M-10:sd": ["T_sd"],
    "A-01": ["T_mean"],
    "M-11": ["h"],
    "G-01": ["stmt"],
    "G-02": ["stmt"],
    "G-03": ["stmt"],
    "M-08": ["pct"],
    "H-01": ["data"],
}


def pendulum(rid: str, n_student: int, rng: random.Random, kinds: list[str]) -> Report | None:
    L = rng.choice([0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.1, 1.2])
    uL, theta = 0.002, rng.choice([5, 8, 10, 12, 15])
    n = rng.randint(5, 8)
    agree = data_mode(rng, kinds)
    offset = rng.uniform(-0.06, 0.06) if agree else rng.choice([-1, 1]) * rng.uniform(0.3, 0.5)
    period = 2 * math.pi * math.sqrt(L / (G_REF + offset))
    three = rng.sample(range(n), 2) if "H-01" in kinds else []
    cells = [num(rng.gauss(period, 0.012), 3 if i in three else 2) for i in range(n)]
    if any(cells[i].endswith("0") for i in three):
        return None
    T = [parse(c) for c in cells]
    mean, sd, sd0 = statistics.fmean(T), statistics.stdev(T), statistics.pstdev(T)
    if sd == 0:
        return None
    se = sd / math.sqrt(n)
    uT = rnd(se, udec(se))

    def g_of(x: dict[str, float]) -> float:
        return 4 * math.pi**2 * x["L"] / x["T"] ** 2

    x, u, power = {"L": L, "T": mean}, {"L": uL, "T": uT}, {"L": 1.0, "T": -2.0}
    g = g_of(x)
    us = propagate(g_of, x, u, power)
    ug = us["ok"]
    us["M-10"] = propagate(g_of, x, {"L": uL, "T": half_range(T)}, power)["ok"]
    if not z_ok(g, ug, G_REF, agree):
        return None

    r = start(rid, "bandul", "Physics Lab Report: Simple Pendulum", kinds, n_student)
    r.profile["lab"] = {"resolution": {"T": 0.01}}
    r.add(Heading("A. Experimental Data"))
    if "D-02" in kinds:  # L written in cm and plugged in unconverted
        L_text, L_q = (
            f"String length: L = {num(100 * L, 1)} ± {num(100 * uL, 1)} cm",
            (100 * L, "cm"),
        )
    else:
        L_text, L_q = f"String length: L = {num(L, 3)} ± {num(uL, 3)} m", (L, "m")
    a = r.add(L_text)
    r.quantity(
        a,
        L_text,
        name="L",
        kind="constant",
        unit=L_q[1],
        value=L_q[0],
        uncertainty=uL * (100 if L_q[1] == "cm" else 1),
    )
    theta_text = f"Initial release angle: theta = {theta}°"
    a = r.add(theta_text)
    r.quantity(a, theta_text, name="theta", kind="constant", unit="deg", value=float(theta))
    r.add("The period of one oscillation was measured with a stopwatch of 0.01 s resolution.")
    table = r.add(Table(["No.", "T (s)"], [[str(i + 1), c] for i, c in enumerate(cells)]))
    r.quantity(table, "T (s)", name="T", kind="data_column", unit="s", values=T, uncertainty=uT)
    if "H-01" in kinds:
        r.expect("H-01", "warning", table, "T")

    r.add(Heading("B. Data Analysis"))
    mean_places = 2 if "M-06" in kinds else 3
    mean_written = rnd(mean, mean_places)
    if "A-01" in kinds:
        mean_written = rnd(mean + rng.choice([-1, 1]) * rng.uniform(0.004, 0.009), 3)
        if near(mean_written, mean, 3):
            return None
    a = r.add(f"Mean period: T = {num(mean_written, mean_places)} s")
    r.claim(a, quantity="T", stat="mean", value=mean_written, unit="s", decimals=mean_places)
    if "A-01" in kinds:
        r.expect("A-01", "error", a, "T", UNCLASSIFIED)

    sd_values = {"ok": sd, "M-03": se, "M-04": sd0, "M-10:sd": half_range(T)}
    sd_kind = next((k for k in ("M-03", "M-04", "M-10:sd") if k in kinds), "ok")
    sd_written = rnd(sd_values[sd_kind], 4)
    rivals = [v for k, v in sd_values.items() if k != sd_kind] + scaled(sd)
    if not unique(sd_written, 4, sd_values[sd_kind], rivals):
        return None
    a = r.add(f"Standard deviation: s_T = {num(sd_written, 4)} s")
    r.claim(a, quantity="T", stat="sd", value=sd_written, unit="s", decimals=4)
    if sd_kind != "ok":
        r.expect("A-01", "error", a, "T", likely(sd_kind.split(":")[0]))
    a = r.add(f"Period uncertainty: u_T = s_T/sqrt(n) = {num(uT, udec(se))} s")
    r.claim(a, quantity="T", stat="se", value=uT, unit="s", decimals=udec(se))

    f = r.add("Formula: g = 4·pi²·L/T²")
    r.formulas.append(
        {"target": "g", "expr": "4*pi^2*L/T^2", "anchor_id": f, "source_text": r.text(f)}
    )
    u_kind = next((k for k in ("M-01", "M-02", "M-07", "M-09", "M-10") if k in kinds), "ok")
    u_written: float | None = None
    if "B-02" not in kinds:
        own = us[u_kind]
        u_places = udec(own)
        u_written = rnd(own, u_places)
        rivals = [v for k, v in us.items() if k.split(":")[0] != u_kind] + scaled(ug)
        rivals.append(propagate(g_of, {"L": L, "T": mean_written}, u, power)["ok"])  # M-06
        if u_kind != "ok" and not unique(u_written, u_places, own, rivals):
            return None
    else:
        u_places = udec(ug)
    g_places = u_places
    g_value = g
    if "D-02" in kinds:
        g_value = 4 * math.pi**2 * (100 * L) / mean**2
        if u_written is not None:
            u_places = udec(g_value * ug / g)
            u_written = rnd(g_value * ug / g, u_places)
            g_places = u_places
    elif "A-02" in kinds:
        g_value = 36 * L / mean**2  # pi taken as 3
        if not unique(rnd(g_value, g_places), g_places, g_value, [g, *scaled(g)]):
            return None
    elif "M-06" in kinds:
        g_value = g_of({"L": L, "T": mean_written})
        if not unique(rnd(g_value, g_places), g_places, g_value, [g, *scaled(g)]):
            return None
    if "E-02" in kinds:
        g_places += 2
    u_text = ""
    if u_written is not None:
        u_text = (
            f" ± {num(ug, u_places + 2)}" if "E-01" in kinds else f" ± {num(u_written, u_places)}"
        )
    g_written = rnd(g_value, g_places)
    claim_g = r.add(f"Result: g = {num(g_written, g_places)}{u_text} m/s²")
    u_claim = (rnd(ug, u_places + 2) if "E-01" in kinds else u_written) if u_text else None
    r.claim(
        claim_g,
        quantity="g",
        stat="value",
        value=g_written,
        uncertainty=u_claim,
        unit="m/s^2",
        decimals=g_places,
    )
    for kind, check, severity, fp in (
        ("D-02", "D-02", "error", likely("M-05")),
        ("A-02", "A-02", "error", UNCLASSIFIED),
        ("M-06", "A-02", "info", likely("M-06")),
        ("B-02", "B-02", "warning", None),
        ("E-01", "E-01", "warning", None),
        ("E-02", "E-02", "warning", None),
    ):
        if kind in kinds:
            r.expect(check, severity, claim_g, "g", fp)
    if u_kind != "ok":
        r.expect("B-01", "info" if u_kind == "M-09" else "error", claim_g, "g", likely(u_kind))

    f = r.add("Initial bob height formula: h = L·(1 - cos theta)")
    r.formulas.append(
        {"target": "h", "expr": "L*(1-cos(theta))", "anchor_id": f, "source_text": r.text(f)}
    )
    drop = 1 - math.cos(math.radians(theta))
    h, uh = 100 * L * drop, 100 * uL * drop  # in cm
    if "M-11" in kinds:  # calculator left in radians
        wrong = 1 - math.cos(theta)
        h_own, uh_own = 100 * L * wrong, 100 * uL * wrong
        h_places = udec(uh_own)
        if not unique(rnd(h_own, h_places), h_places, h_own, [h, *scaled(h)]) or not unique(
            rnd(uh_own, h_places), h_places, uh_own, [uh, *scaled(uh), uL, uL / L, 100 * uL / L]
        ):
            return None
    else:
        h_own, uh_own, h_places = h, uh, udec(uh)
    a = r.add(f"Initial bob height: h = {num(h_own, h_places)} ± {num(uh_own, h_places)} cm")
    r.claim(
        a,
        quantity="h",
        stat="value",
        value=rnd(h_own, h_places),
        uncertainty=rnd(uh_own, h_places),
        unit="cm",
        decimals=h_places,
    )
    if "M-11" in kinds:
        r.expect("A-02", "error", a, "h", likely("M-11"))
        r.expect("B-01", "error", a, "h", likely("M-11"))

    ref_text = "Reference value: g_ref = 9.81 m/s²"
    a = r.add(ref_text)
    r.quantity(a, ref_text, name="g_ref", kind="constant", unit="m/s^2", value=G_REF)
    if "D-02" not in kinds and not percent_error(r, rng, kinds, "g", g_written, G_REF, "g_ref"):
        return None

    r.add(Heading("C. Conclusion"))
    a = conclusion(r, statement_kind(kinds, agree), "g", "g_ref", "the reference value")
    expect_statement(r, kinds, a, "g")
    return r


def percent_error(
    r: Report,
    rng: random.Random,
    kinds: list[str],
    quantity: str,
    written: float,
    reference: float,
    ref_name: str,
) -> bool:
    pe = abs(written - reference) / reference * 100
    places, value = 1, rnd(pe, 1)
    if "M-08" in kinds:  # fraction written where a percentage is meant
        places, value = 3, rnd(pe / 100, 3)
        if not unique(value, places, pe / 100, [pe, pe * 100]):
            return False
    a = r.add(f"Percent error relative to {ref_name}: {num(value, places)} %")
    r.claim(a, quantity=quantity, stat="percent_error", value=value, decimals=places)
    if "M-08" in kinds:
        r.expect("G-04", "error", a, quantity, likely("M-08"))
    return True


# --- Ohm's law -------------------------------------------------------------------------------

OHM = {
    "M-12": ["R_val", "R_u"],
    "M-05": ["R_val", "R_u"],
    "F-01:value": ["R_val"],
    "F-01:u": ["R_u"],
    "E-01": ["R_u"],
    "E-02": ["R_val", "R_u"],
    "F-01:b": ["b"],
    "M-08": ["r2"],
    "H-02": ["data"],
}


@dataclass(frozen=True)
class Fit:
    slope: float
    intercept: float
    slope_u: float
    intercept_u: float
    r2: float


def ols(x: list[float], y: list[float]) -> Fit:
    n = len(x)
    mx, my = statistics.fmean(x), statistics.fmean(y)
    sxx = sum((a - mx) ** 2 for a in x)
    syy = sum((b - my) ** 2 for b in y)
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y, strict=True))
    slope = sxy / sxx
    intercept = my - slope * mx
    s2 = sum((b - slope * a - intercept) ** 2 for a, b in zip(x, y, strict=True)) / (n - 2)
    return Fit(
        slope,
        intercept,
        math.sqrt(s2 / sxx),
        math.sqrt(s2 * (1 / n + mx**2 / sxx)),
        sxy**2 / (sxx * syy),
    )


def ohm(rid: str, n_student: int, rng: random.Random, kinds: list[str]) -> Report | None:
    nominal = rng.choice([22, 33, 47, 56, 68, 82, 150, 220])
    resistance = nominal * rng.uniform(0.97, 1.03)
    n = rng.randint(6, 9)
    first, step = rng.choice([5, 10]), rng.choice([5, 10])
    noise = 0.004 * resistance * (first + step * n) / 1000
    rows = []
    for k in range(n):
        current = first + step * k + rng.gauss(0, 0.1)
        rows.append([num(current, 1), num(resistance * current / 1000 + rng.gauss(0, noise), 2)])
    if "H-02" in kinds:
        j = rng.randrange(n)
        rows.insert(j + 1, list(rows[j]))
    elif len({tuple(row) for row in rows}) < len(rows):
        return None
    current_ma = [parse(i) for i, _ in rows]
    volts = [parse(v) for _, v in rows]
    fit, swapped = ols(current_ma, volts), ols(volts, current_ma)
    R, uR = 1000 * fit.slope, 1000 * fit.slope_u

    r = start(rid, "ohm", "Physics Lab Report: Ohm's Law", kinds, n_student)
    r.add(Heading("A. Experimental Data"))
    r.add(f"The resistor under test has a nominal value of {nominal} ohm.")
    table = r.add(
        Table(["No.", "I (mA)", "V (V)"], [[str(k + 1), *row] for k, row in enumerate(rows)])
    )
    r.quantity(table, "I (mA)", name="I", kind="data_column", unit="mA", values=current_ma)
    r.quantity(table, "V (V)", name="V", kind="data_column", unit="V", values=volts)
    if "H-02" in kinds:
        r.expect("H-02", "info", table, "I, V")

    r.add(Heading("B. Data Analysis"))
    r.add("The graph of V against I is fitted with a linear regression V = R·I + b.")
    own, own_u, fp = R, uR, None
    if "M-12" in kinds:  # I regressed on V
        own, own_u, fp = swapped.slope, swapped.slope_u, likely("M-12")
    elif "M-05" in kinds:  # mA used as A
        own, own_u, fp = fit.slope, fit.slope_u, likely("M-05")
    elif "F-01:value" in kinds:  # slope from the two end points
        own, fp = 1000 * (volts[-1] - volts[0]) / (current_ma[-1] - current_ma[0]), UNCLASSIFIED
    if "F-01:u" in kinds:
        own_u, fp = uR * rng.uniform(3, 5), fp or UNCLASSIFIED
    u_places = udec(own_u)
    value_places = u_places + 2 if "E-02" in kinds else u_places
    candidates = [R, swapped.slope, *scaled(R)]
    rivals = [c for c in candidates if not math.isclose(c, own, rel_tol=1e-9)]
    if own != R and not unique(rnd(own, value_places), value_places, own, rivals):
        return None
    if own_u != uR and near(rnd(own_u, u_places), uR, u_places):
        return None
    u_text = num(uR, u_places + 2) if "E-01" in kinds else num(own_u, u_places)
    a = r.add(f"Slope: R = {num(own, value_places)} ± {u_text} ohm")
    r.claim(
        a,
        quantity="R",
        stat="slope",
        x="I",
        y="V",
        value=rnd(own, value_places),
        uncertainty=parse(u_text),
        unit="ohm",
        decimals=value_places,
    )
    if fp is not None:
        r.expect("F-01", "error", a, "R", fp)
    for kind in ("E-01", "E-02"):
        if kind in kinds:
            r.expect(kind, "warning", a, "R")

    b_places = udec(fit.intercept_u)
    b = -fit.intercept if "F-01:b" in kinds else fit.intercept
    if "F-01:b" in kinds and not unique(
        rnd(b, b_places), b_places, b, [fit.intercept, swapped.intercept, *scaled(fit.intercept)]
    ):
        return None
    a = r.add(f"Intercept: b = {num(b, b_places)} ± {num(fit.intercept_u, b_places)} V")
    r.claim(
        a,
        quantity="b",
        stat="intercept",
        x="I",
        y="V",
        value=rnd(b, b_places),
        uncertainty=rnd(fit.intercept_u, b_places),
        unit="V",
        decimals=b_places,
    )
    if "F-01:b" in kinds:
        r.expect("F-01", "error", a, "b", UNCLASSIFIED)

    r2_places, r2 = (2, 100 * fit.r2) if "M-08" in kinds else (4, fit.r2)
    if "M-08" in kinds and not unique(rnd(r2, 2), 2, r2, [fit.r2]):
        return None
    a = r.add(f"Coefficient of determination: R² = {num(r2, r2_places)}")
    r.claim(a, quantity="R", stat="r2", x="I", y="V", value=rnd(r2, r2_places), decimals=r2_places)
    if "M-08" in kinds:
        r.expect("F-01", "error", a, "R", likely("M-08"))

    r.add(Heading("C. Conclusion"))
    r.add("The graph of V against I is a straight line, consistent with Ohm's law.")
    return r


# --- density ---------------------------------------------------------------------------------

RHO_REF = 2.70
DENSITY = {
    "M-01": ["rho_u"],
    "M-02": ["rho_u"],
    "M-07": ["rho_u"],
    "M-09": ["rho_u"],
    "M-10": ["rho_u"],
    "E-01": ["rho_u"],
    "B-02": ["rho_u"],
    "M-06": ["rho_val", "d_mean"],
    "E-02": ["rho_val", "rho_u"],
    "A-02": ["rho_val"],
    "D-01": ["rho_val", "rho_u"],
    "M-05": ["d_mean"],
    "M-03": ["d_se"],
    "M-04": ["d_se"],
    "A-01": ["h_mean"],
    "G-01": ["stmt"],
    "G-02": ["stmt"],
    "G-03": ["stmt"],
    "M-08": ["pct"],
}


def density(rid: str, n_student: int, rng: random.Random, kinds: list[str]) -> Report | None:
    d0, h0, n = rng.uniform(1.8, 3.0), rng.uniform(3.0, 6.0), 5
    agree = data_mode(rng, kinds)
    offset = rng.uniform(-0.004, 0.004) if agree else rng.choice([-1, 1]) * rng.uniform(0.03, 0.05)
    m = rnd((RHO_REF + offset) * math.pi * d0**2 * h0 / 4, 1)
    um = 0.1
    rows = [[num(rng.gauss(d0, 0.004), 3), num(rng.gauss(h0, 0.006), 3)] for _ in range(n)]
    if len({tuple(row) for row in rows}) < n:
        return None
    d, h = [parse(a) for a, _ in rows], [parse(b) for _, b in rows]
    md, mh = statistics.fmean(d), statistics.fmean(h)
    sd_d = statistics.stdev(d)
    se_d, se_h = sd_d / math.sqrt(n), statistics.stdev(h) / math.sqrt(n)
    se_values = {
        "ok": se_d,
        "M-03": sd_d,
        "M-04": statistics.pstdev(d) / math.sqrt(n),
        "M-10": half_range(d),
    }
    se_kind = next((k for k in ("M-03", "M-04") if k in kinds), "ok")
    ud = rnd(se_values[se_kind], 4)
    uh = rnd(se_h, 4)
    if se_kind != "ok" and not unique(
        ud, 4, se_values[se_kind], [v for k, v in se_values.items() if k != se_kind]
    ):
        return None

    def rho_of(x: dict[str, float]) -> float:
        return 4 * x["m"] / (math.pi * x["d"] ** 2 * x["h"])

    x = {"m": m, "d": md, "h": mh}
    u = {"m": um, "d": ud, "h": uh}
    power = {"m": 1.0, "d": -2.0, "h": -1.0}
    rho = rho_of(x)
    us = propagate(rho_of, x, u, power)
    urho = us["ok"]
    us["M-10"] = propagate(rho_of, x, {"m": um, "d": half_range(d), "h": half_range(h)}, power)[
        "ok"
    ]
    if not z_ok(rho, urho, RHO_REF, agree):
        return None

    r = start(
        rid,
        "massa_jenis",
        "Physics Lab Report: Density of an Aluminium Cylinder",
        kinds,
        n_student,
    )
    r.add(Heading("A. Experimental Data"))
    m_text = f"Cylinder mass: m = {num(m, 1)} ± {num(um, 1)} g"
    a = r.add(m_text)
    r.quantity(a, m_text, name="m", kind="constant", unit="g", value=m, uncertainty=um)
    table = r.add(
        Table(["No.", "d (cm)", "h (cm)"], [[str(k + 1), *row] for k, row in enumerate(rows)])
    )
    r.quantity(table, "d (cm)", name="d", kind="data_column", unit="cm", values=d, uncertainty=ud)
    r.quantity(table, "h (cm)", name="h", kind="data_column", unit="cm", values=h, uncertainty=uh)

    r.add(Heading("B. Data Analysis"))
    d_places = 2 if "M-06" in kinds else 3
    d_written = rnd(md, d_places)
    d_shown = d_written
    if "M-05" in kinds:  # millimetres written with a centimetre label
        d_shown = rnd(10 * md, 2)
        if not unique(d_shown, 2, 10 * md, [md, *scaled(md)[1:]]):
            return None
    shown_places = 2 if "M-05" in kinds else d_places
    a = r.add(f"Mean diameter: d = {num(d_shown, shown_places)} cm")
    r.claim(a, quantity="d", stat="mean", value=d_shown, unit="cm", decimals=shown_places)
    if "M-05" in kinds:
        r.expect("A-01", "error", a, "d", likely("M-05"))
    a = r.add(f"Diameter uncertainty: u_d = s_d/sqrt(n) = {num(ud, 4)} cm")
    r.claim(a, quantity="d", stat="se", value=ud, unit="cm", decimals=4)
    if se_kind != "ok":
        r.expect("A-01", "error", a, "d", likely(se_kind))

    h_written = rnd(mh, 3)
    if "A-01" in kinds:
        h_written = rnd(mh + rng.choice([-1, 1]) * rng.uniform(0.004, 0.009), 3)
        if near(h_written, mh, 3):
            return None
    a = r.add(f"Mean height: h = {num(h_written, 3)} cm")
    r.claim(a, quantity="h", stat="mean", value=h_written, unit="cm", decimals=3)
    if "A-01" in kinds:
        r.expect("A-01", "error", a, "h", UNCLASSIFIED)
    a = r.add(f"Height uncertainty: u_h = s_h/sqrt(n) = {num(uh, 4)} cm")
    r.claim(a, quantity="h", stat="se", value=uh, unit="cm", decimals=4)

    f = r.add("Formula: rho = 4·m/(pi·d²·h)")
    r.formulas.append(
        {"target": "rho", "expr": "4*m/(pi*d^2*h)", "anchor_id": f, "source_text": r.text(f)}
    )
    u_kind = next((k for k in ("M-01", "M-02", "M-07", "M-09", "M-10") if k in kinds), "ok")
    u_places = udec(us[u_kind])
    u_written = rnd(us[u_kind], u_places)
    claimed = {"m": m, "d": d_shown / 10 if "M-05" in kinds else d_written, "h": h_written}
    if u_kind != "ok":
        rivals = [v for k, v in us.items() if k.split(":")[0] != u_kind] + scaled(urho)
        rivals.append(propagate(rho_of, claimed, u, power)["ok"])  # M-06
        if not unique(u_written, u_places, us[u_kind], rivals):
            return None
    rho_places = udec(urho) if "B-02" in kinds else u_places
    rho_value = rho
    if "A-02" in kinds:
        rho_value = rho / 4  # diameter used as radius
    elif "M-06" in kinds:
        rho_value = rho_of(claimed)
    if rho_value != rho and not unique(
        rnd(rho_value, rho_places), rho_places, rho_value, [rho, *scaled(rho)]
    ):
        return None
    if "E-02" in kinds:
        rho_places += 2
    rho_written = rnd(rho_value, rho_places)
    unit_text, unit = ("g/cm²", "g/cm^2") if "D-01" in kinds else ("g/cm³", "g/cm^3")
    u_text, u_claim = "", None
    if "B-02" not in kinds:
        u_claim = rnd(urho, u_places + 2) if "E-01" in kinds else u_written
        u_text = f" ± {num(u_claim, u_places + 2 if 'E-01' in kinds else u_places)}"
    claim_rho = r.add(f"Result: rho = {num(rho_written, rho_places)}{u_text} {unit_text}")
    r.claim(
        claim_rho,
        quantity="rho",
        stat="value",
        value=rho_written,
        uncertainty=u_claim,
        unit=unit,
        decimals=rho_places,
    )
    for kind, check, severity, fp in (
        ("D-01", "D-01", "error", None),
        ("A-02", "A-02", "error", UNCLASSIFIED),
        ("M-06", "A-02", "info", likely("M-06")),
        ("B-02", "B-02", "warning", None),
        ("E-01", "E-01", "warning", None),
        ("E-02", "E-02", "warning", None),
    ):
        if kind in kinds:
            r.expect(check, severity, claim_rho, "rho", fp)
    if u_kind != "ok":
        severity = "info" if u_kind == "M-09" else "error"
        r.expect("B-01", severity, claim_rho, "rho", likely(u_kind))

    ref_text = "Aluminium reference value: rho_ref = 2.70 g/cm³"
    a = r.add(ref_text)
    r.quantity(a, ref_text, name="rho_ref", kind="constant", unit="g/cm^3", value=RHO_REF)
    if not percent_error(r, rng, kinds, "rho", rho_written, RHO_REF, "rho_ref"):
        return None

    r.add(Heading("C. Conclusion"))
    a = conclusion(
        r, statement_kind(kinds, agree), "rho", "rho_ref", "the aluminium reference value"
    )
    expect_statement(r, kinds, a, "rho")
    return r


# --- planting plan ---------------------------------------------------------------------------

Builder = Callable[[str, int, random.Random, list[str]], Report | None]
EXPERIMENTS: dict[str, tuple[Builder, dict[str, list[str]]]] = {
    "bandul": (pendulum, PENDULUM),
    "ohm": (ohm, OHM),
    "massa_jenis": (density, DENSITY),
}
CLEAN = ["bandul", "ohm", "massa_jenis", "bandul", "massa_jenis"]
# Showcase reports for the landing page and the demo video: a few striking, easy-to-explain errors.
SHOWCASE = [
    ("demo-bandul", "bandul", ["M-01", "G-01", "M-04"]),
    ("demo-ohm", "ohm", ["M-05", "H-02"]),
]


def plan(rng: random.Random, catalog: dict[str, list[str]], index: int) -> list[str]:
    """Kinds for report ``index``: every kind is primary in some report, plus 0-2 extra ones."""
    names = list(catalog)
    chosen: list[str] = []
    used: list[str] = []

    def fits(kind: str) -> bool:
        return not any(slot in used for slot in catalog[kind])

    for kind in names[index % len(names) :: REPORTS_PER_EXPERIMENT]:
        if fits(kind):
            chosen.append(kind)
            used += catalog[kind]
    extra = rng.choice([0, 1, 1, 2])
    pool = [k for k in names if k not in chosen]
    rng.shuffle(pool)
    for kind in pool:
        if extra == 0:
            break
        if fits(kind):
            chosen.append(kind)
            used += catalog[kind]
            extra -= 1
    return chosen


def build(seed: int, report_id: str, experiment: str, n_student: int, kinds: list[str]) -> Report:
    rng = random.Random(f"{seed}:{report_id}")
    builder = EXPERIMENTS[experiment][0]
    for _ in range(10_000):
        report = builder(report_id, n_student, rng, kinds)
        if report is not None:
            return report
    raise RuntimeError(f"{report_id}: no data satisfy the planted errors {kinds}")


def generate(seed: int = SEED) -> list[Report]:
    reports = []
    for experiment, (_, catalog) in EXPERIMENTS.items():
        rng = random.Random(f"{seed}:{experiment}:plan")
        for i in range(REPORTS_PER_EXPERIMENT):
            kinds = plan(rng, catalog, i)
            reports.append(build(seed, f"{experiment}-{i + 1:02d}", experiment, i + 1, kinds))
    for i, experiment in enumerate(CLEAN):
        reports.append(build(seed, f"bersih-{i + 1:02d}", experiment, 40 + i, []))
    for i, (report_id, experiment, kinds) in enumerate(SHOWCASE):
        reports.append(build(seed, report_id, experiment, 50 + i, kinds))
    return reports


# --- files -----------------------------------------------------------------------------------

_TIMESTAMP = re.compile(rb"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z")


def normalized_zip(data: bytes) -> bytes:
    """Same archive with fixed entry dates and document timestamps, so output is reproducible."""
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as src, zipfile.ZipFile(out, "w") as dst:
        for info in src.infolist():
            content = src.read(info)
            if info.filename == "docProps/core.xml":
                content = _TIMESTAMP.sub(b"2026-01-01T00:00:00Z", content)
            entry = zipfile.ZipInfo(info.filename, date_time=(1980, 1, 1, 0, 0, 0))
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.external_attr = 0o600 << 16
            dst.writestr(entry, content)
    return out.getvalue()


def to_docx(r: Report) -> bytes:
    document = docx.Document()
    props = document.core_properties
    props.author = props.last_modified_by = "LabLint (synthetic data)"
    props.title = r.title
    props.created = props.modified = FIXED_TIME.replace(tzinfo=None)
    props.revision = 1
    for block in r.body:
        if isinstance(block, Heading):
            document.add_heading(block.text, level=block.level)
        elif isinstance(block, Table):
            rows = [block.header, *block.rows]
            table = document.add_table(rows=len(rows), cols=len(block.header))
            table.style = "Table Grid"
            for i, row in enumerate(rows):
                for j, text in enumerate(row):
                    table.cell(i, j).text = text
        else:
            document.add_paragraph(block)
    buffer = io.BytesIO()
    document.save(buffer)
    return normalized_zip(buffer.getvalue())


def to_pdf(r: Report) -> bytes:
    pdf = FPDF(format="A4")
    pdf.set_creation_date(FIXED_TIME)
    pdf.set_compression(False)  # plain streams: identical bytes whatever zlib the machine has
    pdf.set_title(r.title)
    pdf.set_author("LabLint (synthetic data)")
    pdf.add_page()
    for block in r.body:
        if isinstance(block, Heading):
            pdf.set_font("Helvetica", "B", 14 if block.level == 1 else 12)
            pdf.cell(text=block.text, new_x="LMARGIN", new_y="NEXT", h=9)
        elif isinstance(block, Table):
            pdf.set_font("Helvetica", size=11)
            with pdf.table(width=30 * len(block.header), align="LEFT", line_height=6) as table:
                for row in (block.header, *block.rows):
                    cells = table.row()
                    for text in row:
                        cells.cell(text)
            pdf.ln(3)
        else:
            pdf.set_font("Helvetica", size=11)
            pdf.cell(text=block, new_x="LMARGIN", new_y="NEXT", h=7)
    return bytes(pdf.output())


def to_xlsx(r: Report) -> bytes:
    table = r.table()
    workbook = openpyxl.Workbook()
    props = workbook.properties
    props.creator = props.lastModifiedBy = "LabLint (synthetic data)"
    props.title = r.title
    props.created = props.modified = FIXED_TIME.replace(tzinfo=None)
    sheet = workbook.active
    assert sheet is not None
    sheet.title = "Data"
    sheet.append(table.header)
    for row in table.rows:
        sheet.append([int(row[0]), *(parse(text) for text in row[1:])])
        for cell, text in zip(sheet[sheet.max_row][1:], row[1:], strict=True):
            places = len(text.partition(".")[2])
            cell.number_format = "0." + "0" * places if places else "0"
    buffer = io.BytesIO()
    workbook.save(buffer)
    return normalized_zip(buffer.getvalue())


def to_csv(r: Report) -> bytes:
    table = r.table()
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=",", lineterminator="\n")
    writer.writerows([table.header, *table.rows])
    return buffer.getvalue().encode()


def anchors(r: Report, docx_path: Path) -> dict[str, str]:
    """Body keys → element ids of the DOCX as ingestion reads it (contracts.md section 1)."""
    elements = read_document(docx_path, "docx").elements
    assert len(elements) == len(r.body), r.id
    out: dict[str, str] = {}
    for i, (block, el) in enumerate(zip(r.body, elements, strict=True)):
        if isinstance(block, Table):
            assert el.type == "table", (r.id, i, el.id)
        else:
            text = block.text if isinstance(block, Heading) else block
            assert getattr(el, "text", None) == text, (r.id, i, el.id)
        out[f"@{i}"] = el.id
    return out


def truth(r: Report, seed: int, ids: dict[str, str]) -> Json:
    def resolve(items: list[Json]) -> list[Json]:
        return [{**item, "anchor_id": ids[item["anchor_id"]]} for item in items]

    def graph_item(items: list[Json]) -> list[Json]:
        return [{k: v for k, v in item.items() if v is not None} for item in resolve(items)]

    return {
        "id": r.id,
        "experiment": r.experiment,
        "synthetic": True,
        "seed": seed,
        "planted": r.planted,
        "files": {kind: f"{r.id}.{kind}" for kind in ("docx", "pdf", "xlsx", "csv")},
        "profile": r.profile,
        "graph": {
            "version": 1,
            "quantities": graph_item(r.quantities),
            "formulas": graph_item(r.formulas),
            "claims": graph_item(r.claims),
            "statements": graph_item(r.statements),
        },
        "expected_flags": resolve(r.expected),
    }


def dump(data: Any) -> bytes:
    return (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode()


def write(seed: int, out: Path) -> list[Path]:
    """Write every report under ``out``/<folder>/ and a manifest. Returns the written files."""
    for old in out.glob("*/*"):
        if old.suffix in SUFFIXES:
            old.unlink()
    written: list[Path] = []
    manifest = []
    for r in generate(seed):
        folder = out / next((f for f in ("bersih", "demo") if r.id.startswith(f)), r.experiment)
        folder.mkdir(parents=True, exist_ok=True)
        files = {
            ".docx": to_docx(r),
            ".pdf": to_pdf(r),
            ".xlsx": to_xlsx(r),
            ".csv": to_csv(r),
        }
        for suffix, data in files.items():
            (folder / f"{r.id}{suffix}").write_bytes(data)
            written.append(folder / f"{r.id}{suffix}")
        (folder / f"{r.id}.json").write_bytes(
            dump(truth(r, seed, anchors(r, folder / f"{r.id}.docx")))
        )
        written.append(folder / f"{r.id}.json")
        manifest.append(
            {
                "id": r.id,
                "experiment": r.experiment,
                "folder": folder.name,
                "planted": r.planted,
                "expected_flags": len(r.expected),
            }
        )
    demo = [m["id"] for m in manifest if m["experiment"] == "bandul" and m["folder"] == "bandul"]
    (out / "manifest.json").write_bytes(
        dump(
            {
                "seed": seed,
                "synthetic": True,
                "demo_batch": demo,
                "showcase": [report_id for report_id, _, _ in SHOWCASE],
                "reports": manifest,
            }
        )
    )
    written.append(out / "manifest.json")
    return written


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0] if __doc__ else None)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()
    files = write(args.seed, args.out)
    print(f"wrote {len(files)} files to {args.out}")


if __name__ == "__main__":
    main()
