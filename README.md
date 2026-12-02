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
2. **Render.** Create a Blueprint from this repository. [`render.yaml`](render.yaml) defines the service and asks for `DATABASE_URL` (the Neon string), `LLM_API_KEY` (an OpenRouter key) and `LLM_MODELS` (model IDs, comma-separated, tried in order). The container runs the Alembic migrations before it starts the API.
3. **Vercel.** Import the repository with root directory `frontend` and set `API_ORIGIN` and `NEXT_PUBLIC_API_ORIGIN` to the Render URL. The app proxies `/api/*` to the first, and the browser uploads files straight to the second.
4. **CORS.** `FRONTEND_ORIGIN` in `render.yaml` must be the Vercel URL. Only that origin may upload files to the API.
5. **cron-job.org.** Call `https://<render-url>/api/v1/health` every 10 minutes. That endpoint never touches the database, so Neon can still sleep.

To check a deployment, open `/api/v1/health` and `/api/v1/ready` on the Render URL and on the Vercel URL.

## Benchmark

The benchmark runs on 65 synthetic reports (pendulum, Ohm's law and density, 20 each with planted errors, plus 5 without errors), described in [samples/README.md](samples/README.md). All of them are synthetic data, not real student reports.

The engine is already checked against the ground truth in CI (`backend/tests/golden/`): on the correct claim graphs it raises exactly the expected flags for all 65 reports.

`make bench` measures the whole pipeline on a stratified sample: the first reports of each experiment and as many of the reports without errors, each as DOCX and as PDF. The LLM extracts the claim graph, the engine checks that graph as it is (nobody confirms or corrects the extraction, unlike in the app), and the flags are compared with the ground truth. A flag is correct when the ground truth expects the same check on the same line or table of the report. A fingerprint counts only when the engine reports it as `likely`.

The free tier of the model provider allows 50 requests a day for the whole account, so the benchmark asks for at most 30 extractions a day and caches them. By default it covers reports 01 to 12 of each experiment and the 5 reports without errors (41 of the 65), spread over several days.

### Results so far

Run of 2 December 2026 with `baidu/ernie-5.5-flash-preview:free` on OpenRouter and prompt `v1`. The sample is 12 of the 65 reports: reports 01 to 03 of each experiment and 3 of the 5 reports without errors, each as DOCX and as PDF (24 documents). The numbers describe this sample only, not the full set.

| | DOCX | PDF |
|---|---|---|
| Reports scored | 12 of 65 | 12 of 65 |
| Extraction failed | 0 | 0 |
| Claim F1 | 67% | 67% |
| Reports without planted errors that got no flag | 2 of 3 | 1 of 3 |

| Check | DOCX precision | DOCX recall | PDF precision | PDF recall |
|---|---|---|---|---|
| A-01 | 100% (2/2) | 40% (2/5) | 100% (2/2) | 40% (2/5) |
| B-01 | n/a | 0% (0/6) | n/a | 0% (0/6) |
| F-01 | 100% (5/5) | 100% (5/5) | 100% (5/5) | 100% (5/5) |
| G-02 | 67% (2/3) | 100% (2/2) | 67% (2/3) | 100% (2/2) |
| G-03 | 0% (0/6) | n/a | 0% (0/6) | n/a |
| G-04 | 100% (1/1) | 100% (1/1) | 100% (1/1) | 100% (1/1) |
| H-01 | 100% (1/1) | 100% (1/1) | 100% (1/1) | 100% (1/1) |
| H-02 | 100% (2/2) | 100% (2/2) | 100% (2/2) | 100% (2/2) |
| All | 65% (13/20) | 59% (13/22) | 65% (13/20) | 59% (13/22) |

| Fingerprint | DOCX precision | DOCX recall | PDF precision | PDF recall |
|---|---|---|---|---|
| M-01 | n/a | 0% (0/2) | n/a | 0% (0/2) |
| M-02 | n/a | 0% (0/2) | n/a | 0% (0/2) |
| M-04 | n/a | 0% (0/2) | n/a | 0% (0/2) |
| M-05 | 100% (1/1) | 100% (1/1) | 100% (1/1) | 100% (1/1) |
| M-07 | n/a | 0% (0/2) | n/a | 0% (0/2) |
| M-08 | 100% (2/2) | 100% (2/2) | 100% (2/2) | 100% (2/2) |
| M-10 | n/a | 0% (0/1) | n/a | 0% (0/1) |
| M-12 | 100% (1/1) | 100% (1/1) | 100% (1/1) | 100% (1/1) |
| All | 100% (4/4) | 31% (4/13) | 100% (4/4) | 31% (4/13) |

In each cell the fraction is correct flags over raised flags (precision) or over expected flags (recall). Checks and fingerprints that no report of the sample contains have no row.

What the numbers show:

- The misses come from extraction, not from the engine. On the correct claim graph the engine raises every one of these flags (the golden tests above).
- B-01 and its fingerprints (M-01, M-02, M-07) are never reached. The reports state the uncertainty of a measured column in a sentence, and extraction only accepts an uncertainty that is written in the table itself. Without it the engine cannot recompute a propagated uncertainty. The one false G-02 has the same cause: the conclusion is then judged with the uncertainty the student wrote.
- A-01 only checks the mean. The model reports the standard deviation and the standard error under names of their own (`s_T`, `u_T`) instead of as statistics of the column, so they are not recomputed, and M-04 and M-10 are missed with them.
- All other false positives are G-03. The model reads the line with the percent error as a conclusion that rests on the percent error alone. This is also what flags the reports without planted errors.

## Status

In place: the check engine, document ingestion (DOCX, PDF, XLSX, CSV), LLM extraction with validators, and the synthetic sample generator. In progress: the runs API and the web app.
