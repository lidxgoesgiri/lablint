"""Deterministic varied-layout synthetic physics reports for out-of-distribution testing.

Unlike ``generate_samples.py`` (which uses one fixed template across pendulum, Ohm's law, and
density), every report here covers a different physics experiment and a distinct document layout
under the ``General physics lab`` profile (``{"locale": "en"}``):

1. ``spring-01``       Hooke's law oscillation; results-first academic layout with appendix table
2. ``projectile-01``   Projectile horizontal range; compact key-value worksheet with bullets
3. ``optics-01``       Thin-lens imaging; chronological lab notebook entries
4. ``calorimetry-01``  Specific heat of copper; table-first summary sheet with mixed unit prefixes
5. ``rc-circuit-01``   RC capacitor decay; two-table data log with repeated trials and linear fit
6. ``clean-varied-01`` Static Hooke's law; narrative report with zero planted errors

Run from ``backend/``:

    uv run python scripts/generate_varied_samples.py [--out ../samples/varied]
"""

import argparse
import math
import statistics
from pathlib import Path
from typing import Any

from scripts import generate_samples as gen
from scripts.generate_samples import Heading, Report, Table, anchors, dump, likely, num, rnd, udec

OUT = Path(__file__).resolve().parents[2] / "samples" / "varied"
SEED = 2026
SUFFIXES = (".docx", ".pdf", ".json")


def _base(
    report_id: str, experiment: str, layout: str, title: str, planted: list[str]
) -> tuple[Report, str]:
    r = Report(report_id, experiment, title, planted, {"locale": "en"})
    return r, layout


def build_spring() -> tuple[Report, str]:
    """Results-first academic summary; raw oscillation table sits in an Appendix at the end."""
    r, layout = _base(
        "spring-01",
        "spring_oscillation",
        "results-first-appendix",
        "Determining Spring Stiffness from Vertical Simple Harmonic Motion",
        ["M-01", "G-01"],
    )
    r.add(Heading(r.title, 1))
    r.add(gen.LABEL)
    r.add("PHYS 102 Lab Report - Synthetic Author A (fictional) - Layout: Academic Summary")

    t_vals = [0.71, 0.73, 0.70, 0.74, 0.72, 0.71, 0.73, 0.72]
    m_val, m_u = 0.2500, 0.0005
    t_mean = statistics.mean(t_vals)
    t_sd = statistics.stdev(t_vals)
    t_se = t_sd / math.sqrt(len(t_vals))

    k_val = 4 * math.pi**2 * m_val / t_mean**2
    k_u_dropped = k_val * math.hypot(m_u / m_val, t_se / t_mean)
    k_u_places = udec(k_u_dropped)
    k_text_val = num(k_val, k_u_places)
    k_text_u = num(k_u_dropped, k_u_places)

    r.add(Heading("Abstract and Key Result"))
    r.add(
        "A calibrated brass mass was suspended from a helical steel spring and timed over eight "
        "oscillations (raw timings appear in Appendix A)."
    )
    a_k = r.add(f"Reported stiffness: k = {k_text_val} ± {k_text_u} N/m")
    r.claim(
        a_k,
        quantity="k",
        stat="value",
        value=rnd(k_val, k_u_places),
        decimals=k_u_places,
        uncertainty=rnd(k_u_dropped, k_u_places),
        unit="N/m",
    )
    r.expect("B-01", "error", a_k, "k", likely("M-01"))

    a_ref = r.add("Manufacturer specification: k_ref = 20.5 N/m")
    r.quantity(a_ref, r.text(a_ref), name="k_ref", kind="constant", unit="N/m", value=20.5)

    a_stmt = r.add(
        "Conclusion: Our measured value of k agrees with the manufacturer specification "
        "within experimental uncertainty."
    )
    r.statements.append(
        {
            "kind": "agrees",
            "quantity": "k",
            "reference": "k_ref",
            "anchor_id": a_stmt,
            "source_text": r.text(a_stmt),
        }
    )
    r.expect("G-01", "error", a_stmt, "k")

    r.add(Heading("Method and Calculations"))
    a_m = r.add(f"Suspended mass measured on digital balance: m = {m_val:.4f} ± {m_u:.4f} kg")
    r.quantity(a_m, r.text(a_m), name="m", kind="constant", unit="kg", value=m_val, uncertainty=m_u)
    a_f = r.add("Governing relation: k = 4*pi^2*m/T^2")
    r.formulas.append(
        {"target": "k", "expr": "4*pi^2*m/T^2", "anchor_id": a_f, "source_text": r.text(a_f)}
    )
    a_tm = r.add(f"Average oscillation period: T = {num(t_mean, 3)} s")
    r.claim(a_tm, quantity="T", stat="mean", value=rnd(t_mean, 3), decimals=3, unit="s")
    a_tsd = r.add(f"Sample standard deviation of period: s_T = {num(t_sd, 4)} s")
    r.claim(a_tsd, quantity="T", stat="sd", value=rnd(t_sd, 4), decimals=4, unit="s")
    a_tse = r.add(f"Standard error of period: u_T = {num(t_se, 4)} s")
    r.claim(a_tse, quantity="T", stat="se", value=rnd(t_se, 4), decimals=4, unit="s")

    r.add(Heading("Appendix A: Raw Timing Log"))
    a_tbl = r.add(
        Table(
            ["Trial", "T (s)"],
            [[str(i + 1), f"{v:.2f}"] for i, v in enumerate(t_vals)],
        )
    )
    r.quantity(
        a_tbl,
        "T (s)",
        name="T",
        kind="data_column",
        unit="s",
        values=t_vals,
        uncertainty=rnd(t_se, 4),
    )
    return r, layout


