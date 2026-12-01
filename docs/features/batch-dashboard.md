# Fitur: batch-dashboard

| Branch | Milestone | Referensi PRD |
|---|---|---|
| `feat/batch-dashboard` | M5 (6 Des), hanya kalau sempat. Lingkup sebelum submit dipersempit di [ADR-14](../adr/0014-slay-hacks-2026.md): satu batch demo yang di-seed, tanpa login, tanpa upload ZIP. | 8.2, 9.1 (FR-UP-2), 9.4, 14, 15 |

## Tujuan

Asisten meng-upload satu ZIP berisi laporan satu kelas. Sistem memprosesnya di belakang layar, lalu menampilkan peta kesalahan kelas dan ekspor CSV.

## Lingkup

| Kebutuhan | Prioritas | Spesifikasi |
|---|---|---|
| `POST /courses/{id}/batches` dari `upload_id` ZIP. Maksimal 60 laporan dan 200 MB. Struktur ZIP divalidasi dan dicek terhadap zip bomb. | M | FR-UP-2, PRD 15 |
| Memecah ZIP menjadi submission dan run dengan `auto_confirm=True`. Run yang tidak lolos validator masuk daftar "Perlu ditinjau". | M | FR-CF-3, PRD 8.2 |
| `GET /batches/{id}` dan `GET /batches/{id}/summary` (persentase per kode cek dan per sidik jari) | M | FR-BT-1 |
| `GET /batches/{id}/export.csv` yang aman dari CSV injection | M | FR-XP-1, PRD 15 |
| Halaman dashboard: tabel laporan, peta kesalahan kelas, contoh laporan per jenis kesalahan | M | FR-BT-1 |
| `PATCH /flags/{id}` untuk menolak flag beserta alasannya | S | FR-BT-2 |

## Folder yang dimiliki

- Backend: `api/v1/routes/batches.py`, `PATCH` di `api/v1/routes/flags.py`, `services/batch.py`, `services/export.py`, model, repository dan schema `batches`, migrasinya, dan test integrasinya.
- Frontend: `src/app/(app)/courses/[courseId]/batches/`, `src/features/batch-dashboard/`.

## Kontrak

- Dipakai: `submit_run(..., auto_confirm=True)` dan tabel `flags` dari runs-api, serta `require_course_role` dari auth-courses.

## Definisi selesai

- Batch 20 laporan sintetis selesai tanpa intervensi manual di hosting gratis, dan durasinya tercatat.
- Angka di summary sama dengan hitungan langsung dari tabel `flags`.
- Test CSV injection lulus: sel yang diawali `=`, `+`, `-`, `@`, tab atau carriage return diberi awalan tanda kutip tunggal.
- Flag yang ditolak tercatat beserta pelaku, alasan dan waktunya.

## Di luar lingkup

Alur satu run (runs-api) dan pengaturan mata kuliah (auth-courses).
