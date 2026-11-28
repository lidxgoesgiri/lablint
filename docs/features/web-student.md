# Fitur: web-student

| Branch | Milestone | Referensi PRD |
|---|---|---|
| `feat/web-student` | M3 | 8.1, 9.1 (FR-UP-6), 9.2, 9.4, 16, 20 |

## Tujuan

Halaman untuk mahasiswa: upload laporan, status run, layar konfirmasi, dan hasil dengan jejak hitungan.

## Lingkup

| Kebutuhan | Prioritas | Spesifikasi |
|---|---|---|
| Landing page | M | PRD 20 |
| Halaman upload dengan peringatan privasi dan centang persetujuan, upload langsung ke URL bertoken, progres upload | M | FR-UP-1, FR-UP-6, ADR-11 |
| Status run dengan polling setiap 2 detik | M | ADR-8 |
| Layar konfirmasi dua panel dengan sorotan dua arah. Item bisa diedit, dihapus dan ditambah, termasuk input manual saat ekstraksi gagal. | M | FR-CF-1, FR-CF-2, PRD 8.4 |
| Viewer laporan dari model dokumen, untuk DOCX dan PDF, dirender sebagai teks | M | PRD 11.1, 15 |
| Panel flag: nilai dilaporkan, nilai harapan, jejak hitungan yang bisa disalin, sidik jari, penjelasan | M | FR-RS-1, FR-RS-2 |
| Antarmuka bahasa Inggris | M | PRD 16 |
| Perbandingan antar versi submission | S | FR-RS-3 |
| Antarmuka bahasa Indonesia | S | PRD 16 |

## Folder yang dimiliki

`src/app/(marketing)/`, `src/app/(app)/check/`, `src/app/(app)/runs/`, `src/features/upload/`, `run-status/`, `claim-review/`, `report-viewer/`, `flags/`, `src/lib/i18n/`, dan `tests/e2e/` untuk alur mahasiswa. Semua di dalam `frontend/`.

## Kontrak

- Dipakai: endpoint dari runs-api lewat `src/lib/api/schema.d.ts` yang di-generate, serta bentuk model dokumen, claim graph dan flag di [contracts.md](contracts.md).
- Sebelum runs-api selesai, pakai mock API dengan fixture yang mengikuti contracts.md.

## Definisi selesai

- Test Playwright upload, konfirmasi, lalu hasil, dengan backend yang memakai fixture ekstraksi, hijau.
- Test Vitest untuk viewer, panel flag dan layar konfirmasi hijau.
- Seluruh alur bisa dipakai hanya dengan keyboard. Tingkat keparahan flag tidak hanya dibedakan dengan warna (WCAG 2.2 AA).
- Tidak ada `dangerouslySetInnerHTML`. Dicek dengan aturan lint.

## Di luar lingkup

Login dan pengaturan mata kuliah (auth-courses), serta dashboard batch (batch-dashboard).
