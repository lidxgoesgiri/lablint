# LabLint backend

Python 3.12+, FastAPI, SQLAlchemy 2 and Alembic. Runs execute in a thread pool inside the API process, with run status in Postgres. Extraction calls free models on OpenRouter through the `openai` Python SDK.

The planned structure is in [docs/PRD.md, section 12.6](../docs/PRD.md#126-struktur-repo-dan-folder). This folder will be scaffolded with `uv init --package` at milestone M0.

`src/lablint/engine/` is a pure library: no database, HTTP, file or LLM access. It must not import from `api`, `db`, `services`, `jobs`, `extraction` or `storage`. CI enforces this with import-linter.
