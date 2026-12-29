# Change Plan: 100% Unit Statement Coverage Across All Control-Plane Scripts

## Goal & Motivation
A QA audit of `v0.11.0` measured unit statement coverage across `scripts/*.py` via stdlib `trace` and found gaps in four scripts (alongside `scripts/fleet_sync.py`, covered in `qa-fleet-sync-failure-coverage`):
- `scripts/check_command.py`: 62.2% (28/45)
- `scripts/scaffold.py`: 65.9% (58/88)
- `scripts/verify.py`: 73.0% (409/560)
- `scripts/check_pr_governance.py`: 86.1% (253/294)

Most uncovered lines are `main()` CLI orchestration branches, edge-case validators, and `__main__` entrypoints that were previously exercised only through subprocess E2E tests (invisible to in-process unit coverage) or not tested at all.

This vertical slice adds focused, fast, deterministic unit tests bringing `check_command.py`, `check_pr_governance.py`, `scaffold.py`, and `verify.py` to **100.0% unit statement coverage** (Phase 2), and adds a stdlib `trace`-based higher-scope regression gate (`tests/integration/test_unit_coverage_e2e.py`) asserting 100.0% unit statement coverage across every file in `scripts/*.py` (Phase 3) so coverage can never regress.

## Target Files Across Phases
- **Phase 1 (Preamble):**
  - `specs/changes/qa-scripts-100pct-unit-coverage.md`
- **Phase 2 (Implementation + Unit Tests):**
  - `tests/test_check_command_unit.py`
  - `tests/test_pr_governance_coverage.py`
  - `tests/test_scaffold_coverage.py`
  - `tests/test_verify_coverage.py`
  - (Any unreachable dead code found in `scripts/*.py` while targeting 100% statement coverage)
- **Phase 3 (Higher-Scope E2E Tests):**
  - `tests/integration/test_unit_coverage_e2e.py` (runs stdlib `trace` over the unit test suite and asserts 100.0% statement coverage across all `scripts/*.py`)
- **Phase 4 (Contracts & Living Baseline):**
  - `specs/capabilities/testing-and-verification.md`
  - Archive `specs/changes/qa-scripts-100pct-unit-coverage.md` → `specs/changes/archive/qa-scripts-100pct-unit-coverage.md`

## Invariants
1. Every Python file in `scripts/*.py` achieves 100.0% statement coverage under the unit test suite (`pytest -q --ignore=tests/integration`) using stdlib `trace` (no new external dependencies, preserving ADR-0015).
2. All unit tests remain fast (< 2s total), offline, and deterministic via `monkeypatch` and `tmp_path`.
3. `tests/integration/test_unit_coverage_e2e.py` enforces the 100.0% statement coverage invariant in `higher-scope-tests.yml` (sequenced after `qa-fleet-sync-failure-coverage` and `qa-low-findings-polish` Phase 2 merge).

## Verification Strategy
- **Phase 2:** `python3 scripts/verify.py` + stdlib `trace` statement coverage check
- **Phase 3:** `python3 scripts/verify.py --scope all`

## Rollback Steps
1. Revert the Phase 2–4 commits.
2. Re-run `python3 scripts/verify.py --scope all`.
