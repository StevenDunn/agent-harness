# Change Plan: Starter Terraform Workflow `prod` Environment & Configurable Working Directory

## Goal & Motivation
Although `ADR-0014` and `AGENTS.md` Rule 4 specify scoping `AWS_APPLY_ROLE_ARN` to a protected branch or GitHub Environment (`repo:<owner>/<repo>:environment:prod`), the `apply:` job in `.github/workflows/terraform.yml.jinja` does not currently declare `environment: prod`. Without it, environment-scoped OIDC trust policies fail to match and operators cannot attach GitHub Environment required reviewers or wait timers. Additionally, `TF_WORKING_DIR` is currently hardcoded to `infra/envs/prod`, forcing downstream repositories with different root layouts (e.g., `infra/envs/dev` or `infra`) to manually edit the starter workflow. This slice adds `environment: prod` to the `apply:` job and makes `TF_WORKING_DIR` configurable via `vars.TF_WORKING_DIR` (defaulting to `infra/envs/prod`), without introducing an environment matrix.

## Target Files Across Phases
- **Phase 1 (Preamble):**
  - `specs/changes/terraform-workflow-prod-env-and-dir.md`
- **Phase 2 (Implementation + Unit Tests):**
  - `.github/workflows/terraform.yml.jinja` (add `environment: prod` to `apply:` job; replace hardcoded `TF_WORKING_DIR: "infra/envs/prod"` with job-level `TF_WORKING_DIR: ${{ vars.TF_WORKING_DIR || 'infra/envs/prod' }}` across all jobs and reflect `TF_WORKING_DIR` dynamically in the sticky PR plan comment)
  - `tests/test_starter_terraform_workflow.py` (unit contract tests verifying `environment: prod` on `apply:` and configurable `vars.TF_WORKING_DIR`)
- **Phase 3 (Higher-Scope E2E Tests):**
  - `tests/integration/test_terraform_workflow_env_e2e.py` (Copier-rendered `.github/workflows/terraform.yml` E2E verification of `environment: prod` and `vars.TF_WORKING_DIR`)
- **Phase 4 (Contracts & Living Baseline):**
  - `specs/capabilities/agent-harness.md`
  - `docs/SECURITY_CONTROLS.md`
  - Archive `specs/changes/terraform-workflow-prod-env-and-dir.md` → `specs/changes/archive/terraform-workflow-prod-env-and-dir.md`

## Invariants
1. **Protected Apply Environment:** The `apply:` job declares `environment: prod` so OIDC `sub` claims emit `repo:<owner>/<repo>:environment:prod` and GitHub Environment approval rules apply automatically.
2. **Configurable Working Directory (No Matrix):** Every job sets `TF_WORKING_DIR: ${{ vars.TF_WORKING_DIR || 'infra/envs/prod' }}` at the job level (never using `vars` in workflow-level `env:`), and the sticky PR comment displays the active `TF_WORKING_DIR`.
3. **Preserved Hygiene & Security:** All 40-char Action SHA pins, `timeout-minutes: 10`, PR `cancel-in-progress`, split OIDC roles, and opt-in Infracost cap remain intact.

## Verification Strategy
- **Phase 2:** `pytest -q tests/test_starter_terraform_workflow.py` and `python3 scripts/verify.py`.
- **Phase 3:** `python3 scripts/verify.py --scope all` including `tests/integration/test_terraform_workflow_env_e2e.py`.

## Rollback Steps
1. Revert the Phase 2–4 commits to restore the prior `.github/workflows/terraform.yml.jinja` and living baseline.
2. Re-run `python3 scripts/verify.py --scope all`.
