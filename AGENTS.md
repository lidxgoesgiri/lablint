# Agent rules

These rules apply to every AI coding assistant working in this repository.

## Scope

- `docs/` (product requirements and feature specs) is private and ignored by git. Never commit or push anything in it. If it exists in your checkout, read `docs/features/README.md`, `docs/features/contracts.md` and your feature file before working; otherwise use the spec given in your task.
- Work on one feature only, and only change the folders that feature owns (listed under "Folder yang dimiliki" in its feature file).
- Do not change `docs/features/contracts.md` unless the task asks for a contract change.

## Git and pull requests

- Branch: `feat/<feature-name>` from the latest `main`. One PR per branch, into `main`.
- Commit only with the local git author. Never add a `Co-Authored-By` trailer or any other attribution. Never change `user.name` or `user.email`.
- PR descriptions are short and natural (what changed, why, how to verify), with no footer, watermark or AI note such as "Generated with Claude Code".
- Code, comments, commit messages and PR descriptions are in English.
- Before pushing, lint, type check and tests must pass.

## Code boundaries

- The engine (`backend/src/lablint/engine/`) has no I/O and must not import `api`, `db`, `services`, `jobs`, `extraction` or `storage`.

## Data and secrets

- Never open, read or send files in `samples/private/`. Only run tests that report counts and reason codes for them.
- Never commit `.env` files or secrets.
- CI never calls a real LLM; use fixtures.
