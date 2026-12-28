# Change Plan: Split Read-Only Plan & Write Apply OIDC Roles + OIDC Doc Fix

## Goal
Codify split read-only **Plan/Drift** vs. write **Apply** OIDC IAM roles across `AGENTS.md` (Rule 4) and `skills/terraform-guardrails/SKILL.md` so every downstream project enforces least privilege between PR branches and protected `main`/environment applies, and fix the invalid `repo:ORG@ORG_ID/REPO@REPO_ID:...` OIDC `sub` claim syntax in `skills/terraform-guardrails/SKILL.md`.

## Phased Delivery Plan for This Vertical Slice

### Phase 1 — Preamble PR (This PR — Draft)
- `docs/adr/ADR-0014-oidc-plan-apply-role-split.md` (add — architecture decision record)
- `docs/adr/INDEX.md` (edit — register ADR-0014)
- `specs/changes/terraform-oidc-split-roles.md` (add — this single slice plan covering all 4 phases)
- **Gate:** Requires user approval/merge before Phase 2 starts.

### Phase 2 — Implementation + File/Function-Scoped Tests PR (Gated on Phase 1)
- `AGENTS.md` (edit — update Rule 4 to specify split read-only plan vs. protected-branch/environment write apply OIDC roles)
- `skills/terraform-guardrails/SKILL.md` (edit — replace invalid `repo:ORG@ORG_ID/REPO@REPO_ID:...` syntax with valid GitHub OIDC `sub` claims `repo:<owner>/<repo>:pull_request`, `repo:<owner>/<repo>:ref:refs/heads/main`, and `repo:<owner>/<repo>:environment:<env>`, and codify split `AWS_PLAN_ROLE_ARN` vs. `AWS_APPLY_ROLE_ARN` trust policies)
- `tests/test_oidc_split_roles.py` (add — unit contract tests verifying `AGENTS.md` and `skills/terraform-guardrails/SKILL.md` codify split plan/apply OIDC roles and never contain the invalid `@ORG_ID` / `@REPO_ID` syntax)
- **Gate:** Requires user approval/merge before Phase 3 starts.

### Phase 3 — Higher-Scope Tests PR (Gated on Phase 2)
- `tests/integration/test_oidc_split_roles_e2e.py` (add — E2E test verifying downstream Copier-rendered repos inherit the updated `AGENTS.md` Rule 4 and `skills/terraform-guardrails/SKILL.md` split-role contract)
- **Gate:** Requires user approval/merge before Phase 4 starts.

### Phase 4 — Contracts & Living Baseline PR (Gated on Phases 1–3)
- `specs/capabilities/agent-harness.md` & `docs/SECURITY_CONTROLS.md` (edit — document split Plan/Apply OIDC role contract, register ADR-0014, and update test counts)
- `specs/changes/terraform-oidc-split-roles.md` → `specs/changes/archive/terraform-oidc-split-roles.md` (move — archive completed plan)

## Invariants
1. `skills/terraform-guardrails/SKILL.md` uses only valid GitHub Actions OIDC `sub` claim formats (`repo:<owner>/<repo>:ref:refs/heads/main`, `repo:<owner>/<repo>:pull_request`, `repo:<owner>/<repo>:environment:<env>`).
2. `AGENTS.md` remains well under 150 lines and explicitly requires split read-only plan vs. write apply OIDC roles for IaC CI.
3. No hardcoded AWS account IDs, role ARNs, or personal usernames are introduced (Rules 4 & 6).
4. `python3 scripts/verify.py --scope all` exits `0` at every phase.

## Rollback Steps
1. Close the active draft PR without merging, or revert the merged commit(s) on `main` via `git revert <commit-sha>`.
2. Re-run `python3 scripts/verify.py --scope all` to confirm baseline state.
