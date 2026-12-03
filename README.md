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

After cloning, enable the repository's git hooks (they reject `Co-Authored-By` trailers):

```sh
git config core.hooksPath .githooks
```

Rules for AI coding assistants are in [AGENTS.md](AGENTS.md).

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
- The validator rule that accepts the uncertainty of a column was checked against the ground-truth claim graphs of all 65 reports, without an LLM.
- All reports come from one generator. A report the prompt has not read still has the layout of the ones it was tuned on, so these numbers say nothing about reports with another layout.

## Status

The whole pipeline is in place and runs in the live demo: document ingestion (DOCX, PDF, XLSX, CSV), LLM extraction with validators, the check engine, the runs API and the web app. Three lab profiles are available: simple pendulum, Ohm's law and density. For how much of the benchmark has been measured, see [Benchmark](#benchmark).
