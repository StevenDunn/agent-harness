# Change Plan: Shared E2E Repo Seeding Helpers and Pytest Conftest

## Goal & Motivation
Seven integration test modules under `tests/integration/` currently copy-paste their own `_seed_repo` / `_seed_minimal_repo` / `_init_temp_repo` and `_run_verify` helpers with no shared `conftest.py`. Whenever `scripts/verify.py` gains a new sibling module or baseline requirement (as happened when `scripts/_harness_constants.py` was extracted in PR #199, breaking 4 E2E modules simultaneously), each duplicated helper drifts and fails independently.

This vertical slice introduces a canonical test-only helper module `tests/_e2e_helpers.py` (with unit tests in Phase 2) and wires shared pytest fixtures in `tests/integration/conftest.py` (Phase 3), refactoring the duplicated E2E modules to use a single source of truth for seeding temporary repositories and invoking `scripts/verify.py`.

## Target Files Across Phases
- **Phase 1 (Preamble):**
  - `specs/changes/qa-e2e-shared-conftest.md`
- **Phase 2 (Implementation + Unit Tests):**
  - `tests/_e2e_helpers.py`
  - `tests/test_e2e_helpers.py`
- **Phase 3 (Higher-Scope E2E Tests):**
  - `tests/integration/conftest.py`
  - `tests/integration/test_verify_e2e.py`
  - `tests/integration/test_dockerfile_pinning_e2e.py`
  - `tests/integration/test_pem_secret_scan_e2e.py`
  - `tests/integration/test_terraform_lockfile_e2e.py`
  - `tests/integration/test_terraform_finops_e2e.py`
  - `tests/integration/test_harness_config_e2e.py`
  - `tests/integration/test_verify_doctor_e2e.py`
- **Phase 4 (Contracts & Living Baseline):**
  - `specs/capabilities/testing-and-verification.md`
  - Archive `specs/changes/qa-e2e-shared-conftest.md` → `specs/changes/archive/qa-e2e-shared-conftest.md`

## Invariants
1. `tests/_e2e_helpers.py` always copies both `scripts/verify.py` and `scripts/_harness_constants.py` when staging a local copy of `scripts/` in a temp repo.
2. `tests/integration/conftest.py` provides `seed_minimal_repo` and `run_verify` fixtures without breaking any existing test isolation or environment scrubbing.
3. All unit and integration tests pass cleanly with `python3 scripts/verify.py --scope all`.

## Verification Strategy
- **Phase 2:** `python3 scripts/verify.py`
- **Phase 3:** `python3 scripts/verify.py --scope all`

## Rollback Steps
1. Revert the Phase 2–4 commits.
2. Re-run `python3 scripts/verify.py --scope all`.
