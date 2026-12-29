# Change Plan: Add SHA-Pinned `~/.cache/pip` Caching to `higher-scope-tests.yml`

## Goal & Motivation
`.github/workflows/verify.yml` caches `~/.cache/pip` using SHA-pinned `actions/cache@55cc8345863c7cc4c66a329aec7e433d2d1c52a9 # v6.1.0`, avoiding repeated PyPI downloads across runs. However, `.github/workflows/higher-scope-tests.yml` still installs `pytest==9.2.0` and `requirements.txt` cold on every PR and push. Adding the same SHA-pinned `~/.cache/pip` cache step (gated on `steps.detect.outputs.has_higher_scope == 'true'`) brings `higher-scope-tests.yml` into full CI hygiene parity with `verify.yml` and cuts runner wait time across all downstream repositories.

## Target Files Across Phases
- **Phase 1 (Preamble):**
  - `specs/changes/higher-scope-tests-pip-cache.md`
- **Phase 2 (Implementation + Unit Tests):**
  - `.github/workflows/higher-scope-tests.yml` (add SHA-pinned `actions/cache` for `~/.cache/pip` gated on `steps.detect.outputs.has_higher_scope == 'true'`)
  - `tests/test_ci_hygiene.py` (assert `higher-scope-tests.yml` caches `~/.cache/pip` with SHA-pinned `actions/cache@`)
- **Phase 3 (Higher-Scope E2E Tests):**
  - `tests/integration/test_ci_hygiene_e2e.py` (assert Copier-rendered downstream `higher-scope-tests.yml` preserves `~/.cache/pip` caching)
- **Phase 4 (Contracts & Living Baseline):**
  - `specs/capabilities/agent-harness.md`
  - `docs/SECURITY_CONTROLS.md`
  - Archive `specs/changes/higher-scope-tests-pip-cache.md` → `specs/changes/archive/higher-scope-tests-pip-cache.md`

## Invariants
1. **SHA-Pinned Cache Action:** Uses `actions/cache@55cc8345863c7cc4c66a329aec7e433d2d1c52a9 # v6.1.0` targeting `~/.cache/pip` with key `${{ runner.os }}-pip-higher-3.12-${{ hashFiles('.github/workflows/higher-scope-tests.yml', 'requirements*.txt', 'pyproject.toml') }}`.
2. **Conditional Execution:** Only runs when `steps.detect.outputs.has_higher_scope == 'true'` so repos without higher-scope tests incur zero cache overhead.
3. **Zero Regression:** Preserves `timeout-minutes: 10`, PR `cancel-in-progress` concurrency, and `contents: read` least privilege.

## Verification Strategy
- **Phase 2:** `pytest -q tests/test_ci_hygiene.py tests/test_supply_chain.py` and `python3 scripts/verify.py`.
- **Phase 3:** `python3 scripts/verify.py --scope all`.

## Rollback Steps
1. Revert the Phase 2–4 commits to remove the `actions/cache` step from `.github/workflows/higher-scope-tests.yml`.
2. Re-run `python3 scripts/verify.py --scope all`.
