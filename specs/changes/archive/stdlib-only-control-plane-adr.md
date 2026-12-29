# Change Plan: Codify & Enforce Stdlib-Only Control Plane (`scripts/*.py`)

## Goal & Motivation
Control-plane scripts under `scripts/` execute inside `PreToolUse`/`PostToolUse` hooks, native `.githooks/*`, and zero-install CI jobs (`pr-governance.yml`). Today, their zero-dependency Python 3.12 stdlib-only design is undocumented and unguarded—any accidental third-party import would break local hooks across every downstream repository. This slice records `ADR-0015` and adds an AST-based unit test enforcing that every `scripts/*.py` file imports exclusively from `sys.stdlib_module_names` (or allowed internal stdlib-only `scripts/` helpers, with `scripts/check_pr_governance.py` strictly single-file self-contained).

## Target Files Across Phases
- **Phase 1 (Preamble):**
  - `docs/adr/ADR-0015-stdlib-only-control-plane.md`
  - `docs/adr/INDEX.md`
  - `specs/changes/stdlib-only-control-plane-adr.md`
- **Phase 2 (Implementation + Unit Tests):**
  - `tests/test_stdlib_only_scripts.py` (AST unit test scanning every `scripts/*.py` for non-stdlib imports, plus verifying `scripts/check_pr_governance.py` has zero sibling imports so standalone base-branch fetching always works)
- **Phase 3 (Higher-Scope E2E Tests):**
  - N/A — `tests/test_stdlib_only_scripts.py` is a pure static AST contract test over `scripts/*.py`; no external subprocess, Copier, or integration boundary is introduced. *(Explicitly declared N/A per AGENTS.md Rule 8 for Phase 1 approval.)*
- **Phase 4 (Contracts & Living Baseline):**
  - `specs/capabilities/` (living capability baseline)
  - `docs/SECURITY_CONTROLS.md` (if applicable)
  - Archive `specs/changes/stdlib-only-control-plane-adr.md` → `specs/changes/archive/stdlib-only-control-plane-adr.md`

## Invariants
1. **Zero Third-Party Imports in `scripts/*.py`:** Every `import` and `from ... import` in `scripts/*.py` resolves to `sys.stdlib_module_names` (or an internal `scripts/` module where permitted).
2. **Standalone `check_pr_governance.py`:** `scripts/check_pr_governance.py` imports stdlib modules only (no sibling imports) so `.github/workflows/pr-governance.yml` can safely fetch and execute it standalone from `base.ref`.

## Verification Strategy
- **Phase 2:** `pytest -q tests/test_stdlib_only_scripts.py` and `python3 scripts/verify.py`.

## Rollback Steps
1. Remove `tests/test_stdlib_only_scripts.py` and append a superseding ADR in `docs/adr/` if a third-party runtime dependency is ever approved for `scripts/`.
2. Re-run `python3 scripts/verify.py --scope all`.
