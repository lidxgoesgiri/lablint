# Fitur: samples-benchmark

| Branch | Milestone | Referensi PRD |
|---|---|---|
| `feat/samples-benchmark` | M0–M5 | 17, 18, 20 |

## Tujuan

Data sintetis dengan ground truth untuk test, benchmark dan demo, serta laporan benchmark di README.

## Lingkup

| Kebutuhan | Prioritas | Spesifikasi |
|---|---|---|
| `generate_samples.py`: tiga percobaan (bandul, hukum Ohm, massa jenis) × 20 laporan, plus 5 laporan tanpa kesalahan | M | PRD 17.1 |
| Kesalahan yang ditanam dari katalog M-01 sampai M-12, plus kesalahan satuan, angka penting dan kesimpulan | M | PRD 10.4, 17.1 |
| Output DOCX dan XLSX, lalu PDF lewat LibreOffice headless. Tabel bergaris supaya mudah dibaca `pdfplumber`. | M | PRD 17.1, 21 |
| Ground truth per laporan: claim graph benar dan daftar flag yang diharapkan | M | PRD 17.1 |
| Label "data sintetis" di setiap laporan | M | PRD 17.1 |
| Golden test engine di `backend/tests/golden/`, memakai claim graph benar, tanpa LLM | M | PRD 17.3 |
| `make bench`: ekstraksi (dengan cache, dicicil per hari) lalu engine. Output precision dan recall per kode cek dan per sidik jari, terpisah DOCX dan PDF. | M | PRD 17.2 |
| Set batch demo 20 laporan | M | PRD 20 |
| Tabel hasil benchmark di README | M | PRD 17.2, 18 |

## Folder yang dimiliki

`samples/` (kecuali `samples/private/`), `backend/scripts/generate_samples.py`, `backend/scripts/bench.py`, `backend/tests/golden/`, dan bagian "Benchmark" di `README.md`.

## Kontrak

- Dipakai: bentuk claim graph dan flag di [contracts.md](contracts.md), `run_checks` dari engine, dan `extract` dari extraction.
- Generator dan ground truth bisa dibuat sejak M0, karena hanya butuh contracts.md.

## Definisi selesai

- Generator deterministik: seed yang sama menghasilkan file yang sama.
- Golden test berjalan di CI.
- Tabel benchmark ada di README, dengan tanggal, model dan versi prompt yang dipakai.

## Di luar lingkup

Sampel laporan asli. Sampel itu tetap di `samples/private/` dan tidak pernah dikirim ke LLM.
