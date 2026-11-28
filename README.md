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

## Status

Planning. The product requirements are in [docs/PRD.md](docs/PRD.md). No application code yet.
