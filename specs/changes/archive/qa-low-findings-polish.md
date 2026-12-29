# Change Plan: QA Low-Severity Polish (ADR Title Sanitization & Template-Test Pip Cache)

## Goal & Motivation
A QA audit of `v0.11.0` identified two low-severity polish items, grouped into a single vertical slice at the user's explicit request (Rule 7):
1. `scripts/scaffold.py` appends `| [ADR-NNNN](...) | Proposed | {heading} | {iso_date} |` to `docs/adr/INDEX.md` without escaping Markdown pipe characters (`|`) or collapsing newlines in `--title`, which can corrupt the Markdown table structure.
2. `.github/workflows/template-test.yml` does not cache `~/.cache/pip`, unlike `verify.yml` and `higher-scope-tests.yml`, causing redundant downloads of `copier`, `pytest`, and `pyyaml` on every CI run.

This slice sanitizes ADR titles before writing the `docs/adr/INDEX.md` row and adds `actions/cache` for `~/.cache/pip` in `template-test.yml`.

## Target Files Across Phases
- **Phase 1 (Preamble):**
  - `specs/changes/qa-low-findings-polish.md`
- **Phase 2 (Implementation + Unit Tests):**
  - `scripts/scaffold.py` (escape `|` and collapse newlines in `docs/adr/INDEX.md` table rows)
  - `tests/test_scaffold.py` (unit tests for `|` and newline sanitization in `--title`)
  - `.github/workflows/template-test.yml` (add pinned `actions/cache` step for `~/.cache/pip`)
- **Phase 3 (Higher-Scope E2E Tests):**
  - `tests/integration/test_scaffold_e2e.py` (E2E test verifying `scaffold.py adr` with `|` in `--title` produces a valid Markdown table row in `docs/adr/INDEX.md`)
- **Phase 4 (Contracts & Living Baseline):**
  - `specs/capabilities/ci-and-toolchains.md`
  - Archive `specs/changes/qa-low-findings-polish.md` → `specs/changes/archive/qa-low-findings-polish.md`

## Invariants
1. `scaffold_adr()` escapes `|` as `\|` and collapses newlines/CRs into spaces before appending a row to `docs/adr/INDEX.md`.
2. `.github/workflows/template-test.yml` caches `~/.cache/pip` using the same SHA-pinned `actions/cache` action as `verify.yml` and `higher-scope-tests.yml`.
3. Phase 2 of this slice is sequenced after `qa-ci-copier-strict-gates` Phase 2 merges to avoid merge conflicts on `.github/workflows/template-test.yml`.

## Verification Strategy
- **Phase 2:** `python3 scripts/verify.py`
- **Phase 3:** `python3 scripts/verify.py --scope all`

## Rollback Steps
1. Revert the Phase 2–4 commits.
2. Re-run `python3 scripts/verify.py --scope all`.
