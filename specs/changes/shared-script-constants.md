# Change Plan: Shared Control-Plane Constants (`scripts/_harness_constants.py`)

## Goal & Motivation
Several repository-structure and verification constants (such as `SKIP_DIRS`, `DECOUPLED_TEST_DIRS`, `ADR_INDEX_PATH`, and `VERIFY_SCOPES`) are currently duplicated or hard-coded inline across `scripts/verify.py` and `scripts/fleet_sync.py`. Extracting shared stdlib-only constants into `scripts/_harness_constants.py` provides a single source of truth for control-plane scripts distributed via Copier, while intentionally keeping `scripts/check_pr_governance.py` single-file self-contained so `.github/workflows/pr-governance.yml` can continue fetching and running it standalone from `base.ref` (per `ADR-0015`).

## Target Files Across Phases
- **Phase 1 (Preamble):**
  - `specs/changes/shared-script-constants.md`
- **Phase 2 (Implementation + Unit Tests):**
  - `scripts/_harness_constants.py` (new stdlib-only module exporting `SKIP_DIRS`, `DECOUPLED_TEST_DIRS`, `VERIFY_SCOPES`, `ADR_INDEX_PATH`, `REQUIRED_AWS_DEFAULT_TAGS`)
  - `scripts/verify.py` (import shared constants from `_harness_constants` while preserving backwards-compatible module-level names for existing tests)
  - `scripts/fleet_sync.py` (import `SKIP_DIRS` and `VERIFY_SCOPES` / `"hook"` scope constant from `_harness_constants` where applicable)
  - `tests/test_shared_constants.py` (unit tests verifying single-source-of-truth identity across `_harness_constants`, `verify.py`, and `fleet_sync.py`, and confirming `scripts/_harness_constants.py` is NOT excluded in `copier.yaml`)
- **Phase 3 (Higher-Scope E2E Tests):**
  - `tests/integration/test_verify_e2e.py` (verify `scripts/verify.py` invoked from an arbitrary working directory still resolves its sibling `_harness_constants.py` cleanly)
- **Phase 4 (Contracts & Living Baseline):**
  - `specs/capabilities/` (update verification-gate capability doc & test inventory)
  - Archive `specs/changes/shared-script-constants.md` → `specs/changes/archive/shared-script-constants.md`

## Invariants
1. **Stdlib-Only (`ADR-0015`):** `scripts/_harness_constants.py` imports exclusively from the Python 3.12 stdlib (`pathlib`).
2. **Standalone `check_pr_governance.py` Preserved:** `scripts/check_pr_governance.py` does NOT import `_harness_constants` so `pr-governance.yml` can still fetch a single raw file from `base.ref`.
3. **Downstream Distribution:** `scripts/_harness_constants.py` is shipped to downstream repositories via Copier (not excluded in `copier.yaml`) and works when `scripts/verify.py` is executed from any working directory (`python3 /path/to/scripts/verify.py`).

## Verification Strategy
- **Phase 2:** `pytest -q tests/test_shared_constants.py` and `python3 scripts/verify.py`.
- **Phase 3:** `python3 scripts/verify.py --scope all`.

## Rollback Steps
1. Inline the constants back into `scripts/verify.py` and `scripts/fleet_sync.py` and remove `scripts/_harness_constants.py`.
2. Re-run `python3 scripts/verify.py --scope all`.