def build_projectile() -> tuple[Report, str]:
    """Compact key-value lab worksheet; plants M-11 (deg/rad swap) and E-01 (u sig figs)."""
    r, layout = _base(
        "projectile-01",
        "projectile_range",
        "compact-worksheet",
        "Lab Worksheet 4: Horizontal Range of a Launched Steel Ball",
        ["M-11", "E-01", "E-02"],
    )
    r.add(Heading(r.title, 1))
    r.add(gen.LABEL)
    r.add("Course: PHYS 101 | Student: Synthetic Author B (fictional) | Format: Worksheet")

    v0, v0_u = 12.40, 0.10
    theta_deg, theta_u = 35.0, 0.5
    g_val = 9.81

    # True range uses sin(2 * 35 deg) = sin(70 deg); student evaluates sin(2 * 35 rad) instead.
    r_rad_mistake = v0**2 * math.sin(2 * theta_deg) / g_val
    # True uncertainty in R (with angle converted to radians):
    theta_rad = math.radians(theta_deg)
    theta_u_rad = math.radians(theta_u)
    dr_dv = 2 * v0 * math.sin(2 * theta_rad) / g_val
    dr_dt = v0**2 * 2 * math.cos(2 * theta_rad) / g_val
    u_r_true = math.hypot(dr_dv * v0_u, dr_dt * theta_u_rad)
    # Write u_r with 3 significant figures (E-01) so the uncertainty is consistent but over-precise.
    u_places = 3
    u_r_written = rnd(u_r_true, u_places)
    r_written = rnd(r_rad_mistake, u_places)

    r.add(Heading("Input Parameters"))
    r.add(
        Table(
            ["Parameter", "Value", "Unit"],
            [
                ["v0", f"{v0:.2f} ± {v0_u:.2f}", "m/s"],
                ["theta", f"{theta_deg:.1f} ± {theta_u:.1f}", "deg"],
                ["g", f"{g_val:.2f}", "m/s^2"],
            ],
        )
    )
    a_v0 = r.add(f"- Initial launch speed: v0 = {v0:.2f} ± {v0_u:.2f} m/s")
    r.quantity(
        a_v0, r.text(a_v0), name="v0", kind="constant", unit="m/s", value=v0, uncertainty=v0_u
    )
    a_th = r.add(f"- Elevation angle: theta = {theta_deg:.1f} ± {theta_u:.1f} deg")
    r.quantity(
        a_th,
        r.text(a_th),
        name="theta",
        kind="constant",
        unit="deg",
        value=theta_deg,
        uncertainty=theta_u,
    )
    a_g = r.add(f"- Gravitational acceleration: g = {g_val:.2f} m/s^2")
    r.quantity(a_g, r.text(a_g), name="g", kind="constant", unit="m/s^2", value=g_val)

    r.add(Heading("Derived Horizontal Range"))
    a_f = r.add("- Formula used: R = v0^2*sin(2*theta)/g")
    r.formulas.append(
        {
            "target": "R",
            "expr": "v0^2*sin(2*theta)/g",
            "anchor_id": a_f,
            "source_text": r.text(a_f),
        }
    )
    a_r = r.add(f"- Computed range: R = {r_written:.{u_places}f} ± {u_r_written:.{u_places}f} m")
    r.claim(
        a_r,
        quantity="R",
        stat="value",
        value=r_written,
        decimals=u_places,
        uncertainty=u_r_written,
        unit="m",
    )
    r.expect("A-02", "error", a_r, "R", likely("M-11"))
    r.expect("E-01", "warning", a_r, "R")
    r.expect("E-02", "warning", a_r, "R")
    return r, layout


