# Change Plan: Private-Repo Discovery via `installation/repositories` in `scripts/fleet_sync.py`

## Goal
Fix `discover_repos()` in `scripts/fleet_sync.py` so GitHub App installation tokens reliably discover **both private and public** opted-in repositories via `GET /installation/repositories` (filtered by `archived == false` and the configured topic, with zero GitHub Search indexing lag), falling back cleanly to `GET /search/repositories` when running with a non-App user token (e.g., local CLI usage).

## Phased Delivery Plan for This Vertical Slice

### Phase 1 — Preamble PR (This PR — Draft)
- `specs/changes/fleet-sync-installation-discovery.md` (add — this single slice plan covering all 4 phases; refines `docs/adr/ADR-0007-fleet-copier-sync.md`)
- **Gate:** Requires user approval/merge before Phase 2 starts.

### Phase 2 — Implementation + File/Function-Scoped Tests PR (Gated on Phase 1)
- `scripts/fleet_sync.py` (edit — add `discover_installation_repos(owner, topic, exclude_repo)` querying `gh api installation/repositories --paginate` and filtering by `owner` (case-insensitive), `not archived`, `topic` in `topics` (case-insensitive), and `exclude_repo`; update `discover_repos()` to try `discover_installation_repos()` first and fall back to `search/repositories` when `installation/repositories` is unavailable for non-App tokens)
- `tests/test_fleet_sync.py` (edit — add unit tests covering `installation/repositories` discovery including private repos, owner/topic/archived/exclude filtering, and fallback to `search/repositories` when `installation/repositories` returns 403/non-App error)
- **Gate:** Requires user approval/merge before Phase 3 starts.

### Phase 3 — Higher-Scope Tests PR (Gated on Phase 2)
- `tests/integration/test_fleet_sync_e2e.py` (edit — add black-box subprocess E2E test verifying `scripts/fleet_sync.py --mode drift` discovers a private opted-in repo via `gh api installation/repositories` and falls back to `search/repositories` when `installation/repositories` fails)
- **Gate:** Requires user approval/merge before Phase 4 starts.

### Phase 4 — Contracts & Living Baseline PR (Gated on Phases 1–3)
- `specs/capabilities/agent-harness.md` & `docs/runbooks/fleet-copier-sync.md` (edit — document `installation/repositories`-first discovery with `search/repositories` fallback and updated test counts)
- `specs/changes/fleet-sync-installation-discovery.md` → `specs/changes/archive/fleet-sync-installation-discovery.md` (move — archive completed plan)

## Invariants
1. GitHub App installation tokens discover private and public opted-in repos with zero search-index delay.
2. Archived repos, repos lacking the configured topic, repos owned by another owner, and `exclude_repo` (the template repo itself) are never returned.
3. Local CLI users running with a personal `gh` user token seamlessly fall back to `GET /search/repositories`.
4. No hardcoded credentials, org names, or personal identity are introduced (Rules 4 & 6).
5. `python3 scripts/verify.py --scope all` exits `0` at every phase.

## Rollback Steps
1. Close the active draft PR without merging, or revert the merged commit(s) on `main` via `git revert <commit-sha>`.
2. Re-run `python3 scripts/verify.py --scope all` to confirm baseline state.
