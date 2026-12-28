# Change Plan: Opt-In Starter Terraform Deployment & Detect-Only Drift Workflow

## Goal
Ship a reusable, opt-in starter GitHub Actions Terraform workflow (`.github/workflows/terraform.yml.jinja`, rendered only when `include_terraform: true` in `copier.yaml` and protected via `_skip_if_exists`) so every new Terraform repository bootstrapped from `agent-harness` gets standardized, 40-char SHA-pinned GitOps automation out of the box:
- **PR Plan (`AWS_PLAN_ROLE_ARN` — read-only OIDC role):** runs `terraform plan -detailed-exitcode` and posts/updates a sticky PR comment (`timeout-minutes: 10`, PR `cancel-in-progress: true`, Terraform plugin cache).
- **Main Apply (`AWS_APPLY_ROLE_ARN` — write OIDC role):** runs serialized `terraform apply -auto-approve` on pushes to `main` (`concurrency` with `cancel-in-progress: false`, `timeout-minutes: 10`).
- **Scheduled Drift Detection (`AWS_PLAN_ROLE_ARN` — detect-only):** runs daily `terraform plan -detailed-exitcode`, filters output-only diffs via `resource_changes`, and opens/updates/closes a `[Drift]` GitHub Issue without ever running `apply`.

## Phased Delivery Plan for This Vertical Slice

### Phase 1 — Preamble PR (This PR — Draft)
- `specs/changes/starter-terraform-workflow.md` (add — this single slice plan covering all 4 phases; refines `ADR-0002`, `ADR-0010`, `ADR-0014`)
- **Gate:** Requires user approval/merge before Phase 2 starts.

### Phase 2 — Implementation + File/Function-Scoped Tests PR (Gated on Phase 1)
- `.github/workflows/terraform.yml.jinja` (add — opt-in Copier template with 40-char SHA-pinned Actions, `timeout-minutes: 10`, `concurrency`, Terraform plugin caching, split `AWS_PLAN_ROLE_ARN` / `AWS_APPLY_ROLE_ARN` OIDC roles, sticky PR plan comments, serialized `main` apply, detect-only daily drift detection, and graceful skip when OIDC/state vars are not yet configured)
- `copier.yaml` (edit — exclude `.github/workflows/terraform.yml` when `include_terraform` is `false`, and protect `.github/workflows/terraform.yml` under `_skip_if_exists`)
- `tests/test_starter_terraform_workflow.py` (add — unit contract tests validating 40-char SHA pins, `timeout-minutes: 10`, `concurrency`, split `AWS_PLAN_ROLE_ARN` vs. `AWS_APPLY_ROLE_ARN`, detect-only drift job without `apply`, and `copier.yaml` conditional exclusion + `_skip_if_exists` protection)
- **Gate:** Requires user approval/merge before Phase 3 starts.

### Phase 3 — Higher-Scope Tests PR (Gated on Phase 2)
- `tests/integration/test_copier_template_e2e.py` (edit — extend Copier v9 E2E smoke tests to verify `.github/workflows/terraform.yml` is rendered when `include_terraform=true`, omitted when `include_terraform=false`, and preserved on `copier update` via `_skip_if_exists`)
- **Gate:** Requires user approval/merge before Phase 4 starts.

### Phase 4 — Contracts & Living Baseline PR (Gated on Phases 1–3)
- `specs/capabilities/agent-harness.md` & `docs/SECURITY_CONTROLS.md` (edit — document opt-in starter `.github/workflows/terraform.yml` blueprint and update test counts)
- `specs/changes/starter-terraform-workflow.md` → `specs/changes/archive/starter-terraform-workflow.md` (move — archive completed plan)

## Invariants
1. `.github/workflows/terraform.yml` is only rendered into downstream repos when `include_terraform: true` and is protected by `_skip_if_exists` so project customizations survive `copier update`.
2. Every Action in `.github/workflows/terraform.yml.jinja` is pinned to a 40-char lowercase commit SHA, every job has `timeout-minutes: 10`, PR plans use `AWS_PLAN_ROLE_ARN`, `main` applies use `AWS_APPLY_ROLE_ARN`, and scheduled drift is strictly detect-only.
3. No hardcoded AWS account IDs, bucket names, role ARNs, or personal usernames appear anywhere (Rules 4 & 6).
4. `python3 scripts/verify.py --scope all` exits `0` at every phase.

## Rollback Steps
1. Close the active draft PR without merging, or revert the merged commit(s) on `main` via `git revert <commit-sha>`.
2. Re-run `python3 scripts/verify.py --scope all` to confirm baseline state.
