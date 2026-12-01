# Fitur: web-student

| Branch | Milestone | Referensi PRD |
|---|---|---|
| `feat/web-student` | M3–M4 (3–5 Des) | 8.1, 9.1 (FR-UP-6), 9.2, 9.4, 16, 20, [docs/ui-ux.md](../ui-ux.md) |

## Tujuan

Landing page dan halaman untuk mahasiswa: upload laporan, status run, layar konfirmasi, dan hasil dengan jejak hitungan. Tampilan dan gerak mengikuti [docs/ui-ux.md](../ui-ux.md), termasuk prioritas M, S dan C di sana.

## Lingkup

| Kebutuhan | Prioritas | Spesifikasi |
|---|---|---|
| Fondasi UI/UX: token warna dan tipografi, `motion-tokens.ts`, reduced motion, Lenis | M | ui-ux.md 2, 3, 6, 7 |
| Landing page sesuai ui-ux.md bagian 4. Semua demo memakai output engine dari sampel sintetis. | M | ui-ux.md 4, PRD 20 |
| Upload tanpa login (ADR-14), dengan pilihan profil praktikum dari file seed | M | ADR-14 |
| Halaman upload dengan peringatan privasi dan centang persetujuan, upload langsung ke URL bertoken, progres upload | M | FR-UP-1, FR-UP-6, ADR-11 |
| Status run dengan polling setiap 2 detik, ditampilkan sebagai status pill dinamis | M | ADR-8, ui-ux.md 5 |
| Layar konfirmasi dua panel dengan sorotan dua arah. Item bisa diedit, dihapus dan ditambah, termasuk input manual saat ekstraksi gagal. | M | FR-CF-1, FR-CF-2, PRD 8.4 |
| Viewer laporan dari model dokumen, untuk DOCX dan PDF, dirender sebagai teks | M | PRD 11.1, 15 |
| Panel flag: nilai dilaporkan, nilai harapan, jejak hitungan yang bisa disalin, sidik jari, penjelasan. Inline action Copy trace, Explain, Show in report. | M | FR-RS-1, FR-RS-2, ui-ux.md 5 |
| Antarmuka bahasa Inggris | M | PRD 16 |
| Perbandingan antar versi submission | C | FR-RS-3, ADR-14 |
| Antarmuka bahasa Indonesia | C | PRD 16, ADR-14 |

## Folder yang dimiliki

`src/app/(marketing)/`, `src/app/(app)/check/`, `src/app/(app)/runs/`, `src/features/landing/`, `src/features/upload/`, `run-status/`, `claim-review/`, `report-viewer/`, `flags/`, `src/components/motion/`, `src/lib/motion-tokens.ts`, `src/hooks/`, `src/lib/i18n/`, dan `tests/e2e/` untuk alur mahasiswa. Semua di dalam `frontend/`. Token warna di `src/app/globals.css` juga diubah oleh fitur ini.

## Kontrak

- Dipakai: endpoint dari runs-api lewat `src/lib/api/schema.d.ts` yang di-generate, serta bentuk model dokumen, claim graph dan flag di [contracts.md](contracts.md).
- Sebelum runs-api selesai, pakai mock API dengan fixture yang mengikuti contracts.md.

## Definisi selesai

- Test Playwright upload, konfirmasi, lalu hasil, dengan backend yang memakai fixture ekstraksi, hijau.
- Test Vitest untuk viewer, panel flag dan layar konfirmasi hijau.
- Seluruh alur bisa dipakai hanya dengan keyboard. Tingkat keparahan flag tidak hanya dibedakan dengan warna (WCAG 2.2 AA).
- Tidak ada `dangerouslySetInnerHTML`. Dicek dengan aturan lint.
- Definisi selesai di [docs/ui-ux.md bagian 8](../ui-ux.md#8-urutan-kerja-dan-definisi-selesai) terpenuhi.

## Di luar lingkup

Login dan pengaturan mata kuliah (auth-courses), serta dashboard batch (batch-dashboard).
