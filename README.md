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
[![Reads reports with qwen4-35b-a3b on Adaption](https://img.shields.io/badge/Reads_reports_with-qwen4--35b--a3b%20on%20Adaption-84C3EF?style=flat-square&labelColor=0C0B0A)](#-benchmark)

**Try it:** [check a report](https://lablint.vercel.app/check) (three one-click samples) · [a finished example](https://lablint.vercel.app/runs/example-pendulum) · [the class dashboard](https://lablint.vercel.app/batches/demo)

</div>

## ✨ Why LabLint

- 🧮 **Lab reports fail silently on small math slips.** Swapping population and sample standard deviation, dropping an exponent during uncertainty propagation, mixing unit prefixes, or rounding finer than uncertainty can flip a conclusion, and verifying every step by hand takes lecturers hours.
- 📐 **Every reported number is recomputed from the report's own raw data.** LabLint checks descriptive statistics, derived formulas, uncertainty propagation, units, rounding, linear fits, percent error, and conclusions, attaching a step-by-step calculation trace to every flag. Profiles for the simple pendulum, Ohm's law, and density sit beside a general physics lab profile for any other formula-based experiment; the test corpus covers nine experiments.
- 🛡️ **The model reads, code computes.** The LLM extracts measurements, formulas, claims, and conclusion statements, and writes down which calculation gives each result. It never states a result itself: validators reject any number that is not written in the report, and code does the arithmetic. When a recomputed result differs from the report, the number is hidden and the model has to work it out again, so that a wrong formula of the model does not end up as a mistake of the student.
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
  D --> S["Doubted numbers are hidden and read again"]
  S --> E["Student confirms or edits"]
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

A result can follow neatly from a wrong formula, a wrong row or a wrong unit. For that case the model is asked which calculation belongs to each result. Code does the calculation, and the result is flagged under the codes above only when a second question, in which the number is hidden, leads to the same other value.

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

## ⚖️ The same model with and without LabLint

A chat model can be asked to check a report too, so we measured both: `qwen4-35b-a3b` on its own, and the same model inside LabLint, on the same text. The reports are synthetic, have planted mistakes, and were written without access to the code. Nobody looked at a result before all rounds were done. This is the newest set, of 24 December, with 14 reports and three rounds each:

| | Model alone | LabLint |
|---|---|---|
| Planted mistakes found, of 14 | 5, 6, 7 | 10, 6, 9 |
| Right numbers called wrong | 4, 18, 10 | 1, 0, 1 |
| Reports without a mistake that were told a number is wrong, of 5 | 1, 4, 1 | 1, 0, 1 |

One set is a small sample. Over all six sets and three rounds each, LabLint found 142 of 234 planted mistakes and the model alone 141, while LabLint called 46 right numbers wrong and the model alone 216. So LabLint finds about as many mistakes as the same model without it, and far more of what it reports is true.

All six sets, with every report, every answer and the scoring rules, are in [`samples/blind/`](samples/blind/), and any of the reports can be uploaded to the [live demo](https://lablint.vercel.app/check).

What the engine adds beyond the count:

- **The same input gives the same flags.** The model only reads and names formulas. The arithmetic, the unit conversion and the verdict are code.
- **Every flag can be audited.** It shows the numbers taken from the report, the formula and each step. The propagation of uncertainties is tested against a Monte Carlo oracle (JCGM 101:2008).
- **Numbers cannot be made up.** A validator drops any number that is not written at its cited place, and the student confirms what was read before the checks run.
- **A flag names the likely mistake.** 12 error fingerprints test which known mistake reproduces the student's own number, such as `M-01` power factor dropped.

## 📊 Benchmark

### Blind tests

Each set is an honest measurement only once: its misses were used to improve the next version. The three numbers in a cell are three rounds.

| Set | Reports | Mistakes found: LabLint | Mistakes found: model alone | Right numbers called wrong: LabLint | Right numbers called wrong: model alone |
|---|---|---|---|---|---|
| 1 (22 December) | 12 | 9, 8, 8 of 12 | 7, 7, 5 of 12 | 0, 6, 1 | 24, 17, 14 |
| 2 (22 December) | 12 | 8, 9, 8 of 12 | 9, 10, 7 of 12 | 7, 9, 7 | 8, 18, 19 |
| 3 (23 December) | 12 | 4, 4, 5 of 12 | 7, 9, 8 of 12 | 0, 0, 0 | 3, 10, 4 |
| 4 (24 December) | 14 | 11, 10, 10 of 14 | 11, 10, 10 of 14 | 5, 1, 0 | 13, 4, 15 |
| 5 (24 December) | 14 | 8, 8, 7 of 14 | 8, 7, 8 of 14 | 3, 3, 2 | 16, 14, 5 |
| 6 (24 December) | 14 | 10, 6, 9 of 14 | 5, 6, 7 of 14 | 1, 0, 1 | 4, 18, 10 |

Set 3 showed the largest gap: LabLint recomputed what the student had written, so a wrong formula that was worked out neatly passed the check. Since then the model is also asked which formula belongs to a result.

### Synthetic suite for the built-in labs

Reports 13 to 20 of the pendulum, Ohm's law and density sets (24 reports with planted mistakes), read by the version that is online now and checked without a person confirming what was read:

| | DOCX | PDF |
|---|---|---|
| Correct flags among all flags raised | 48 of 48 | 48 of 48 |
| Expected flags that were raised | 48 of 48 | 48 of 48 |
| Named mistakes that were right | 22 of 22 | 22 of 22 |
| Claims read as in the ground truth (F1) | 93% | 93% |

These reports come from the same generator as the ones used during development, and they are run again after every change. So this shows that the checks hold for the built-in labs, and says nothing about other layouts.

<details>
<summary>Per-check and per-fingerprint tables, method</summary>

### Method

- **Blind sets:** six sets of `.docx` reports from physics, chemistry, biology, geology, soil science, engineering and food labs, in English and Indonesian, with the scoring rules in [`samples/blind/README.md`](samples/blind/README.md). The model alone gets one request per report, LabLint sends three or four.
- **Synthetic suite:** 65 reports (pendulum, Ohm's law and density with 20 each, plus 5 without a mistake) and 6 reports of other experiments in other layouts ([`samples/varied/`](samples/varied/)). `make bench` sends a sample to the configured model, runs the engine on what was read, and compares the flags with the ground truth. A flag counts as correct when the ground truth expects the same check on the same line or table. A fingerprint counts only when it is reported as `likely`.
- **Engine baseline:** checked in CI (`backend/tests/golden/`). On the ground-truth claim graphs the engine raises exactly the expected flags for all 65 synthetic reports and all 6 reports with other layouts.

| Check | DOCX precision | DOCX recall | PDF precision | PDF recall |
|---|---|---|---|---|
| A-01 | 100% (11/11) | 100% (11/11) | 100% (11/11) | 100% (11/11) |
| A-02 | 100% (4/4) | 100% (4/4) | 100% (4/4) | 100% (4/4) |
| B-01 | 100% (7/7) | 100% (7/7) | 100% (7/7) | 100% (7/7) |
| D-01 | 100% (1/1) | 100% (1/1) | 100% (1/1) | 100% (1/1) |
| E-01 | 100% (2/2) | 100% (2/2) | 100% (2/2) | 100% (2/2) |
| E-02 | 100% (2/2) | 100% (2/2) | 100% (2/2) | 100% (2/2) |
| F-01 | 100% (7/7) | 100% (7/7) | 100% (7/7) | 100% (7/7) |
| G-01 | 100% (3/3) | 100% (3/3) | 100% (3/3) | 100% (3/3) |
| G-02 | 100% (3/3) | 100% (3/3) | 100% (3/3) | 100% (3/3) |
| G-03 | 100% (3/3) | 100% (3/3) | 100% (3/3) | 100% (3/3) |
| G-04 | 100% (3/3) | 100% (3/3) | 100% (3/3) | 100% (3/3) |
| H-02 | 100% (2/2) | 100% (2/2) | 100% (2/2) | 100% (2/2) |
| All | 100% (48/48) | 100% (48/48) | 100% (48/48) | 100% (48/48) |

| Fingerprint | DOCX precision | DOCX recall | PDF precision | PDF recall |
|---|---|---|---|---|
| M-01 | 100% (2/2) | 100% (2/2) | 100% (2/2) | 100% (2/2) |
| M-02 | 100% (1/1) | 100% (1/1) | 100% (1/1) | 100% (1/1) |
| M-03 | 100% (1/1) | 100% (1/1) | 100% (1/1) | 100% (1/1) |
| M-04 | 100% (4/4) | 100% (4/4) | 100% (4/4) | 100% (4/4) |
| M-05 | 100% (2/2) | 100% (2/2) | 100% (2/2) | 100% (2/2) |
| M-07 | 100% (1/1) | 100% (1/1) | 100% (1/1) | 100% (1/1) |
| M-08 | 100% (4/4) | 100% (4/4) | 100% (4/4) | 100% (4/4) |
| M-09 | 100% (1/1) | 100% (1/1) | 100% (1/1) | 100% (1/1) |
| M-10 | 100% (3/3) | 100% (3/3) | 100% (3/3) | 100% (3/3) |
| M-11 | 100% (2/2) | 100% (2/2) | 100% (2/2) | 100% (2/2) |
| M-12 | 100% (1/1) | 100% (1/1) | 100% (1/1) | 100% (1/1) |
| All | 100% (22/22) | 100% (22/22) | 100% (22/22) | 100% (22/22) |

In each cell the fraction is correct flags over raised flags (precision) or over expected flags (recall). Checks and fingerprints that these reports do not contain have no row.

</details>

## 🧱 Architecture and stack

| Layer | Stack |
|---|---|
| Frontend | Next.js 16 (`16.4.6`), React 19 (`19.3.0`), Tailwind CSS 4 (`4.3.3`), TanStack Query (`5.108`), GSAP (`3.15`), Motion (`14.14`) |
| Backend | Python 3.12+, FastAPI (`>=0.165`), SQLAlchemy 2, Alembic (`>=1.20`), Pydantic 2 (`>=2.14`), Pint (`>=0.24`), SymPy (`>=1.13`), SciPy (`>=1.14`) |
| Ingestion | `python-docx` (`>=1.1`), `pdfplumber` (`>=0.11`), `openpyxl` (`>=3.1`), `defusedxml` (`>=0.7.1`) |
| LLM | OpenAI-compatible API (`openai` SDK). The live demo uses `qwen4-35b-a3b` on Adaption, with two more models to pick from or fall back to; a second provider such as OpenRouter is optional |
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

- **Hosted LLM disclosure and consent:** Uploaded report text is sent to a hosted AI model at Adaption (or at the second provider, if one is configured), which may store what it receives or use it for training. The upload page asks for reports without personal data and requires a confirmation tick before uploading.
- **Synthetic samples only:** Every report in [`samples/`](samples/) and every example or demo-batch report on the site is synthetic.
- **Access and retention:** There are no user accounts. Each run receives a random 128-bit ID in its URL, so anyone with the link can open it. Uploaded files are deleted within 24 hours. A run's extracted text, claims, and flags are deleted after 90 days, or at once with `DELETE /api/v1/runs/{id}` (the web app has no button for it yet); the model's cached reading of a report goes 90 days after its last use.
- **File limits and refused inputs:** One report per run (DOCX or text-layer PDF, max 30 pages) plus up to five XLSX or CSV data files; 10 MB per file, 25 MB total per run, 10,000 parsed items per file, and a 120-second parse timeout. Scanned PDFs (no OCR), encrypted PDFs, password-protected Office files, macro-enabled files (`.docm`, `.xlsm`, `vbaProject.bin`), zip bombs, and XML with DTDs or entities (`defusedxml`) are refused before parsing.
- **Rate limits:** By default, one IP address can start 20 runs per hour (60 file uploads per hour), and the API process reads two reports at a time. Requests that the Vercel proxy forwards with the shared `ORIGIN_SECRET` count only against the visitor's own address. Every other request also counts against the address that reaches the API's edge, at 50 times those limits, which caps forged addresses.

## ⚠️ Limitations

- **Input formats and scope:** PDFs exported from Word, printed from a browser or written in LaTeX are read; on pages with two narrow columns a result can still be lost. No OCR, so scanned PDFs and handwriting are refused. Images, charts, and photos inside reports are ignored; Word equation-editor objects are flattened to plain text. A whole class cannot be uploaded at once—`/batches/demo` shows one pre-checked synthetic batch of 20 reports.
- **Checking scope:** LabLint recomputes numbers from the report's own raw data and cannot judge whether the physical measurements themselves are valid. Four lab profiles exist (simple pendulum, Ohm's law, density, and a general physics lab profile for any formula-based experiment; instrument-resolution check `H-01` applies only where a profile specifies resolution). Because the engine only checks extracted and confirmed items—and validators drop ungrounded items, listing them on the confirm screen for manual addition—a report with zero flags is not proof that it has no errors.
- **Language and benchmark scope:** Interface and explanations are English only; reports may be in English or Indonesian. Every report in the benchmark is synthetic, and the blind sets are Word files only. The numbers say nothing yet about real student reports.
- **Free-plan hosting:** The API keeps itself awake, but Render may restart it at any time and starts it in roughly a minute. If it is asleep, the site wakes it from the visitor's browser and offers a button when Render refuses that. A report takes three or four model requests. LabLint sends at most 12 a minute and stops at a daily limit (`LLM_DAILY_QUOTA`); after that, claims can still be entered by hand.

| External service | Used for |
|---|---|
| Adaption (OpenRouter as an option) | Hosted AI models that read the reports |
| Vercel | Web app hosting |
| Render | API and in-process run executor |
| Neon | Postgres database |

All software dependencies are listed in [`backend/pyproject.toml`](backend/pyproject.toml) and [`frontend/package.json`](frontend/package.json).

## 🗺️ Status

The full pipeline is implemented and running in the live demo: document ingestion (DOCX, PDF, XLSX, CSV), LLM extraction with grounding validators, deterministic check engine, runs API, and web app. Four lab profiles are available: simple pendulum, Ohm's law, density, and general physics lab. Agreement and regression flags show a chart, results export as Markdown feedback or a printable A4 report, and the upload page offers three one-click synthetic samples. The class dashboard shows one seeded batch of 20 synthetic reports; custom batch uploads, login, and courses are not part of this version. See [Benchmark](#-benchmark) for what has been measured so far.

## 🙌 Credits

Built by Ida Bagus Giri Krisnabhawa for [SLAY HACKS 2026](https://slayy-hacks.devpost.com/).
