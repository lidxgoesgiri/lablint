# Fitur LabLint

[PRD](../PRD.md) tetap menjadi spesifikasi lengkap. Folder ini memecah PRD menjadi paket kerja per fitur, supaya fitur bisa dikerjakan paralel tanpa saling menimpa file. Setiap file fitur berisi lingkup, folder yang dimiliki, kontrak dengan fitur lain, dan definisi selesai.

Kontrak data antarfitur ada di [contracts.md](contracts.md). Kontrak ini disepakati sebelum fitur mana pun mulai dikerjakan.

Sejak 1 Desember 2026 target lomba adalah SLAY HACKS 2026, dengan batas submit 8 Desember 2026, 05:00 WIB. Scope dipotong di [ADR-14](../adr/0014-slay-hacks-2026.md), dan spesifikasi UI/UX ada di [docs/ui-ux.md](../ui-ux.md).

| Fitur | Branch | Milestone | Status | Bergantung pada |
|---|---|---|---|---|
| [infra](infra.md) | `feat/infra` | M0 | Di `main`. Deploy publik dicek ulang di M2. | - |
| [engine](engine.md) | `feat/engine` | M1 | Di `main` | infra |
| [ingestion](ingestion.md) | `feat/ingestion` | M1 | Di `main` | infra |
| [extraction](extraction.md) | `feat/extraction` | M2 (1–2 Des) | Dikerjakan | infra, engine (parser rumus dan satuan) |
| [auth-courses](auth-courses.md) | `feat/auth-courses` | Setelah submit | Ditunda (ADR-14) | infra |
| [runs-api](runs-api.md) | `feat/runs-api` | M3 (3–4 Des) | Belum mulai | infra, engine, ingestion, extraction |
| [web-student](web-student.md) | `feat/web-student` | M3–M4 (3–5 Des) | Belum mulai | infra, runs-api |
| [batch-dashboard](batch-dashboard.md) | `feat/batch-dashboard` | M5 (6 Des), hanya kalau sempat | S, disederhanakan (ADR-14) | runs-api |
| [samples-benchmark](samples-benchmark.md) | `feat/samples-benchmark` | M2 (1–2 Des), benchmark di M4 | Dikerjakan | infra |

## Urutan merge

```mermaid
flowchart LR
  infra --> engine
  infra --> ingestion
  infra --> auth[auth-courses]
  infra --> samples[samples-benchmark]
  engine --> extraction
  ingestion --> extraction
  extraction --> runs[runs-api]
  runs --> web[web-student]
  runs --> batch[batch-dashboard]
```

Panah berarti "di-merge lebih dulu". Pengerjaannya bisa lebih awal dari urutan merge:

- Setelah infra selesai, engine, ingestion, auth-courses dan samples-benchmark bisa dikerjakan bersamaan.
- extraction bisa mulai dengan fixture model dokumen dari contracts.md, sebelum ingestion selesai.
- runs-api bisa mulai dengan fake yang memakai signature dari contracts.md, sebelum engine, ingestion dan extraction selesai.
- web-student bisa mulai dengan mock API dari contracts.md, sebelum runs-api selesai.

## Aturan file bersama

- Setiap file hanya diubah oleh fitur pemiliknya. Daftarnya ada di bagian "Folder yang dimiliki" di setiap file fitur.
- Ada beberapa file yang memang dipakai bersama:
  - `backend/src/lablint/api/v1/router.py` dan `backend/src/lablint/models/__init__.py`: setiap fitur hanya menambah baris untuk router atau modelnya sendiri.
  - `backend/migrations/versions/`: setiap fitur membuat revisi Alembic sendiri. Sebelum merge, rebase ke `main` dan arahkan `down_revision` ke head terbaru, supaya rantai migrasi tetap satu jalur.
  - `contracts.md`: hanya diubah lewat PR khusus kontrak, dari branch `feat/contracts-<topik>`. Fitur yang memakai kontrak itu disesuaikan di PR yang sama atau sesudahnya.
- Aturan branch, commit dan pull request ada di [PRD bagian 19](../PRD.md#19-timeline-28-november--21-desember-2026).
