# LabLint frontend

Next.js (App Router), TypeScript, Tailwind CSS, shadcn/ui and TanStack Query.

The planned structure is in [docs/PRD.md, section 12.6](../docs/PRD.md#126-struktur-repo-dan-folder). This folder will be scaffolded with `create-next-app` (pnpm) at milestone M0.

The API client types are generated from the backend's OpenAPI schema with `make api-types`. Do not edit `src/lib/api/schema.d.ts` by hand.
