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

bench:
	@echo "not implemented"

# Needs a running backend (make dev). Regenerates the typed API client schema.
api-types:
	cd frontend && pnpm exec openapi-typescript $(API_URL)/openapi.json -o src/lib/api/schema.d.ts