def build_optics() -> tuple[Report, str]:
    """Chronological lab notebook; plants M-02 (added abs uncs) and M-08 (percent/fraction)."""
    r, layout = _base(
        "optics-01",
        "thin_lens_optics",
        "lab-notebook",
        "Lab Notebook: Thin Convex Lens Magnification and Focal Length",
        ["M-02", "M-08"],
    )
    r.add(Heading(r.title, 1))
    r.add(gen.LABEL)
    r.add("Notebook Owner: Synthetic Author C (fictional) - Optics Bench #3")

    d_i, u_di = 36.0, 0.4
    d_o, u_do = 18.0, 0.2
    mag_val = d_i / d_o
    # Mistake M-02: student adds absolute uncertainties (0.4 + 0.2 = 0.6), not quadrature (0.03).
    mag_u_bad = u_di + u_do
    # Focal length f = d_o*d_i/(d_o + d_i) = 12.00 cm; compare against stamped 12.20 cm.
    f_val = d_o * d_i / (d_o + d_i)
    df_do = (d_i / (d_o + d_i)) ** 2
    df_di = (d_o / (d_o + d_i)) ** 2
    f_u = math.hypot(df_do * u_do, df_di * u_di)
    f_u_places = udec(f_u)
    f_ref = 12.20
    pct_true = abs(rnd(f_val, f_u_places) - f_ref) / f_ref * 100.0
    # Mistake M-08: writes fraction (0.016 %) instead of percent (1.6 %).
    pct_bad = pct_true / 100.0

    r.add(Heading("Entry 1 - Bench Measurements"))
    r.add(
        Table(
            ["Quantity", "Measurement", "Unit"],
            [
                ["d_o", f"{d_o:.1f} ± {u_do:.1f}", "cm"],
                ["d_i", f"{d_i:.1f} ± {u_di:.1f}", "cm"],
                ["f_ref", f"{f_ref:.2f}", "cm"],
            ],
        )
    )
    a_do = r.add(f"Object distance from lens center: d_o = {d_o:.1f} ± {u_do:.1f} cm")
    r.quantity(
        a_do, r.text(a_do), name="d_o", kind="constant", unit="cm", value=d_o, uncertainty=u_do
    )
    a_di = r.add(f"Sharp image distance on screen: d_i = {d_i:.1f} ± {u_di:.1f} cm")
    r.quantity(
        a_di, r.text(a_di), name="d_i", kind="constant", unit="cm", value=d_i, uncertainty=u_di
    )

    r.add(Heading("Entry 2 - Lateral Magnification"))
    a_fm = r.add("Magnification equation: M = d_i/d_o")
    r.formulas.append(
        {"target": "M", "expr": "d_i/d_o", "anchor_id": a_fm, "source_text": r.text(a_fm)}
    )
    a_m = r.add(f"Calculated magnification: M = {mag_val:.1f} ± {mag_u_bad:.1f}")
    r.claim(
        a_m,
        quantity="M",
        stat="value",
        value=rnd(mag_val, 1),
        decimals=1,
        uncertainty=rnd(mag_u_bad, 1),
    )
    r.expect("B-01", "error", a_m, "M", likely("M-02"))

    r.add(Heading("Entry 3 - Focal Length Check"))
    a_ff = r.add("Thin-lens focal length: f = d_o*d_i/(d_o + d_i)")
    r.formulas.append(
        {
            "target": "f",
            "expr": "d_o*d_i/(d_o + d_i)",
            "anchor_id": a_ff,
            "source_text": r.text(a_ff),
        }
    )
    a_f = r.add(f"Focal length result: f = {num(f_val, f_u_places)} ± {num(f_u, f_u_places)} cm")
    r.claim(
        a_f,
        quantity="f",
        stat="value",
        value=rnd(f_val, f_u_places),
        decimals=f_u_places,
        uncertainty=rnd(f_u, f_u_places),
        unit="cm",
    )
    a_ref = r.add(f"Lens stamp nominal value: f_ref = {f_ref:.2f} cm")
    r.quantity(a_ref, r.text(a_ref), name="f_ref", kind="constant", unit="cm", value=f_ref)
    a_pct = r.add(f"Percent error against lens stamp: {pct_bad:.3f} %")
    r.claim(
        a_pct,
        quantity="f",
        stat="percent_error",
        value=rnd(pct_bad, 3),
        decimals=3,
        unit="percent",
    )
    r.expect("G-04", "error", a_pct, "f", likely("M-08"))
    return r, layout


