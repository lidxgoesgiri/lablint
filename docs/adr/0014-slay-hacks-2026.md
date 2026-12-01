# ADR-14: Pindah ke SLAY HACKS 2026 dan memotong scope ke 6 hari

| Item | Isi |
|---|---|
| Status | Diterima |
| Tanggal | 1 Desember 2026 |
| Menggantikan | Target lomba, timeline dan sebagian prioritas di PRD v0.4 |

## Konteks

LabLint semula disiapkan untuk Arbiter Hacks V1 dengan batas submit 21 Desember 2026. Proyek sekarang diarahkan ke SLAY HACKS 2026 ([ringkasan rules](../slay-hacks-2026-rules.md)), dengan batas submit **7 Desember 2026, 17:00 EST (8 Desember 2026, 05:00 WIB)**.

Pada 1 Desember, infra, engine dan ingestion sudah ada di `main`. Extraction dan generator sampel sedang dikerjakan. Sisa waktu sekitar 6 hari, dikerjakan sendiri.

Rules yang berpengaruh ke produk:

- 6.5: harus ada prototipe yang berjalan, dan deskripsi proyek harus akurat.
- 6.7: keterbatasan yang signifikan dan dependensi eksternal wajib diungkap.
- 6.11: melebih-lebihkan fungsi proyek bisa membuat diskualifikasi.
- 6.13: submission publik tidak boleh berisi kredensial atau data pribadi.
- Kriteria penilaian (rules bagian 9): Innovation and Originality 25%, Technical Implementation 25%, Real World Impact 20%, AI Integration and Responsible Use 15%, User Experience and Presentation 15%.

## Keputusan

1. **Target dan batas waktu.** Target lomba diganti ke SLAY HACKS 2026. Submit paling lambat **7 Desember, 21:00 WIB**. Sisa waktu sampai 8 Desember 05:00 WIB hanya buffer.
2. **Akun dan mata kuliah dipotong dari MVP.** FR-AU-1, FR-AU-2 dan FR-AU-3 turun ke C. Fitur `auth-courses` tidak dikerjakan sebelum submit.
   - Submission dan run dibuat tanpa login. Aksesnya lewat ID acak 128 bit di URL (capability URL). Endpoint pembuatan submission diberi rate limit per IP.
   - Profil mata kuliah memakai default engine. Profil praktikum (bandul, hukum Ohm) dimuat dari file seed di repo, dan dipilih di halaman upload. FR-CO-1 turun ke C.
3. **Mode batch disederhanakan.** Upload ZIP (FR-UP-2) turun ke C. Dashboard batch (FR-BT-1) dan ekspor CSV (FR-XP-1) turun ke S, dan hanya menampilkan satu batch demo dari 20 laporan sintetis yang diproses lebih dulu oleh script seed, tanpa login.
4. **Dipotong ke C:** perbandingan versi submission (FR-RS-3), menolak flag (FR-BT-2), antarmuka bahasa Indonesia, cek H-02 dan H-03, command palette.
5. **UI/UX** mengikuti [docs/ui-ux.md](../ui-ux.md), yang diadaptasi dari addendum UI/UX. Bagian addendum yang menyiratkan fitur yang tidak ada (Auto-Fix, integrasi CLI/IDE/CI, paket harga) diganti, supaya sesuai rules 6.5 dan 6.11.
6. **Pengungkapan wajib** di README dan write-up Devpost: model AI lewat OpenRouter (model gratis dan konsekuensi privasinya), keterbatasan format (tanpa OCR, tanpa tulisan tangan), cakupan percobaan (bandul dan hukum Ohm), dan bahwa batch demo memakai laporan sintetis.

## Konsekuensi

- Alur mahasiswa (upload, konfirmasi, hasil dengan jejak hitungan) dan landing page menjadi fokus demo.
- Tanpa login, siapa pun yang tahu URL run bisa membukanya. Ini cukup untuk demo dengan data sintetis. Peringatan privasi (FR-UP-6) tetap wajib, dan file asli tetap dihapus maksimal 24 jam.
- Kalau semua M selesai sebelum 6 Desember, urutan yang dikembalikan: dashboard batch demo, ekspor CSV, lalu login.
