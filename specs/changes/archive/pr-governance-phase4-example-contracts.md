# Change Plan: Allow Phase 4 Example Config Contracts Under Runtime Directories

## Goal
Fix `validate_phase_paths()` in `scripts/check_pr_governance.py` so Phase 4 (Contracts & Living Baseline) PRs are permitted to add or update config contract files (such as `infra/envs/prod/terraform.tfvars.example` or `app/.env.example`) that already satisfy `is_phase4_baseline_file(path)`, aligning enforcement with `AGENTS.md` Rule 8 while continuing to block actual runtime implementation files (`*.tf`, `*.py`, etc.) in Phase 4.

## Phased Delivery Plan for This Vertical Slice

### Phase 1 — Preamble PR (This PR — Draft)
- `specs/changes/pr-governance-phase4-example-contracts.md` (add — this single slice plan covering all 4 phases; refines `docs/adr/ADR-0006-pr-governance-ci.md`)
- **Gate:** Requires user approval/merge before Phase 2 starts.

### Phase 2 — Implementation + File/Function-Scoped Tests PR (Gated on Phase 1)
- `scripts/check_pr_governance.py` (edit — update `validate_phase_paths()` for `phase == 4` so `runtime_code` checks `p.startswith(PHASE4_FORBIDDEN_CODE_PREFIXES) and not is_phase4_baseline_file(p)`)
- `tests/test_pr_governance.py` (edit — add unit tests verifying `infra/envs/prod/terraform.tfvars.example` and `app/.env.example` are allowed in Phase 4 while `infra/envs/prod/main.tf` and `app/main.py` remain rejected)
- **Gate:** Requires user approval/merge before Phase 3 starts.

### Phase 3 — Higher-Scope Tests PR (Gated on Phase 2)
- `tests/integration/test_pr_governance_e2e.py` (edit — add black-box subprocess E2E test confirming Phase 4 passes with `infra/envs/prod/terraform.tfvars.example` + `specs/capabilities/...` and still fails closed when `infra/envs/prod/main.tf` is bundled)
- **Gate:** Requires user approval/merge before Phase 4 starts.

### Phase 4 — Contracts & Living Baseline PR (Gated on Phases 1–3)
- `specs/capabilities/agent-harness.md` (edit — document Phase 4 example contract allowance under `infra/`/`app/`/`src/` and update test counts)
- `specs/changes/pr-governance-phase4-example-contracts.md` → `specs/changes/archive/pr-governance-phase4-example-contracts.md` (move — archive completed plan)

## Invariants
1. Phase 4 PRs allow `*.tfvars.example`, `.env.example`, and other `is_phase4_baseline_file(p)` contracts even when colocated inside `infra/`, `app/`, or `src/`.
2. Phase 4 PRs still fail closed on any runtime implementation file (`infra/envs/prod/main.tf`, `app/main.py`, `scripts/verify.py`, etc.).
3. No hardcoded personal identity or credentials are introduced (Rules 4 & 6).
4. `python3 scripts/verify.py --scope all` exits `0` at every phase.

## Rollback Steps
1. Close the active draft PR without merging, or revert the merged commit(s) on `main` via `git revert <commit-sha>`.
2. Re-run `python3 scripts/verify.py --scope all` to confirm baseline state.
