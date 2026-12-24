# Change Plan: Spec Archive Lifecycle (`specs/changes/archive/`)

## Goal
Keep `specs/changes/` strictly focused on *active* delta plans so coding agents and reviewers do not wade through dozens of completed plans when locating the active specification. Codify a lightweight archival convention where **PR 4 (Contracts & Living Baseline)** moves the completed slice plan from `specs/changes/<slug>.md` to `specs/changes/archive/<slug>.md` once folded into `specs/capabilities/`, enforce the Phase 1 vs. Phase 4 archive boundary in `scripts/check_pr_governance.py`, and archive all previously completed plans in this repository in Phase 4.

## Phased Delivery Plan for This Vertical Slice

### Phase 1 — Preamble PR (This PR — Draft)
- `specs/changes/spec-archive-lifecycle.md` (add — this single slice plan covering all 4 phases; extends ADR-0001, ADR-0004, and ADR-0006)
- **Gate:** Requires user approval/merge before Phase 2 starts.

### Phase 2 — Implementation + File/Function-Scoped Tests PR (Gated on Phase 1)
- `AGENTS.md` (edit — update Rule 8's **PR 4 — Contracts & Living Baseline** bullet to archive completed `specs/changes/<slug>.md` plans to `specs/changes/archive/<slug>.md`)
- `.github/pull_request_template.md` (edit — note archiving the completed slice plan to `specs/changes/archive/<slug>.md` in the Phase 4 checklist item)
- `scripts/check_pr_governance.py` (edit — reject edits under `specs/changes/archive/` in Phase 1 PRs so new plans are always created as active plans in `specs/changes/<slug>.md`, while explicitly permitting `specs/changes/<slug>.md` → `specs/changes/archive/<slug>.md` archival moves alongside baseline updates in Phase 4)
- `tests/test_harness_contract.py` & `tests/test_pr_governance.py` (edit — assert `specs/changes/archive/` in `AGENTS.md` and `.github/pull_request_template.md`, and unit-test Phase 1 rejection and Phase 4 acceptance of `specs/changes/archive/` paths)
- **Gate:** Requires user approval/merge before Phase 3 starts.

### Phase 3 — Higher-Scope Tests PR (Gated on Phase 2)
- `tests/integration/test_pr_governance_e2e.py` (edit — add black-box subprocess E2E tests confirming `scripts/check_pr_governance.py` blocks `specs/changes/archive/` in Phase 1 PRs and permits archiving a completed spec alongside living baseline updates in Phase 4 PRs)
- **Gate:** Requires user approval/merge before Phase 4 starts.

### Phase 4 — Contracts & Living Baseline PR (Gated on Phases 1–3)
- `specs/changes/*.md` → `specs/changes/archive/*.md` (move — archive all completed slice plans in `agent-harness`, including `specs/changes/spec-archive-lifecycle.md`, leaving `specs/changes/` clean for active work)
- `specs/capabilities/agent-harness.md` (edit — document `specs/changes/archive/` lifecycle and updated test counts)
- `README.md` (edit — document `specs/changes/archive/` in repository structure and Core Operating Principles)

## Invariants
1. Completed plans are never deleted — they move to `specs/changes/archive/<slug>.md` in Phase 4 so decision provenance stays intact while `specs/changes/` contains only active plans.
2. `copier.yaml` continues to exclude `/specs/changes/` recursively (so neither active nor archived template plans leak into downstream repos).
3. `AGENTS.md` remains `< 150` lines and symlinked to `CLAUDE.md` and `GEMINI.md`.
4. No hardcoded credentials, secrets, or personal identity are introduced (Rules 4 & 6).
5. `python3 scripts/verify.py --scope all` exits `0` at every phase.

## Rollback Steps
1. Close the active draft PR without merging, or revert the merged commit(s) on `main` via `git revert <commit-sha>`.
2. Re-run `python3 scripts/verify.py --scope all` to confirm baseline state.
