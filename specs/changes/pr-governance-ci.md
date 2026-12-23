# Change Plan: Automated PR Governance CI Workflow (`.github/workflows/pr-governance.yml`)

## Goal
Automate enforcement of the 4-phase approval-gated PR cadence (`AGENTS.md` Rule 8), vertical-slice exception auditing (Rule 7), and optional portability denylist scanning (Rule 6) via a zero-dependency validator (`scripts/check_pr_governance.py`) invoked by a least-privilege GitHub Actions workflow (`.github/workflows/pr-governance.yml`).

## Phased Delivery Plan for This Vertical Slice

### Phase 1 — Preamble PR (This PR — Draft)
- `specs/changes/pr-governance-ci.md` (add — this single slice plan covering all 4 phases)
- `docs/adr/ADR-0006-pr-governance-ci.md` (add — architectural decision for PR governance CI and `vars.PORTABILITY_DENYLIST`)
- `docs/adr/INDEX.md` (edit — register ADR-0006)
- **Gate:** Requires user approval/merge before Phase 2 starts.

### Phase 2 — Implementation + File/Function-Scoped Tests PR (Gated on Phase 1)
- `scripts/check_pr_governance.py` (add — executable Python stdlib-only validator checking single-phase selection, phase-to-path guardrails, gating PR `#<num>` format and optional live `MERGED` verification via `gh`, auditable Rule 7 exception marker, and optional `PORTABILITY_DENYLIST` scan)
- `.github/workflows/pr-governance.yml` (add — least-privilege `pull_request` workflow on `opened`, `edited`, `reopened`, `synchronize`, `ready_for_review` invoking `scripts/check_pr_governance.py --verify-gating-pr` with `${{ vars.PORTABILITY_DENYLIST }}`)
- `tests/test_pr_governance.py` (add — unit tests covering checkbox parsing, phase-to-path rules for all 4 phases, Rule 7 exception handling, gating PR reference parsing and mocked `MERGED`/unmerged checks, portability denylist matching, and workflow contract checks)
- **Gate:** Requires user approval/merge before Phase 3 starts.

### Phase 3 — Higher-Scope Tests PR (Gated on Phase 2)
- `tests/integration/test_pr_governance_e2e.py` (add — black-box subprocess E2E tests running `scripts/check_pr_governance.py` against realistic PR body files, changed-file lists, mocked `gh` CLI stubs on `PATH`, and `PORTABILITY_DENYLIST` fixtures)
- `tests/integration/test_copier_template_e2e.py` (edit — assert that `scripts/check_pr_governance.py` and `.github/workflows/pr-governance.yml` are distributed to Copier-rendered downstream projects)
- **Gate:** Requires user approval/merge before Phase 4 starts.

### Phase 4 — Contracts & Living Baseline PR (Gated on Phases 1–3)
- `specs/capabilities/agent-harness.md` (edit — document automated PR governance CI capability and updated test inventory)
- `docs/SECURITY_CONTROLS.md` & `docs/SECURITY_CONTROLS.md.jinja` (edit — add/update security control entries for automated PR governance & configurable Rule 6 portability denylist)
- `README.md` (edit — document `.github/workflows/pr-governance.yml`, `scripts/check_pr_governance.py`, `PORTABILITY_DENYLIST` repository variable, and `ADR-0006`)

## Invariants
1. `scripts/check_pr_governance.py` uses Python stdlib only and exits `0` on valid PR metadata/files and `1` on any governance violation.
2. `.github/workflows/pr-governance.yml` requests least-privilege permissions (`contents: read`, `pull-requests: read`) and re-runs when PR descriptions are edited (`edited`).
3. No personal usernames, organization IDs, or credentials are hardcoded anywhere in committed code, workflows, tests, or ADRs (Rules 4 & 6); `PORTABILITY_DENYLIST` defaults to empty.
4. Both `scripts/check_pr_governance.py` and `.github/workflows/pr-governance.yml` are propagated to downstream projects by Copier.
5. `python3 scripts/verify.py --scope all` exits `0` at every phase.

## Rollback Steps
1. Close the active draft PR without merging, or revert the merged commit(s) on `main` via `git revert <commit-sha>`.
2. Re-run `python3 scripts/verify.py --scope all` to confirm baseline state.