def build_calorimetry() -> tuple[Report, str]:
    """Table-first summary sheet; plants D-02 (unconverted prefix g/kJ) and B-02 (missing u)."""
    r, layout = _base(
        "calorimetry-01",
        "calorimetry",
        "table-first-sheet",
        "Calorimetry Data Sheet: Specific Heat Capacity of Copper",
        ["D-02", "B-02"],
    )
    r.add(Heading(r.title, 1))
    r.add(gen.LABEL)
    r.add("Prepared by Synthetic Author D (fictional) - Thermodynamics Module")

    q_kj, q_u = 4.62, 0.05
    m_g, m_u = 300.0, 0.5
    dt_k, dt_u = 40.0, 0.2
    # Student substitutes raw numbers without converting kJ -> J or g -> kg:
    # 4.62 / (300.0 * 40.0) = 0.000385, written as 0.000385 J/(kg*K) instead of 385 J/(kg*K).
    c_raw_unconverted = q_kj / (m_g * dt_k)

    r.add(Heading("Summary of Measured Inputs"))
    r.add(
        Table(
            ["Symbol", "Reading", "Unit"],
            [
                ["Q", f"{q_kj:.2f} ± {q_u:.2f}", "kJ"],
                ["m", f"{m_g:.1f} ± {m_u:.1f}", "g"],
                ["dT", f"{dt_k:.1f} ± {dt_u:.1f}", "K"],
            ],
        )
    )
    a_q = r.add(f"Heat supplied by immersion heater: Q = {q_kj:.2f} ± {q_u:.2f} kJ")
    r.quantity(a_q, r.text(a_q), name="Q", kind="constant", unit="kJ", value=q_kj, uncertainty=q_u)
    a_m = r.add(f"Copper block mass: m = {m_g:.1f} ± {m_u:.1f} g")
    r.quantity(a_m, r.text(a_m), name="m", kind="constant", unit="g", value=m_g, uncertainty=m_u)
    a_dt = r.add(f"Temperature rise: dT = {dt_k:.1f} ± {dt_u:.1f} K")
    r.quantity(
        a_dt, r.text(a_dt), name="dT", kind="constant", unit="K", value=dt_k, uncertainty=dt_u
    )

    r.add(Heading("Specific Heat Calculation"))
    a_f = r.add("Formula: c = Q/(m*dT)")
    r.formulas.append(
        {"target": "c", "expr": "Q/(m*dT)", "anchor_id": a_f, "source_text": r.text(a_f)}
    )
    a_c = r.add(f"Specific heat of copper: c = {c_raw_unconverted:.6f} J/(kg*K)")
    r.claim(
        a_c,
        quantity="c",
        stat="value",
        value=rnd(c_raw_unconverted, 6),
        decimals=6,
        unit="J/(kg*K)",
    )
    r.expect("D-02", "error", a_c, "c", likely("M-05"))

    # Second derived quantity has correct unit conversion (kJ -> J) but omits uncertainty (B-02).
    cap_val = (q_kj * 1000.0) / dt_k
    a_fcap = r.add("Heat capacity formula: C_th = Q/dT")
    r.formulas.append(
        {"target": "C_th", "expr": "Q/dT", "anchor_id": a_fcap, "source_text": r.text(a_fcap)}
    )
    a_cap = r.add(f"Total heat capacity of block: C_th = {cap_val:.1f} J/K")
    r.claim(
        a_cap,
        quantity="C_th",
        stat="value",
        value=rnd(cap_val, 1),
        decimals=1,
        unit="J/K",
    )
    r.expect("B-02", "warning", a_cap, "C_th")
    return r, layout


