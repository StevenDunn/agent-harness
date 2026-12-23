# Change Plan: Central Fleet Copier Sync Orchestrator (Option A — Central Fan-Out)

## Goal
Automate fleet-wide Copier drift visibility and draft PR rollout from `agent-harness` to opted-in downstream repositories using a template-only orchestrator (`scripts/fleet_sync.py` + `.github/workflows/fleet-sync.yml`), scoped GitHub App authentication, and zero hardcoded personal or organization identity.

## Phased Delivery Plan for This Vertical Slice

### Phase 1 — Preamble PR (This PR — Draft)
- `specs/changes/fleet-copier-sync.md` (add — this single slice plan covering all 4 phases)
- `docs/adr/ADR-0007-fleet-copier-sync.md` (add — architectural decision for Option A Central Fan-Out)
- `docs/adr/INDEX.md` (edit — register ADR-0007)
- **Gate:** Requires user approval/merge before Phase 2 starts.

### Phase 2 — Implementation + File/Function-Scoped Tests PR (Gated on Phase 1)
- `scripts/fleet_sync.py` (add — executable stdlib-only Python CLI implementing SemVer tag discovery, `.copier-answers.yml` `_commit` parsing, `--mode drift` Markdown ledger generation, and `--mode sync` with `--dry-run`, Copier update, `scripts/verify.py` execution, and `--draft` PR creation compatible with downstream `pr-governance.yml`)
- `.github/workflows/fleet-sync.yml` (add — central workflow triggered on `push` tags `v*`, weekly `schedule`, and `workflow_dispatch`, using `actions/create-github-app-token@v2`, dynamic `${{ github.repository_owner }}`, and `vars.FLEET_SYNC_TOPIC`)
- `copier.yaml` (edit — add `.github/workflows/fleet-sync.yml`, `/scripts/fleet_sync.py`, and `/docs/runbooks/fleet-copier-sync.md` to `_exclude`)
- `tests/test_fleet_sync.py` (add — unit and contract tests for SemVer parsing/sorting, `.copier-answers.yml` parsing, drift status classification, Markdown ledger rendering, draft PR body generation, workflow contract, and `copier.yaml` exclusion)
- **Gate:** Requires user approval/merge before Phase 3 starts.

### Phase 3 — Higher-Scope Tests PR (Gated on Phase 2)
- `tests/integration/test_fleet_sync_e2e.py` (add — black-box subprocess E2E tests invoking `scripts/fleet_sync.py` in `--mode drift` and `--mode sync --dry-run` against mocked `gh` stubs on `PATH` and writing a summary file)
- `tests/integration/test_copier_template_e2e.py` (edit — assert `.github/workflows/fleet-sync.yml`, `scripts/fleet_sync.py`, `docs/runbooks/fleet-copier-sync.md`, and `docs/adr/ADR-0007-fleet-copier-sync.md` do NOT leak into Copier-rendered downstream repos)
- **Gate:** Requires user approval/merge before Phase 4 starts.

### Phase 4 — Contracts & Living Baseline PR (Gated on Phases 1–3)
- `docs/runbooks/fleet-copier-sync.md` (add — operator runbook covering GitHub App creation with least-privilege permissions, configuring `FLEET_SYNC_APP_ID` / `FLEET_SYNC_APP_PRIVATE_KEY` and `FLEET_SYNC_TOPIC`, labeling downstream repos with topic `agent-harness`, and running dry-run drift/sync dispatches)
- `specs/capabilities/agent-harness.md` (edit — document Central Fleet Copier Sync Orchestrator capability and updated test inventory)
- `docs/SECURITY_CONTROLS.md` (edit — add `AH-SEC-11` covering least-privilege GitHub App fleet sync, no long-lived PATs, draft PRs only, and template-only exclusion)
- `README.md` (edit — list `fleet-sync.yml`, `fleet_sync.py`, `ADR-0007`, and `docs/runbooks/fleet-copier-sync.md`, and add a Fleet Sync overview pointing to the runbook)

## Invariants
1. `.github/workflows/fleet-sync.yml`, `scripts/fleet_sync.py`, and `docs/runbooks/fleet-copier-sync.md` are excluded in `copier.yaml` so downstream repos never inherit the central orchestrator.
2. Fleet sync never hardcodes personal usernames, org names, or static tokens (Rules 4 & 6); it uses dynamic `${{ github.repository_owner }}` and GitHub App installation tokens.
3. Sync PRs are always opened as drafts (`--draft`, Rule 5) and include an auditable `<!-- rule-7-exception: ... -->` marker for downstream `pr-governance.yml` compatibility.
4. `scripts/fleet_sync.py` uses Python stdlib only and supports `--dry-run` without mutating remote repositories.
5. `python3 scripts/verify.py --scope all` exits `0` at every phase.

## Rollback Steps
1. Close the active draft PR without merging, or revert the merged commit(s) on `main` via `git revert <commit-sha>`.
2. Re-run `python3 scripts/verify.py --scope all` to confirm baseline state.
