# Fitur: extraction

| Branch | Milestone | Referensi PRD |
|---|---|---|
| `feat/extraction` | M2 | 9.2, 11.2, 11.3, 11.4, ADR-13 |

## Tujuan

Mengubah model dokumen menjadi claim graph yang sudah divalidasi, memakai model gratis di OpenRouter.

## Lingkup

| Kebutuhan | Prioritas | Spesifikasi |
|---|---|---|
| Klien OpenRouter dengan SDK `openai`, `response_format` `json_schema` strict, dan `provider.require_parameters: true` | M | PRD 11.2 |
| Model dicoba berurutan dari `LLM_MODELS`, dengan retry, backoff dan cek `finish_reason` | M | PRD 8.4, 11.2 |
| Rate limiter 15 request per menit dan pencatat kuota harian | M | PRD 11.2, 11.4 |
| Prompt berversi di `prompts/` | M | PRD 11.2 |
| Validator berurutan: skema, anchor, angka (sesuai `locale`), rumus, satuan | M | FR-EX-1, FR-EX-2, FR-EX-3, PRD 11.3 |
| Cache ekstraksi lewat Protocol `ExtractionCache` | M | PRD 11.2 |
| Benchmark kecil untuk menentukan urutan tiga kandidat model | M | PRD 11.2 |

## Folder yang dimiliki

`backend/src/lablint/extraction/`, `backend/tests/unit/extraction/`, `docs/adr/` (ADR pilihan model).

## Kontrak

- Disediakan: `extract`, `ExtractionResult`, dan Protocol `ExtractionCache` ([contracts.md](contracts.md#5-fungsi-publik)).
- Dipakai: `DocumentModel` dari ingestion, `ClaimGraph` dari engine, `engine.expr.parse` dan `engine.units.parse_unit`.
- Sebelum ingestion selesai, pakai fixture model dokumen yang mengikuti contracts.md.

## Definisi selesai

- Test dengan respons LLM tiruan (fixture) hijau di CI. CI tidak pernah memanggil LLM sungguhan.
- Test prompt injection lulus: angka yang tidak ada di dokumen selalu dibuang oleh validator.
- Test `locale` lulus: `1.250` dibaca seribu dua ratus lima puluh di `id`, dan yang ambigu ditandai.
- Benchmark ekstraksi tercatat, terpisah untuk DOCX dan PDF. Urutan model final dicatat di `docs/adr/`.
- Script benchmark menolak file dari `samples/private/`, supaya data asli tidak terkirim ke LLM gratis.

## Di luar lingkup

Menyimpan ke database (implementasi cache Postgres ada di runs-api) dan memutuskan benar atau salah.
