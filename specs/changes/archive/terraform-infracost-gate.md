# Change Plan: Opt-In Infracost PR Cost Estimation & Hard Cap Gate

## Goal & Motivation
Static HCL linters cannot calculate the dollar impact of legitimate-but-expensive AWS resources such as NAT Gateways, Multi-AZ RDS instances, or Interface VPC Endpoints. Without automated shift-left cost estimation and a hard PR cap, an agent-authored Terraform change can quietly add hundreds of dollars per month to an AWS account before anyone notices on the next invoice. This slice adds an opt-in `infracost` job to the Copier-distributed starter workflow (`.github/workflows/terraform.yml.jinja`) that posts a sticky monthly cost-delta PR comment and enforces a fail-closed hard monthly cost-increase cap via `vars.INFRACOST_MAX_MONTHLY_DIFF` (defaulting to `100` USD).

## Target Files Across Phases
- **Phase 1 (Preamble):**
  - `specs/changes/terraform-infracost-gate.md`
- **Phase 2 (Implementation + Unit Tests):**
  - `.github/workflows/terraform.yml.jinja` (opt-in `infracost` PR job gated on `vars.ENABLE_INFRACOST == 'true'`, SHA-pinned `infracost/actions/setup@57439dfedd082925ec2ea437469312b772518f17 # v5.0.2`, `timeout-minutes: 10`, sticky PR comment via `infracost comment github`, and fail-closed monthly delta comparison against `vars.INFRACOST_MAX_MONTHLY_DIFF` defaulting to `100` USD)
  - `tests/test_starter_terraform_workflow.py` (unit contract tests for Infracost job SHA pin, timeout, opt-in guard, sticky PR comment, and hard cap enforcement)
- **Phase 3 (Higher-Scope E2E Tests):**
  - `tests/integration/test_infracost_workflow_e2e.py` (Copier-rendered `.github/workflows/terraform.yml` E2E verification of Infracost job syntax, SHA pin, timeout, opt-in guard, and hard cap check)
- **Phase 4 (Contracts & Living Baseline):**
  - `specs/capabilities/agent-harness.md`
  - `docs/SECURITY_CONTROLS.md`
  - Archive `specs/changes/terraform-infracost-gate.md` → `specs/changes/archive/terraform-infracost-gate.md`

## Invariants
1. **Opt-In by Default:** The `infracost` job runs only on `pull_request` events when `vars.ENABLE_INFRACOST == 'true'`, so repositories without `secrets.INFRACOST_API_KEY` remain unaffected and green.
2. **Zero AWS Credentials Required:** The `infracost` job uses least-privilege permissions (`contents: read`, `pull-requests: write`) and operates directly on Terraform HCL without assuming any AWS IAM role.
3. **Supply-Chain & Hygiene Parity:** Every Action in the `infracost` job is pinned to a 40-char commit SHA (`actions/checkout`, `infracost/actions/setup@57439dfedd082925ec2ea437469312b772518f17 # v5.0.2`), and the job enforces `timeout-minutes: 10`.
4. **Sticky PR Comment + Hard Monthly Cap:** The job computes `infracost breakdown` / `infracost diff` against the base branch, posts/updates a sticky PR comment (`--behavior=update`), and fails closed if `diffTotalMonthlyCost` exceeds `vars.INFRACOST_MAX_MONTHLY_DIFF` (default `100` USD).

## Verification Strategy
- **Phase 2:** `pytest -q tests/test_starter_terraform_workflow.py` and `python3 scripts/verify.py`.
- **Phase 3:** `python3 scripts/verify.py --scope all` including `tests/integration/test_infracost_workflow_e2e.py` and CI `template-test.yml`.

## Rollback Steps
1. Revert the Phase 2–4 commits to remove the `infracost` job from `.github/workflows/terraform.yml.jinja` and restore the prior baseline documentation.
2. Re-run `python3 scripts/verify.py --scope all` to confirm clean rollback.
