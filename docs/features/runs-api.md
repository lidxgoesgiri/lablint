# Fitur: runs-api

| Branch | Milestone | Referensi PRD |
|---|---|---|
| `feat/runs-api` | M3 (3–4 Des) | 7.2, 8.1, 8.4, 9.1, 9.2, 12.1–12.3, 13, 14, 15, ADR-3, ADR-11 |

## Tujuan

Alur satu run di backend, dari upload file sampai flag tersimpan, dijalankan oleh pelaksana run di proses API.

## Lingkup

| Kebutuhan | Prioritas | Spesifikasi |
|---|---|---|
| `POST /uploads` dan `PUT /uploads/{id}`: token HMAC 5 menit, sekali pakai, batas ukuran ditegakkan saat menulis, CORS hanya untuk `PUT` dari domain frontend | M | FR-UP-1, ADR-11, PRD 15 |
| `POST /submissions` tanpa login (ADR-14) yang mewajibkan persetujuan privasi dan memilih profil praktikum dari file seed, dan `GET /submissions/{id}`. ID submission dan run acak 128 bit. Rate limit per IP untuk pembuatan submission. | M | FR-UP-1, FR-UP-6, ADR-14 |
| Endpoint run: status, model dokumen, claim graph, simpan edit, konfirmasi, daftar flag | M | FR-CF-2, PRD 14 |
| Pelaksana run: `ThreadPoolExecutor` 2 thread, klaim atomik, pemulihan saat startup, retry maksimal 2 kali | M | ADR-3, PRD 16 |
| Pipeline `ingest_and_extract` dan `compute`, yang memanggil ingestion, extraction dan engine | M | PRD 12.3 |
| Auto-confirm kalau semua validator lolos, dipakai oleh script seed batch demo | S | FR-CF-3, ADR-14 |
| Implementasi Postgres untuk `ExtractionCache` | M | PRD 11.2 |
| Pembersihan berkala: file lebih dari 24 jam dan upload yang tidak dipakai | M | PRD 15 |
| Pesan error untuk setiap kondisi gagal | M | PRD 8.4 |
| `audit_events` untuk aksi penting | S | PRD 13 |

## Folder yang dimiliki

- Backend: `api/v1/routes/uploads.py`, `submissions.py`, `runs.py` dan `flags.py` (hanya `GET`), `services/run_pipeline.py`, `jobs/`, `storage/`, model, repository dan schema untuk `uploads`, `submissions`, `files`, `check_runs`, `run_documents`, `claim_graphs`, `flags`, `extraction_cache` dan `audit_events`, migrasi tabel-tabel itu, dan test integrasinya.

## Kontrak

- Disediakan: endpoint REST di [PRD 14](../PRD.md#14-desain-api), yang tipenya di-generate ke frontend dengan `make api-types`. Untuk batch-dashboard: `submit_run(submission_id, *, auto_confirm: bool)`.
- Dipakai: `read_document` (ingestion), `extract` (extraction), `run_checks` (engine). `get_current_user` dan `require_course_role` dari auth-courses ditunda (ADR-14).
- Sebelum fitur lain selesai, pakai fake dengan signature yang sama dari [contracts.md](contracts.md#5-fungsi-publik).

## Definisi selesai

- Test integrasi satu run penuh, dengan LLM tiruan, hijau.
- Test restart lulus: run yang tertahan di status belum selesai diproses ulang, dan tidak pernah diproses dua kali.
- Token upload yang kedaluwarsa atau dipakai ulang ditolak. Upload yang melebihi batas dihentikan.
- File asli terhapus paling lambat 24 jam setelah run selesai.
- Alur mahasiswa berjalan end-to-end di URL publik, bersama web-student.

## Di luar lingkup

Batch, dashboard, ekspor CSV, dan menolak flag (semuanya di batch-dashboard).
