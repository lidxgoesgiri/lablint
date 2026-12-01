# Fitur: auth-courses

| Branch | Milestone | Referensi PRD |
|---|---|---|
| `feat/auth-courses` | Ditunda sampai setelah submit ([ADR-14](../adr/0014-slay-hacks-2026.md)) | 7.3, 8.3, 9.5, 13, 14, 15 |

## Tujuan

Akun, sesi login, peran per mata kuliah, serta profil mata kuliah dan profil praktikum.

## Lingkup

| Kebutuhan | Prioritas | Spesifikasi |
|---|---|---|
| Daftar, login, logout, `GET /me`. Password di-hash dengan argon2id. Cookie `HttpOnly`, `Secure`, `SameSite=Lax`. CSRF double-submit. Rate limit login. | M | FR-AU-1, PRD 15 |
| Peran per mata kuliah: student, assistant, instructor | M | FR-AU-2 |
| Buat mata kuliah, kode kelas, kode asisten, gabung dengan kode | M | FR-AU-3, PRD 8.3 |
| Edit profil mata kuliah (divalidasi dengan tipe `Profile` dari engine) dan profil praktikum | M | FR-CO-1, PRD 7.3 |
| Halaman frontend: login, daftar, daftar mata kuliah, pengaturan mata kuliah, profil praktikum | M | PRD 8.3 |
| Script seed akun demo | M | PRD 16 |
| SSO kampus | C | FR-AU-4 |

## Folder yang dimiliki

- Backend: `api/deps.py`, `api/v1/routes/auth.py`, `courses.py` dan `labs.py`, model, repository dan schema untuk `users`, `courses`, `course_members` dan `labs`, migrasi tabel-tabel itu, `scripts/seed_demo.py`, dan test integrasi untuk route-route tersebut.
- Frontend: `src/app/(auth)/`, `src/app/(app)/layout.tsx` (penjaga login), `src/app/(app)/courses/page.tsx`, `src/app/(app)/courses/[courseId]/page.tsx`, `courses/[courseId]/settings/`, `courses/[courseId]/labs/`, `src/features/auth/`, `src/features/course-settings/`.

## Kontrak

- Disediakan: dependency FastAPI `get_current_user` dan `require_course_role(*roles)`, serta endpoint `/auth/*`, `/me`, `/courses*` dan `/labs/*` di [PRD 14](../PRD.md#14-desain-api).
- Dipakai: tipe `Profile` dari engine.

## Definisi selesai

- Test otorisasi lulus: mahasiswa hanya melihat miliknya sendiri, dan asisten hanya melihat mata kuliahnya.
- Request yang mengubah data tanpa token CSRF ditolak.
- Percobaan login berulang dibatasi.
- Login dan logout berjalan di URL publik lewat rewrite Vercel.

## Di luar lingkup

Upload, run, dan batch.
