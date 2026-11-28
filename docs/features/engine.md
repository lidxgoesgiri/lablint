# Fitur: engine

| Branch | Milestone | Referensi PRD |
|---|---|---|
| `feat/engine` | M1 | 7.1, 7.3, 9.3, 10, 15 (grammar rumus), 17.3 |

## Tujuan

Library Python murni yang menerima claim graph dan profil, lalu mengembalikan daftar flag lengkap dengan jejak hitungan. Tidak ada I/O sama sekali.

## Lingkup

| Kebutuhan | Prioritas | Spesifikasi |
|---|---|---|
| Grammar rumus Lark ke SymPy, dengan daftar putih | M | ADR-7, PRD 15 |
| Satuan dengan `pint` dan daftar putih | M | PRD 10.5 |
| Aturan perbandingan yang sadar pembulatan | M | PRD 10.1 |
| Rambatan tiga konvensi: `quadrature`, `linear_sum`, `max_min` | M | PRD 10.3 |
| Cek A, B, D, E, F, G dan H-01 | M | PRD 10.2, FR-EN-A sampai FR-EN-H1 |
| Kesesuaian dengan referensi, dihitung dua kali | M | PRD 10.6 |
| Sidik jari M-01 sampai M-12 | M | PRD 10.4, FR-EN-C |
| Penjelasan dari template, bahasa Inggris | M | PRD 10.8 |
| Penjelasan dari template, bahasa Indonesia | S | PRD 10.8 |
| Cek H-02 dan H-03 | C | FR-EN-H2 |

## Folder yang dimiliki

`backend/src/lablint/engine/`, `backend/src/lablint/explain/`, `backend/tests/unit/engine/`.

## Kontrak

- Disediakan: `run_checks`, `expr.parse`, `units.parse_unit`, serta tipe `ClaimGraph`, `Profile` dan `Flag` ([contracts.md](contracts.md)).
- Dipakai: tidak ada.
- Engine tidak boleh meng-import dari `api`, `db`, `services`, `jobs`, `extraction` atau `storage`. Dicek import-linter di CI.

## Definisi selesai

- Ada unit test untuk setiap cek, setiap sidik jari, setiap konvensi rambatan, dan aturan pembulatan.
- Contoh bandul di PRD 10.3 menghasilkan flag B-01 dengan sidik jari M-01 berstatus `likely`. Nilai harapannya ditulis manual di test.
- Property test dengan hypothesis lulus: quadrature tidak pernah lebih besar dari linear_sum, dan nilai yang benar tidak pernah di-flag.
- Oracle Monte Carlo cocok dengan hasil quadrature untuk input kecil.
- Grammar menolak semua upaya injeksi di test.
- Precision dan recall ≥ 0,98 di benchmark engine, yang memakai claim graph benar dari samples-benchmark.

## Di luar lingkup

Membaca file, memanggil LLM, dan menyimpan ke database.
