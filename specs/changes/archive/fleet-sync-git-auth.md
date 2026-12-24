# Change Plan: Scoped `GIT_CONFIG_*` Credential Auth in `scripts/fleet_sync.py`

## Goal
Fix live authentication in `scripts/fleet_sync.py` so `git push --force-with-lease` and `copier update` (including private template or downstream repositories) authenticate reliably using `GH_TOKEN` via `gh auth git-credential` in both GitHub Actions and local operator runs — without mutating global `~/.gitconfig` or exposing tokens in remote URLs or process command lines.

## Phased Delivery Plan for This Vertical Slice

### Phase 1 — Preamble PR (This PR — Draft)
- `specs/changes/fleet-sync-git-auth.md` (add — this single slice plan covering all 4 phases; extends ADR-0007)
- **Gate:** Requires user approval/merge before Phase 2 starts.

### Phase 2 — Implementation + File/Function-Scoped Tests PR (Gated on Phase 1)
- `scripts/fleet_sync.py` (edit — add `build_git_auth_env()` appending scoped `GIT_CONFIG_*` entries resetting `credential.https://github.com.helper` to `!gh auth git-credential` while preserving existing `GIT_CONFIG_*` entries and setting `GIT_TERMINAL_PROMPT=0`; pass `env` through `_run_cmd()` on clone, `copier update`, and `git push` calls)
- `tests/test_fleet_sync.py` (edit — add unit tests verifying `build_git_auth_env()` sets `GIT_TERMINAL_PROMPT=0`, configures `credential.https://github.com.helper = !gh auth git-credential` after clearing stale helpers, preserves pre-existing `GIT_CONFIG_*` entries, and never leaks `GH_TOKEN` into config values)
- **Gate:** Requires user approval/merge before Phase 3 starts.

### Phase 3 — Higher-Scope Tests PR (Gated on Phase 2)
- `tests/integration/test_fleet_sync_e2e.py` (edit — add black-box subprocess E2E test executing live `--mode sync` against a local bare git remote using mocked `gh` and `copier` stubs on `PATH`, asserting `GIT_CONFIG_*` and `GIT_TERMINAL_PROMPT=0` are propagated into `copier` and `git push` subprocesses and that `gh pr create --draft` is invoked without modifying `~/.gitconfig`)
- **Gate:** Requires user approval/merge before Phase 4 starts.

### Phase 4 — Contracts & Living Baseline PR (Gated on Phases 1–3)
- `docs/runbooks/fleet-copier-sync.md` (edit — note that `scripts/fleet_sync.py` injects scoped `GIT_CONFIG_*` auth automatically for both CI and local runs without mutating `~/.gitconfig`)
- `specs/capabilities/agent-harness.md` (edit — document scoped `GIT_CONFIG_*` git auth in section 7 and updated test inventory)
- `docs/SECURITY_CONTROLS.md` (edit — note non-persistent `GIT_CONFIG_*` credential helper in `AH-SEC-11`)
- `specs/changes/fleet-sync-git-auth.md` → `specs/changes/archive/fleet-sync-git-auth.md` (move — archive completed plan)

## Invariants
1. `scripts/fleet_sync.py` never mutates `~/.gitconfig` and never embeds `GH_TOKEN` in git URLs, `.git/config`, or command-line arguments.
2. Pre-existing `GIT_CONFIG_COUNT` / `GIT_CONFIG_KEY_*` / `GIT_CONFIG_VALUE_*` entries in the caller environment are preserved rather than overwritten.
3. `GIT_TERMINAL_PROMPT=0` prevents non-interactive CI runs from hanging on credential prompts.
4. No hardcoded credentials, secrets, or personal identity are introduced (Rules 4 & 6).
5. `python3 scripts/verify.py --scope all` exits `0` at every phase.

## Rollback Steps
1. Close the active draft PR without merging, or revert the merged commit(s) on `main` via `git revert <commit-sha>`.
2. Re-run `python3 scripts/verify.py --scope all` to confirm baseline state.
