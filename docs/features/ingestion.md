# Fitur: ingestion

| Branch | Milestone | Referensi PRD |
|---|---|---|
| `feat/ingestion` | M2, bisa mulai di M1 | 8.4, 9.1, 11.1, 15, ADR-12 |

## Tujuan

Mengubah file DOCX, PDF, XLSX dan CSV menjadi model dokumen dengan anchor yang stabil, sambil menolak file berbahaya.

## Lingkup

| Kebutuhan | Prioritas | Spesifikasi |
|---|---|---|
| DOCX: paragraf, tabel, sel, persamaan OMML menjadi teks linear. Gambar diabaikan. | M | FR-UP-3, PRD 11.1 |
| PDF: baris dan tabel dengan `pdfplumber`, beserta halaman dan bbox | M | FR-UP-5, ADR-12 |
| XLSX dengan `openpyxl` (`data_only=True`) dan CSV dengan `pandas` | M | FR-UP-4 |
| Satuan dari header, misalnya `T (s)` dan `L / cm` | M | FR-UP-4 |
| Deteksi `locale` dari format angka | M | PRD 11.3 |
| Penolakan file: tipe dicek dari isi, batas ukuran, zip bomb (50 MB setelah dekompresi, jumlah entri), XXE dengan `defusedxml`, makro, PDF terenkripsi, PDF scan, PDF lebih dari 30 halaman | M | PRD 8.4, 15 |
| Batas waktu parsing | M | PRD 15 |

## Folder yang dimiliki

`backend/src/lablint/ingestion/`, `backend/tests/unit/ingestion/` (termasuk fixture file kecil).

## Kontrak

- Disediakan: `read_document`, tipe `DocumentModel`, dan `RejectedFile` dengan kode alasan ([contracts.md](contracts.md#1-model-dokumen)).
- Dipakai: tidak ada.

## Definisi selesai

- Semua sampel sintetis DOCX dan PDF dari samples-benchmark terbaca, dan tabelnya terdeteksi.
- Sampel asli di `samples/private/` terbaca tanpa crash. Test ini hanya dijalankan lokal, tidak di CI.
- File berbahaya di fixture ditolak dengan kode alasan yang benar: zip bomb, XXE, `.docm`, PDF terenkripsi, dan PDF scan.
- Membaca file yang sama dua kali menghasilkan ID yang sama.

## Di luar lingkup

OCR, pemanggilan LLM, dan penyimpanan ke database.
