# Kontrak antarfitur

Versi 1. Kontrak ini dipakai bersama oleh beberapa fitur. Perubahan hanya lewat PR khusus kontrak (lihat [README](README.md#aturan-file-bersama)).

Semua tipe di bawah ditulis sebagai model Pydantic v2 di backend. Frontend memakai tipe yang di-generate dari OpenAPI dengan `make api-types`.

## 1. Model dokumen

Pemilik: [ingestion](ingestion.md). Pemakai: extraction, runs-api, web-student. Penjelasan di [PRD 11.1](../PRD.md#111-ingestion).

```json
{
  "version": 1,
  "source": { "kind": "pdf", "filename": "bandul.pdf", "sha256": "…", "pages": 6 },
  "locale": "id",
  "elements": [
    { "id": "pg-1:l3", "type": "line", "text": "Percobaan bandul sederhana", "page": 1, "bbox": [72.0, 90.1, 301.5, 104.0] },
    { "id": "pg-2:t1", "type": "table", "page": 2, "bbox": [72.0, 200.0, 520.0, 380.0],
      "rows": [
        [ { "id": "pg-2:t1:r0:c0", "text": "L (m)", "unit": "m" }, { "id": "pg-2:t1:r0:c1", "text": "T (s)", "unit": "s" } ],
        [ { "id": "pg-2:t1:r1:c0", "text": "1,000" }, { "id": "pg-2:t1:r1:c1", "text": "2,031" } ]
      ] },
    { "id": "eq-4", "type": "equation", "text": "g = 4π^2 L / T^2" }
  ]
}
```

- `type`: `paragraph`, `line`, `table` atau `equation`. DOCX memakai `paragraph`, sedangkan PDF memakai `line`.
- `page` dan `bbox` hanya ada untuk PDF.
- ID harus stabil: membaca file yang sama dua kali menghasilkan ID yang sama.
- `text` adalah teks persis dari dokumen. Validator anchor bergantung pada field ini.
- `unit` (opsional) adalah satuan yang dibaca dari sel header, yaitu baris pertama tabel. Contohnya `T (s)` menjadi `s`, `L / cm` menjadi `cm`, dan `m [kg]` menjadi `kg`. Field ini hanya petunjuk, karena engine tetap memvalidasi satuan terhadap whitelist-nya. Kalau tidak ada satuan, field ini tidak muncul.
- `formula` (opsional) hanya ada untuk XLSX. Field ini diisi kalau sel berisi rumus tetapi file tidak menyimpan nilai cached, sehingga `text` kosong. Sel seperti ini ditandai di layar konfirmasi ([PRD 11.1](../PRD.md#111-ingestion)).
- Field opsional yang tidak diisi tidak muncul di JSON (`exclude_none=True`).

## 2. Claim graph

Pemilik: [engine](engine.md). Pemakai: extraction, runs-api, web-student, samples-benchmark. Penjelasan di [PRD 7.1](../PRD.md#71-claim-graph).

```json
{
  "version": 1,
  "quantities": [
    { "name": "T", "kind": "data_column", "unit": "s", "values": [2.031, 2.024, 2.022],
      "uncertainty": 0.011, "anchor_id": "pg-2:t1", "source_text": "T (s)" },
    { "name": "g_ref", "kind": "constant", "unit": "m/s^2", "value": 9.81, "uncertainty": 0.0,
      "anchor_id": "pg-1:l12", "source_text": "g = 9,81 m/s²" }
  ],
  "formulas": [
    { "target": "g", "expr": "4*pi^2*L/T^2", "anchor_id": "eq-4", "source_text": "g = 4π^2 L / T^2" }
  ],
  "claims": [
    { "quantity": "g", "stat": "value", "value": 9.62, "uncertainty": 0.06, "unit": "m/s^2",
      "decimals": 2, "anchor_id": "pg-3:l7", "source_text": "g = 9,62 ± 0,06 m/s²" }
  ],
  "statements": [
    { "kind": "agrees", "quantity": "g", "reference": "g_ref",
      "anchor_id": "pg-4:l2", "source_text": "nilai g sesuai dengan nilai referensi" }
  ]
}
```

- `quantities[].kind`: `data_column`, `constant` atau `derived`.
- `claims[].stat`: `value`, `mean`, `sd`, `se`, `n`, `slope`, `intercept`, `r2` atau `percent_error`.
- `claims[].decimals`: jumlah angka di belakang koma yang ditulis mahasiswa. Dipakai aturan perbandingan di [PRD 10.1](../PRD.md#101-aturan-perbandingan-yang-sadar-pembulatan).
- `statements[].kind`: `agrees`, `disagrees` atau `percent_error_only`.
- `expr` memakai sintaks grammar rumus (`+ - * / ^`, kurung, fungsi daftar putih di [PRD 15](../PRD.md#15-keamanan-dan-privasi)).

## 3. Profil

Pemilik: engine. Pemakai: auth-courses (menyimpan dan mengedit), runs-api. Bentuk JSON dan nilai default ada di [PRD 7.3](../PRD.md#73-profil-mata-kuliah).

## 4. Flag

Pemilik: engine. Pemakai: runs-api, web-student, batch-dashboard, samples-benchmark. Bentuk JSON ada di [PRD 10.7](../PRD.md#107-struktur-flag).

- `severity`: `error`, `warning` atau `info`.
- `fingerprint.confidence`: `likely`, `possible` atau `unclassified`.

## 5. Fungsi publik

| Fungsi | Pemilik | Keterangan |
|---|---|---|
| `lablint.engine.run_checks(graph: ClaimGraph, profile: Profile) -> list[Flag]` | engine | Murni, deterministik, tanpa I/O |
| `lablint.engine.expr.parse(text: str) -> Expr` | engine | Melempar `ExprError` untuk ekspresi di luar grammar |
| `lablint.engine.units.parse_unit(text: str) -> Unit` | engine | Hanya satuan di daftar putih |
| `lablint.ingestion.read_document(path: Path, kind: FileKind) -> DocumentModel` | ingestion | Melempar `RejectedFile(reason, message)` |
| `lablint.extraction.extract(doc: DocumentModel, *, cache: ExtractionCache) -> ExtractionResult` | extraction | `ExtractionResult` berisi `graph`, `rejected_items`, `model`, `prompt_version` |
| `ExtractionCache` (Protocol: `get(key)`, `put(key, graph)`) | extraction | Implementasi Postgres disediakan runs-api |

## 6. Status run

`uploaded`, `ingesting`, `extracting`, `awaiting_confirmation`, `computing`, `completed`, `failed`. Transisinya ada di [PRD 7.2](../PRD.md#72-siklus-hidup-check-run).

## 7. Error API

Semua error memakai RFC 9457 (`application/problem+json`) dengan field `type`, `title`, `status`, `detail`, dan `code` (contoh: `file_rejected.pdf_scanned`, `quota_exhausted`). Kode untuk file yang ditolak sama dengan `RejectedFile.reason`.