def build_rc_circuit() -> tuple[Report, str]:
    """Two-table electromagnetism report; plants F-01 (M-12 axes swapped) and A-01 (M-04 ddof=0)."""
    r, layout = _base(
        "rc-circuit-01",
        "rc_circuit",
        "two-table-analysis",
        "RC Discharge Analysis: Supply Stability and Decay Rate",
        ["M-04", "M-12"],
    )
    r.add(Heading(r.title, 1))
    r.add(gen.LABEL)
    r.add("Electronics Lab Group 7 - Synthetic Author E (fictional)")

    v0_readings = [5.01, 4.98, 5.03, 4.99, 5.02, 4.97]
    v0_mean = statistics.mean(v0_readings)
    v0_sd_pop = statistics.pstdev(v0_readings)  # Mistake M-04: ddof=0 instead of ddof=1

    # Linear fit y = ln(V0/V) against t (s); true slope is ~0.25 1/s, swapped slope is ~4.0 s.
    t_s = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0]
    y_ln = [0.24, 0.51, 0.74, 1.02, 1.25, 1.49]
    # Swapped OLS slope (t as y, y_ln as x):
    y_bar = statistics.mean(y_ln)
    t_bar = statistics.mean(t_s)
    slope_swapped = sum((y - y_bar) * (t - t_bar) for t, y in zip(t_s, y_ln, strict=True)) / sum(
        (y - y_bar) ** 2 for y in y_ln
    )

    r.add(Heading("Part 1: Initial Supply Voltage Stability"))
    a_t1 = r.add(
        Table(
            ["Reading", "V0 (V)"],
            [[str(i + 1), f"{v:.2f}"] for i, v in enumerate(v0_readings)],
        )
    )
    r.quantity(a_t1, "V0 (V)", name="V0", kind="data_column", unit="V", values=v0_readings)

    a_vm = r.add(f"Mean supply voltage: V0 = {num(v0_mean, 3)} V")
    r.claim(a_vm, quantity="V0", stat="mean", value=rnd(v0_mean, 3), decimals=3, unit="V")
    a_vsd = r.add(f"Standard deviation of V0: s_V0 = {num(v0_sd_pop, 4)} V")
    r.claim(a_vsd, quantity="V0", stat="sd", value=rnd(v0_sd_pop, 4), decimals=4, unit="V")
    r.expect("A-01", "error", a_vsd, "V0", likely("M-04"))

    r.add(Heading("Part 2: Exponential Decay Linearization"))
    a_t2 = r.add(
        Table(
            ["t (s)", "y"],
            [[f"{t:.1f}", f"{y:.2f}"] for t, y in zip(t_s, y_ln, strict=True)],
        )
    )
    r.quantity(a_t2, "t (s)", name="t", kind="data_column", unit="s", values=t_s)
    r.quantity(a_t2, "y", name="y", kind="data_column", values=y_ln)

    a_sl = r.add(f"Linear fit slope of y against t: slope = {num(slope_swapped, 2)} 1/s")
    r.claim(
        a_sl,
        quantity="y",
        stat="slope",
        value=rnd(slope_swapped, 2),
        decimals=2,
        unit="1/s",
        x="t",
        y="y",
    )
    r.expect("F-01", "error", a_sl, "y", likely("M-12"))
    return r, layout


