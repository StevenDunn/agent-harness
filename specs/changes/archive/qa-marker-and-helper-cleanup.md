# Change Plan: QA Marker Selection and Remaining E2E Helper Cleanup

## Goal & Motivation
A second QA audit pass on `main` (`1ad46f3`) identified zero Critical/High/Medium findings and two low-severity polish items, grouped into a single follow-up slice at the user's explicit request (Rule 7):
1. `.github/workflows/template-test.yml` still selects Copier E2E tests via substring matching (`pytest -v -k "copier" tests/integration/`) rather than strict marker selection (`pytest -v -m copier tests/integration/`), even though all 7 Copier E2E tests now carry `@pytest.mark.copier` and `pytest.ini` enforces `--strict-markers`.
2. Two integration test functions (`test_verify_autodiscovers_and_runs_terraform_test_for_roots_and_modules` in `tests/integration/test_terraform_test_discovery_e2e.py` and `test_githooks_pre_commit_blocks_secret_and_allows_clean_commit` in `tests/integration/test_verify_e2e.py`) still copy `scripts/verify.py`, `scripts/_harness_constants.py`, and `ruff.toml` manually instead of delegating to `seed_minimal_repo(..., copy_scripts=True)` in `tests/_e2e_helpers.py`.

This slice switches `template-test.yml` to `-m copier` (Phase 2) and consolidates the last two manual script-copy blocks onto `tests/_e2e_helpers.py` (Phase 3).

## Target Files Across Phases
- **Phase 1 (Preamble):**
  - `specs/changes/qa-marker-and-helper-cleanup.md`
- **Phase 2 (Implementation + Unit Tests):**
  - `.github/workflows/template-test.yml`
  - `tests/test_harness_contract.py`
  - `tests/test_ci_hygiene.py`
- **Phase 3 (Higher-Scope E2E Tests):**
  - `tests/integration/test_terraform_test_discovery_e2e.py`
  - `tests/integration/test_verify_e2e.py`
- **Phase 4 (Contracts & Living Baseline):**
  - `specs/capabilities/ci-and-toolchains.md`
  - Archive `specs/changes/qa-marker-and-helper-cleanup.md` → `specs/changes/archive/qa-marker-and-helper-cleanup.md`

## Invariants
1. `.github/workflows/template-test.yml` runs `pytest -v -m copier tests/integration/` so only tests explicitly marked with `@pytest.mark.copier` execute in `template-test`.
2. Zero files under `tests/integration/` manually copy `scripts/verify.py` or `scripts/_harness_constants.py` — all delegate to `tests/_e2e_helpers.seed_minimal_repo(..., copy_scripts=True)`.
3. Unit statement coverage across all `scripts/*.py` remains pegged at 100.0%.

## Verification Strategy
- **Phase 2:** `python3 scripts/verify.py`
- **Phase 3:** `python3 scripts/verify.py --scope all`

## Rollback Steps
1. Revert the Phase 2–4 commits.
2. Re-run `python3 scripts/verify.py --scope all`.
