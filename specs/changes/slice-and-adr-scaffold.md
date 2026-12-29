# Change Plan: Vertical Slice & ADR Scaffolding CLI (`scripts/scaffold.py`)

## Goal & Motivation
Under `AGENTS.md` Rules 1, 2, 7, and 8, every new vertical slice starts with a structured 4-phase plan in `specs/changes/<slug>.md`, and every architectural decision requires a numbered `docs/adr/ADR-NNNN-<slug>.md` file plus a matching row appended to `docs/adr/INDEX.md`. Today, developers have to copy-paste previous specs or ADRs, manually look up the next available `ADR-NNNN` number, and hand-format Markdown table rows—adding tedious boilerplate to every Phase 1 PR.

This slice introduces a tiny, Python 3.12 stdlib-only `scripts/scaffold.py` CLI (`python3 scripts/scaffold.py slice <slug>` and `python3 scripts/scaffold.py adr <slug> --title "..."`)—shipped to all downstream repositories via Copier—that scaffolds standardized plans and auto-numbered ADRs (appending to `docs/adr/INDEX.md` without ever overwriting existing files or accepted ADRs).

## Target Files Across Phases
- **Phase 1 (Preamble):**
  - `specs/changes/slice-and-adr-scaffold.md`
- **Phase 2 (Implementation + Unit Tests):**
  - `scripts/scaffold.py` (stdlib-only CLI with `slice <slug> [--title ...]` and `adr <slug> [--title ...]` subcommands; validates kebab-case slugs, refuses to overwrite existing files, auto-calculates next `ADR-NNNN`, appends row to `docs/adr/INDEX.md`, supports `--repo-root` for testing)
  - `tests/test_scaffold.py` (unit tests for slug validation, slice plan creation, duplicate-file fail-closed rejection, ADR auto-numbering, `docs/adr/INDEX.md` row append, and Copier distribution)
- **Phase 3 (Higher-Scope E2E Tests):**
  - `tests/integration/test_scaffold_e2e.py` (black-box subprocess E2E tests running `scripts/scaffold.py slice` and `scripts/scaffold.py adr` in an isolated temp repo and verifying `scripts/verify.py --scope hook` passes on the generated artifacts)
- **Phase 4 (Contracts & Living Baseline):**
  - `specs/capabilities/pr-governance.md` & `docs/ARCHITECTURE.md` (document `scripts/scaffold.py` in Copier-managed control plane & test inventory)
  - Archive `specs/changes/slice-and-adr-scaffold.md` → `specs/changes/archive/slice-and-adr-scaffold.md`

## Invariants
1. **Non-Destructive / Immutable ADRs (Rule 2):** `scripts/scaffold.py` fails closed if the target `specs/changes/<slug>.md` or `docs/adr/ADR-NNNN-<slug>.md` already exists, and only appends to `docs/adr/INDEX.md`.
2. **Strict Slug Hygiene:** Rejects slugs containing path separators, `..`, spaces, or uppercase characters (only lowercase `[a-z0-9-]+`).
3. **Stdlib-Only (`ADR-0015`):** Uses only Python 3.12 stdlib (`argparse`, `datetime`, `pathlib`, `re`, `sys`).

## Verification Strategy
- **Phase 2:** `pytest -q tests/test_scaffold.py tests/test_stdlib_only_scripts.py` and `python3 scripts/verify.py`.
- **Phase 3:** `python3 scripts/verify.py --scope all`.

## Rollback Steps
1. Revert Phase 2–4 commits to remove `scripts/scaffold.py` and its tests.
2. Re-run `python3 scripts/verify.py --scope all`.