def build_clean_varied() -> tuple[Report, str]:
    """Clean narrative academic report (static Hooke's law); must produce zero flags."""
    r, layout = _base(
        "clean-varied-01",
        "static_hookes_law",
        "narrative-clean",
        "Static Calibration of a Helical Extension Spring",
        [],
    )
    r.add(Heading(r.title, 1))
    r.add(gen.LABEL)
    r.add("Independent Lab Verification - Synthetic Author F (fictional)")

    x_m = [0.020, 0.041, 0.060, 0.081, 0.100, 0.121]
    f_n = [0.50, 1.00, 1.50, 2.00, 2.50, 3.00]
    x_bar = statistics.mean(x_m)
    f_bar = statistics.mean(f_n)
    sxx = sum((x - x_bar) ** 2 for x in x_m)
    sxy = sum((x - x_bar) * (f - f_bar) for x, f in zip(x_m, f_n, strict=True))
    syy = sum((f - f_bar) ** 2 for f in f_n)
    slope = sxy / sxx
    intercept = f_bar - slope * x_bar
    r2 = sxy**2 / (sxx * syy)
    residuals = [f - (slope * x + intercept) for x, f in zip(x_m, f_n, strict=True)]
    s_res = math.sqrt(sum(e**2 for e in residuals) / (len(x_m) - 2))
    u_slope = s_res / math.sqrt(sxx)
    u_places = udec(u_slope)

    x_max, u_xmax = 0.121, 0.001
    energy = 0.5 * slope * x_max**2
    u_energy = energy * math.hypot(u_slope / slope, 2 * u_xmax / x_max)
    e_places = udec(u_energy)

    r.add(Heading("1. Experimental Procedure and Data"))
    r.add(
        "Six slotted weights were hung in succession and the equilibrium spring extension x was "
        "recorded against applied force F."
    )
    a_tbl = r.add(
        Table(
            ["x (m)", "F (N)"],
            [[f"{x:.3f}", f"{f:.2f}"] for x, f in zip(x_m, f_n, strict=True)],
        )
    )
    r.quantity(a_tbl, "x (m)", name="x", kind="data_column", unit="m", values=x_m)
    r.quantity(a_tbl, "F (N)", name="F", kind="data_column", unit="N", values=f_n)

    r.add(Heading("2. Regression and Stored Elastic Energy"))
    a_sl = r.add(
        f"Fitted spring constant: k = {num(slope, u_places)} ± {num(u_slope, u_places)} N/m"
    )
    r.claim(
        a_sl,
        quantity="k",
        stat="slope",
        value=rnd(slope, u_places),
        decimals=u_places,
        uncertainty=rnd(u_slope, u_places),
        unit="N/m",
        x="x",
        y="F",
    )
    a_r2 = r.add(f"Coefficient of determination: R^2 = {num(r2, 4)}")
    r.claim(a_r2, quantity="k", stat="r2", value=rnd(r2, 4), decimals=4, x="x", y="F")

    a_xm = r.add(f"Maximum measured extension: x_max = {x_max:.3f} ± {u_xmax:.3f} m")
    r.quantity(
        a_xm,
        r.text(a_xm),
        name="x_max",
        kind="constant",
        unit="m",
        value=x_max,
        uncertainty=u_xmax,
    )
    a_fk = r.add("Stored elastic energy formula: E = 0.5*k*x_max^2")
    r.formulas.append(
        {
            "target": "E",
            "expr": "0.5*k*x_max^2",
            "anchor_id": a_fk,
            "source_text": r.text(a_fk),
        }
    )
    # Link k constant equal to slope with u_slope for the derived energy formula
    r.quantity(
        a_sl,
        r.text(a_sl),
        name="k",
        kind="constant",
        unit="N/m",
        value=rnd(slope, u_places),
        uncertainty=rnd(u_slope, u_places),
    )
    a_e = r.add(
        f"Elastic potential energy at full load: "
        f"E = {num(energy, e_places)} ± {num(u_energy, e_places)} J"
    )
    r.claim(
        a_e,
        quantity="E",
        stat="value",
        value=rnd(energy, e_places),
        decimals=e_places,
        uncertainty=rnd(u_energy, e_places),
        unit="J",
    )

    r.add(Heading("3. Verification Against Rated Stiffness"))
    a_ref = r.add("Rated spring stiffness: k_ref = 25.0 N/m")
    r.quantity(a_ref, r.text(a_ref), name="k_ref", kind="constant", unit="N/m", value=25.0)
    a_stmt = r.add(
        "The experimental value of k agrees with the rated stiffness within uncertainty."
    )
    r.statements.append(
        {
            "kind": "agrees",
            "quantity": "k",
            "reference": "k_ref",
            "anchor_id": a_stmt,
            "source_text": r.text(a_stmt),
        }
    )
    return r, layout


