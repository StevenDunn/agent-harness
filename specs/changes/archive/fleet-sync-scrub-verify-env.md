# Change Plan: Scrub Credentials & Limit Scope When Fleet Sync Verifies Downstream Repos

## Goal & Motivation
In `scripts/fleet_sync.py`, `sync_repository()` executes a cloned downstream repository's `scripts/verify.py` (which runs that repo's `pytest` suite) with `env=None`, inheriting the parent `fleet-sync.yml` environment — including `GH_TOKEN` (the cross-repo GitHub App installation token with write access to every installed repository). If any single downstream repository or its test dependencies are compromised, that untrusted code can steal `GH_TOKEN` and laterally compromise the entire fleet. This slice introduces a dedicated `build_scrubbed_verify_env()` helper that strips all GitHub/Git/Fleet-Sync credentials (`GH_TOKEN`, `GITHUB_TOKEN`, `GIT_CONFIG_*`, `FLEET_SYNC_*`) before invoking downstream `scripts/verify.py`, and restricts the pre-PR check to `--scope hook` (letting each downstream repository's own isolated CI execute full `verify.py` on the draft PR).

## Target Files Across Phases
- **Phase 1 (Preamble):**
  - `specs/changes/fleet-sync-scrub-verify-env.md`
- **Phase 2 (Implementation + Unit Tests):**
  - `scripts/fleet_sync.py` (add `build_scrubbed_verify_env()` stripping `GH_TOKEN`, `GITHUB_TOKEN`, `GIT_CONFIG_*`, and `FLEET_SYNC_*`; invoke downstream `scripts/verify.py --scope hook` with that scrubbed env)
  - `tests/test_fleet_sync.py` (unit tests verifying `build_scrubbed_verify_env()` strips all sensitive vars and `sync_repository()` passes scrubbed env + `--scope hook`)
- **Phase 3 (Higher-Scope E2E Tests):**
  - `tests/integration/test_fleet_sync_e2e.py` (E2E test verifying a downstream `scripts/verify.py` spy receives `--scope hook` and sees zero `GH_TOKEN`/`GITHUB_TOKEN`/`GIT_CONFIG_*` variables)
- **Phase 4 (Contracts & Living Baseline):**
  - `specs/capabilities/agent-harness.md`
  - `docs/SECURITY_CONTROLS.md`
  - Archive `specs/changes/fleet-sync-scrub-verify-env.md` → `specs/changes/archive/fleet-sync-scrub-verify-env.md`

## Invariants
1. **Zero Token Leakage:** `build_scrubbed_verify_env()` removes `GH_TOKEN`, `GITHUB_TOKEN`, any `GIT_CONFIG_*` key, and any `FLEET_SYNC_*` key from the environment passed to downstream `scripts/verify.py`.
2. **Minimal Downstream Execution Surface:** `fleet_sync.py` invokes `scripts/verify.py --scope hook` rather than full `--scope unit` (avoiding execution of untrusted downstream `pytest` suites inside the central orchestrator).
3. **No `--trust` Flag:** `copier update` continues to run without `--trust`.

## Verification Strategy
- **Phase 2:** `pytest -q tests/test_fleet_sync.py` and `python3 scripts/verify.py`.
- **Phase 3:** `python3 scripts/verify.py --scope all`.

## Rollback Steps
1. Revert the Phase 2–4 commits to restore the prior `sync_repository()` invocation.
2. Re-run `python3 scripts/verify.py --scope all`.
