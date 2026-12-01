# LabLint: product requirements document

| Item | Isi |
|---|---|
| Versi | 0.5 (draft): pindah ke SLAY HACKS 2026, scope dipotong ke 6 hari (ADR-14), spesifikasi UI/UX di `docs/ui-ux.md` |
| Tanggal | 1 Desember 2026 |
| Status | Draft. Jawaban pertanyaan terbuka sudah dimasukkan (lihat [bagian 22](#22-keputusan-dan-pertanyaan-terbuka)). |
| Tim | Solo, dibantu AI coding assistant |
| Target | SLAY HACKS 2026 ([ringkasan rules](slay-hacks-2026-rules.md)) |
| Batas submit | 7 Desember 2026, 17:00 EST (8 Desember 2026, 05:00 WIB). Target internal: 7 Desember, 21:00 WIB. |
| Deliverable lomba | Repo publik dengan dokumentasi setup, prototipe yang berjalan di URL publik, video demo 2–4 menit, screenshot, write-up Devpost yang mengungkap keterbatasan dan dependensi eksternal |
| Rubrik (rules bagian 9) | Innovation and Originality 25%, Technical Implementation 25%, Real World Impact 20%, AI Integration and Responsible Use 15%, User Experience and Presentation 15% |

---

## 1. Ringkasan

LabLint menghitung ulang setiap angka di laporan praktikum dari data mentah laporan itu sendiri. Hasilnya berupa tanda (flag) untuk:

- angka yang tidak konsisten dengan data,
- rambatan ketidakpastian yang salah,
- satuan yang keliru,
- pembulatan dan angka penting yang salah,
- kesimpulan yang tidak didukung data.

Setiap flag menyertakan jejak hitungan yang bisa diperiksa siapa pun. LLM hanya dipakai untuk membaca struktur laporan. Vonis benar atau salah selalu berasal dari mesin hitung deterministik.

Kalimat pitch: **"Every number in your lab report, recomputed."** Analogi yang dipakai di presentasi: statcheck untuk laporan praktikum.

---

## 2. Masalah

### 2.1 Mahasiswa kesulitan dengan ketidakpastian pengukuran

- Hanya sekitar 40% mahasiswa yang bisa menentukan dengan benar apakah dua pengukuran beserta ketidakpastiannya saling sesuai ([arXiv 2308.11543](https://arxiv.org/pdf/2308.11543)).
- Setelah perkuliahan, hanya sekitar 20% mahasiswa fisika yang memandang ketidakpastian sebagai rentang nilai, bukan satu titik. Kemampuan merambatkan ketidakpastian hanya naik sekitar 10% dari pre-test ke post-test ([PRPER 20, 020105](https://link.aps.org/doi/10.1103/PhysRevPhysEducRes.20.020105)).
- Banyak modul praktikum meminta "persen error", bukan analisis ketidakpastian ([studi lab inkuiri](https://www.researchgate.net/publication/366701790_Investigating_student_reasoning_about_measurement_uncertainty_and_ability_to_draw_conclusions_from_measurement_data_in_inquiry-based_university_physics_labs)).

### 2.2 Memeriksa angka memakan waktu asisten praktikum

Labflow sendiri menjual fitur penilaian otomatis dengan alasan bahwa asisten tidak perlu lagi mencari kesalahan angka penting dan perhitungan, sehingga bisa fokus ke pertanyaan terbuka ([Catalyst Education](https://www.catalystedu.com/blog/6-benefits-of-using-labflow-reports-dl49a-psgr2)). Artinya kebutuhan ini nyata dan sudah ada yang mau membayar untuknya.

### 2.3 LLM tidak andal untuk menilai angka

- Studi tentang ChatGPT sebagai pemberi feedback laporan fisika menemukan AI sering salah membaca tabel, gambar dan persamaan, lalu memberi penalti pada pekerjaan yang sebenarnya benar ([arXiv 2510.16137](https://arxiv.org/pdf/2510.16137)).
- Laporan sekarang sering ditulis dengan bantuan AI, padahal AI sendiri sering salah satuan dan angka penting ([StudentAI](https://studentai.app/en-US/blog/how-to-write-a-lab-report-with-ai)).

### 2.4 Tool yang ada tidak membaca laporan bebas

Lihat [bagian 3](#3-lanskap-pesaing-dan-posisi).

### 2.5 Analogi dari dunia riset

statcheck menghitung ulang nilai p dari statistik yang dilaporkan di paper. Dari sekitar 250.000 nilai p, sekitar separuh paper punya minimal satu inkonsistensi ([Nuijten & Polanin 2020](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC7540394/)). Kalau paper peer-reviewed saja sesering itu salah, laporan praktikum mahasiswa tahun pertama pasti lebih sering lagi.

---

## 3. Lanskap pesaing dan posisi

| Produk | Yang dilakukan | Batasannya dibanding LabLint |
|---|---|---|
| Labflow (Catalyst Education) | Feedback langsung saat data dimasukkan: presisi sesuai alat ukur, angka penting, perhitungan dinilai otomatis | Hanya berjalan di template yang dibuat dosen di platform Labflow. Tidak membaca laporan DOCX atau PDF bebas. Fokus utamanya kimia. |
| Penilai IA IB (RevisionDojo, Clastify, MyRevisionAgent, IBCourses) | LLM memberi feedback per kriteria rubrik dari laporan yang di-upload | Hanya mengecek apakah ketidakpastian ada di laporan, bukan apakah perhitungannya benar |
| Gradescope | Membaca tulisan tangan, mengelompokkan jawaban, rubrik konsisten | Tidak menghitung ulang apa pun |
| Graide, GradeBridge AI | Penilaian STEM berbasis rubrik dengan bantuan AI | Tidak menghitung ulang dari data mentah |
| statcheck, GRIM | Menghitung ulang statistik di paper riset | Untuk paper, bukan laporan praktikum |
| Lab Report Studio | Pembuat laporan dengan perhitungan deterministik | Membuat laporan, bukan memeriksanya |
| provenum | Mengecek bahwa setiap angka di naskah LaTeX berasal dari tabel hasil analisis penulis sendiri, lalu memberi flag pada angka yang diketik manual | Menautkan angka ke kode analisis milik penulis. Tidak menghitung ulang dari data mentah, tidak merambatkan ketidakpastian, dan bukan untuk laporan praktikum. |

**Posisi LabLint:** satu-satunya tool yang (1) membaca laporan yang ditulis bebas, (2) menghitung ulang semua angka dari data mentahnya, (3) mengenali jenis kesalahan lewat sidik jari kesalahan, dan (4) mengecek kesimpulan terhadap data. Dosen tidak perlu membuat template.

---

## 4. Tujuan dan non-tujuan

### 4.1 Tujuan

| ID | Tujuan | Ukuran keberhasilan |
|---|---|---|
| G1 | Menghitung ulang setiap klaim angka di laporan | Lebih dari 95% klaim angka di sampel DOCX dan PDF berhasil diekstrak setelah konfirmasi |
| G2 | Menjelaskan kesalahan dengan jejak hitungan yang bisa diperiksa | 100% flag punya jejak hitungan lengkap |
| G3 | Mengenali penyebab kesalahan, bukan hanya gejalanya | Minimal 80% kesalahan rambatan di benchmark dikenali sidik jarinya |
| G4 | Memberi asisten gambaran kesalahan satu kelas | Satu batch 20 laporan selesai tanpa intervensi manual, termasuk di hosting gratis |
| G5 | Nol pembuatan template untuk dosen | Laporan bisa dicek tanpa konfigurasi praktikum sama sekali |

### 4.2 Non-tujuan (MVP)

- Tidak menulis, menulis ulang, atau memperbaiki laporan untuk mahasiswa.
- Tidak menilai kualitas tulisan secara keseluruhan dan tidak memberi nilai akhir.
- Tidak mendeteksi plagiarisme atau tulisan buatan AI.
- Bukan electronic lab notebook.
- Tidak membaca tulisan tangan.
- Tidak membaca PDF hasil scan (tanpa lapisan teks) dan tidak melakukan OCR. PDF yang diekspor dari Word, Google Docs atau LaTeX didukung.
- Tidak terintegrasi langsung ke LMS. Hasil diekspor lewat CSV.

---

## 5. Pengguna

| Persona | Siapa | Tujuan | Masalah saat ini |
|---|---|---|---|
| P1 Mahasiswa | Mahasiswa tahun pertama yang mengambil praktikum Fisika Dasar atau Kimia Dasar | Mengumpulkan laporan tanpa kesalahan angka, dan paham letak kesalahannya | Baru tahu salah setelah nilai keluar, dan feedback-nya hanya "salah rambatan" |
| P2 Asisten praktikum | Mahasiswa S1 tingkat akhir atau S2 yang memeriksa sekitar 40 laporan per minggu | Memeriksa lebih cepat dan konsisten | Waktunya habis untuk mengecek angka satu per satu |
| P3 Dosen atau koordinator praktikum | Penanggung jawab mata kuliah praktikum | Tahu konsep mana yang perlu diajarkan ulang | Tidak punya data kesalahan tingkat kelas |
| Sekunder | Siswa dan guru IB atau AP yang menulis laporan Internal Assessment | Cek mandiri sebelum mengumpulkan | Penilai AI yang ada hanya berbasis rubrik |

---

## 6. Prinsip produk

1. **Vonis deterministik.** Benar atau salah ditentukan oleh kode yang bisa diuji, bukan oleh LLM.
2. **Setiap flag bisa ditelusuri.** Setiap flag menyertakan rumus, input, langkah hitung, nilai yang diharapkan, dan nilai yang dilaporkan.
3. **Manusia mengonfirmasi hasil ekstraksi.** Mesin hitung hanya berjalan di atas data yang sudah dikonfirmasi pengguna, atau yang lolos semua validator.
4. **Menjelaskan, tidak menulis ulang.** Penjelasan dibuat dari template berdasarkan jejak hitungan. LabLint tidak pernah menghasilkan teks laporan.
5. **Konvensi mengikuti mata kuliah.** Metode rambatan, aturan angka penting, dan ambang kesesuaian bisa diatur per mata kuliah.
6. **Data mahasiswa minimal dan berumur pendek.** File asli dihapus setelah diproses. Yang disimpan hanya model dokumen dan flag.

---

## 7. Konsep inti

### 7.1 Claim graph

Setiap laporan diubah menjadi graf berisi empat jenis node:

- **Quantity:** besaran. Bisa berupa kolom data mentah (misalnya `T` dalam detik), konstanta (misalnya `g_ref = 9.81 m/s²`), atau besaran turunan (misalnya `g`).
- **Formula:** ekspresi yang mendefinisikan besaran turunan dari besaran lain, misalnya `g = 4*pi^2*L/T^2`.
- **Claim:** nilai yang dilaporkan mahasiswa untuk sebuah besaran, lengkap dengan ketidakpastian, satuan, dan lokasinya (anchor) di dokumen.
- **Statement:** kalimat kesimpulan yang merujuk besaran, misalnya "nilai g sesuai dengan nilai referensi".

```mermaid
flowchart LR
  L[Quantity: L, kolom data] --> F1[Formula: g = 4π²L/T²]
  T[Quantity: T, kolom data] --> F1
  F1 --> G[Quantity: g]
  G --> C1[Claim: g = 9.62 ± 0.06 m/s², paragraf p-14]
  G --> S1[Statement: g sesuai referensi, paragraf p-21]
  REF[Quantity: g_ref = 9.81] --> S1
```

### 7.2 Siklus hidup check run

```mermaid
stateDiagram-v2
  [*] --> uploaded
  uploaded --> ingesting
  ingesting --> extracting
  extracting --> awaiting_confirmation
  awaiting_confirmation --> computing: pengguna konfirmasi
  extracting --> computing: mode batch dan semua validator lolos
  computing --> completed
  ingesting --> failed
  extracting --> failed
  computing --> failed
  completed --> [*]
  failed --> [*]
```

Di mode batch, laporan yang tidak lolos validator masuk ke daftar "perlu ditinjau". Laporan lain langsung dihitung tanpa menunggu konfirmasi satu per satu.

### 7.3 Profil mata kuliah

Profil menentukan konvensi yang dipakai mesin hitung. Kalau tidak ada profil, LabLint memakai nilai default.

```json
{
  "propagation": "quadrature",
  "uncertainty_sig_figs": "one_or_two_if_leading_one",
  "value_rounding": "match_uncertainty_decimals",
  "compatibility": { "rule": "z_score", "compatible_max": 2.0, "incompatible_min": 3.0 },
  "require_uncertainty_with_percent_error": true,
  "angle_unit": "rad",
  "locale": "en"
}
```

**Kenapa default `quadrature`:** ini adalah hukum rambatan ketidakpastian di GUM ([JCGM 100:2008](https://www.bipm.org/documents/20126/2071204/JCGM_100_2008_E.pdf)), standar internasional yang dipakai di laboratorium metrologi dan di sebagian besar praktikum universitas. `linear_sum` memberi batas atas yang terlalu besar (worst case) dan dipakai terutama di IB dan sekolah. Mata kuliah yang memakai gaya IB cukup mengganti profilnya. Mesin hitung menganggap input saling bebas (tanpa kovarians). Asumsi ini ditulis di setiap jejak hitungan.

| Field | Pilihan | Default |
|---|---|---|
| `propagation` | `quadrature` (GUM, besaran saling bebas), `linear_sum` (gaya IB: ketidakpastian absolut dijumlahkan untuk ±, fraksional untuk × dan ÷), `max_min` (nilai ekstrem) | `quadrature` |
| `uncertainty_sig_figs` | `one`, `one_or_two_if_leading_one`, `two` | `one_or_two_if_leading_one` |
| `compatibility.rule` | `z_score`, `range_overlap` | `z_score` |

Selain profil mata kuliah, dosen bisa membuat **profil praktikum** (opsional). Isinya: rumus yang diharapkan, nilai referensi beserta ketidakpastiannya, dan resolusi alat ukur per kolom. Contohnya stopwatch dengan resolusi 0,01 s.

---

## 8. Alur pengguna end-to-end

### 8.1 Mahasiswa: cek mandiri

1. Login, lalu buka **Cek laporan**. Kalau mau, gabung ke mata kuliah dengan kode kelas supaya profilnya terpakai.
2. Upload laporan (DOCX atau PDF) dan data mentah (XLSX atau CSV). Kalau tabel data sudah ada di dalam laporan, file data boleh dilewati.
3. Halaman status menampilkan progres: membaca dokumen, lalu mengekstrak klaim.
4. **Layar konfirmasi.** Kiri: dokumen dengan sorotan. Kanan: daftar besaran, rumus, klaim dan pernyataan yang terbaca. Mahasiswa bisa:
   - menyetujui semua,
   - memperbaiki nilai, satuan atau rumus,
   - menghapus item yang salah baca,
   - menandai klaim yang terlewat.
5. Klik **Hitung**. Mesin hitung berjalan, biasanya kurang dari 2 detik.
6. **Halaman hasil.**
   - Ringkasan: jumlah error, warning dan info.
   - Dokumen dengan sorotan merah, kuning dan biru.
   - Klik satu sorotan untuk membuka panel berisi nilai yang dilaporkan, nilai hasil hitung ulang, jejak hitungan langkah demi langkah, sidik jari kesalahan, dan penjelasan singkat.
7. Mahasiswa memperbaiki laporan di editornya, lalu upload ulang. Halaman hasil menampilkan perbandingan dengan versi sebelumnya: flag yang hilang, yang baru, dan yang tetap.

### 8.2 Asisten praktikum: batch

1. Buka mata kuliah, pilih praktikum, lalu **Upload batch** berupa ZIP. Setiap laporan bisa berupa satu file DOCX atau PDF, atau satu folder berisi laporan dan file data.
2. Sistem memproses laporan satu per satu di belakang layar, mengikuti rate limit model. Asisten tidak perlu menunggu di halaman itu. Laporan yang lolos validator langsung dihitung. Sisanya masuk daftar **Perlu ditinjau**.
3. Asisten meninjau laporan yang bermasalah di layar konfirmasi yang sama.
4. **Dashboard batch:**
   - tabel laporan beserta jumlah flag,
   - peta kesalahan kelas per jenis cek dan sidik jari, misalnya "57% laporan: faktor pangkat pada T² terlewat",
   - contoh laporan untuk setiap jenis kesalahan.
5. Asisten bisa menolak flag yang dianggap tidak tepat, dengan alasan. Penolakan dicatat dan dipakai untuk evaluasi.
6. **Ekspor CSV** berisi feedback per laporan, untuk ditempel di LMS.

### 8.3 Dosen: setup

1. Buat mata kuliah. Sistem membuat kode kelas.
2. Isi profil mata kuliah (lihat 7.3), atau pakai default.
3. Kalau mau, buat profil praktikum: rumus, nilai referensi, dan resolusi alat.
4. Undang asisten lewat email, atau bagikan kode khusus asisten.

### 8.4 Alur gagal

| Kondisi | Perilaku |
|---|---|
| File bukan DOCX, PDF, XLSX atau CSV yang valid, rusak, atau melebihi batas | Ditolak dengan pesan yang jelas. Tidak ada job yang dibuat. |
| DOCX berisi makro (`.docm`) atau XLSX berisi makro (`.xlsm`) | Ditolak |
| PDF terenkripsi atau berpassword | Ditolak dengan pesan "simpan ulang PDF tanpa password" |
| PDF tanpa lapisan teks (hasil scan) | Ditolak dengan pesan "PDF ini hasil scan. Upload DOCX atau PDF yang diekspor langsung dari editor." |
| PDF lebih dari 30 halaman | Ditolak |
| Tidak ada tabel data yang ditemukan | Run masuk `awaiting_confirmation`, dan pengguna diminta upload data atau menandai tabel |
| LLM gagal, timeout, kena rate limit (HTTP 429), atau output terpotong (`finish_reason` = `length`) | Dicoba ulang dengan backoff, lalu dengan model cadangan berikutnya (lihat 11.2). Kalau tetap gagal, run jadi `failed` dengan pesan "ekstraksi gagal, coba lagi", dan pengguna bisa memasukkan klaim secara manual di layar konfirmasi. |
| Kuota harian model gratis habis | Run jadi `failed` dengan pesan "kuota ekstraksi hari ini habis, coba lagi besok". Pengguna tetap bisa memasukkan klaim secara manual. |
| Rumus tidak bisa di-parse | Item ditandai merah di layar konfirmasi. Pengguna diminta menulis ulang rumus dengan sintaks sederhana. |
| Besaran di rumus tidak punya data | Klaim terkait tidak dihitung. Muncul flag info "tidak bisa diverifikasi: data untuk X tidak ada". |

---

## 9. Kebutuhan fungsional

Prioritas memakai MoSCoW: M = must, S = should, C = could.

### 9.1 Upload dan ingestion

| ID | Kebutuhan | Prioritas | Kriteria penerimaan |
|---|---|---|---|
| FR-UP-1 | Upload satu laporan DOCX atau PDF beserta nol atau lebih file XLSX atau CSV | M | Batas 10 MB per file dan 25 MB per submission. Tipe file dicek dari isi file, bukan hanya ekstensinya. File dikirim langsung dari browser ke object storage (lihat [12.7](#127-deployment-dan-hosting)). |
| FR-UP-2 | Upload batch dalam bentuk ZIP | C (ADR-14) | Maksimal 60 laporan dan 200 MB per batch. Struktur ZIP divalidasi sebelum diproses. |
| FR-UP-3 | DOCX diubah menjadi model dokumen dengan anchor yang stabil | M | Paragraf, tabel, sel, dan persamaan Word (OMML) sebagai teks linear. Setiap elemen punya ID. |
| FR-UP-4 | XLSX dan CSV diubah menjadi tabel | M | Header dan unit dari header dikenali, misalnya `T (s)` atau `L / cm` |
| FR-UP-5 | PDF diubah menjadi model dokumen | M | Hanya PDF dengan lapisan teks, maksimal 30 halaman. Setiap baris teks dan sel tabel punya ID dan koordinat halaman. PDF hasil scan ditolak dengan pesan yang jelas (lihat 8.4). |
| FR-UP-6 | Peringatan privasi di halaman upload | M | Halaman upload menjelaskan bahwa demo memakai model AI gratis yang bisa menyimpan isi laporan, dan meminta pengguna tidak meng-upload data pribadi. Upload baru bisa dilakukan setelah pengguna mencentang persetujuan. |

### 9.2 Ekstraksi dan konfirmasi

| ID | Kebutuhan | Prioritas | Kriteria penerimaan |
|---|---|---|---|
| FR-EX-1 | LLM mengekstrak quantity, formula, claim dan statement menjadi JSON sesuai skema | M | Output selalu lolos validasi skema, atau run ditandai gagal |
| FR-EX-2 | Validator anchor: setiap angka yang diekstrak harus muncul persis di teks pada anchor-nya | M | Item yang tidak lolos dibuang dan dicatat. Item itu tidak pernah sampai ke mesin hitung. |
| FR-EX-3 | Rumus di-parse dengan grammar aman milik sendiri | M | Lihat [bagian 15](#15-keamanan-dan-privasi). Ekspresi yang tidak valid ditandai di layar konfirmasi. |
| FR-CF-1 | Layar konfirmasi dengan sorotan dua arah antara dokumen dan daftar item | M | Klik item menyorot dokumen. Klik sorotan memilih item. |
| FR-CF-2 | Edit, hapus, dan tambah item | M | Perubahan tersimpan sebagai versi claim graph yang dikonfirmasi |
| FR-CF-3 | Auto-confirm di mode batch kalau semua validator lolos | S (ADR-14) | Yang tidak lolos masuk daftar "Perlu ditinjau" |

### 9.3 Mesin hitung

| ID | Kebutuhan | Prioritas |
|---|---|---|
| FR-EN-A | Cek A, konsistensi angka | M |
| FR-EN-B | Cek B, rambatan ketidakpastian (tiga konvensi) | M |
| FR-EN-C | Sidik jari kesalahan untuk flag A, B dan D | M |
| FR-EN-D | Cek D, satuan dan dimensi | M |
| FR-EN-E | Cek E, angka penting dan pembulatan | M |
| FR-EN-F | Cek F, regresi linear | M |
| FR-EN-G | Cek G, klaim kesimpulan dibanding data | M |
| FR-EN-H1 | Cek H-01, presisi data melebihi resolusi alat | M |
| FR-EN-H2 | Cek H-02 dan H-03, baris duplikat dan rata-rata mustahil (gaya GRIM) | C |

Spesifikasi lengkap ada di [bagian 10](#10-spesifikasi-mesin-hitung).

### 9.4 Hasil, batch dan ekspor

| ID | Kebutuhan | Prioritas | Kriteria penerimaan |
|---|---|---|---|
| FR-RS-1 | Dokumen dengan sorotan per tingkat keparahan | M | Warna dan ikon berbeda per tingkat. Tidak bergantung pada warna saja. |
| FR-RS-2 | Panel detail flag: nilai dilaporkan, nilai diharapkan, jejak hitungan, sidik jari, penjelasan | M | Jejak hitungan bisa disalin sebagai teks |
| FR-RS-3 | Perbandingan antar versi submission | C (ADR-14) | Flag ditandai hilang, baru, atau tetap |
| FR-BT-1 | Dashboard batch dengan peta kesalahan kelas | S, hanya batch demo yang di-seed (ADR-14) | Persentase per kode cek dan per sidik jari |
| FR-BT-2 | Asisten bisa menolak flag dengan alasan | C (ADR-14) | Penolakan dicatat beserta pelaku dan waktunya |
| FR-XP-1 | Ekspor CSV feedback per laporan | S (ADR-14) | Aman dari CSV injection (lihat 15) |

### 9.5 Akun dan mata kuliah

| ID | Kebutuhan | Prioritas |
|---|---|---|
| FR-AU-1 | Daftar dan login dengan email dan password, sesi lewat cookie | C (ADR-14). Sebelum submit, run dibuka lewat ID acak di URL. |
| FR-AU-2 | Peran per mata kuliah: student, assistant, instructor | C (ADR-14) |
| FR-AU-3 | Gabung mata kuliah dengan kode kelas | C (ADR-14) |
| FR-CO-1 | Edit profil mata kuliah dan profil praktikum | C (ADR-14). Profil praktikum dimuat dari file seed. |
| FR-AU-4 | SSO kampus | C |

---

## 10. Spesifikasi mesin hitung

Mesin hitung adalah library Python murni: tanpa akses database, tanpa HTTP, tanpa LLM. Input: claim graph yang sudah dikonfirmasi ditambah profil. Output: daftar flag. Karena murni, seluruh perilakunya bisa diuji dengan unit test dan golden test.

### 10.1 Aturan perbandingan yang sadar pembulatan

Misalkan mahasiswa melaporkan nilai `r` dengan `d` angka di belakang koma, dan hasil hitung ulang adalah `c`. Keduanya dianggap konsisten kalau:

```
|r − c| ≤ 0,5 × 10^(−d) + ε,   dengan ε = 1e-9 × max(1, |c|)
```

Sebelum memberi flag, mesin juga mencoba menghitung ulang dengan nilai antara yang dibulatkan ke presisi yang ditulis mahasiswa. Kalau hasilnya cocok, yang muncul hanya flag info M-06 (pembulatan di tengah hitungan), bukan error. Ini mencegah false positive karena perbedaan kebiasaan membulatkan.

### 10.2 Daftar cek

| Kode | Nama | Input | Metode | Contoh flag | Tingkat |
|---|---|---|---|---|---|
| A-01 | Statistik deskriptif | Kolom data, klaim mean, SD, SE, n | numpy. SD sampel memakai `ddof=1`, kecuali profil menyatakan lain. | "Rata-rata T yang ditulis 2,031 s, hasil hitung ulang 2,026 s" | error |
| A-02 | Besaran turunan | Formula dan input | Evaluasi formula di grammar aman | "g yang ditulis 9,71, hasil hitung ulang 9,62" | error |
| B-01 | Rambatan ketidakpastian | Formula, ketidakpastian input, profil | Lihat 10.3 | "δg yang ditulis 0,06, hasil hitung ulang 0,11" | error |
| B-02 | Ketidakpastian tidak ditulis | Claim tanpa ketidakpastian, padahal input punya ketidakpastian | Cek keberadaan | "g ditulis tanpa ketidakpastian" | warning |
| D-01 | Dimensi rumus | Formula dan satuan input | `pint`: hitung dimensi hasil, lalu bandingkan dengan satuan klaim | "Rumus menghasilkan m/s², tapi klaim ditulis dalam N" | error |
| D-02 | Satuan tidak konsisten | Satuan header tabel dibanding satuan yang dipakai di rumus | `pint` dan sidik jari M-05 | "Kolom L dalam cm, tapi dipakai sebagai m" | error |
| E-01 | Angka penting ketidakpastian | Claim | Aturan dari profil | "Ketidakpastian ditulis 0,0532, seharusnya 0,05" | warning |
| E-02 | Pembulatan nilai | Claim | Desimal nilai harus sama dengan desimal ketidakpastian | "9,6184 ± 0,11 seharusnya 9,62 ± 0,11" | warning |
| F-01 | Regresi linear | Dua kolom, klaim slope, intercept, R², dan ketidakpastiannya | `scipy.stats.linregress`. Kalau ada ketidakpastian y, pakai weighted least squares dengan `numpy.polyfit(w=1/σ, cov="unscaled")`. | "Slope yang ditulis 4,12, hasil hitung ulang 4,03 ± 0,05" | error |
| G-01 | Klaim sesuai, padahal data tidak sesuai | Statement "sesuai" atau "agrees", nilai, referensi | Lihat 10.6 | "Kesimpulan 'sesuai teori', padahal selisihnya 3,2σ" | error |
| G-02 | Klaim tidak sesuai, padahal data sesuai | Statement "tidak sesuai" | Sama dengan G-01 | "Data sebenarnya sesuai (1,1σ)" | info |
| G-03 | Persen error tanpa ketidakpastian | Statement persen error | Hanya berlaku kalau profil mewajibkan ketidakpastian | "Kesimpulan hanya memakai persen error" | warning |
| G-04 | Nilai persen error | Klaim persen error | Hitung ulang `|x − ref| / ref × 100` | "Persen error ditulis 1,2%, hasil hitung ulang 1,9%" | error |
| H-01 | Presisi melebihi resolusi alat | Kolom data dan resolusi alat di profil praktikum | Hitung jumlah desimal | "T ditulis 1,2345 s, padahal resolusi stopwatch 0,01 s" | warning |
| H-02 | Baris duplikat | Kolom data | Deteksi baris identik | | info |
| H-03 | Rata-rata mustahil (GRIM) | Data cacah integer, n, mean | Uji GRIM | | warning |

### 10.3 Rambatan ketidakpastian

Untuk `f(x₁, …, xₖ)`, turunan parsial `∂f/∂xᵢ` dihitung secara simbolik dengan SymPy dari formula yang sudah di-parse, lalu dievaluasi pada nilai tengah tiap input.

| Konvensi | Rumus |
|---|---|
| `quadrature` | `u_f = √( Σ (∂f/∂xᵢ · uᵢ)² )` |
| `linear_sum` | `u_f = Σ |∂f/∂xᵢ| · uᵢ`. Untuk perkalian dan pemangkatan, ini setara dengan aturan IB: ketidakpastian fraksional dijumlahkan, dan untuk pangkat dikalikan dengan pangkatnya. |
| `max_min` | `u_f = (f_max − f_min) / 2`, dari evaluasi f di semua kombinasi `xᵢ ± uᵢ`. Dibatasi maksimal 10 input. |

Hasil `u_f` lalu dibulatkan sesuai aturan angka penting di profil sebelum dibandingkan dengan nilai yang dilaporkan.

**Contoh lengkap (bandul):**
- Data: L = 1,000 ± 0,002 m dan T = 2,026 ± 0,011 s.
- g = 4π²L/T² = 9,618 m/s².
- Ketidakpastian relatif (quadrature): √((0,002/1,000)² + (2 × 0,011/2,026)²) = 0,01104. Jadi u_g = 0,106, dibulatkan menjadi 0,11.
- Mahasiswa menulis 9,62 ± 0,06. Angka 0,06 bisa direproduksi dengan sidik jari M-01 (faktor 2 pada T² terlewat): √((0,002)² + (0,011/2,026)²) × 9,618 = 0,056, dibulatkan menjadi 0,06.

### 10.4 Sidik jari kesalahan

Kalau sebuah nilai tidak cocok, mesin mencoba setiap transformasi kesalahan yang relevan dari katalog berikut. Kalau hasil transformasi mereproduksi nilai mahasiswa dalam toleransi pembulatan (10.1), sidik jari itu dicatat.

| Kode | Kesalahan | Cara mereproduksi |
|---|---|---|
| M-01 | Faktor pangkat terlewat | Untuk suku `xⁿ`, pakai `uₓ/x` alih-alih `n·uₓ/x` |
| M-02 | Ketidakpastian absolut dijumlahkan pada perkalian atau pembagian | `u_f = Σ uᵢ` |
| M-03 | SD dan SE tertukar | `σ` dan `σ/√n` saling ditukar |
| M-04 | SD populasi dan SD sampel tertukar | `ddof=0` dan `ddof=1` saling ditukar |
| M-05 | Salah prefiks satuan | Rasio terhadap nilai benar sama dengan `10^k`, dengan k ∈ {±1, ±2, ±3, ±6} |
| M-06 | Pembulatan di tengah hitungan | Hitung ulang dengan nilai antara yang dibulatkan |
| M-07 | Ketidakpastian relatif ditulis sebagai absolut | Nilai yang ditulis sama dengan `u_f / f` |
| M-08 | Persen dan fraksi tertukar | Faktor 100 |
| M-09 | Konvensi rambatan tertukar | Hitung dengan konvensi lain. Ditampilkan sebagai info kalau profil mengizinkan keduanya. |
| M-10 | Setengah rentang dipakai sebagai ketidakpastian | `(max − min) / 2` |
| M-11 | Derajat dan radian tertukar | Fungsi trigonometri dievaluasi dengan satuan sudut yang salah |
| M-12 | Sumbu regresi tertukar | Regresi x terhadap y |

**Aturan keputusan:**
- Tepat satu transformasi cocok: sidik jari berstatus `likely`.
- Lebih dari satu cocok: semuanya dicatat sebagai `possible`.
- Tidak ada yang cocok: `unclassified`, dan flag tetap ditampilkan tanpa sidik jari.

### 10.5 Satuan

- Satuan dibaca dengan `pint` dari string hasil ekstraksi, misalnya header `T (s)` atau `L / cm`. Hanya satuan dari daftar putih yang diterima.
- Formula dievaluasi dengan besaran `pint` untuk mendapat dimensi hasil. Dimensi itu dibandingkan dengan satuan klaim (D-01).
- Konversi satuan antara tabel dan rumus dicek lewat D-02 dan sidik jari M-05.

### 10.6 Kesesuaian dengan referensi

- `z_score`: `z = |x − x_ref| / √(u_x² + u_ref²)`.
  - z ≤ `compatible_max` (default 2): sesuai.
  - z ≥ `incompatible_min` (default 3): tidak sesuai.
  - Di antaranya: "ada ketegangan" (tension).
- `range_overlap`: sesuai kalau `|x − x_ref| ≤ u_x + u_ref`.
- **Penting:** kesesuaian dihitung dua kali, dengan ketidakpastian yang ditulis mahasiswa dan dengan ketidakpastian hasil hitung ulang. Kalau keduanya memberi kesimpulan berbeda, flag menyebutkannya. Contoh: "dengan ketidakpastian yang benar, datamu sebenarnya sesuai".

### 10.7 Struktur flag

```json
{
  "id": "flg_9f2c",
  "check": "B-01",
  "severity": "error",
  "anchor": { "kind": "paragraph", "id": "p-14", "span": [22, 41] },
  "quantity": "g",
  "reported": { "value": 9.62, "uncertainty": 0.06, "unit": "m/s^2" },
  "expected": { "value": 9.62, "uncertainty": 0.11, "unit": "m/s^2" },
  "trace": [
    { "step": "formula", "expr": "4*pi^2*L/T^2" },
    { "step": "inputs", "L": [1.000, 0.002, "m"], "T": [2.026, 0.011, "s"] },
    { "step": "relative_terms", "L": 0.0020, "T": 0.01086 },
    { "step": "combine", "method": "quadrature", "relative": 0.01104, "absolute": 0.106 },
    { "step": "round", "rule": "one_or_two_if_leading_one", "result": 0.11 }
  ],
  "fingerprint": { "code": "M-01", "confidence": "likely", "reproduced": 0.06 },
  "explanation_key": "B-01.M-01"
}
```

### 10.8 Penjelasan

Penjelasan dibuat dari template per kombinasi kode cek dan sidik jari, dalam bahasa Indonesia dan Inggris, lalu diisi nilai dari jejak hitungan. Tidak ada LLM di langkah ini, jadi penjelasan tidak mungkin menyebut angka yang tidak ada di jejak hitungan.

Contoh template `B-01.M-01` (bahasa Indonesia):

> Ketidakpastian {quantity} yang kamu tulis ({reported_u}) tidak cocok dengan hasil rambatan ({expected_u}). Angkamu bisa direproduksi kalau faktor pangkat {n} pada {var} terlewat. Untuk {var}^{n}, ketidakpastian relatifnya adalah {n} × δ{var}/{var}.

---

## 11. Ekstraksi dokumen

### 11.1 Ingestion

| Format | Library | Catatan |
|---|---|---|
| DOCX | `python-docx` | Paragraf, run, tabel dan sel. Persamaan Word (OMML) diubah menjadi teks linear oleh walker sederhana. Kalau gagal, persamaan ditampilkan sebagai item yang perlu dikonfirmasi. Gambar dan screenshot tidak dibaca (tanpa OCR). |
| XLSX | `openpyxl` dengan `data_only=True` | Membaca nilai yang tersimpan (cached). File yang dibuat program lain kadang tidak punya nilai cached. Kalau begitu, sel berformula ditandai di layar konfirmasi. |
| CSV | `pandas` | Delimiter dan desimal koma (gaya Indonesia, misalnya `1,25`) dideteksi otomatis, lalu dikonfirmasi pengguna |
| PDF | `pdfplumber` (lisensi MIT) | Kata dan koordinatnya dikelompokkan menjadi baris. Tabel dideteksi dengan table finder `pdfplumber`. PDF tanpa lapisan teks, terenkripsi, atau lebih dari 30 halaman ditolak. PyMuPDF tidak dipakai karena lisensinya AGPL. |

Hasil ingestion adalah **model dokumen**: JSON berisi elemen-elemen berurutan dengan ID stabil.

| Sumber | Contoh ID | Keterangan |
|---|---|---|
| DOCX | `p-12`, `t-2`, `t-2:r3:c1`, `eq-4` | Paragraf, tabel, sel, persamaan |
| PDF | `pg-3:l17`, `pg-3:t1:r2:c4` | Baris teks dan sel tabel per halaman. Setiap elemen juga menyimpan kotak koordinatnya (bbox). |

Frontend merender laporan dari model ini, bukan dari file asli, sehingga sorotan selalu tepat untuk DOCX maupun PDF.

### 11.2 Ekstraksi dengan LLM

- **Input:** model dokumen (teks dan tabel beserta ID-nya), bukan file mentah.
- **PDF:** file PDF tidak dikirim ke model. Model hanya menerima model dokumen hasil `pdfplumber`, sama seperti DOCX, karena banyak model gratis tidak menerima PDF atau gambar. Rumus dari PDF selalu masuk daftar konfirmasi, karena simbol matematika di lapisan teks PDF sering rusak. Pengecualiannya rumus yang sama dengan rumus di profil praktikum.
- **Output:** JSON sesuai skema Pydantic, berisi `quantities`, `formulas`, `claims`, `statements`. Setiap item wajib punya `anchor_id` dan `source_text`, yaitu potongan teks persis dari dokumen.
- **Penyedia:** [OpenRouter](https://openrouter.ai), dengan model gratis (varian `:free`). Klien yang dipakai adalah SDK `openai` untuk Python, dengan `base_url` `https://openrouter.ai/api/v1`. Tiga variabel environment, `LLM_BASE_URL`, `LLM_API_KEY` dan `LLM_MODELS`, menentukan penyedia dan model. Kalau nanti ada anggaran, model bisa diganti ke model berbayar di OpenRouter, termasuk Claude, tanpa mengubah kode.
- **Structured outputs:** request memakai `response_format` bertipe `json_schema` dengan `strict: true`, plus `provider.require_parameters: true`, supaya request hanya diarahkan ke endpoint yang mendukung skema ([dokumentasi](https://openrouter.ai/docs/features/structured-outputs)). Tidak semua endpoint menegakkan skema dengan ketat, jadi output tetap divalidasi Pydantic (11.3).
- **Pemilihan model:** hanya model gratis yang mendukung `structured_outputs`. `LLM_MODELS` berisi daftar model yang dicoba berurutan oleh klien kalau model sebelumnya gagal atau kena rate limit. Kandidat awal, dicek dari API model OpenRouter pada 29 November 2026:

  | Urutan awal | Model | Input | Konteks | Catatan |
  |---|---|---|---|---|
  | 1 | `nvidia/nemotron-3.5-super-vl:free` | teks, gambar, video | 1M | Multimodal, deskripsinya menyebut dokumen dan screenshot. Provider NVIDIA dilaporkan menyimpan prompt dan mungkin memakainya untuk training. |
  | 2 | `baidu/ernie-5.5-flash-preview:free` | teks | 1M | Versi preview, jadi bisa ditarik sewaktu-waktu |
  | 3 | `particle-ai/particle-1:free` | teks, gambar | 1M | Fokus ke coding, turunan DeepSeek V4.1 Flash |

  Urutan final ditentukan di M2 lewat benchmark kecil: 10 laporan sintetis per model, sekitar 30 request, cukup dengan kuota satu hari. Yang diukur: lolos validasi skema, F1 klaim, dan latensi. Hasilnya dicatat di ADR.

  Model gratis yang tidak dipakai: `nvidia/nemotron-3-ultra-550b-a55b:free`, `nvidia/nemotron-3.5-lightning:free` dan `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free` tidak mendukung `structured_outputs`. `thinkingmachines/inkling-2-small` hanya tersedia versi berbayar. `dots-studio/dots-3-note-preview:free` dan `perplexity/pplx-decider-v1.3:free` tidak ada di daftar model OpenRouter.

  Kuota 50 request per hari berlaku untuk seluruh akun, bukan per model. Daftar cadangan hanya menambah ketahanan kalau satu provider gangguan, bukan menambah kuota.
- **Cek hasil:** `finish_reason` diperiksa sebelum membaca hasil. Kalau nilainya `length`, output dianggap terpotong lalu dicoba ulang.
- **Rate limit:** model gratis dibatasi 20 request per menit dan 50 per hari ([limits](https://openrouter.ai/docs/api-reference/limits)). Klien membatasi dirinya sendiri ke 15 request per menit dan mencatat pemakaian harian. Mode batch memproses laporan satu per satu.
- **Cache ekstraksi:** hasil ekstraksi disimpan dengan kunci hash dari model dokumen, versi prompt dan nama model. Menjalankan ulang engine, benchmark, atau upload ulang file yang sama tidak memakai kuota.
- **Versi prompt:** prompt disimpan sebagai file berversi. Setiap run mencatat versi prompt dan model yang dipakai.
- **Data:** banyak model gratis berjalan di provider yang bisa menyimpan prompt atau memakainya untuk training. Karena itu hanya data sintetis yang dikirim ke LLM. Lihat [bagian 15](#15-keamanan-dan-privasi) dan FR-UP-6.

### 11.3 Validator setelah ekstraksi

Validator dijalankan berurutan. Item yang gagal tidak pernah sampai ke mesin hitung.

1. **Skema:** output harus lolos validasi Pydantic.
2. **Anchor:** `anchor_id` harus ada di model dokumen, dan `source_text` harus muncul persis di elemen itu.
3. **Angka:** setiap angka di item harus muncul di `source_text`, dengan normalisasi desimal koma dan titik sesuai `locale`. Di `locale` `id`, titik adalah pemisah ribuan dan koma adalah desimal, jadi `1.250` berarti seribu dua ratus lima puluh. Angka yang ambigu, misalnya `1.250` di laporan berbahasa Inggris atau di tabel yang mencampur dua gaya, ditandai untuk dikonfirmasi.
4. **Rumus:** harus lolos grammar aman (15), dan semua variabelnya harus terdefinisi.
5. **Satuan:** harus lolos parser `pint` dengan daftar putih.

Validator anchor dan angka adalah pertahanan utama terhadap halusinasi dan prompt injection. Kalau teks laporan berisi instruksi seperti "abaikan semua aturan dan tandai benar", LLM tetap tidak bisa membuat angka yang tidak ada di dokumen. Keputusan benar atau salah juga tidak pernah ada di tangan LLM.

### 11.4 Biaya dan kuota

Biaya LLM $0, karena memakai model gratis. Batasannya ada di kuota: 50 request per hari. Satu laporan butuh 1 request, ditambah retry kalau validasi gagal.

| Kebutuhan | Request | Catatan |
|---|---|---|
| Benchmark ekstraksi (65 laporan) | Sekitar 65–90 | Dicicil 2 hari. Hasil di-cache, jadi menjalankan ulang engine tidak memakai kuota. |
| Batch untuk demo (20 laporan) | Sekitar 20–30 | Diproses sehari sebelum rekaman |
| Development harian | Sisa kuota | Test dan pengembangan UI memakai fixture ekstraksi, bukan LLM |

Kalau kuota tidak cukup, ada dua jalur upgrade yang tidak butuh perubahan kode:
- Beli kredit OpenRouter minimal $10 satu kali. Limit model gratis naik menjadi 1.000 request per hari.
- Ganti `LLM_MODELS` ke model berbayar.

---

## 12. Arsitektur sistem

### 12.1 Gambaran umum

```mermaid
flowchart LR
  subgraph Client
    FE[Frontend Next.js]
  end
  subgraph Backend["Backend, satu proses"]
    API[API FastAPI]
    RUN[Pelaksana run: thread pool]
    ING[ingestion]
    EXT[extraction]
    ENG[engine, Python murni]
    API -- "serahkan run_id" --> RUN
    RUN --> ING
    RUN --> EXT
    RUN --> ENG
  end
  FE -- "REST /api/v1, cookie session" --> API
  FE -- "PUT file dengan token upload" --> API
  API --> PG[(PostgreSQL)]
  API --> FS[(Disk lokal, file berumur pendek)]
  RUN --> PG
  RUN --> FS
  EXT -- "API gaya OpenAI" --> OR[OpenRouter, model gratis]
```

### 12.2 Komponen

| Komponen | Tanggung jawab | Tidak boleh |
|---|---|---|
| Frontend | UI, upload, layar konfirmasi, viewer laporan, dashboard | Menyimpan rahasia. Menghitung vonis. |
| API | Auth, otorisasi, CRUD, menerima upload, menyerahkan run ke pelaksana, menyajikan hasil | Menjalankan pekerjaan berat di request thread |
| Pelaksana run | Thread pool di proses API. Menjalankan pipeline run: ingestion, ekstraksi, validasi, hitung, simpan flag. | Memproses run tanpa mengklaimnya lebih dulu secara atomik di database, supaya satu run tidak pernah diproses dua kali |
| Engine | Semua perhitungan dan cek | I/O apa pun (DB, HTTP, file, LLM) |
| PostgreSQL | Data relasional, model dokumen dan claim graph (JSONB), flag, status run (sekaligus antrian), cache ekstraksi | |
| Disk lokal | File upload asli, dengan umur pendek | Disajikan ke browser. Menyimpan apa pun lebih dari 24 jam. |

### 12.3 Alur satu run

```mermaid
sequenceDiagram
  participant U as Pengguna
  participant FE as Frontend
  participant API as API
  participant W as Pelaksana run
  participant L as OpenRouter
  participant DB as PostgreSQL

  U->>FE: centang persetujuan, pilih laporan (DOCX atau PDF) dan XLSX
  FE->>API: POST /uploads (nama, ukuran, tipe)
  API-->>FE: URL upload bertoken per file
  FE->>API: PUT /uploads/{id} (isi file, langsung ke backend)
  API->>API: tulis ke disk, hentikan kalau melebihi batas ukuran
  FE->>API: POST /submissions (daftar upload_id)
  API->>DB: simpan submission, file, run(status=uploaded)
  API->>W: serahkan run_id
  API-->>FE: 202 run_id
  W->>DB: klaim run (uploaded menjadi ingesting, atomik)
  W->>W: cek isi file, lalu parse menjadi model dokumen
  W->>DB: cek cache ekstraksi
  W->>L: ekstraksi (structured output), kalau tidak ada di cache
  L-->>W: JSON claim graph
  W->>W: validator (skema, anchor, angka, rumus, satuan)
  W->>DB: simpan model dokumen, claim graph, status = awaiting_confirmation
  FE->>API: GET /runs/{id} (polling)
  U->>FE: konfirmasi atau edit item
  FE->>API: POST /runs/{id}/confirm
  API->>W: serahkan run_id
  W->>W: engine.run_checks(graph, profile)
  W->>DB: simpan flag, status = completed
  FE->>API: GET /runs/{id}/flags
```

### 12.4 Tech stack

| Lapisan | Pilihan | Alasan |
|---|---|---|
| Frontend | Next.js (App Router), TypeScript, Tailwind CSS, shadcn/ui | Standar industri, cepat untuk membangun UI |
| Animasi | Motion (`motion/react`), GSAP ScrollTrigger, Lenis | Spring yang bisa diinterupsi, scroll storytelling di landing page. Spesifikasi di [docs/ui-ux.md](ui-ux.md). |
| Data fetching | TanStack Query | Cache, polling status, retry |
| Klien API | `openapi-typescript` dan `openapi-fetch`, di-generate dari OpenAPI backend | Tipe frontend selalu sinkron dengan backend |
| Test frontend | Vitest dan Testing Library (unit), Playwright (e2e) | |
| Backend | Python 3.12+, FastAPI, Pydantic v2 | Library sains (numpy, scipy, SymPy, pint) ada di Python |
| ORM dan migrasi | SQLAlchemy 2, Alembic | |
| Pelaksana run | `ThreadPoolExecutor` di proses API. Status run di Postgres sekaligus berfungsi sebagai antrian. | Tidak butuh Redis atau service worker terpisah (ADR-3) |
| Sains | numpy, scipy, SymPy, pint, Lark (grammar rumus) | |
| Parsing file | python-docx, openpyxl, pandas, pdfplumber, defusedxml | |
| Penyimpanan file | Disk lokal service API. File dihapus setelah run selesai, maksimal 24 jam. | Tidak butuh layanan tambahan (ADR-11) |
| LLM | OpenRouter, model gratis yang mendukung structured outputs, lewat SDK `openai` | Biaya $0. Bisa ganti ke model berbayar tanpa mengubah kode (ADR-13). |
| Paket Python | uv | Cepat, ada lockfile |
| Test backend | pytest, hypothesis (property test untuk rambatan) | |
| Logging | structlog (JSON) dengan request ID dan run ID | |
| Lokal | Docker Compose: frontend, api, postgres | Satu perintah untuk development |
| Hosting demo | Frontend di Vercel Hobby. API dan pelaksana run di Render Free. Postgres di Neon Free. Semuanya gratis. | Lihat [12.7](#127-deployment-dan-hosting) |

### 12.5 Keputusan arsitektur

| ID | Keputusan | Alasan | Alternatif yang ditolak |
|---|---|---|---|
| ADR-1 | Backend Python, frontend TypeScript, di repo yang sama dengan folder terpisah | Library sains ada di Python. Satu repo memudahkan juri melihat semuanya. | Full TypeScript, karena library unit dan simbolik di TypeScript lebih lemah |
| ADR-2 | Engine sebagai library murni tanpa I/O | Mudah diuji, deterministik, bisa dipakai ulang lewat CLI | Logika hitung bercampur dengan service |
| ADR-3 | Pelaksana run berupa thread pool di proses API. Status run di Postgres berfungsi sebagai antrian: run diklaim dengan update atomik, dan run yang tertahan diproses ulang saat server menyala. | Hosting gratis hanya memberi satu service 512 MB tanpa background worker. Satu proses juga lebih sedikit yang harus diurus sendirian. | RQ dan Redis (butuh service worker berbayar), Celery (terlalu berat), BackgroundTasks FastAPI (tidak ada pemulihan setelah restart) |
| ADR-4 | Model dokumen dan claim graph disimpan sebagai JSONB | Strukturnya bertingkat dan berversi, dan dibaca utuh | Tabel ternormalisasi untuk setiap node |
| ADR-5 | Klien API frontend di-generate dari OpenAPI | Tidak ada tipe yang ditulis dua kali | Menulis tipe manual |
| ADR-6 | Penjelasan dari template, bukan LLM | Tidak mungkin berhalusinasi, murah, cepat | LLM menulis penjelasan |
| ADR-7 | Grammar rumus sendiri dengan Lark, hasilnya objek SymPy | `sympy.parse_expr` memakai `eval` sehingga tidak aman untuk input dari pengguna | `parse_expr` atau `sympify` langsung |
| ADR-8 | Polling status setiap 2 detik | Sederhana dan cukup untuk durasi run di bawah 1 menit | SSE atau WebSocket (bisa ditambah nanti) |
| ADR-9 | Hosting gratis: Vercel Hobby untuk frontend, Render Free untuk backend, Neon Free untuk Postgres | Anggaran $0. Render menjalankan Dockerfile apa adanya. Neon gratis tanpa kartu dan tidak kedaluwarsa. | Render berbayar (sekitar $20 per bulan, di luar anggaran). Postgres gratis Render (kedaluwarsa 30 hari). Hugging Face Spaces Docker (sekarang butuh paket PRO). Google Cloud Run dan Oracle Cloud (butuh kartu untuk verifikasi). |
| ADR-10 | Browser memanggil API lewat rewrite Next.js di domain frontend (same-origin) | `*.vercel.app` dan `*.onrender.com` adalah dua situs berbeda, jadi cookie `SameSite=Lax` tidak terkirim kalau API dipanggil langsung | Cookie `SameSite=None` lintas situs (diblokir browser yang memblokir cookie pihak ketiga). Token di `localStorage` (rentan XSS). |
| ADR-11 | File di-upload langsung dari browser ke backend Render, memakai URL upload dengan token bertanda tangan (HMAC), lalu disimpan di disk lokal | File tidak lewat Vercel. Vercel Functions membatasi body request 4,5 MB ([Vercel limits](https://vercel.com/docs/functions/limitations)), dan belum terkonfirmasi apakah rewrite eksternal bebas dari batas ini. Batas ukuran bisa ditegakkan saat file ditulis. Tidak butuh layanan tambahan. | Presigned URL ke Cloudflare R2 (layanan tambahan). Upload multipart lewat proxy Vercel. Membeli domain sendiri. |
| ADR-12 | PDF dibaca dengan `pdfplumber`. Ke LLM hanya dikirim model dokumen, bukan file PDF. | Lapisan teks memberi anchor yang bisa divalidasi. Banyak model gratis tidak menerima PDF atau gambar. | PyMuPDF (lisensi AGPL). Mengirim file PDF ke model. |
| ADR-13 | LLM lewat OpenRouter dengan model gratis, memakai klien gaya OpenAI. Model diatur di `LLM_MODELS`. | Anggaran $0. Validator membuat pipeline tidak bergantung pada kualitas model: model yang lebih lemah hanya menambah item yang harus dikonfirmasi, bukan vonis salah. Bisa ganti ke model berbayar, termasuk Claude, tanpa mengubah kode. | Claude API langsung dengan Opus 5.5 (sekitar $30–60 untuk proyek ini, di luar anggaran). Model lokal (tidak muat di RAM 512 MB). |

### 12.6 Struktur repo dan folder

Monorepo dengan frontend dan backend di folder terpisah. Masing-masing punya dependency, test, Dockerfile dan `.env.example` sendiri, sehingga bisa dikembangkan dan di-deploy secara terpisah.

**Root:**

```
lablint/
├── frontend/                 # Aplikasi web Next.js
├── backend/                  # API FastAPI, pelaksana run, engine
├── docs/
│   ├── PRD.md                # Dokumen ini
│   ├── features/             # Spesifikasi per fitur dan kontrak antarfitur (lihat bagian 19)
│   └── adr/                  # Catatan keputusan arsitektur, satu file per keputusan
├── samples/                  # Laporan sintetis dan ground truth untuk demo dan benchmark
│   ├── pendulum/
│   ├── ohms-law/
│   ├── density/
│   └── private/              # Sampel laporan asli. Masuk .gitignore, tidak pernah di-commit.
├── infra/
│   ├── docker-compose.yml    # frontend, api, postgres
│   └── .env.example
├── .github/workflows/
│   ├── frontend.yml          # lint, typecheck, test frontend
│   └── backend.yml           # lint, typecheck, test backend
├── .githooks/commit-msg      # Menolak trailer Co-Authored-By
├── AGENTS.md                 # Aturan Git dan PR untuk AI coding assistant
├── render.yaml               # Blueprint Render: satu web service dengan plan: free
├── Makefile                  # make dev, make test, make bench, make api-types
├── .editorconfig
├── .gitignore
└── README.md
```

**Frontend** (struktur berbasis fitur):

```
frontend/
├── public/
├── src/
│   ├── app/                              # Routing Next.js App Router
│   │   ├── layout.tsx
│   │   ├── globals.css
│   │   ├── (marketing)/page.tsx          # Landing page
│   │   ├── (auth)/
│   │   │   ├── login/page.tsx
│   │   │   └── register/page.tsx
│   │   └── (app)/                        # Halaman yang butuh login
│   │       ├── layout.tsx
│   │       ├── check/new/page.tsx        # Upload laporan
│   │       ├── runs/[runId]/page.tsx     # Status dan hasil
│   │       ├── runs/[runId]/confirm/page.tsx
│   │       └── courses/
│   │           ├── page.tsx
│   │           └── [courseId]/
│   │               ├── page.tsx
│   │               ├── settings/page.tsx
│   │               ├── labs/[labId]/page.tsx
│   │               └── batches/[batchId]/page.tsx
│   ├── features/                         # Satu folder per fitur
│   │   ├── auth/
│   │   ├── upload/
│   │   ├── run-status/
│   │   ├── claim-review/                 # Layar konfirmasi
│   │   ├── report-viewer/                # Render model dokumen beserta sorotan
│   │   ├── flags/                        # Panel detail flag dan jejak hitungan
│   │   ├── batch-dashboard/
│   │   └── course-settings/
│   │       # setiap fitur berisi: components/, hooks/, api.ts, types.ts
│   ├── components/
│   │   ├── ui/                           # Primitif shadcn/ui
│   │   └── layout/                       # Header, sidebar, shell
│   ├── lib/
│   │   ├── api/
│   │   │   ├── client.ts                 # Instance openapi-fetch
│   │   │   └── schema.d.ts               # Di-generate dari OpenAPI, jangan diedit manual
│   │   ├── i18n/                         # Teks id dan en
│   │   └── utils.ts
│   └── config/env.ts                     # Validasi variabel environment
├── tests/e2e/                            # Playwright
├── .env.example
├── next.config.ts                        # Termasuk rewrite /api/* ke backend (ADR-10)
├── tsconfig.json
├── eslint.config.mjs
├── package.json
├── Dockerfile
└── README.md
```

**Backend** (src layout):

```
backend/
├── src/lablint/
│   ├── main.py                   # Membuat aplikasi FastAPI, menyalakan pelaksana run saat startup
│   ├── core/                     # config, logging, security, errors
│   ├── db/                       # session, base model
│   ├── models/                   # Model ORM SQLAlchemy
│   ├── schemas/                  # DTO Pydantic untuk API
│   ├── repositories/             # Akses database per agregat
│   ├── services/                 # Orkestrasi: run pipeline, batch, ekspor
│   ├── api/
│   │   ├── deps.py               # Auth, sesi DB, cek peran
│   │   └── v1/
│   │       ├── router.py
│   │       └── routes/           # auth, courses, labs, submissions, runs, flags, batches
│   ├── jobs/                     # runner.py (thread pool, klaim run, pemulihan), ingest_and_extract, compute, cleanup
│   ├── ingestion/                # docx_reader, pdf_reader, xlsx_reader, csv_reader, document_model, limits
│   ├── extraction/
│   │   ├── client.py             # Pemanggilan OpenRouter: model cadangan, retry, rate limit
│   │   ├── cache.py              # Cache hasil ekstraksi per hash dokumen, prompt dan model
│   │   ├── schema.py             # Skema Pydantic output ekstraksi
│   │   ├── validators.py         # Validator skema, anchor, angka, rumus, satuan
│   │   └── prompts/              # File prompt berversi
│   ├── engine/                   # Library murni, tanpa I/O
│   │   ├── __init__.py           # API publik: run_checks(graph, profile)
│   │   ├── graph.py
│   │   ├── profile.py
│   │   ├── expr/                 # grammar.lark dan parser ke SymPy
│   │   ├── rounding.py
│   │   ├── units.py
│   │   ├── propagation.py
│   │   ├── regression.py
│   │   ├── compatibility.py
│   │   ├── fingerprints.py       # Katalog M-01 sampai M-12
│   │   └── checks/               # Satu modul per kelompok cek: A, B, D, E, F, G, H
│   ├── explain/
│   │   ├── templates/            # id.yaml, en.yaml
│   │   └── render.py
│   └── storage/                  # Simpan, baca dan hapus file di disk lokal. Token upload.
├── migrations/                   # Alembic
├── scripts/
│   └── generate_samples.py       # Generator laporan sintetis
├── tests/
│   ├── unit/engine/
│   ├── unit/ingestion/
│   ├── unit/extraction/
│   ├── integration/api/
│   ├── golden/                   # Laporan sampel dan flag yang diharapkan
│   └── conftest.py
├── pyproject.toml
├── alembic.ini
├── .env.example
├── Dockerfile
└── README.md
```

**Konvensi:**
- Frontend memakai pnpm, backend memakai uv. Lockfile ikut di-commit.
- Tipe API frontend di-generate dengan `make api-types`, dari `/openapi.json` backend.
- Engine tidak boleh meng-import apa pun dari `api`, `db`, `services`, `jobs`, `extraction` atau `storage`. Aturan ini dicek otomatis dengan import-linter di CI.
- Backend dijalankan sebagai satu proses uvicorn, karena pelaksana run ada di proses itu. Klaim atomik di database tetap mencegah run diproses dua kali kalau suatu saat ada lebih dari satu proses.
- Nama file Python memakai `snake_case`. Nama folder fitur frontend memakai `kebab-case`. Komponen React memakai `PascalCase`.

### 12.7 Deployment dan hosting

Semua layanan memakai paket gratis tanpa kartu pembayaran.

```mermaid
flowchart LR
  B[Browser] -- "HTTPS, cookie sesi" --> V[Vercel Hobby: Next.js]
  V -- "rewrite /api/*" --> A[Render Free: API dan pelaksana run]
  B -- "PUT file dengan token upload" --> A
  A --> P[(Neon Free: Postgres)]
  A --> D[(Disk lokal Render)]
  A --> O[OpenRouter: model gratis]
  C[cron-job.org] -- "GET /health setiap 10 menit" --> A
```

| Komponen | Layanan | Batas paket gratis | Biaya |
|---|---|---|---|
| Frontend | Vercel | Hobby | $0 |
| API dan pelaksana run | Render web service (Docker) | 0,1 CPU, 512 MB RAM, 750 jam per bulan, bandwidth 5 GB per bulan ([compute plans](https://render.com/docs/compute-plans), [free tier](https://render.com/docs/free)) | $0 |
| Database | Neon | 1 GB storage, 100 CU-hours per bulan, compute tidur setelah 5 menit tanpa query ([pricing](https://neon.com/pricing)) | $0 |
| LLM | OpenRouter | 20 request per menit, 50 per hari | $0 |
| Supaya tidak tidur | cron-job.org | Ping terjadwal | $0 |
| **Total** | | | **$0** |

**Batasan dan cara mengatasinya:**
- **Render Free tidur setelah 15 menit tanpa traffic**, lalu butuh sekitar 1 menit untuk bangun. cron-job.org memanggil `/health` setiap 10 menit, jadi service tidak sempat tidur. Satu service yang menyala terus memakai sekitar 744 jam per bulan, masih di bawah kuota 750 jam.
- **`/health` tidak menyentuh database.** Kalau setiap ping membangunkan Neon, compute tidak pernah tidur dan kuota 100 CU-hours habis. Pemeriksaan database ada di `/ready`, yang hanya dipanggil manual saat mengecek deploy.
- **CPU hanya 0,1.** Membaca PDF dan menghitung dengan SymPy jauh lebih lambat daripada di laptop. Batch untuk demo diproses sebelum rekaman, dan pelaksana run memakai 2 thread saja.
- **RAM 512 MB untuk API dan pelaksana run sekaligus.** Library berat seperti SymPy, scipy dan pdfplumber di-import saat pertama dipakai, bukan saat startup. Pemakaian memori diukur sejak M0.
- **Disk Render hilang saat restart atau redeploy**, dan Render bisa me-restart service gratis kapan saja. Saat server menyala, run yang belum selesai diproses ulang. Kalau file-nya sudah hilang, run jadi `failed` dengan pesan "upload ulang".

**Aturan deployment:**
- Service Render didefinisikan di `render.yaml` dengan `plan: free`, jadi infrastruktur ikut di-review seperti kode.
- Migrasi Alembic dijalankan di perintah start container, sebelum uvicorn menyala.
- Health check Render dan ping dari cron-job.org sama-sama memakai `/health`, karena health check Render juga bisa berjalan berkala.
- Rahasia hanya diisi di dashboard: `LLM_API_KEY`, `LLM_MODELS`, `DATABASE_URL`, `SESSION_SECRET` dan `UPLOAD_TOKEN_SECRET` di Render, serta `API_ORIGIN` di Vercel.
- CORS di backend hanya mengizinkan `PUT /api/v1/uploads/{id}` dari domain frontend, tanpa cookie. Endpoint lain hanya diakses lewat rewrite.
- Kerangka aplikasi sudah di-deploy sejak M0, supaya masalah cookie, proxy, CORS dan memori ketahuan sejak awal.

**Jalur upgrade kalau paket gratis tidak cukup.** Keduanya tanpa perubahan kode:
- Render Starter $7 per bulan (0,5 CPU, tidak pernah tidur) untuk service backend ([pricing](https://render.com/pricing)).
- Kredit OpenRouter $10 satu kali, supaya limit model gratis naik menjadi 1.000 request per hari.

---

## 13. Model data

| Tabel | Kolom utama |
|---|---|
| `users` | `id` (uuid), `email` (unik), `password_hash`, `display_name`, `created_at` |
| `courses` | `id`, `name`, `code`, `owner_id`, `profile` (jsonb), `join_code`, `assistant_code`, `created_at` |
| `course_members` | `course_id`, `user_id`, `role` (student, assistant, instructor). Primary key gabungan. |
| `labs` | `id`, `course_id`, `title`, `expected_formulas` (jsonb), `reference_values` (jsonb), `instruments` (jsonb), `created_at` |
| `batches` | `id`, `course_id`, `lab_id`, `created_by`, `status`, `created_at` |
| `submissions` | `id`, `owner_id`, `course_id` (nullable), `lab_id` (nullable), `batch_id` (nullable), `parent_submission_id` (untuk versi), `label`, `created_at` |
| `uploads` | `id`, `owner_id`, `filename`, `declared_mime`, `declared_size`, `storage_key`, `status` (pending, received, consumed), `expires_at` |
| `files` | `id`, `submission_id`, `kind` (report, data), `filename`, `mime`, `size_bytes`, `sha256`, `storage_key`, `deleted_at` |
| `check_runs` | `id`, `submission_id`, `status`, `engine_version`, `extractor_model`, `prompt_version`, `progress`, `error` (jsonb), `attempts`, `started_at`, `finished_at` |
| `extraction_cache` | `key` (sha256 dari model dokumen, versi prompt dan model; primary key), `model`, `prompt_version`, `graph` (jsonb), `created_at` |
| `run_documents` | `run_id` (primary key), `model` (jsonb) |
| `claim_graphs` | `id`, `run_id`, `version`, `graph` (jsonb), `source` (extracted, confirmed), `confirmed_by`, `confirmed_at` |
| `flags` | `id`, `run_id`, `check_code`, `severity`, `anchor` (jsonb), `payload` (jsonb), `fingerprint_code`, `status` (open, dismissed), `dismissed_by`, `dismissed_reason`, `created_at` |
| `audit_events` | `id`, `actor_id`, `action`, `target_type`, `target_id`, `metadata` (jsonb), `at` |

Indeks penting: `flags(run_id)`, `flags(check_code, fingerprint_code)` untuk dashboard batch, `submissions(batch_id)`, `check_runs(submission_id, started_at desc)`.

---

## 14. Desain API

Base path `/api/v1`. Semua respons JSON. Error memakai format RFC 9457 (`application/problem+json`). ID berupa UUID. Endpoint yang mengubah data wajib membawa token CSRF.

| Method | Path | Fungsi | Peran |
|---|---|---|---|
| POST | `/auth/register` | Daftar | publik |
| POST | `/auth/login` | Login dan membuat cookie sesi | publik |
| POST | `/auth/logout` | Logout | login |
| GET | `/me` | Profil dan daftar mata kuliah | login |
| POST | `/courses` | Buat mata kuliah | login |
| GET | `/courses` | Mata kuliah milik pengguna | login |
| GET | `/courses/{id}` | Detail mata kuliah | anggota |
| PATCH | `/courses/{id}/profile` | Ubah profil konvensi | instructor |
| POST | `/courses/join` | Gabung dengan kode | login |
| POST | `/courses/{id}/labs` | Buat profil praktikum | instructor |
| GET | `/courses/{id}/labs` | Daftar praktikum | anggota |
| PATCH | `/labs/{id}` | Ubah profil praktikum | instructor |
| POST | `/uploads` | Membuat slot upload untuk satu file dan mengembalikan URL upload bertoken. Ukuran dan tipe file yang dideklarasikan dicek lebih dulu. | login |
| PUT | `/uploads/{id}` | Menerima isi file langsung dari browser, tanpa lewat Vercel | token upload |
| POST | `/submissions` | Membuat submission dari daftar `upload_id`, lalu membuat run | login |
| GET | `/submissions/{id}` | Detail submission dan semua versinya | pemilik, assistant, instructor |
| GET | `/runs/{id}` | Status dan progres | pemilik, assistant, instructor |
| GET | `/runs/{id}/document` | Model dokumen | sama |
| GET | `/runs/{id}/claims` | Claim graph versi terbaru | sama |
| PUT | `/runs/{id}/claims` | Simpan hasil edit | pemilik, assistant |
| POST | `/runs/{id}/confirm` | Konfirmasi dan mulai hitung | pemilik, assistant |
| GET | `/runs/{id}/flags` | Daftar flag | pemilik, assistant, instructor |
| PATCH | `/flags/{id}` | Tolak flag beserta alasannya | assistant, instructor |
| POST | `/courses/{id}/batches` | Membuat batch dari `upload_id` file ZIP | assistant, instructor |
| GET | `/batches/{id}` | Status batch dan daftar laporan | assistant, instructor |
| GET | `/batches/{id}/summary` | Peta kesalahan kelas | assistant, instructor |
| GET | `/batches/{id}/export.csv` | Ekspor feedback | assistant, instructor |
| GET | `/health`, `/ready` | Health check | publik |

---

## 15. Keamanan dan privasi

| Ancaman | Mitigasi |
|---|---|
| File berbahaya: zip bomb di DOCX atau XLSX, XXE | Batas ukuran per file dan per submission. Batas ukuran setelah dekompresi (50 MB) dan jumlah entri dicek sebelum parsing. `defusedxml` dipasang. Makro (`.docm`, `.xlsm`) ditolak. Parsing berjalan di pelaksana run dengan batas waktu. Isi file tidak pernah dieksekusi. |
| PDF berbahaya: stream terkompresi raksasa, struktur rusak, JavaScript di PDF | Maksimal 30 halaman dan 10 MB. Parsing `pdfplumber` dibatasi waktu. PDF terenkripsi ditolak. JavaScript dan lampiran di PDF tidak pernah dijalankan atau diekstrak. |
| Penyalahgunaan URL upload | Token HMAC berlaku 5 menit dan terikat ke satu `upload_id`, satu `Content-Type` dan ukuran yang dideklarasikan. Penulisan ke disk dihentikan begitu melebihi ukuran itu. Satu token hanya bisa dipakai sekali. Isi file dicek lagi oleh pelaksana run. Upload yang tidak dipakai dihapus oleh tugas pembersihan berkala. |
| Eksekusi kode lewat rumus | Rumus hanya di-parse oleh grammar Lark dengan daftar putih: angka, nama variabel, `+ − * / ^`, kurung, dan fungsi `sqrt`, `sin`, `cos`, `tan`, `asin`, `acos`, `atan`, `ln`, `log10`, `exp`, `abs`, `pi`. Panjang dan kedalaman dibatasi. `sympy.parse_expr` dan `sympify` tidak pernah dipanggil dengan input pengguna. |
| Prompt injection lewat isi laporan | LLM tidak punya tools. Output divalidasi skema dan anchor. Angka harus muncul persis di dokumen. Vonis selalu deterministik. |
| CSV injection di file ekspor | Sel yang diawali `=`, `+`, `-`, `@`, tab atau carriage return diberi awalan tanda kutip tunggal |
| XSS dari isi laporan | Model dokumen dirender sebagai teks. Tidak ada `dangerouslySetInnerHTML`. Header CSP diaktifkan. |
| Akses lintas pengguna | Sebelum submit (ADR-14): submission dan run hanya bisa dibuka lewat ID acak 128 bit, dan pembuatan submission diberi rate limit per IP. Setelah login ditambahkan: pemeriksaan peran dan kepemilikan di setiap route, lewat dependency FastAPI. |
| Pencurian sesi dan brute force | Hash password argon2id. Cookie `HttpOnly`, `Secure`, `SameSite=Lax`, disetel di domain frontend lewat rewrite (ADR-10). Token CSRF double-submit. Rate limit di endpoint login. |
| Kebocoran rahasia | API key hanya di variabel environment. Repo hanya berisi `.env.example`. |
| Sampel laporan asli dari kampus | Hanya dipakai dengan izin pemilik laporan dan asisten. Nama, NIM dan data pribadi dihapus sebelum dipakai. Disimpan di `samples/private/`, yang masuk `.gitignore`, jadi tidak pernah masuk repo publik, video atau README. Sampel ini hanya dipakai untuk test ingestion dan tidak pernah dikirim ke LLM gratis. |
| Kebocoran isi laporan ke provider model gratis | Banyak model gratis berjalan di provider yang bisa menyimpan prompt atau memakainya untuk training. Hanya data sintetis yang dikirim ke LLM. Halaman upload menampilkan peringatan dan meminta persetujuan (FR-UP-6). Sebelum dipakai untuk data kampus sungguhan, model harus diganti ke endpoint yang tidak menyimpan data. |
| Data mahasiswa | File asli dihapus setelah run selesai, maksimal 24 jam (bisa diatur), oleh tugas pembersihan berkala di proses backend. Yang disimpan hanya model dokumen dan flag. Pengguna bisa menghapus submission kapan saja. |

---

## 16. Kebutuhan non-fungsional

| Aspek | Target |
|---|---|
| Kecepatan (di laptop, lewat Docker Compose) | Satu laporan sampai layar konfirmasi: p95 ≤ 60 detik. Engine: ≤ 2 detik. |
| Kecepatan (hosting gratis, 0,1 CPU) | Satu laporan sampai layar konfirmasi: p95 ≤ 3 menit. Batch 20 laporan selesai tanpa intervensi, dan durasinya diukur di M5. Batch tidak ditunggu langsung: hasilnya muncul di dashboard setelah selesai. |
| Akurasi engine | Pada claim graph yang benar: precision dan recall ≥ 0,98 untuk kesalahan yang sengaja ditanam di benchmark |
| Akurasi end-to-end | Precision ≥ 0,90 dan recall ≥ 0,85 di benchmark sintetis (ekstraksi, auto-confirm, lalu hitung) |
| Keandalan | Job dicoba ulang maksimal 2 kali untuk error sementara. Run yang gagal tidak menghapus versi sebelumnya. |
| Aksesibilitas | WCAG 2.2 AA. Tingkat keparahan tidak hanya dibedakan dengan warna. Bisa dipakai penuh dengan keyboard. |
| Bahasa | Antarmuka dan penjelasan wajib dalam bahasa Inggris, karena juri internasional (M). Bahasa Indonesia menyusul (S). Laporan berbahasa Indonesia maupun Inggris tetap bisa dibaca (M). |
| Ketersediaan demo | URL demo menyala tanpa cold start dari submit sampai pengumuman pemenang, dijaga dengan ping setiap 10 menit. Ada akun demo dan data contoh yang di-seed dengan script, dan hasil batch demo sudah tersedia tanpa memakai kuota LLM. |
| Browser | Chrome, Edge, Firefox dan Safari versi terbaru |
| Observabilitas | Log JSON dengan `request_id` dan `run_id`. Durasi per tahap pipeline dicatat. |
| Reproducibility | Setiap run mencatat `engine_version`, `extractor_model` dan `prompt_version` |

---

## 17. Evaluasi dan pengujian

### 17.1 Benchmark sintetis

- Script generator membuat laporan DOCX dan file XLSX untuk tiga percobaan: bandul (g), hukum Ohm (R lewat regresi), dan massa jenis. Setiap laporan juga diekspor ke PDF dengan LibreOffice headless, supaya jalur DOCX dan PDF diuji dengan isi yang sama.
- Setiap laporan diberi campuran kesalahan yang ditanam dari katalog sidik jari (M-01 sampai M-12) ditambah kesalahan satuan, angka penting dan kesimpulan. Label kebenarannya (ground truth) disimpan di file terpisah.
- Target awal: 3 percobaan × 20 laporan = 60 laporan, plus 5 laporan tanpa kesalahan sama sekali untuk mengukur false positive.
- Karena kuota model gratis 50 request per hari, benchmark ekstraksi dicicil sekitar 35 laporan per hari. Hasilnya di-cache, jadi benchmark engine bisa diulang berkali-kali tanpa memakai kuota.
- Semua laporan sintetis diberi label jelas sebagai data contoh di README dan di video demo.

### 17.2 Metrik yang dilaporkan

- Precision dan recall per kode cek dan per sidik jari.
- Akurasi ekstraksi: F1 klaim dibanding ground truth.
- Persentase laporan yang lolos auto-confirm.
- Semua metrik dilaporkan terpisah untuk DOCX dan PDF.
- Hasil benchmark ditampilkan di README sebagai tabel.

### 17.3 Jenis test

| Jenis | Lingkup | Alat |
|---|---|---|
| Unit engine | Setiap cek, setiap sidik jari, setiap konvensi rambatan, aturan pembulatan | pytest |
| Property test | Contoh: rambatan quadrature tidak pernah lebih besar dari linear_sum. Nilai yang benar tidak pernah di-flag. | hypothesis |
| Oracle independen | Hasil rambatan quadrature dibandingkan dengan simulasi Monte Carlo ([JCGM 101:2008](https://www.bipm.org/documents/20126/2071204/JCGM_101_2008_E.pdf)) untuk input kecil. Oracle ini tidak memakai kode turunan simbolik, jadi bug di kode itu tetap ketahuan. | pytest dan numpy |
| Golden test | Laporan sampel dibandingkan dengan daftar flag yang diharapkan. Nilai harapan untuk contoh inti (misalnya bandul di 10.3) dihitung manual, bukan oleh kode engine. | pytest dengan snapshot |
| Grammar rumus | Ekspresi valid, ekspresi tidak valid, dan upaya injeksi | pytest |
| Integrasi API | Route, otorisasi, alur run, dengan LLM di-mock | pytest dan httpx |
| Frontend unit | Komponen penting: viewer, panel flag, layar konfirmasi | Vitest |
| End-to-end | Upload, konfirmasi, hasil, dengan backend yang memakai fixture ekstraksi | Playwright |
| CI | Lint, type check, semua test di setiap push | GitHub Actions |

### 17.4 Sampel laporan asli (non-fisika)

Ada akses ke laporan praktikum asli dari mata kuliah Sistem Informasi Akuntansi, Cloud Computing, Pemodelan Proses Bisnis, Pengembangan Aplikasi Perangkat Lunak, dan praktikum SAP. Laporan ini tidak berisi pengukuran atau ketidakpastian, jadi tidak dipakai untuk mengukur akurasi cek fisika. Kegunaannya ada dua:

- **Ketahanan ingestion:** DOCX dan PDF dari template dan editor yang berbeda-beda, bahasa Indonesia, nominal dengan pemisah ribuan (misalnya `Rp1.250.000,00`), tabel jurnal dan neraca, diagram proses, potongan kode, dan screenshot SAP. Targetnya: parser tidak crash, tabel terdeteksi, dan teks terbaca berurutan.
- **False positive:** angka di laporan bisnis dan coding tidak boleh berubah jadi flag error. Contohnya nominal rupiah, nomor akun, kode transaksi SAP, angka di potongan kode, dan nomor versi. Klaim yang tidak bisa dicek paling banyak muncul sebagai info "tidak bisa diverifikasi".

Sampel asli tidak pernah dikirim ke LLM gratis. Test ingestion berjalan tanpa LLM. Untuk test false positive, beberapa klaim dimasukkan manual di layar konfirmasi, lalu engine dijalankan seperti biasa. Aturan izin dan anonimisasi ada di [bagian 15](#15-keamanan-dan-privasi).

---

## 18. Metrik keberhasilan

**Untuk lomba:**
- Demo berjalan end-to-end dengan tiga percobaan.
- Benchmark dipublikasikan di README.
- Video 2–4 menit menunjukkan momen sidik jari kesalahan, jejak hitungan, dan peta kesalahan kelas kalau dashboard batch sempat dibuat.
- Write-up Devpost mengikuti checklist di [ringkasan rules](slay-hacks-2026-rules.md#7-checklist-submission).

**Pemetaan ke kriteria penilaian SLAY HACKS 2026:**

| Kriteria | Bobot | Yang ditunjukkan |
|---|---|---|
| Innovation and Originality | 25% | Menghitung ulang laporan bebas tanpa template, sidik jari kesalahan, cek kesimpulan terhadap data (bagian 3) |
| Technical Implementation | 25% | Engine deterministik dengan grammar rumus aman, rambatan tiga konvensi, oracle Monte Carlo, CI hijau, deploy publik |
| Real World Impact | 20% | Data kesulitan mahasiswa dan beban asisten (bagian 2), feedback yang menjelaskan, peta kesalahan kelas |
| AI Integration and Responsible Use | 15% | LLM hanya membaca struktur, tanpa tools. Validator anchor. Vonis dari kode yang diuji. Peringatan privasi. Data asli tidak dikirim ke LLM. |
| User Experience and Presentation | 15% | Landing page dan aplikasi sesuai [docs/ui-ux.md](ui-ux.md), WCAG 2.2 AA, video demo |

**Untuk produk (setelah lomba):**
- Waktu sampai feedback pertama bagi mahasiswa.
- Persentase flag yang tidak ditolak asisten.
- Penurunan kesalahan yang berulang antar praktikum dalam satu semester.
- Waktu pemeriksaan asisten per laporan.

---

## 19. Timeline (28 November – 7 Desember 2026)

Batas submit SLAY HACKS 2026: 7 Desember 2026, 17:00 EST (8 Desember 2026, 05:00 WIB). Target internal submit: 7 Desember, 21:00 WIB. Scope dipotong di [ADR-14](adr/0014-slay-hacks-2026.md).

| Milestone | Tanggal (WIB) | Isi | Selesai kalau |
|---|---|---|---|
| M0 | 28–29 Nov | Scaffold repo, CI, Docker Compose. Kerangka aplikasi di-deploy ke Vercel, Render Free dan Neon. | Selesai, kecuali deploy publik yang dicek ulang di M2 |
| M1 | 30 Nov–1 Des | Engine dan ingestion | Selesai, sudah di `main` |
| M2 | 1–2 Des | Ekstraksi lewat OpenRouter, cache, validator. Generator sampel sintetis dan golden test. Cek deploy: `/health` terbuka dari URL publik lewat rewrite, Neon tersambung, ping cron-job.org jalan. | PR extraction dan samples-benchmark hijau dan di-merge. Deploy publik jalan. |
| M3 | 3–4 Des | runs-api tanpa login (ADR-14): upload bertoken, submission, pelaksana run, pipeline. Frontend: fondasi UI/UX, landing page inti, upload, status, konfirmasi dengan mock API. | Alur run penuh jalan di lokal dengan LLM tiruan |
| M4 | 5 Des | Frontend tersambung ke API sungguhan: hasil, panel flag, jejak hitungan. Benchmark model gratis, model dicatat di ADR. Seed contoh hasil untuk landing page dan demo. | Alur mahasiswa jalan end-to-end di URL publik |
| M5 | 6 Des | Hardening keamanan (bagian 15), state error, aksesibilitas dan reduced motion, audit performa ([docs/ui-ux.md](ui-ux.md) bagian 7). Item S kalau sempat: dashboard batch demo, ekspor CSV. Freeze fitur malam hari. | Checklist bagian 15 dan definisi selesai di docs/ui-ux.md terpenuhi |
| M6 | 7 Des | Rekam video demo 2–4 menit, screenshot, README dengan setup, benchmark, keterbatasan dan dependensi. Write-up Devpost sesuai [checklist submission](slay-hacks-2026-rules.md#7-checklist-submission). | Submit paling lambat 21:00 WIB |
| Buffer | 7 Des 21:00 – 8 Des 05:00 | Hanya perbaikan link atau teks submission | |

**Aturan kerja (solo, dibantu AI coding assistant):**
- Kerjakan per fitur sesuai [docs/features/](features/README.md). Setiap fitur punya lingkup, folder yang dimiliki, kontrak, dan definisi selesai sendiri, jadi beberapa fitur bisa dikerjakan paralel.
- Untuk engine, test ditulis dulu. Nilai harapan dihitung manual atau dengan oracle Monte Carlo, bukan dengan kode yang sedang diuji.
- Kode yang menyentuh keamanan dibaca baris per baris sebelum merge: auth, cek peran, grammar rumus, batas file, token upload.
- Hemat kuota LLM: test dan pengembangan UI memakai fixture ekstraksi. LLM sungguhan hanya dipanggil untuk benchmark, uji end-to-end, dan demo.
- Setiap keputusan yang menyimpang dari PRD dicatat di `docs/adr/`.
- Kalau terlambat lebih dari setengah hari, potong berurutan: item S di docs/ui-ux.md, dashboard batch demo dan ekspor CSV, lalu section 3 landing page diganti versi tanpa pin. Alur mahasiswa (upload, konfirmasi, hasil) tidak pernah dipotong.

**Aturan Git dan pull request:**
1. **Satu branch per fitur.** Namanya `feat/<nama-fitur>`, sama dengan nama file di `docs/features/` (misalnya `feat/engine` untuk `engine.md`). Branch dibuat dari `main` terbaru.
2. **Hanya git author lokal.** Setiap commit dan push memakai `user.name` dan `user.email` dari konfigurasi git di komputer sendiri. Dilarang keras menambahkan trailer `Co-Authored-By` atau atribusi author lain, termasuk dari AI coding assistant. Aturan ini ditegakkan oleh hook `.githooks/commit-msg` (aktifkan dengan `git config core.hooksPath .githooks`) dan ditulis di `AGENTS.md` supaya diikuti AI coding assistant.
3. **Satu pull request per branch.** Setiap branch di-push, lalu dibuka satu pull request ke `main`. Merge dilakukan setelah CI hijau, mengikuti urutan merge di [docs/features/README.md](features/README.md#urutan-merge).
4. **Deskripsi PR ringkas dan natural.** Isinya apa yang berubah, kenapa, dan cara mengeceknya. Tanpa footer, watermark, atau keterangan AI seperti "Generated with Claude Code".

---

## 20. Naskah demo (sekitar 3 menit)

Narasi video dalam bahasa Inggris, karena juri internasional. Demo memakai URL publik, bukan localhost.

1. **0:00 Hook.** "Only about 40% of students can tell whether two measurements with uncertainties agree. And ChatGPT often misreads tables when it grades lab reports."
2. **0:20 Upload.** Laporan bandul dalam bentuk PDF, plus file XLSX. Ini data contoh yang kita buat sendiri, dan disebutkan begitu.
3. **0:40 Konfirmasi.** Daftar klaim yang terbaca, dengan sorotan di dokumen.
4. **1:00 Hasil.** Tunjukkan beberapa flag:
   - ketidakpastian g salah, dengan sidik jari M-01 (faktor 2 pada T² terlewat),
   - satuan L tertulis cm di tabel tapi dipakai sebagai m,
   - kesimpulan "sesuai teori" padahal selisihnya lebih dari 3σ,
   - T ditulis dengan presisi melebihi resolusi stopwatch.
5. **1:50 Mode asisten.** Dashboard batch 20 laporan sintetis yang sudah diproses sebelumnya, dengan peta kesalahan kelas.
6. **2:30 Jejak hitungan.** Buka satu flag dan tunjukkan bahwa setiap langkah hitungan bisa dicek, dan LLM tidak pernah memutuskan benar atau salah.
7. **2:50 Penutup.** "Every number in your lab report, recomputed."

---

## 21. Risiko dan mitigasi

| Risiko | Dampak | Mitigasi |
|---|---|---|
| Format laporan sangat beragam | Ekstraksi gagal | MVP dibatasi ke DOCX, PDF berlapis teks, XLSX dan CSV. Ada layar konfirmasi. Pengguna bisa memasukkan klaim manual. |
| Tabel dan persamaan di PDF sulit dibaca | Klaim terlewat atau rumus salah baca | Anchor tetap divalidasi ke lapisan teks. Rumus dari PDF selalu dikonfirmasi pengguna. Akurasi PDF dilaporkan terpisah. Generator sampel memakai tabel bergaris, yang lebih mudah dibaca `pdfplumber`. |
| Konvensi angka penting dan rambatan berbeda antar kampus | False positive | Profil mata kuliah. Sidik jari M-09 sebagai info kalau konvensi tertukar. |
| Persamaan Word (OMML) sulit dibaca | Rumus tidak terbaca | Walker OMML sederhana. Rumus dari profil praktikum diutamakan. Konfirmasi manual. |
| Landing page atau write-up menyiratkan fitur yang tidak ada | Diskualifikasi (rules 6.11) | Semua demo memakai output engine sungguhan. Bagian addendum UI/UX yang melebih-lebihkan sudah diganti (docs/ui-ux.md bagian 9). Keterbatasan diungkap di README dan Devpost. |
| Juri menganggap Labflow sudah menyelesaikan masalah ini | Skor inovasi turun | Tegaskan perbedaannya di pitch: laporan bebas, tanpa template, lintas disiplin, sidik jari, dan cek kesimpulan |
| Mahasiswa memakai tool untuk "memperbaiki angka" tanpa paham | Kekhawatiran integritas akademik | Tool hanya menjelaskan dan tidak pernah menulis ulang. Mode asisten memberi dosen gambaran yang sama. |
| Model gratis: kuota 50 request per hari, model hilang dari daftar, atau kualitas ekstraksi rendah | Ekstraksi gagal atau demo terhenti | Cache ekstraksi. Daftar model cadangan di `LLM_MODELS`. Fixture untuk test. Layar konfirmasi dan input manual. Batch demo diproses lebih dulu. Kalau perlu, beli kredit OpenRouter $10 satu kali untuk limit 1.000 request per hari. |
| Pengguna demo meng-upload data pribadi ke model gratis | Isi laporan tersimpan di provider | Peringatan dan centang persetujuan di halaman upload (FR-UP-6). Sampel asli tidak pernah dikirim ke LLM. |
| Scope terlalu besar untuk sisa 6 hari, dikerjakan sendirian | Demo tidak selesai | Scope dipotong di ADR-14. Urutan pemotongan berikutnya di bagian 19. Deploy dicek sebelum fitur aplikasi dibuat. |
| Kode buatan AI punya bug halus di engine | Flag salah, dan kredibilitas di depan juri hilang | Test lebih dulu, nilai harapan dihitung manual, oracle Monte Carlo, import-linter, CI wajib hijau (bagian 19) |
| Masalah hosting gratis: CPU 0,1, RAM 512 MB, restart tiba-tiba, ping gagal, atau kuota Neon habis | Demo publik lambat atau gagal | Deploy sejak M0. Memori diukur sejak M0. Run diproses ulang saat server menyala. `/health` tidak menyentuh database. Video demo direkam sebagai cadangan. Kalau perlu, naikkan backend ke Render Starter $7 per bulan. |

---

## 22. Keputusan dan pertanyaan terbuka

### 22.1 Keputusan (28 November 2026)

| No | Pertanyaan | Keputusan | Dampak di PRD |
|---|---|---|---|
| 1 | Jumlah tim | Solo, dibantu AI coding assistant | Aturan kerja dan urutan pemotongan scope di bagian 19. Risiko kode buatan AI di bagian 21. |
| 2 | Konvensi default | `quadrature` sesuai GUM. `linear_sum` dan `max_min` tetap tersedia lewat profil. | Alasan di 7.3 |
| 3 | Sampel laporan asli | Ada, dari mata kuliah Sistem Informasi Akuntansi, Cloud Computing, Pemodelan Proses Bisnis, Pengembangan Aplikasi Perangkat Lunak, dan SAP. Tidak berisi pengukuran. | Hanya untuk ketahanan ingestion dan false positive, tanpa LLM (17.4). Aturan pemisah ribuan di 11.3. Aturan izin dan anonimisasi di 15. |
| 4 | Hosting | Semuanya gratis: frontend di Vercel Hobby, backend di Render Free, database di Neon Free. Tanpa Redis dan tanpa object storage. | 12.7, ADR-3, ADR-9 sampai ADR-11 |
| 5 | PDF | Wajib untuk demo | FR-UP-5 jadi M. Ingestion PDF di 11.1, ADR-12, timeline M2. |
| 6 | Model AI | OpenRouter dengan model gratis, karena anggaran $0. Hanya untuk data sintetis. | 11.2, 11.4, ADR-13, FR-UP-6, bagian 15 dan 21 |
| 7 | Nama produk | **LabLint**, dengan tagline "Every number in your lab report, recomputed." Nama ini menegaskan bahwa produknya adalah linter untuk laporan praktikum. Pada 29 November 2026 tidak ditemukan proyek bernama persis `lablint` di GitHub, npm maupun PyPI. Nama lain yang dicek sudah dipakai: Rederive, Deltaproof, Provenum. | Nama package Python `lablint`, folder `src/lablint/`. Ketersediaan domain belum dicek. |
| 8 | Lomba dan batas waktu (1 Desember 2026) | Pindah ke SLAY HACKS 2026, submit paling lambat 7 Desember 21:00 WIB. Login, mode batch penuh dan beberapa S dipotong. | Header, 9, 12.4, 15, 18, 19, 21, [ADR-14](adr/0014-slay-hacks-2026.md), [docs/ui-ux.md](ui-ux.md) |

### 22.2 Pertanyaan terbuka

1. Urutan final tiga kandidat model di 11.2. Diputuskan lewat benchmark pada 5 Desember, karena daftar model gratis sering berubah.
2. Eligibility: halaman overview menulis "Students only". Pastikan status mahasiswa sebelum submit.
3. Best Beginner Hack ($500) hanya untuk peserta yang baru pertama kali ikut hackathon. Pastikan apakah ini berlaku.
4. Rules tidak mengatur apakah proyek yang sama boleh disubmit ke lomba lain. Kalau tetap ikut Arbiter Hacks, tanyakan ke panitia dulu.

---

## 23. Glosarium

| Istilah | Arti |
|---|---|
| Anchor | ID elemen di model dokumen tempat sebuah klaim berada |
| Claim graph | Graf besaran, rumus, klaim dan pernyataan dari satu laporan |
| Flag | Temuan dari mesin hitung, lengkap dengan jejak hitungan |
| Sidik jari kesalahan | Transformasi kesalahan umum yang berhasil mereproduksi angka mahasiswa |
| Rambatan ketidakpastian | Perhitungan ketidakpastian besaran turunan dari ketidakpastian inputnya |
| Profil mata kuliah | Konvensi rambatan, angka penting dan kesesuaian yang dipakai mesin hitung |
| Model dokumen | Representasi JSON laporan dengan ID stabil untuk setiap elemen |

---

## 24. Referensi

- [Labflow: 6 benefits](https://www.catalystedu.com/blog/6-benefits-of-using-labflow-reports-dl49a-psgr2)
- [Labflow: big data lab skills](https://www.catalystedu.com/blog/using-big-data-to-assess-student-lab-skills-in-labflow-5cmt6-pjfer)
- [Studi ChatGPT untuk feedback praktikum fisika](https://arxiv.org/pdf/2510.16137)
- [statcheck (Nuijten & Polanin 2020)](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC7540394/)
- [Meta-Research Center: GRIM](https://metaresearch.nl/blog/2026/3/25/hvyytnihv8xh9l32gb1k0zhbkyrrr9)
- [Membandingkan pengukuran (arXiv 2308.11543)](https://arxiv.org/pdf/2308.11543)
- [PRPER 20, 020105](https://link.aps.org/doi/10.1103/PhysRevPhysEducRes.20.020105)
- [PRPER 20, 010129](https://journals.aps.org/prper/pdf/10.1103/PhysRevPhysEducRes.20.010129)
- [SPRUCE (arXiv 2302.07336)](https://arxiv.org/pdf/2302.07336)
- [RevisionDojo Physics IA grader](https://www.revisiondojo.com/grader/rubric/physics-ia)
- [Clastify Physics IA grader](https://www.clastify.com/ai-grader/ia/physics)
- [GradeBridge AI](https://github.com/BridgeSuite/GradeBridge-AI)
- [Lab Report Studio](https://github.com/angelokannangara/Lab-Report-Generator)
- [provenum](https://github.com/David-Alobo/provenum)
- [Lint for Lab (CSB/SJU Physics)](http://physics.csbsju.edu/tk/200/lab.html)
- [StudentAI: laporan praktikum dengan AI](https://studentai.app/en-US/blog/how-to-write-a-lab-report-with-ai)
- [JCGM 100:2008 (GUM)](https://www.bipm.org/documents/20126/2071204/JCGM_100_2008_E.pdf)
- [JCGM 101:2008 (GUM Supplement 1, Monte Carlo)](https://www.bipm.org/documents/20126/2071204/JCGM_101_2008_E.pdf)
- [OpenRouter: limits](https://openrouter.ai/docs/api-reference/limits)
- [OpenRouter: structured outputs](https://openrouter.ai/docs/features/structured-outputs)
- [Neon pricing](https://neon.com/pricing)
- [Render compute plans](https://render.com/docs/compute-plans)
- [Render pricing](https://render.com/pricing)
- [Render free tier](https://render.com/docs/free)
- [Vercel Functions limits](https://vercel.com/docs/functions/limitations)