def generate() -> list[tuple[Report, str]]:
    return [
        build_spring(),
        build_projectile(),
        build_optics(),
        build_calorimetry(),
        build_rc_circuit(),
        build_clean_varied(),
    ]


def write(out: Path = OUT) -> list[Path]:
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("*"):
        if old.is_file() and old.suffix in SUFFIXES:
            old.unlink()
    written: list[Path] = []
    manifest: list[dict[str, Any]] = []
    for report, layout in generate():
        for suffix, data in ((".docx", gen.to_docx(report)), (".pdf", gen.to_pdf(report))):
            target = out / f"{report.id}{suffix}"
            target.write_bytes(data)
            written.append(target)
        truth_data = gen.truth(report, SEED, anchors(report, out / f"{report.id}.docx"))
        truth_data["layout"] = layout
        truth_data["files"] = {"docx": f"{report.id}.docx", "pdf": f"{report.id}.pdf"}
        truth_path = out / f"{report.id}.json"
        truth_path.write_bytes(dump(truth_data))
        written.append(truth_path)
        manifest.append(
            {
                "id": report.id,
                "experiment": report.experiment,
                "layout": layout,
                "planted": report.planted,
                "expected_flags": len(report.expected),
            }
        )
    manifest_path = out / "manifest.json"
    manifest_path.write_bytes(dump({"seed": SEED, "synthetic": True, "reports": manifest}))
    written.append(manifest_path)
    return written


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0] if __doc__ else None)
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()
    files = write(args.out)
    print(f"wrote {len(files)} files to {args.out}")


if __name__ == "__main__":
    main()
