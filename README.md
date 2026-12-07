# LabLint

Every number in your lab report, recomputed.

LabLint checks student lab reports by recomputing every reported number from the report's own raw data. It flags wrong uncertainty propagation, unit errors, rounding and significant-figure errors, and conclusions the data does not support. Every flag comes with a calculation trace. The LLM only reads the report's structure; every verdict comes from a deterministic engine.

Built for [SLAY HACKS 2026](https://slayy-hacks.devpost.com/).

Live demo: https://lablint.vercel.app

## Repository layout

| Folder | Contents |
|---|---|
| `frontend/` | Next.js web app |
| `backend/` | FastAPI API, in-process run executor and the check engine |
| `samples/` | Synthetic lab reports with ground truth, for demos and benchmarks |
| `infra/` | Docker Compose and environment templates |

## Development

Requirements: Docker, GNU make, [uv](https://docs.astral.sh/uv/), Node.js 24 and pnpm.

| Command | What it does |
|---|---|
| `make dev` | Starts Postgres, the API (http://localhost:8000) and the frontend (http://localhost:3000) with Docker Compose |
| `make test` | Backend tests (pytest) and frontend unit tests (Vitest) |
| `make lint` | Ruff, mypy and import-linter for the backend; ESLint and `tsc` for the frontend |
| `make api-types` | Regenerates `frontend/src/lib/api/schema.d.ts` from the running backend's `/openapi.json` |
| `make bench` | Extraction benchmark on the synthetic samples (see [Benchmark](#benchmark)); needs `LLM_API_KEY` and `LLM_MODELS` in `backend/.env` |

Install dependencies once with `uv sync` in `backend/` and `pnpm install` in `frontend/`. Playwright tests run with `pnpm test:e2e` in `frontend/` (first `pnpm exec playwright install chromium`).

Health endpoints: `GET /api/v1/health` never touches the database; `GET /api/v1/ready` checks it.

## Deployment

Everything runs on free plans: the frontend on Vercel, the API and run executor on Render (Docker), Postgres on Neon, and a cron-job.org ping that keeps the free Render instance awake.

1. **Neon.** Create a project in AWS Singapore (`ap-southeast-1`) and copy its direct connection string.
2. **Render.** Create a Blueprint from this repository. [`render.yaml`](render.yaml) defines the service and asks for `DATABASE_URL` (the Neon string), `LLM_API_KEY` (the key of the model provider), `LLM_MODELS` (model IDs, comma-separated, tried in order), `LLM_BASE_URL` (empty for OpenRouter, or `https://api.prod.adaptionlabs.ai/api/v1` for Adaption) and `LLM_REASONING_EFFORT` (empty on OpenRouter, `none` for Adaption's `deepseek-v4-flash`). A second provider is optional: `LLM2_BASE_URL`, `LLM2_API_KEY`, `LLM2_MODELS` and `LLM2_REASONING_EFFORT`. The upload page then offers the models of both by name, and the first model of `LLM_MODELS` is shown as recommended. Render asks for these only when the Blueprint is created; on an existing service change them in its Environment tab. The container runs the Alembic migrations before it starts the API.
3. **Vercel.** Import the repository with root directory `frontend` and set `API_ORIGIN` and `NEXT_PUBLIC_API_ORIGIN` to the Render URL. The app proxies `/api/*` to the first, and the browser uploads files straight to the second.
4. **CORS.** `FRONTEND_ORIGIN` in `render.yaml` must be the Vercel URL. Only that origin may upload files to the API.
5. **cron-job.org.** Call `https://<render-url>/api/v1/health` every 10 minutes. That endpoint never touches the database, so Neon can still sleep.

To check a deployment, open `/api/v1/health` and `/api/v1/ready` on the Render URL and on the Vercel URL.

## Class dashboard

`/batches/demo` shows what a teaching assistant gets for a whole class: the share of reports per check and per error fingerprint, example reports for each, a table of all reports and a CSV export of the feedback.

It shows one batch, and that batch is synthetic sample data: the 20 pendulum reports listed as `demo_batch` in [`samples/synthetic/manifest.json`](samples/synthetic/manifest.json), written by the sample generator with planted mistakes. No student wrote any of them. Uploading a batch of your own, login and courses are not part of this version.

The batch is checked ahead of time, so opening the dashboard calls neither the API nor a model:

```sh
cd backend && uv run python -m scripts.seed_demo_batch
```

The script reads each DOCX with the ingestion code and runs the engine on the ground-truth claim graph of that report. The LLM does not extract the claim graph here; the [Benchmark](#benchmark) measures that step. The script writes the batch with its summary, one result view per report and the CSV into `frontend/`. A test in `backend/tests/golden/` fails when the committed files differ from what the script writes, and checks the summary against a direct count of the flags. In the CSV, a cell that a spreadsheet would run as a formula (one that starts with `=`, `+`, `-`, `@`, a tab or a carriage return) gets a leading single quote.

## Benchmark

The benchmark runs on 65 synthetic reports (pendulum, Ohm's law and density, 20 each with planted errors, plus 5 without errors), described in [samples/README.md](samples/README.md). All of them are synthetic data, not real student reports.

The engine is already checked against the ground truth in CI (`backend/tests/golden/`): on the correct claim graphs it raises exactly the expected flags for all 65 reports.

`make bench` measures the whole pipeline on a stratified sample: the first reports of each experiment and as many of the reports without errors, each as DOCX and as PDF. The LLM extracts the claim graph, the engine checks that graph as it is (nobody confirms or corrects the extraction, unlike in the app), and the flags are compared with the ground truth. A flag is correct when the ground truth expects the same check on the same line or table of the report. A fingerprint counts only when the engine reports it as `likely`.

The free tier of the model provider allows 50 requests a day for the whole account, so the benchmark asks for at most 30 extractions a day and caches them. The benchmark set is reports 01 to 12 of each experiment and the 5 reports without errors (41 of the 65). Reports 13 to 20 of each experiment are left for developing the prompt.

### Results so far

Run started on 2 December 2026 with `baidu/ernie-5.5-flash-preview:free` on OpenRouter and prompt `v2`. The benchmark set takes three days at 30 requests a day, so the tables grow until 4 December. The numbers describe the reports named with each table, not the full set.

**Reports no model had read before.** Reports 05 to 12 of each experiment and one report without errors (25 of the 65) were never extracted by any model before this run, and the prompt was not developed on them. Scored so far: reports 05 to 08 of each experiment and the report without errors, 13 of the 65, each as DOCX and as PDF (26 documents).

| | DOCX | PDF |
|---|---|---|
| Reports scored | 13 of 65 | 13 of 65 |
| Precision, all checks | 100% (21/21) | 100% (21/21) |
| Recall, all checks | 100% (21/21) | 100% (21/21) |
| Claim F1 | 94% | 95% |
| Extraction failed | 0 | 0 |
| Reports without planted errors that got no flag | 1 of 1 | 1 of 1 |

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

| Fingerprint | DOCX precision | DOCX recall | PDF precision | PDF recall |
|---|---|---|---|---|
| M-05 | 100% (1/1) | 100% (1/1) | 100% (1/1) | 100% (1/1) |
| M-06 | 100% (2/2) | 100% (2/2) | 100% (2/2) | 100% (2/2) |
| M-07 | 100% (2/2) | 100% (2/2) | 100% (2/2) | 100% (2/2) |
| M-08 | 100% (2/2) | 100% (2/2) | 100% (2/2) | 100% (2/2) |
| M-10 | 100% (2/2) | 100% (2/2) | 100% (2/2) | 100% (2/2) |
| All | 100% (9/9) | 100% (9/9) | 100% (9/9) | 100% (9/9) |

In each cell the fraction is correct flags over raised flags (precision) or over expected flags (recall). Checks and fingerprints that no report of the sample contains have no row.

**The whole benchmark set.** Not measured yet. It adds reports 01 to 04 of each experiment and 4 reports without errors to the 25 above. 14 of those 16 reports were read while prompt v2 was written (reports 01 to 03 of each experiment and of the reports without errors, `bandul-04` and `bersih-04`), so that table will not be a held-out result.

**How the prompt got here.**

- Prompt v1 was measured first, on reports 01 to 03 of each experiment and 3 reports without errors: precision 65% and recall 59% over all checks, in both formats. It left measured columns without their uncertainty, gave SD and SE claims names of their own, and read the line with the percent error as a conclusion. Prompt v2 and one validator rule address these three things.
- Prompt v2 was tuned with the model on reports from 13 to 20 only. Those reports are not in any table here.
- Prompt v3 added explicit handling for data-file decimal points (`d1:`, `d2:` cells) alongside scientific notation validation; prompt v4 clarifies that linear regression (`slope`, `intercept`, `r2`) belongs only in `claims`, not as prose in `formulas`.
- The live demo now defaults to `deepseek-v4-flash` on Adaption (`reasoning_effort=none`) with automatic fallback to a configured secondary provider (OpenRouter) when a visitor leaves the default model selected.
- The validator rule that accepts the uncertainty of a column was checked against the ground-truth claim graphs of all 65 reports, without an LLM.
- All reports come from one generator. A report the prompt has not read still has the layout of the ones it was tuned on, so these numbers say nothing about reports with another layout.

## Status

The whole pipeline is in place and runs in the live demo: document ingestion (DOCX, PDF, XLSX, CSV), LLM extraction with validators, the check engine, the runs API and the web app. Three lab profiles are available: simple pendulum, Ohm's law and density. The class dashboard shows one seeded batch of synthetic reports (see [Class dashboard](#class-dashboard)). For how much of the benchmark has been measured, see [Benchmark](#benchmark).

## Limitations and external dependencies

**What it can read.**

- One report per run, as DOCX or as a PDF with a text layer, plus up to five XLSX or CSV files with the data. Each file is at most 10 MB, all files of a run together 25 MB, and a PDF has at most 30 pages.
- There is no OCR. A scanned PDF is refused, so handwriting cannot be read. Encrypted PDFs, password-protected Office files and files with macros are refused too.
- Images, charts and photos inside a report are not read. Equations typed in Word's equation editor are turned into plain text.
- A whole class cannot be uploaded at once. The [class dashboard](#class-dashboard) shows one batch of 20 synthetic reports that was checked ahead of time.

**What it checks.**

- LabLint recomputes numbers from the data in the report. It cannot tell whether the measurements themselves are right.
- There are three lab profiles: simple pendulum, Ohm's law and density. Other experiments have no profile yet.
- The engine only checks what was read. The model can miss an item or misread one, and a validator drops every item whose number is not written in the report at the place the model points to. The confirm screen lists what was left out, and those items can be added by hand. So a report without flags is not proof that it has no errors.
- The benchmark runs on synthetic reports that all come from one generator, and it says nothing about reports with another layout. See [Benchmark](#benchmark) for what has been measured.
- The interface and the explanations are in English only.

**Privacy.**

- The text of an uploaded report is sent to a hosted AI model at OpenRouter or Adaption. The provider may store what it receives or use it for training. The upload page therefore asks for reports without personal data, and for a tick that confirms it.
- There are no accounts. A run has a random 128-bit ID in its URL, and anyone who has the link can open it.
- Uploaded files are deleted within 24 hours. The text read from the report, the claims and the flags stay in the database, and a run cannot be deleted yet.
- Every report in `samples/` and every example on the site is synthetic.

**The live demo runs on free plans.**

- The free Render instance sleeps after 15 minutes without a request and then takes about a minute to wake. The cron-job.org ping (see [Deployment](#deployment)) is there to prevent that, and the upload page says so when the API is waking.
- The free models on OpenRouter allow 50 requests a day for the whole account, and by default LabLint sends at most 15 requests a minute. When the daily limit is reached, the run says so, and the claims can still be entered by hand.
- By default one address can start 20 runs an hour, and two runs are processed at a time, inside the API process.

**External services.**

| Service | Used for |
|---|---|
| OpenRouter, Adaption | The hosted AI models that read the structure of a report |
| Vercel | The web app |
| Render | The API and the run executor |
| Neon | Postgres |
| cron-job.org | The ping that keeps the Render instance awake |

The libraries are listed in [`backend/pyproject.toml`](backend/pyproject.toml) and [`frontend/package.json`](frontend/package.json).
