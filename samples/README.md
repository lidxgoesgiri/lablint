# Samples

Everything in `synthetic/` is **synthetic data**: generated lab reports with fictional authors, made for tests, the benchmark and the demo. None of it is a real student report. Every document also says so in its second paragraph.

Real reports, if any, go in `private/`. That folder is ignored by git, never committed and never sent to an LLM.

## Layout

| Path | Contents |
|---|---|
| `synthetic/bandul/` | 20 simple pendulum reports (g from L and T, initial height h with a cosine) |
| `synthetic/ohm/` | 20 Ohm's law reports (R from a linear fit of V against I) |
| `synthetic/massa_jenis/` | 20 density reports (aluminium cylinder, ρ from m, d and h) |
| `synthetic/bersih/` | 5 reports without any error, to measure false positives |
| `synthetic/demo/` | 2 showcase reports for the landing page and demo video (see below) |
| `synthetic/manifest.json` | Every report with its planted errors, plus the 20-report demo batch |
| `varied/` | 6 varied-layout synthetic reports across 6 additional physics experiments (spring oscillation, projectile range, thin-lens optics, copper calorimetry, RC capacitor decay, static Hooke's law) under the `General physics lab` profile |
| `other_labs/` | 15 ordinary course reports from other labs, such as a titration, an enzyme and a half-life, 3 of them without a mistake (see below) |
| `blind/` | Six sets of reports for the blind tests, with their planted mistakes, what LabLint reported and what the same model answered on its own (see [`blind/README.md`](blind/README.md)) |

Each report comes as `<id>.docx`, `<id>.pdf` (same text), `<id>.xlsx` and `<id>.csv` (the data table), and `<id>.json` with the ground truth:

- `planted`: the errors planted in the report, for example `M-01` or `G-03`.
- `profile`: the course profile to check it with.
- `graph`: the correct claim graph (quantities, formulas, claims and statements), anchored to the element IDs ingestion gives the DOCX.
- `expected_flags`: check, severity, anchor, quantity and fingerprint of every flag the engine must raise.

The planted errors cover fingerprints M-01 to M-12 plus unit (D-01, D-02), significant-figure and rounding (E-01, E-02), missing uncertainty (B-02), conclusion (G-01 to G-04) and data-quality (H-01, H-02) errors. The demo batch is `bandul-01` to `bandul-20`, one class doing the same experiment.

The showcase reports are not part of the benchmark count:

- `demo-bandul`: g = 9,35 ± 0,03 m/s² reported as agreeing with 9,81. The uncertainty drops the factor 2 of T² (M-01), the standard deviation uses n instead of n − 1 (M-04), and the conclusion is wrong even with the correct uncertainty (G-01).
- `demo-ohm`: the slope is reported in V/mA as if it were ohm (M-05), and one row of the table is duplicated (H-02).

The reports in `other_labs/` are fictional too, but written one by one in the style of a course report, and their text does not say that they are test data. Each comes as `<id>.docx` and `<id>.json`:

- `lab`: the lab a student would pick for it.
- `mistakes`: the planted mistakes in words, and `wrong`: the numbers written and the right ones. `follows` lists numbers that are wrong only because of these.
- `readings`: three readings of the report as the extraction model gave them. `backend/tests/golden/test_other_labs.py` runs the validators and the engine on them: every mistake must be found and no other number accused. No model is called.

## Regenerating

From `backend/`:

```sh
uv run python scripts/generate_samples.py
```

The generator is deterministic: the same seed (`--seed`, default 2026) writes byte-identical files. Expected flags come from what was planted, computed with plain Python math, not from the engine. When a planted number could also be read as a different mistake, the generator draws new data, so every label is unambiguous.

`backend/tests/golden/` runs in CI and checks that the engine raises exactly the expected flags, that every anchor points at its source text in the DOCX, that the PDF has the same text, and that the committed files are what the generator writes.

PDFs are drawn with fpdf2 instead of being exported from the DOCX with LibreOffice (PRD 17.1). That keeps them reproducible and lets CI build them without LibreOffice. The tables have ruled borders so pdfplumber finds them.
