# Change Plan: Migrate `fleet-sync.yml` from Deprecated `app-id` to `client-id`

## Goal
Eliminate the GitHub Actions deprecation warning (`Input 'app-id' has been deprecated with message: Use 'client-id' instead.`) emitted by `actions/create-github-app-token@v3` in `.github/workflows/fleet-sync.yml`, while preserving backwards compatibility with existing `FLEET_SYNC_APP_ID` secrets alongside the preferred `FLEET_SYNC_APP_CLIENT_ID` secret.

## Phased Delivery Plan for This Vertical Slice

### Phase 1 — Preamble PR (This PR — Draft)
- `specs/changes/fleet-sync-client-id.md` (add — this single slice plan covering all phases; refines `ADR-0007`)
- **Gate:** Requires user approval/merge before Phase 2 starts.

### Phase 2 — Implementation + File/Function-Scoped Tests PR (Gated on Phase 1)
- `.github/workflows/fleet-sync.yml` (edit — replace deprecated `app-id:` input with `client-id: ${{ secrets.FLEET_SYNC_APP_CLIENT_ID || secrets.FLEET_SYNC_APP_ID }}`, and update credential detection to accept either `FLEET_SYNC_APP_CLIENT_ID` or `FLEET_SYNC_APP_ID`)
- `tests/test_fleet_sync.py` (edit — assert `fleet-sync.yml` uses `client-id:` and does not use deprecated `app-id:`)
- **Gate:** Requires user approval/merge before Phase 4 starts.

### Phase 3 — Higher-Scope Tests (N/A — Explicit Approval Requested in Phase 1)
- **Justification:** `.github/workflows/fleet-sync.yml` is a template-only workflow excluded from Copier copies (`copier.yaml`), and `scripts/fleet_sync.py` is unchanged; no integration, Copier, or subprocess E2E test surface changes.

### Phase 4 — Contracts & Living Baseline PR (Gated on Phases 1–2)
- `docs/runbooks/fleet-copier-sync.md` (edit — document `FLEET_SYNC_APP_CLIENT_ID` as preferred with `FLEET_SYNC_APP_ID` backwards-compatible fallback)
- `specs/capabilities/agent-harness.md` & `docs/SECURITY_CONTROLS.md` (edit — update `fleet-sync.yml` secret note)
- `specs/changes/fleet-sync-client-id.md` → `specs/changes/archive/fleet-sync-client-id.md` (move — archive completed plan)

## Invariants
1. `.github/workflows/fleet-sync.yml` contains zero deprecated `app-id:` inputs on `actions/create-github-app-token`.
2. Existing installations configured with `FLEET_SYNC_APP_ID` continue to work without breaking, while new installations can use `FLEET_SYNC_APP_CLIENT_ID`.
3. `actions/create-github-app-token` remains pinned to its immutable 40-char commit SHA (`ADR-0010`).
4. `python3 scripts/verify.py --scope all` exits `0` at every phase.

## Rollback Steps
1. Close the active draft PR without merging, or revert the merged commit(s) on `main` via `git revert <commit-sha>`.
2. Re-run `python3 scripts/verify.py --scope all` to confirm baseline state.
