# LabLint

Every number in your lab report, recomputed.

LabLint checks student lab reports by recomputing every reported number from the report's own raw data. It flags wrong uncertainty propagation, unit errors, rounding and significant-figure errors, and conclusions the data does not support. Every flag comes with a calculation trace. The LLM only reads the report's structure; every verdict comes from a deterministic engine.

Built for Arbiter Hacks V1 (General track).

## Repository layout

| Folder | Contents |
|---|---|
| `frontend/` | Next.js web app |
| `backend/` | FastAPI API, in-process run executor and the check engine |
| `docs/` | Product requirements, per-feature specs (`docs/features/`) and architecture decisions |
| `samples/` | Synthetic lab reports with ground truth, for demos and benchmarks |
| `infra/` | Docker Compose and environment templates |

The full folder structure is in [docs/PRD.md, section 12.6](docs/PRD.md#126-struktur-repo-dan-folder).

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

## Benchmark

The benchmark runs on 65 synthetic reports (pendulum, Ohm's law and density, 20 each with planted errors, plus 5 without errors), described in [samples/README.md](samples/README.md). All of them are synthetic data, not real student reports.

The engine is already checked against the ground truth in CI (`backend/tests/golden/`): on the correct claim graphs it raises exactly the expected flags for all 65 reports.

The extraction benchmark (precision and recall per check and per fingerprint, DOCX and PDF separately) is not run yet. It needs the extraction step; the results table will go here with the date, model and prompt version.

## Status

Milestone M0: the app skeleton (frontend, API, database, CI and deployment config) is in place. Feature work follows the plan in [docs/features/](docs/features/README.md).
