<div align="center">

<img src=".github/assets/lablint-mark.svg" alt="LabLint mark" width="72" height="72" />

# LabLint

**Every number in your lab report, recomputed.**

Checks student physics lab reports against their own raw data, flags calculation and conclusion errors with step-by-step traces, and names the likely mistake behind each number.

[![Live demo](https://img.shields.io/badge/Live%20demo-lablint.vercel.app-E8DCC7?style=flat-square&labelColor=0C0B0A)](https://lablint.vercel.app)
[![Watch the video](https://img.shields.io/badge/Watch_the_video-YouTube-FF7E76?style=flat-square&logo=youtube&logoColor=white&labelColor=0C0B0A)](https://youtu.be/0SW1FVjx8qM)
[![SLAY HACKS 2026](https://img.shields.io/badge/Built%20for-SLAY%20HACKS%202026-262320?style=flat-square&labelColor=0C0B0A)](https://slayy-hacks.devpost.com/)
[![Backend CI](https://github.com/lidxgoesgiri/lablint/actions/workflows/backend.yml/badge.svg)](https://github.com/lidxgoesgiri/lablint/actions/workflows/backend.yml)
[![Frontend CI](https://github.com/lidxgoesgiri/lablint/actions/workflows/frontend.yml/badge.svg)](https://github.com/lidxgoesgiri/lablint/actions/workflows/frontend.yml)
[![Reads reports with Adaption deepseek-v4-flash](https://img.shields.io/badge/Reads_reports_with-Adaption%20deepseek--v4--flash-84C3EF?style=flat-square&labelColor=0C0B0A)](#-benchmark)

**Try it:** [check a report](https://lablint.vercel.app/check) (three one-click samples) · [a finished example](https://lablint.vercel.app/runs/example-pendulum) · [the class dashboard](https://lablint.vercel.app/batches/demo)

</div>

## ✨ Why LabLint

- 🧮 **Lab reports fail silently on small math slips.** Swapping population and sample standard deviation, dropping an exponent during uncertainty propagation, mixing unit prefixes, or rounding finer than uncertainty can flip a conclusion, and verifying every step by hand takes lecturers hours.
- 📐 **Every reported number is recomputed from the report's own raw data.** LabLint checks descriptive statistics, derived formulas, uncertainty propagation, units, rounding, linear fits, percent error, and conclusions, attaching a step-by-step calculation trace to every flag. Profiles for the simple pendulum, Ohm's law, and density sit beside a general physics lab profile for any other formula-based experiment; the test corpus covers nine experiments.
- 🛡️ **The AI reads structure; a deterministic engine issues every verdict.** The LLM extracts measurements, formulas, claims, and conclusion statements. Validators reject any number not written at the cited anchor, the student confirms or edits what was read before math runs, and the same input always yields the same answer.
- 🔎 **Flags identify the likely mistake, with safe fallbacks.** Each mismatch is tested against 12 error fingerprints (such as population vs. sample SD). If extraction fails or daily quota runs out, the student can type values in by hand and still run the checks; when everything matches, LabLint says so.
- 🧾 **Feedback ready to hand back.** Agreement and regression flags come with a chart of the numbers behind them, and the results copy as Markdown for an LMS comment box, download as `.md`, or print as an A4 report with every trace open.
- 👩‍🏫 **Class-wide mistake overview for lecturers.** `/batches/demo` summarizes common checks and error fingerprints with CSV export across one pre-checked batch of 20 synthetic reports (uploading a whole class at once is not part of this version).

![LabLint landing page showing the tagline and an interactive check of the synthetic pendulum report](.github/assets/screenshots/01-landing-hero.png)

## 🧭 How it works

```mermaid
flowchart LR
  A["Upload (DOCX/PDF + optional XLSX/CSV)"] --> B["Ingestion (anchors & tables)"]
  B --> C["LLM reads structure"]
  C --> D["Validators (every number in report)"]
  D --> E["Student confirms or edits"]
  E --> F["Deterministic engine"]
  F --> G["Flags with trace & likely cause"]
```

1. **Upload the report and optional raw data.** Add one DOCX or text-layer PDF plus up to five XLSX or CSV data files, choose a lab profile (simple pendulum, Ohm's law, density, or general physics lab) and model, and confirm that the upload contains no personal data. Without a report at hand, one click loads a synthetic sample: a pendulum report with three planted mistakes, a projectile worksheet for the general lab, or an Ohm's law report without mistakes.

   ![LabLint upload form with the synthetic pendulum sample attached, three one-click sample buttons, and four lab profiles with simple pendulum selected](.github/assets/screenshots/02-upload-form.png)

2. **Review and confirm what was read.** Every extracted quantity, formula, claim, and statement links back to its exact paragraph or table cell. Items rejected by validators are listed separately so the student can edit, restore, or enter values by hand before checking.

   ![LabLint claim review screen highlighting the reported gravity result in the left report panel beside extracted formulas, claims, and statements](.github/assets/screenshots/03-claim-review.png)

3. **Inspect flags, calculation traces, and likely causes.** The engine recomputes every claim without calling an LLM. Expanding a flag reveals the reported vs. expected values, the plain-English explanation, the matched error fingerprint, and the full calculation trace.

   ![LabLint results view with flag B-01 expanded to show reported versus expected uncertainty, fingerprint M-01 for a dropped power factor, and the seven-step calculation trace](.github/assets/screenshots/04-results-trace.png)

   Agreement flags (`G-01`, `G-02`) plot the reported and recomputed values with their uncertainties against the reference value, each with its `z`. Regression flags (`F-01`) plot the table's points, the refit line, and the line the reported slope or intercept draws once its unit is applied. **Copy feedback**, **Download .md**, and **Print / PDF** turn the whole result into Markdown for an LMS comment box or an A4 report with every flag open.

   ![LabLint results view with flag G-01 expanded: a chart of the reported 9.35 ± 0.03 and recomputed 9.35 ± 0.05 m/s² against the dashed reference line at 9.81, z = 15.3 and 9.71, and the Copy feedback, Download .md, and Print / PDF actions above the flags](.github/assets/screenshots/04b-agreement-chart.png)

4. **Confirm clean reports explicitly.** When every recomputed claim matches the report and validators left nothing out, LabLint reports that all numbers check out.

   ![LabLint results view for a clean synthetic Ohm's law report showing the all-numbers-check-out status and zero flags](.github/assets/screenshots/05-all-clear.png)

5. **Scan class-wide error patterns on `/batches/demo`.** Teaching assistants can inspect how often each check and error fingerprint appeared across 20 synthetic pendulum reports, open any report for its trace, and download a formula-safe CSV.

   ![LabLint class dashboard showing 20 synthetic simple pendulum reports, 41 flags, check rates, error fingerprints, and CSV export](.github/assets/screenshots/06-class-dashboard.png)

<details>
<summary>How the demo class dashboard batch is built</summary>

`/batches/demo` displays one batch of 20 synthetic pendulum reports (`bandul-01` to `bandul-20`, listed as `demo_batch` in [`samples/synthetic/manifest.json`](samples/synthetic/manifest.json)). A sample generator wrote them with planted mistakes; no student wrote any of them. Uploading a batch of your own, login, and courses are not part of this version.

The batch is checked ahead of time so opening the dashboard calls neither the API nor a model:

```sh
cd backend && uv run python -m scripts.seed_demo_batch
```

The script ingests each DOCX and runs the engine on its ground-truth claim graph (without LLM extraction; the [Benchmark](#-benchmark) measures extraction), then writes the summary, per-report results, and CSV into `frontend/`. A golden test in `backend/tests/golden/` fails if committed files drift from the script output and cross-checks summary totals directly against flags. In the CSV export, any cell starting with `=`, `+`, `-`, `@`, a tab, or a carriage return gets a leading single quote to neutralize spreadsheet formulas.

</details>

## 🔍 What it checks

LabLint runs 16 deterministic checks across families A through H (there is no C family in the engine).

| Code | Family | Severity | What it checks |
|---|---|---|---|
| `A-01` | Numerical | Error | Recomputes mean, sample SD (`ddof=1`), standard error, and count `n` from raw data columns |
| `A-02` | Numerical | Error / Info | Evaluates a derived quantity from its stated formula and checks it within rounding tolerance |
| `B-01` | Uncertainty | Error / Info | Propagates input uncertainties (quadrature by default) and compares with the reported uncertainty |
| `B-02` | Uncertainty | Warning | Flags a derived result written without an uncertainty when its inputs have uncertainties |
| `D-01` | Units | Error | Checks dimensional consistency between formula inputs or data columns and the reported unit |
| `D-02` | Units | Error | Detects derived values evaluated without converting input unit prefixes (for example cm used as m) |
| `E-01` | Rounding | Warning | Checks uncertainty significant figures against the profile rule (default: 1, or 2 if leading digit is 1) |
| `E-02` | Rounding | Warning | Checks that a reported value is rounded to the same decimal place as its uncertainty |
| `F-01` | Regression | Error | Recomputes OLS or weighted linear fit (slope, intercept, `r²`, and uncertainties) from two data columns |
| `G-01` | Conclusion | Error | Conclusion claims agreement with a reference value, but the compatibility test (`z`-score) disagrees |
| `G-02` | Conclusion | Info | Conclusion claims disagreement with a reference value, but the compatibility test agrees |
| `G-03` | Conclusion | Warning | Conclusion relies on percent error alone without comparing against uncertainty |
| `G-04` | Conclusion | Error | Recomputes percent error against the reference value and checks the reported percentage |
| `H-01` | Data quality | Warning | Flags raw column measurements recorded finer than the lab profile's instrument resolution |
| `H-02` | Data quality | Info | Flags identical multi-column rows inside a data table |
| `H-03` | Data quality | Warning | Flags a mean of whole-number measurements that is mathematically impossible for `n` and precision (GRIM) |

<details>
<summary>Error fingerprints (M-01 to M-12)</summary>

When a reported number disagrees with the recomputed value, the engine tests whether any known mistake reproduces the reported number within rounding tolerance. One match is labeled `likely`, multiple matches `possible`, and none `unclassified`. An `M-06` match downgrades the flag severity to `info`.

| Code | Likely mistake |
|---|---|
| `M-01` | Power factor dropped during uncertainty propagation |
| `M-02` | Absolute uncertainties added for a product or quotient |
| `M-03` | Standard deviation (SD) and standard error (SE) swapped |
| `M-04` | Population (`n`) and sample (`n − 1`) standard deviation swapped |
| `M-05` | Wrong unit prefix (off by a power of 10) |
| `M-06` | Rounding in an intermediate calculation step |
| `M-07` | Relative uncertainty written as absolute uncertainty |
| `M-08` | Percent and fraction swapped (factor of 100) |
| `M-09` | Another propagation convention used (for example linear sum instead of quadrature) |
| `M-10` | Half the data range used as uncertainty |
| `M-11` | Degrees and radians swapped in trigonometric functions |
| `M-12` | Linear regression axes (`x` and `y`) swapped |

</details>

## ⚖️ Pure LLM vs. LabLint

| | Asking a chat model to check the report | LabLint |
|---|---|---|
| **Arithmetic** | Recomputes in generated text and can state a wrong number with confidence | A deterministic engine recomputes every claim in code, with unit conversion; the same input always gives the same flags |
| **Uncertainty** | Rarely propagates it, and shows no way to audit the result | Propagates step by step and shows each step in the trace; the propagation is tested against a Monte Carlo oracle (JCGM 101:2008) |
| **Grounding** | Can quote numbers that are not in the report | Validators drop any extracted number not written at its cited place, and the student confirms what was read before any math runs |
| **Diagnosis** | General advice such as "check your calculation" | 12 error fingerprints test which known mistake reproduces the student's own number, such as `M-01` power factor dropped |

## 📊 Benchmark

Latest run: **14 December 2026**, `deepseek-v4-flash` on Adaption (the live demo's default model) with prompt `v4`. Each report is read by the model and checked by the engine without human confirmation, then the flags are compared with the ground truth.

| Metric | Held-out, DOCX | Held-out, PDF | Varied layouts, DOCX | Varied layouts, PDF |
|---|---|---|---|---|
| Reports scored | 13 of 65 | 13 of 65 | 6 of 6 | 6 of 6 |
| Precision, all checks | 100% (21/21) | 100% (21/21) | 100% (10/10) | 100% (11/11) |
| Recall, all checks | 100% (21/21) | 100% (21/21) | 91% (10/11) | 100% (11/11) |
| Claim F1 | 94% | 94% | 74% | 88% |
| Extraction failed | 0 | 0 | 0 | 0 |
| Reports without planted errors that got no flag | 1 of 1 | 1 of 1 | 1 of 1 | 1 of 1 |

- **Held-out:** reports 05 to 08 of pendulum, Ohm's law, and density plus 1 clean report (13 of 65 synthetic reports, 26 documents). No model read them while a prompt was written.
- **Varied layouts:** the 6 reports in [`samples/varied/`](samples/varied/), six other experiments (spring oscillation, projectile range, thin lens, calorimetry, RC decay, Hooke's law) written by a second generator in six layouts (results first with an appendix, compact worksheet, lab notebook, table-first sheet, two-table analysis, narrative), checked with the general physics lab profile. They were written after prompt `v4`, so no prompt was tuned on them.
- **The one miss:** in the DOCX of `optics-01`, the model tied the percent-error claim to a quantity named `percent_error` instead of `f`, so `G-04` and its fingerprint `M-08` could not run. The PDF of the same report was read correctly.
- **Earlier baseline:** on the same held-out set, `baidu/ernie-5.5-flash-preview:free` on OpenRouter with prompt `v2` (2 to 4 December) also scored 100% precision and 100% recall, with claim F1 of 94% (DOCX) and 95% (PDF).

<details>
<summary>Full per-check and per-fingerprint tables, method, and prompt history</summary>

### Method

- **Corpus:** 65 synthetic reports (pendulum, Ohm's law, and density: 20 each with planted errors, plus 5 without errors) plus 6 varied-layout out-of-distribution synthetic reports in [`samples/varied/`](samples/varied/) covering six additional physics experiments (spring oscillation, projectile range, thin-lens optics, copper calorimetry, RC capacitor decay, and static Hooke's law) under the `General physics lab` profile, described in [`samples/README.md`](samples/README.md). All are synthetic data, not real student reports.
- **Engine baseline:** Checked in CI (`backend/tests/golden/`). On the ground-truth claim graphs, the engine raises the exact expected flags for all 65 synthetic reports and all 6 varied-layout reports.
- **Pipeline measurement (`make bench`):** Runs on a stratified sample in both DOCX and PDF (use `make bench ARGS="--suite varied"` to score the 6 varied-layout reports, or `--suite all` for both). The LLM extracts the claim graph and the engine checks it directly without human confirmation or edits. A flag counts as correct when the ground truth expects the same check on the same line or table. A fingerprint counts only when reported as `likely`.
- **Splits and budget:** The free tier of OpenRouter allows 50 requests/day for the whole account, so `make bench` requests at most 30 extractions/day and caches them. The benchmark set is reports 01 to 12 of each experiment plus the 5 clean reports (41 of 65); reports 13 to 20 are reserved for prompt development. Within the 41 reports, 25 (reports 05 to 12 of each experiment and 1 clean report) were never read by any model before this run.

### Per-check results (held-out 13 of 65 reports, 26 documents, `deepseek-v4-flash`, prompt `v4`)

| Check | DOCX precision | DOCX recall | PDF precision | PDF recall |
|---|---|---|---|---|
| A-02 | 100% (3/3) | 100% (3/3) | 100% (3/3) | 100% (3/3) |
| B-01 | 100% (4/4) | 100% (4/4) | 100% (4/4) | 100% (4/4) |
| B-02 | 100% (2/2) | 100% (2/2) | 100% (2/2) | 100% (2/2) |
| E-01 | 100% (3/3) | 100% (3/3) | 100% (3/3) | 100% (3/3) |
| E-02 | 100% (1/1) | 100% (1/1) | 100% (1/1) | 100% (1/1) |
| F-01 | 100% (5/5) | 100% (5/5) | 100% (5/5) | 100% (5/5) |
| G-02 | 100% (1/1) | 100% (1/1) | 100% (1/1) | 100% (1/1) |
| H-01 | 100% (1/1) | 100% (1/1) | 100% (1/1) | 100% (1/1) |
| H-02 | 100% (1/1) | 100% (1/1) | 100% (1/1) | 100% (1/1) |
| All | 100% (21/21) | 100% (21/21) | 100% (21/21) | 100% (21/21) |

### Per-fingerprint results (held-out 13 of 65 reports, 26 documents, `deepseek-v4-flash`, prompt `v4`)

| Fingerprint | DOCX precision | DOCX recall | PDF precision | PDF recall |
|---|---|---|---|---|
| M-05 | 100% (1/1) | 100% (1/1) | 100% (1/1) | 100% (1/1) |
| M-06 | 100% (2/2) | 100% (2/2) | 100% (2/2) | 100% (2/2) |
| M-07 | 100% (2/2) | 100% (2/2) | 100% (2/2) | 100% (2/2) |
| M-08 | 100% (2/2) | 100% (2/2) | 100% (2/2) | 100% (2/2) |
| M-10 | 100% (2/2) | 100% (2/2) | 100% (2/2) | 100% (2/2) |
| All | 100% (9/9) | 100% (9/9) | 100% (9/9) | 100% (9/9) |

The `ernie-5.5-flash-preview` run with prompt `v2` gave the same per-check and per-fingerprint rows on this set.

### Per-check results (varied layouts, 6 reports, 12 documents, `deepseek-v4-flash`, prompt `v4`)

| Check | DOCX precision | DOCX recall | PDF precision | PDF recall |
|---|---|---|---|---|
| A-01 | 100% (1/1) | 100% (1/1) | 100% (1/1) | 100% (1/1) |
| A-02 | 100% (1/1) | 100% (1/1) | 100% (1/1) | 100% (1/1) |
| B-01 | 100% (2/2) | 100% (2/2) | 100% (2/2) | 100% (2/2) |
| B-02 | 100% (1/1) | 100% (1/1) | 100% (1/1) | 100% (1/1) |
| D-02 | 100% (1/1) | 100% (1/1) | 100% (1/1) | 100% (1/1) |
| E-01 | 100% (1/1) | 100% (1/1) | 100% (1/1) | 100% (1/1) |
| E-02 | 100% (1/1) | 100% (1/1) | 100% (1/1) | 100% (1/1) |
| F-01 | 100% (1/1) | 100% (1/1) | 100% (1/1) | 100% (1/1) |
| G-01 | 100% (1/1) | 100% (1/1) | 100% (1/1) | 100% (1/1) |
| G-04 | n/a | 0% (0/1) | 100% (1/1) | 100% (1/1) |
| All | 100% (10/10) | 91% (10/11) | 100% (11/11) | 100% (11/11) |

### Per-fingerprint results (varied layouts, 6 reports, 12 documents, `deepseek-v4-flash`, prompt `v4`)

| Fingerprint | DOCX precision | DOCX recall | PDF precision | PDF recall |
|---|---|---|---|---|
| M-01 | 100% (1/1) | 100% (1/1) | 100% (1/1) | 100% (1/1) |
| M-02 | 100% (1/1) | 100% (1/1) | 100% (1/1) | 100% (1/1) |
| M-04 | 100% (1/1) | 100% (1/1) | 100% (1/1) | 100% (1/1) |
| M-05 | 100% (1/1) | 100% (1/1) | 100% (1/1) | 100% (1/1) |
| M-08 | n/a | 0% (0/1) | 100% (1/1) | 100% (1/1) |
| M-11 | 100% (1/1) | 100% (1/1) | 100% (1/1) | 100% (1/1) |
| M-12 | 100% (1/1) | 100% (1/1) | 100% (1/1) | 100% (1/1) |
| All | 100% (6/6) | 86% (6/7) | 100% (7/7) | 100% (7/7) |

In each cell the fraction is correct flags over raised flags (precision) or over expected flags (recall). Checks and fingerprints absent from the scored sample have no row.

### Whole benchmark set status

Not measured yet. It adds reports 01 to 04 of each experiment and 4 clean reports to the 25 held-out reports above. Fourteen of those 16 reports (01 to 03 of each experiment and of the clean reports, plus `bandul-04` and `bersih-04`) were read while prompt `v2` was written, so that full table will not be a held-out result.

### How the prompt got here

- **Prompt `v1`** was measured first on reports 01 to 03 of each experiment plus 3 clean reports: **65% precision and 59% recall** across all checks in both formats. It left measured columns without uncertainty, gave SD and SE claims separate names, and read the percent-error line as a conclusion. Prompt `v2` and one validator rule addressed those three issues.
- **Prompt `v2`** was tuned only on reports 13 to 20, which are excluded from all benchmark tables.
- **Prompt `v3`** added explicit handling for data-file decimal points (`d1:`, `d2:` cells) and scientific notation validation; **prompt `v4`** clarifies that linear regression (`slope`, `intercept`, `r2`) belongs only in `claims`, not as prose in `formulas`.
- **Prompt `v4` measured** on 14 December with `deepseek-v4-flash` on Adaption: the same held-out result as `v2`, and the first numbers on reports with other layouts (the varied set above).
- **Live demo default:** The hosted demo defaults to `deepseek-v4-flash` on Adaption with automatic fallback to a configured secondary provider (OpenRouter) when the default model is left selected.
- **Validator check:** The validator rule accepting column uncertainty was checked against the ground-truth claim graphs of all 65 reports without an LLM.
- **Layout caveat:** The 65 synthetic reports come from one generator, so even unseen ones share the layout the prompt was tuned on. The 6 varied-layout reports are the only measurement on other layouts, and they are synthetic too.

</details>

## 🧱 Architecture and stack

| Layer | Stack |
|---|---|
| Frontend | Next.js 16 (`16.4.6`), React 19 (`19.3.0`), Tailwind CSS 4 (`4.3.3`), TanStack Query (`5.108`), GSAP (`3.15`), Motion (`14.14`) |
| Backend | Python 3.12+, FastAPI (`>=0.165`), SQLAlchemy 2, Alembic (`>=1.20`), Pydantic 2 (`>=2.14`), Pint (`>=0.24`), SymPy (`>=1.13`), SciPy (`>=1.14`) |
| Ingestion | `python-docx` (`>=1.1`), `pdfplumber` (`>=0.11`), `openpyxl` (`>=3.1`), `defusedxml` (`>=0.7.1`) |
| LLM | OpenAI-compatible API (`openai` SDK) via Adaption (default `deepseek-v4-flash`) and OpenRouter (secondary provider / fallback) |
| Hosting | Free plans: Vercel (web app), Render Docker (API and in-process run executor), Neon (Postgres) |

**Code boundary:** The check engine (`backend/src/lablint/engine/`) and template explainer (`backend/src/lablint/explain/`) perform no I/O and cannot import `api`, `db`, `services`, `jobs`, `extraction`, `storage`, HTTP clients, or database drivers—enforced in CI by `import-linter`.

| Folder | Contents |
|---|---|
| [`frontend/`](frontend/) | Next.js web app |
| [`backend/`](backend/) | FastAPI API, in-process run executor, and deterministic check engine |
| [`samples/`](samples/) | Synthetic lab reports with ground truth, for demos and benchmarks |
| [`infra/`](infra/) | Docker Compose and environment templates |

<details>
<summary>Deployment setup (free-plan stack)</summary>

1. **Neon.** Create a Postgres project in AWS Singapore (`ap-southeast-1`) and copy its direct connection string.
2. **Render.** Create a Blueprint from [`render.yaml`](render.yaml) and configure `DATABASE_URL`, `LLM_API_KEY`, `LLM_MODELS`, `LLM_BASE_URL`, and `LLM_REASONING_EFFORT` (plus optional secondary provider variables `LLM2_BASE_URL`, `LLM2_API_KEY`, `LLM2_MODELS`, and `LLM2_REASONING_EFFORT`). The upload page lists models from both providers by name, marking the first entry of `LLM_MODELS` as recommended. On an existing service, update these in the Render Environment tab. The container runs Alembic migrations before starting the API.
3. **Vercel.** Import this repository with root directory `frontend` and set `API_ORIGIN` (for `/api/*` rewrites) and `NEXT_PUBLIC_API_ORIGIN` (for direct browser file uploads).
4. **Origin secret.** Set `ORIGIN_SECRET` to the same random value (`openssl rand -hex 32`) on Render and on Vercel, then redeploy both. Vercel sends it with every `/api/*` request it proxies ([`frontend/vercel.json`](frontend/vercel.json)), so the API rate limits those per visitor.
5. **CORS.** Set `FRONTEND_ORIGIN` in [`render.yaml`](render.yaml) to the Vercel URL so only that origin may upload files to the API.
6. **Staying awake.** Render's free plan puts a service to sleep after 15 idle minutes, so on Render the API requests its own `/api/v1/health` every 5 minutes (`KEEP_AWAKE_INTERVAL_S`; `0` lets it sleep). Because `/api/v1/health` never touches Postgres, Neon can still sleep between visits. A month awake takes up to 744 of the 750 free hours of a Render workspace, so suspend any other free service in it.
7. **Live check.** On Render the API has the first model of `LLM_MODELS` read one line every 3 hours, about 8 requests of `LLM_DAILY_QUOTA` a day. `/api/v1/ready` answers 503 while the database or that model does not answer, and the log line `model_check_failed` has the reason. [`live.yml`](.github/workflows/live.yml) asks the deployed site for `/api/v1/ready` every 3 hours, and GitHub mails a failed run to the person who set the schedule. Put your own address in that file.

Verify a deployment by opening `/api/v1/health` and `/api/v1/ready` on both the Render URL and the Vercel URL.

</details>

## 🚀 Quickstart

Requirements: Docker, GNU make, [uv](https://docs.astral.sh/uv/), Node.js 24, and pnpm.

Install dependencies once with `uv sync` in `backend/` and `pnpm install` in `frontend/`. The frontend uses its typed mock API (engine fixtures) unless `NEXT_PUBLIC_API_MOCK=false` (or `API_ORIGIN` is set).

| Command | What it does |
|---|---|
| `make dev` | Starts Postgres, the API (`http://localhost:8000`), and the frontend (`http://localhost:3000`) with Docker Compose |
| `make test` | Runs backend tests (`pytest`) and frontend unit tests (Vitest) |
| `make lint` | Runs Ruff, `mypy`, and `import-linter` for the backend; ESLint and `tsc` for the frontend |
| `make api-types` | Regenerates `frontend/src/lib/api/schema.d.ts` from the running backend's `/openapi.json` |
| `make bench` | Runs the extraction benchmark on synthetic samples (needs `LLM_API_KEY` and `LLM_MODELS` in `backend/.env`) |

Playwright browser tests run with `pnpm test:e2e` in `frontend/` (after `pnpm exec playwright install chromium`). Health endpoints: `GET /api/v1/health` never touches Postgres; `GET /api/v1/ready` checks the database connection and, on Render, tells whether the model answered when it was last asked.

<details>
<summary>Environment variable names</summary>

See [`backend/.env.example`](backend/.env.example), [`frontend/.env.example`](frontend/.env.example), and [`infra/.env.example`](infra/.env.example) for templates. Never commit `.env` files.

- **Backend & LLM:** `DATABASE_URL`, `LOG_LEVEL`, `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODELS`, `LLM_REASONING_EFFORT`, `LLM_DAILY_QUOTA`, `LLM2_BASE_URL`, `LLM2_API_KEY`, `LLM2_MODELS`, `LLM2_REASONING_EFFORT`, `LLM2_DAILY_QUOTA`
- **Backend security & retention:** `SESSION_SECRET`, `UPLOAD_TOKEN_SECRET`, `FRONTEND_ORIGIN`, `STORAGE_DIR`, `FILE_RETENTION_HOURS`, `RUN_RETENTION_DAYS`, `CACHE_RETENTION_DAYS`, `CLEANUP_INTERVAL_S`, `KEEP_AWAKE_INTERVAL_S`, `SUBMISSIONS_PER_HOUR`, `UPLOADS_PER_HOUR`, `RUN_EDITS_PER_HOUR`, `EDGE_LIMIT_FACTOR`, `ORIGIN_SECRET`
- **Frontend:** `API_ORIGIN`, `NEXT_PUBLIC_API_ORIGIN`, `NEXT_PUBLIC_API_MOCK`, and `ORIGIN_SECRET` (read by Vercel's edge, not by the app)

</details>

## 🧪 Tests and CI

CI runs on every push to `main` and every pull request via [`.github/workflows/backend.yml`](.github/workflows/backend.yml) and [`.github/workflows/frontend.yml`](.github/workflows/frontend.yml). CI never calls a real LLM.

- **Backend CI (with Postgres 16):** `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy` (strict mode), `uv run lint-imports`, and `uv run pytest`.
- **Golden suite (`backend/tests/golden/`):** Runs without an LLM to verify that the engine raises exact expected flags across all 65 synthetic reports, 2 showcase reports, and 6 varied-layout reports, every anchor matches source text in DOCX and PDF, sample generation is deterministic, and the seeded demo batch matches `scripts.seed_demo_batch`.
- **Frontend CI:** `pnpm lint` (ESLint), `pnpm typecheck` (`next typegen && tsc --noEmit`), and `pnpm test` (Vitest).
- **Local verification:** Run `make lint`, `make test`, `pnpm test:e2e` (in `frontend/`), or `make bench` (extraction benchmark against a configured LLM provider).

## 🔒 Privacy and safety

- **Hosted LLM disclosure and consent:** Uploaded report text is sent to a hosted AI model at Adaption or OpenRouter, which may store what it receives or use it for training. The upload page asks for reports without personal data and requires a confirmation tick before uploading.
- **Synthetic samples only:** Every report in [`samples/`](samples/) and every example or demo-batch report on the site is synthetic.
- **Access and retention:** There are no user accounts. Each run receives a random 128-bit ID in its URL, so anyone with the link can open it. Uploaded files are deleted within 24 hours. A run's extracted text, claims, and flags are deleted after 90 days, or at once with `DELETE /api/v1/runs/{id}` (the web app has no button for it yet); the model's cached reading of a report goes 90 days after its last use.
- **File limits and refused inputs:** One report per run (DOCX or text-layer PDF, max 30 pages) plus up to five XLSX or CSV data files; 10 MB per file, 25 MB total per run, 10,000 parsed items per file, and a 120-second parse timeout. Scanned PDFs (no OCR), encrypted PDFs, password-protected Office files, macro-enabled files (`.docm`, `.xlsm`, `vbaProject.bin`), zip bombs, and XML with DTDs or entities (`defusedxml`) are refused before parsing.
- **Rate limits:** By default, one IP address can start 20 runs per hour (60 file uploads per hour), and two runs are processed concurrently inside the API process. Requests that the Vercel proxy forwards with the shared `ORIGIN_SECRET` count only against the visitor's own address. Every other request also counts against the address that reaches the API's edge, at 50 times those limits, which caps forged addresses.

## ⚠️ Limitations

- **Input formats and scope:** No OCR, so scanned PDFs and handwriting are refused. Images, charts, and photos inside reports are ignored; Word equation-editor objects are flattened to plain text. A whole class cannot be uploaded at once—`/batches/demo` shows one pre-checked synthetic batch of 20 reports.
- **Checking scope:** LabLint recomputes numbers from the report's own raw data and cannot judge whether the physical measurements themselves are valid. Four lab profiles exist (simple pendulum, Ohm's law, density, and a general physics lab profile for any formula-based experiment; instrument-resolution check `H-01` applies only where a profile specifies resolution). Because the engine only checks extracted and confirmed items—and validators drop ungrounded items, listing them on the confirm screen for manual addition—a report with zero flags is not proof that it has no errors.
- **Language and benchmark scope:** Interface and explanations are English only. The LLM benchmark uses synthetic reports only: 65 from one generator and 6 varied-layout reports from a second one. It says nothing yet about real student reports.
- **Free-plan hosting:** The API keeps itself awake, but Render may restart it at any time and starts it in roughly a minute. If it is asleep, the site wakes it from the visitor's browser and offers a button when Render refuses that. OpenRouter free models allow 50 requests/day account-wide, and LabLint limits itself to 15 requests/minute by default; when daily quota runs out, claims can still be entered by hand.

| External service | Used for |
|---|---|
| OpenRouter, Adaption | Hosted AI models that read report structure |
| Vercel | Web app hosting |
| Render | API and in-process run executor |
| Neon | Postgres database |

All software dependencies are listed in [`backend/pyproject.toml`](backend/pyproject.toml) and [`frontend/package.json`](frontend/package.json).

## 🗺️ Status

The full pipeline is implemented and running in the live demo: document ingestion (DOCX, PDF, XLSX, CSV), LLM extraction with grounding validators, deterministic check engine, runs API, and web app. Four lab profiles are available: simple pendulum, Ohm's law, density, and general physics lab. Agreement and regression flags show a chart, results export as Markdown feedback or a printable A4 report, and the upload page offers three one-click synthetic samples. The class dashboard shows one seeded batch of 20 synthetic reports; custom batch uploads, login, and courses are not part of this version. See [Benchmark](#-benchmark) for what has been measured so far.

## 🙌 Credits

Built by Ida Bagus Giri Krisnabhawa for [SLAY HACKS 2026](https://slayy-hacks.devpost.com/).
