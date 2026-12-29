# Change Plan: Fleet Sync Failure/Conflict Path Tests and 100% Unit Coverage

## Goal & Motivation
A QA audit of `v0.11.0` measured `scripts/fleet_sync.py` at only **49.5% unit statement coverage** (148/299 statements), leaving critical failure-handling paths untested in both unit and E2E suites:
- `_has_conflict_markers()` (detecting merge conflict markers after `copier update`) has zero test coverage.
- `fetch_copier_answers()` and `find_open_sync_pr()` error and edge-case branches lack direct unit tests.
- `sync_repository()` conflict-marker handling, non-zero `copier update` failures, and failed `scripts/verify.py --scope hook` post-sync verification paths are not exercised end-to-end.

This vertical slice brings `scripts/fleet_sync.py` to **100.0% unit statement coverage** in Phase 2 and adds E2E tests covering conflict-marker detection and failed post-sync verification in Phase 3.

## Target Files Across Phases
- **Phase 1 (Preamble):**
  - `specs/changes/qa-fleet-sync-failure-coverage.md`
- **Phase 2 (Implementation + Unit Tests):**
  - `tests/test_fleet_sync.py` (100% unit statement coverage of `scripts/fleet_sync.py`, including `_has_conflict_markers`, `fetch_copier_answers`, `find_open_sync_pr`, `discover_installation_repos`, `discover_repos`, `sync_repository`, `main`, and `__main__`)
  - `scripts/fleet_sync.py` (only if unreachable dead code is identified while reaching 100% statement coverage)
- **Phase 3 (Higher-Scope E2E Tests):**
  - `tests/integration/test_fleet_sync_e2e.py` (E2E tests for conflict-marker detection and failed `verify.py --scope hook` during live sync)
- **Phase 4 (Contracts & Living Baseline):**
  - `specs/capabilities/fleet-distribution.md`
  - Archive `specs/changes/qa-fleet-sync-failure-coverage.md` → `specs/changes/archive/qa-fleet-sync-failure-coverage.md`

## Invariants
1. `scripts/fleet_sync.py` achieves 100.0% unit statement coverage under stdlib `trace`.
2. Conflict markers left by `copier update` and failed `verify.py --scope hook` runs are surfaced cleanly in the draft PR body and drift ledger.
3. All unit tests remain fast, offline, and deterministic (no live GitHub API calls).

## Verification Strategy
- **Phase 2:** `python3 scripts/verify.py` + stdlib `trace` statement coverage check on `scripts/fleet_sync.py`
- **Phase 3:** `python3 scripts/verify.py --scope all`

## Rollback Steps
1. Revert the Phase 2–4 commits.
2. Re-run `python3 scripts/verify.py --scope all`.
