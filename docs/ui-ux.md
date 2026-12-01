# LabLint: UI/UX, landing page dan motion system

| Item | Isi |
|---|---|
| Versi | 1.0, diadaptasi dari addendum "UI/UX, Full-Animation Landing Page & Motion System" |
| Tanggal | 1 Desember 2026 |
| Berlaku untuk | [web-student](features/web-student.md), [batch-dashboard](features/batch-dashboard.md) |
| Prinsip | Technical precision meets tactile full-motion experience |

Dokumen ini adalah spesifikasi UI/UX yang mengikat untuk frontend. Isinya diambil dari addendum UI/UX, lalu disesuaikan dengan tiga hal:

1. **Fitur yang benar-benar ada.** Rules SLAY HACKS 2026 (6.5 dan 6.11) mewajibkan deskripsi proyek akurat, dan melebih-lebihkan fungsi proyek bisa membuat diskualifikasi. Jadi setiap animasi, demo dan angka di landing page harus menggambarkan fungsi LabLint yang sungguhan. Bagian addendum yang menyiratkan fitur yang tidak ada (integrasi CLI/IDE/CI/Git, paket harga, Auto-Fix) diganti. Lihat [bagian 9](#9-perubahan-dari-addendum).
2. **Prinsip produk di [PRD bagian 6](PRD.md#6-prinsip-produk).** LabLint menjelaskan dan tidak pernah menulis ulang laporan. Tidak ada tombol atau animasi yang "memperbaiki" angka.
3. **Waktu.** Deadline submit 8 Desember 2026, 05:00 WIB. Setiap item diberi prioritas MoSCoW (M, S, C). Item C hanya dikerjakan kalau semua M dan S sudah selesai.

---

## 1. Filosofi gerak

| Pilar | Arti untuk LabLint |
|---|---|
| Zero dead viewport | Setiap viewport landing page punya elemen aktif: demo mini, visual yang bergerak sesuai scroll, atau elemen yang bisa dicoba. Tidak ada blok teks dan ikon statis yang kosong. |
| Functional and narrative motion | Setiap animasi punya satu dari tiga peran: menjelaskan alur LabLint (scroll storytelling), menjaga kontinuitas ruang, atau memberi umpan balik atas aksi pengguna. |
| Interruptible spring physics | Tab, modal, popover, dropdown, filter dan drawer memakai spring, bukan durasi linear, supaya tetap halus kalau aksi dibatalkan di tengah transisi. |
| Seamless brand continuity | Suasana landing page berlanjut ke aplikasi. Di aplikasi, gerak lebih cepat dan tajam supaya tidak menghambat kerja. |

---

## 2. Bahasa visual

- **Tema utama (M): Obsidian Technical Dark.** Latar `#06070A` / `#0A0C12`, supaya glow, beam, sorotan flag dan canvas tampil kontras.
- **Tema terang (C): Precision Daylight.** Putih dingin `#F8FAFC` dengan bayangan mikro berlapis.
- **Elevasi permukaan (M):** hairline border `1px solid rgba(255, 255, 255, 0.08)`. Saat hover, border menyala mengikuti posisi kursor lewat radial spotlight gradient (S).
- **Warna tingkat keparahan flag (M):** error, warning dan info punya warna dan ikon yang berbeda. Keparahan tidak boleh dibedakan hanya dengan warna (WCAG 2.2 AA, FR-RS-1).
- **Tipografi (M):**
  - Display dan heading: `Geist` (sudah terpasang). Variable font untuk animasi weight shift.
  - Angka, rumus, jejak hitungan: `Geist Mono` dengan `font-variant-numeric: tabular-nums`, supaya rolling counter tidak bergeser horizontal.
- **Bahasa antarmuka (M):** Inggris, karena juri internasional ([PRD 16](PRD.md#16-kebutuhan-non-fungsional)).

---

## 3. Motion tokens

Satu sumber kebenaran di `frontend/src/lib/motion-tokens.ts`. Semua komponen wajib memakai token ini.

| Token | Tipe | Nilai | Dipakai untuk |
|---|---|---|---|
| `spring.snappy` | Spring | `stiffness: 450, damping: 32, mass: 0.8` | Tombol tap, toggle, tab pill (`layoutId`), badge morph |
| `spring.tactile` | Spring | `stiffness: 340, damping: 26, mass: 0.9` | Dropdown, popover, tooltip, inline action bar |
| `spring.fluid` | Spring | `stiffness: 240, damping: 28, mass: 1.0` | Morphing dialog, expandable card, drawer |
| `spring.magnetic` | Spring | `stiffness: 180, damping: 18, mass: 0.6` | Tombol CTA magnetik |
| `ease.editorial` | Cubic bezier | `cubic-bezier(0.22, 1, 0.36, 1)` | Split-text masked reveal, transisi section besar |
| `ease.sharp` | Cubic bezier | `cubic-bezier(0.2, 0, 0, 1)` | Sidebar, panel aplikasi |
| `duration.instant` | Durasi | `120ms` | Hover, focus ring, icon micro-bounce |
| `duration.fast` | Durasi | `220ms` | Konten tab, toast, skeleton cross-fade |
| `duration.normal` | Durasi | `450ms` | Kartu bento masuk, modal |
| `duration.cinematic` | Durasi | `750ms` | Hero reveal, footer curtain, transisi halaman |
| `stagger.tight` | Stagger | `35ms` per item | Daftar flag, daftar klaim |
| `stagger.editorial` | Stagger | `70ms` per baris | Baris judul hero, kartu bento |

---

## 4. Landing page

Smooth scroll memakai **Lenis**, yang disambungkan ke **GSAP ScrollTrigger** untuk animasi berbasis progres scroll. Interaksi mikro di dalam section memakai **Motion** (`motion/react`).

**Aturan konten (M):** semua demo di landing page memakai output engine sungguhan dari sampel sintetis ([samples-benchmark](features/samples-benchmark.md)). Data itu disimpan sebagai fixture JSON yang di-generate dari engine, bukan diketik tangan, dan diberi label "Example report". Angka metrik hanya boleh muncul kalau berasal dari benchmark yang tercatat di README.

### 4.0 Lapisan global

| Elemen | Prioritas | Perilaku |
|---|---|---|
| Navbar morphing | M | Saat `y = 0`: lebar penuh, transparan, garis bawah tipis. Saat `y > 80px`: berubah dengan spring jadi pill mengambang di tengah atas, `backdrop-filter: blur(16px)`. |
| Scroll progress hairline | S | Garis 2px di navbar, dari 0% sampai 100% sesuai posisi baca |
| Ambient cursor | C | Spotlight radial lembut yang menerangi border kartu, plus tarikan magnetik di CTA utama. Hanya desktop, mati otomatis di layar sentuh. |

### 4.1 Section 1: hero dan sandbox LabLint (M)

- **Tujuan:** menangkap perhatian dalam kurang dari 1,5 detik, dan langsung menunjukkan nilai LabLint lewat simulasi, bukan gambar statis.
- **Background:** gradient mesh atau grid diagnostik dengan CSS atau Canvas 2D, bereaksi pelan terhadap posisi mouse. Shader WebGL (OGL) hanya C.
- **Headline:** masked line reveal dengan `ease.editorial`, plus efek decrypt singkat pada kata kunci "recomputed". Semua selesai dalam kurang dari 800 ms supaya LCP tetap baik. Teks: "Every number in your lab report, recomputed."
- **Sandbox interaktif (centerpiece):** potongan laporan bandul sintetis. Tiga preset bisa diklik:
  1. **Scan report:** garis pemindai bergerak, angka yang terbaca tersorot satu per satu dengan stagger.
  2. **Inspect a flag:** flag ketidakpastian g muncul dengan sidik jari M-01 ("factor 2 on T² missed").
  3. **Show the math:** jejak hitungan terbuka langkah demi langkah, nilai dilaporkan dibanding nilai harapan.
  Status pill berubah dari `Idle` ke `Scanning` ke `2 issues found`. Tidak ada preset "Auto-Fix", karena LabLint tidak memperbaiki laporan.
- **CTA:** "Check a report" (ke halaman upload) dan "See an example" (ke hasil contoh yang di-seed).

### 4.2 Section 2: marquee jenis kesalahan (C)

Dua baris marquee bergerak berlawanan arah. Isinya jenis kesalahan yang benar-benar dikenali engine (misalnya "Missed factor 2 in T²", "cm used as m", "Conclusion beyond 3σ", "Precision beyond instrument resolution"), bukan logo perusahaan atau metrik karangan. Kecepatan mengikuti velocity scroll, melambat saat di-hover. Wajib punya tombol pause, dan berhenti total di mode reduced motion.

### 4.3 Section 3: alur kerja yang di-pin dan di-scrub (M)

GSAP ScrollTrigger `pin: true, scrub: 0.8`. Kolom kiri: tracing beam vertikal dengan 4 langkah bernomor. Kolom kanan: satu kanvas visual yang berubah bentuk, bukan ganti gambar.

| Fase | Progres | Langkah LabLint yang ditunjukkan |
|---|---|---|
| 1. Read | 0–25% | DOCX, PDF, XLSX atau CSV masuk dan berubah jadi model dokumen dengan anchor |
| 2. Extract | 25–50% | LLM membaca struktur: quantity, formula, claim. Validator mencoret item yang angkanya tidak muncul persis di dokumen. |
| 3. Recompute | 50–75% | Engine deterministik menghitung ulang. Bounding box muncul di angka yang tidak cocok, dengan spring pop. |
| 4. Explain | 75–100% | Klaim yang benar berubah jadi centang hijau satu per satu. Yang salah tetap ditandai dan membuka penjelasan beserta jejak hitungan. Ditutup summary badge dengan rolling counter jumlah klaim yang dihitung ulang. |

Pesan inti di fase 2–3: **LLM hanya membaca, vonis selalu dari kode yang bisa diuji.** Ini bagian penilaian "AI Integration and Responsible Use".

Fallback mobile (layar < 768px): pin dimatikan. Setiap fase jadi kartu vertikal yang masuk dengan `whileInView`.

### 4.4 Section 4: bento fitur (M untuk kartu 1, 2, 5; S untuk kartu 3, 4)

Bento asimetris. Setiap kartu punya spotlight border yang mengikuti mouse (S) dan satu interaksi mini.

| Kartu | Isi | Interaksi |
|---|---|---|
| 1. Filter flags | Daftar flag contoh | Toggle pill per tingkat keparahan dan kode cek, daftar menyaring dengan animasi `layout` |
| 2. Pipeline | Node Read → Extract → Validate → Recompute → Explain | SVG beam menyala bergantian |
| 3. Error fingerprints | Daftar sidik jari M-01 sampai M-12 | Hover satu sidik jari menampilkan contoh angka salah dan penyebabnya |
| 4. Benchmark | Precision dan recall dari benchmark sintetis | Sparkline tergambar (`pathLength 0 → 1`) dan rolling counter. **Hanya tampil kalau angka benchmark sudah ada di README.** |
| 5. Calculation trace | Satu flag | Klik untuk membuka morphing dialog (`layoutId`) berisi jejak hitungan lengkap |

### 4.5 Section 5: before / after (S)

Slider pembanding yang bisa di-drag, dengan handle spring dan snap magnetik di tengah. Kiri: laporan seperti ditulis mahasiswa. Kanan: laporan yang sama dengan sorotan flag dan nilai harapan di sampingnya. Laporannya tidak ditulis ulang.

### 4.6 Section 6: cara kerja dan dependensi (S)

Peta beam dengan logo LabLint di tengah. Node di sekelilingnya adalah komponen dan dependensi sungguhan: format input (DOCX, PDF, XLSX, CSV), LLM lewat OpenRouter, engine (Python, SymPy, pint), web app, dan ekspor CSV. Hover satu node meredupkan jalur lain (`opacity: 0.25`) dan menampilkan ringkasan singkat. Section ini sekaligus memenuhi kewajiban mengungkap dependensi eksternal (rules 6.7).

### 4.7 Section 7: untuk siapa (S)

Pengganti section paket harga, karena LabLint tidak punya paket berbayar. Segmented toggle Student / Teaching assistant / Lecturer dengan pill meluncur (`spring.snappy`). Isi berubah per persona sesuai [PRD bagian 5](PRD.md#5-pengguna).

### 4.8 Section 8: footer CTA (M, efek curtain S)

Section di atasnya bergeser naik menyingkap footer (sticky curtain reveal, S). Tombol CTA "Check a report" dengan `spring.magnetic` dan shimmer saat hover. Footer juga memuat link repo GitHub, batasan utama, dan catatan privasi singkat.

---

## 5. Aplikasi (upload, konfirmasi, hasil)

Di dalam aplikasi, gerak bergeser dari sinematik ke cepat, taktil, dan tanpa hambatan.

| Elemen | Prioritas | Perilaku |
|---|---|---|
| Status pill dinamis | M | Berubah lebar dan isi dengan `layout`: `Uploading` → `Reading` → `Extracting` → `Needs review` → `Checking` → `3 issues found` (pulse amber) atau `All numbers check out` (centang SVG). Mengikuti status run dari polling 2 detik (ADR-8). |
| Daftar flag beranimasi | M | Item masuk dengan `stagger.tight`. Saat difilter, item keluar dengan slide dan tinggi mengecil, item di bawahnya naik lewat `layout`. |
| Inline action bar per flag | M | Saat hover atau fokus: **Copy trace**, **Explain**, **Show in report**. Ikon salin berubah jadi centang selama 1,5 detik. Tidak ada Auto-Fix. |
| Sorotan dua arah di layar konfirmasi | M | Klik item menyorot dokumen dengan `spring.tactile`, klik sorotan memilih item (FR-CF-1) |
| Skeleton ke konten | M | Shimmer pelan, cross-fade ke konten dengan dimensi sama (CLS < 0,05) |
| Tab Overview / Flags / Claims / Trace | S | Pill meluncur dan slide sesuai arah indeks tab |
| Toast bertumpuk | S | Gaya Sonner, swipe to dismiss |
| Command palette `Cmd/Ctrl + K` | C | Spring scale 0,96 → 1,0, hasil dengan `stagger.tight` |
| Efek suara | Tidak dikerjakan | Tidak menambah nilai untuk demo |

---

## 6. Lapisan mesin animasi

| Lapisan | Teknologi | Tanggung jawab |
|---|---|---|
| Core UI | Next.js 16, React 19, TypeScript, Tailwind CSS v4, shadcn/ui di atas Base UI (sudah terpasang) | Komponen, token CSS, grid responsif |
| 1. Micro-CSS | CSS transition, keyframes, `@starting-style` | Hover, focus ring, shimmer, marquee |
| 2. Interaksi dan layout | `motion` (`motion/react`) | Spring, `layoutId`, `AnimatePresence`, gesture |
| 3. Scroll | `gsap` (ScrollTrigger) dan `lenis` | Smooth scroll, section 3 yang di-pin, curtain footer |
| 4. Visual ambient | CSS gradient atau Canvas 2D. OGL hanya kalau sempat (C). Tidak memakai Three.js. | Background hero dan footer |

Komponen dari Animate UI, Magic UI, Motion Primitives, React Bits dan sejenisnya boleh disalin lewat `shadcn` CLI, **satu per satu sesuai kebutuhan**, lalu disesuaikan dengan token di atas. Jangan memasang seluruh pustaka. Periksa lisensi setiap komponen yang disalin (rules 6.5 dan 6.6).

### 6.1 Folder

Semua di `frontend/src/`, mengikuti kepemilikan folder di [web-student](features/web-student.md):

```text
app/(marketing)/page.tsx       # landing page
features/landing/              # section landing: hero-sandbox, workflow, bento, before-after, how-it-works, personas, footer
features/landing/fixtures/     # output engine untuk sandbox dan bento, di-generate dari sampel sintetis
components/motion/             # wrapper gerak yang dipakai ulang: TextReveal, Magnetic, SpotlightCard, ScrollBeam
lib/motion-tokens.ts           # token di bagian 3
hooks/use-reduced-motion.ts    # preferensi OS
hooks/use-device-tier.ts       # pointer kasar, layar kecil, perangkat lemah
hooks/use-lenis-scroll.ts      # Lenis + sinkronisasi ScrollTrigger
```

---

## 7. Batas performa dan aksesibilitas (wajib, memblokir rilis)

### 7.1 Performa

- Stabil di 60 fps saat scroll di laptop kelas menengah.
- LCP ≤ 2,5 s. Teks hero tidak boleh menunggu canvas atau GSAP.
- CLS < 0,05. Semua elemen beranimasi punya ruang yang sudah dipesan.
- INP < 200 ms.
- Hanya menganimasikan `transform`, `opacity` dan `clip-path`. Perubahan ukuran memakai `layout` dari Motion.
- Canvas, beam dan demo yang berulang berhenti saat di luar viewport (`IntersectionObserver`) atau saat tab tidak aktif (`document.hidden`).
- GSAP dan modul section di bawah lipatan dimuat dengan dynamic `import()`.

### 7.2 Degradasi

| Kondisi | Penyesuaian |
|---|---|
| Layar sentuh (`pointer: coarse`) | Cursor spotlight dan tarikan magnetik mati |
| Layar < 768px | Section 3 tidak di-pin, jadi kartu vertikal. Partikel dikurangi. |
| Perangkat lemah (`hardwareConcurrency <= 4`) | Background statis, `backdrop-filter` dibatasi |

### 7.3 Aksesibilitas (WCAG 2.2 AA)

- `<MotionConfig reducedMotion="user">` di root. Dengan `prefers-reduced-motion: reduce`: Lenis mati, ScrollTrigger tidak pin dan tidak scrub, paralaks dan zoom diganti cross-fade 150 ms atau perubahan instan, marquee berhenti. Tidak ada informasi yang hilang.
- Sandbox hero, kartu bento, tab dan dialog bisa dipakai penuh dengan `Tab`, `Enter`, `Space` dan `Esc`. `:focus-visible` kontras.
- Focus trap hanya aktif saat dialog terbuka.
- Tingkat keparahan flag dibedakan dengan ikon dan teks, bukan hanya warna.

---

## 8. Urutan kerja dan definisi selesai

| Hari (WIB) | Pekerjaan |
|---|---|
| 3 Des | Fondasi: token warna dan tipografi, `motion-tokens.ts`, hooks, Lenis, reduced motion. Hero dengan sandbox dari fixture. |
| 4 Des | Section 3 (pin + scrub), bento kartu 1, 2 dan 5, footer. Aplikasi: upload, status pill, layar konfirmasi dengan mock API. |
| 5 Des | Aplikasi: hasil, daftar flag, inline action bar, jejak hitungan. Sambung ke runs-api sungguhan. |
| 6 Des | Item S yang sempat. Audit reduced motion, keyboard, Lighthouse dan profiling DevTools. |

Definisi selesai:

- [ ] Setiap section landing page punya minimal satu elemen interaktif atau narasi gerak aktif.
- [ ] Semua demo dan angka di landing page berasal dari output engine atau benchmark sungguhan.
- [ ] Tombol, tab dan modal bisa diinterupsi di tengah transisi tanpa flicker atau state yang tersangkut.
- [ ] Tidak ada dropped frame berkepanjangan saat fast scroll dari hero sampai footer (DevTools Performance).
- [ ] Canvas berhenti merender saat di luar viewport atau tab tidak aktif.
- [ ] Mode `prefers-reduced-motion: reduce` sudah diuji: tidak ada paralaks, marquee bergerak, atau scroll-jacking.
- [ ] Navigasi keyboard berfungsi tanpa terjebak di elemen animasi.
- [ ] Lighthouse mobile: Performance ≥ 85, Accessibility ≥ 95.

---

## 9. Perubahan dari addendum

| Addendum | Di dokumen ini | Alasan |
|---|---|---|
| Preset sandbox "Auto-Fix" | "Show the math" | LabLint tidak menulis ulang laporan ([PRD 6](PRD.md#6-prinsip-produk)). Menampilkan fitur yang tidak ada melanggar rules 6.5 dan 6.11. |
| Inline action "Auto-Fix" dan "Ignore" | "Copy trace", "Explain", "Show in report" | Sama seperti di atas. Menolak flag (FR-BT-2) dipotong dari scope. |
| Marquee logo teknologi dan metrik | Marquee jenis kesalahan yang dikenali engine (C) | Tidak ada logo mitra atau metrik yang bisa diklaim |
| Peta integrasi CLI, IDE, CI/CD, Git, API | Peta komponen dan dependensi sungguhan | Integrasi itu tidak ada. Dependensi eksternal wajib diungkap (rules 6.7). |
| Section paket harga | Section persona | LabLint tidak punya paket berbayar |
| Bento "Keyboard-first speed" (Cmd+K) | Kartu sidik jari kesalahan | Command palette hanya C |
| Fase 4 "semua indikator merah jadi hijau" | Klaim benar jadi hijau, yang salah tetap ditandai dan dijelaskan | LabLint tidak memperbaiki kesalahan |
| WebGL / Three.js sebagai default | CSS atau Canvas 2D. OGL hanya C. | Waktu 6 hari dan bundle kecil |
| Efek suara | Tidak dikerjakan | Tidak menambah nilai demo |
| Memasang Watermelon UI dan enam pustaka lain | Motion, GSAP, Lenis, plus komponen yang disalin satu per satu | Bundle, lisensi dan waktu |
| WCAG 2.1 AA | WCAG 2.2 AA | Mengikuti target yang lebih ketat di PRD 16 |
