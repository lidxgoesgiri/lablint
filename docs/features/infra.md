# Fitur: infra

| Branch | Milestone | Referensi PRD |
|---|---|---|
| `feat/infra` | M0 | 12.4, 12.6, 12.7, 19 |

## Tujuan

Kerangka repo yang bisa dijalankan di laptop dan sudah ter-deploy, supaya fitur lain tinggal mengisi foldernya masing-masing.

## Lingkup

- Scaffold frontend dengan `create-next-app` (pnpm, TypeScript, Tailwind, App Router), lalu shadcn/ui, TanStack Query dan `openapi-fetch`. Rewrite `/api/*` ke backend di `next.config.ts` (ADR-10).
- Scaffold backend dengan `uv init --package`: aplikasi FastAPI, `GET /health` (tanpa database), `GET /ready` (cek database), config, logging structlog, sesi SQLAlchemy, dan Alembic.
- Docker Compose dengan tiga service: frontend, api, postgres.
- CI GitHub Actions untuk lint, type check dan test, frontend maupun backend. Aturan import engine dicek dengan import-linter.
- Perintah `make dev`, `make test`, `make bench` dan `make api-types`.
- Deployment gratis: `render.yaml` dengan `plan: free`, project Vercel dengan root `frontend/`, database Neon, dan ping cron-job.org ke `/health` setiap 10 menit.
- Penegakan aturan Git: hook `.githooks/commit-msg` yang menolak trailer `Co-Authored-By`, dan `AGENTS.md` berisi aturan Git dan PR untuk AI coding assistant.
- `.env.example` untuk frontend dan backend.

## Folder yang dimiliki

- Root: `infra/`, `.github/`, `.githooks/`, `render.yaml`, `Makefile`, `AGENTS.md`, `.editorconfig`, `.gitignore`.
- Frontend: file konfigurasi di root `frontend/`, `src/app/layout.tsx`, `src/app/globals.css`, `src/components/ui/`, `src/components/layout/`, `src/lib/api/client.ts`, `src/config/`.
- Backend: file konfigurasi di root `backend/`, `Dockerfile`, `alembic.ini`, `migrations/env.py`, `src/lablint/main.py`, `src/lablint/core/`, `src/lablint/db/`, `src/lablint/api/v1/router.py` (versi awal).

## Kontrak yang disediakan

- `GET /health` dan `GET /ready`.
- Variabel environment di [PRD 12.7](../PRD.md#127-deployment-dan-hosting).
- Handler error RFC 9457 dan format log JSON dengan `request_id` (lihat [contracts.md](contracts.md#7-error-api)).

## Definisi selesai

- `make dev` menjalankan ketiga service, dan `make test` hijau.
- `/health` bisa dibuka dari URL publik Vercel lewat rewrite.
- Pemakaian memori backend saat idle di Render tercatat di PR.
- Commit yang berisi trailer `Co-Authored-By` ditolak oleh hook.

## Di luar lingkup

Logika fitur apa pun.
