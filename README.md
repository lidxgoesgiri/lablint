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
| `make bench` | Benchmark (not implemented yet) |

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

The extraction benchmark (precision and recall per check and per fingerprint, DOCX and PDF separately) is not run yet. It needs the extraction step; the results table will go here with the date, model and prompt version.

## Status

In place: the check engine, document ingestion (DOCX, PDF, XLSX, CSV), LLM extraction with validators, and the synthetic sample generator. In progress: the runs API and the web app.
