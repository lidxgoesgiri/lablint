# LabLint backend

Python 3.12+, FastAPI, SQLAlchemy 2 and Alembic. Runs execute in a thread pool inside the API process, with run status in Postgres. Extraction calls free models on OpenRouter through the `openai` Python SDK.

`src/lablint/engine/` is a pure library: no database, HTTP, file or LLM access. It must not import from `api`, `db`, `services`, `jobs`, `extraction` or `storage`. CI enforces this with import-linter.
