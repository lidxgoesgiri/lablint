COMPOSE := docker compose -f infra/docker-compose.yml
API_URL ?= http://localhost:8000

.PHONY: dev test lint bench api-types

# Frontend on :3000, API on :8000, Postgres on :5432.
dev:
	$(COMPOSE) up --build

test:
	cd backend && uv run pytest
	cd frontend && pnpm test

lint:
	cd backend && uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run lint-imports
	cd frontend && pnpm lint && pnpm typecheck

# Extraction benchmark on samples/synthetic. Needs LLM_API_KEY and LLM_MODELS in backend/.env.
# Extractions are cached: when the daily budget is spent, run it again on a later day.
# make bench ARGS="--reports 3" scores a smaller sample.
bench:
	cd backend && uv run python scripts/bench.py $(ARGS)

# Needs a running backend (make dev). Regenerates the typed API client schema.
api-types:
	cd frontend && pnpm exec openapi-typescript $(API_URL)/openapi.json -o src/lib/api/schema.d.ts
