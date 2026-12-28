# Change Plan: Terraform FinOps Static Cost-Hygiene Guardrails

## Goal & Motivation
AI coding agents optimizing for "make it work" routinely emit AWS Terraform defaults that silently bleed monthly spend: missing `default_tags` on `provider "aws"` (breaking Cost Explorer attribution despite `AGENTS.md` Rule 4), `aws_cloudwatch_log_group` resources without `retention_in_days` (AWS defaults to *Never Expire*), legacy `gp2` EBS/RDS volumes (~20% more expensive and slower than `gp3`), and previous-generation EC2/RDS instance families (`t2.*`, `m4.*`, `c4.*`, `r4.*`, `db.t2.*`, `db.m4.*`). Because Checkov does not fail on these strictly-dominated defaults out of the box, this slice adds fast, offline, fail-closed static checks in `scripts/verify.py` so every downstream Terraform repository enforces baseline FinOps hygiene automatically.

## Target Files Across Phases
- **Phase 1 (Preamble):**
  - `specs/changes/terraform-finops-static-checks.md`
- **Phase 2 (Implementation + Unit Tests):**
  - `scripts/verify.py` (`validate_terraform_finops` invoked during `--scope unit` when `infra/` contains `.tf` files)
  - `tests/test_terraform_finops.py`
- **Phase 3 (Higher-Scope E2E Tests):**
  - `tests/integration/test_terraform_finops_e2e.py`
- **Phase 4 (Contracts & Living Baseline):**
  - `specs/capabilities/agent-harness.md`
  - `docs/SECURITY_CONTROLS.md`
  - Archive `specs/changes/terraform-finops-static-checks.md` → `specs/changes/archive/terraform-finops-static-checks.md`

## Invariants
1. **Provider `default_tags` (Rule 4):** Every `provider "aws"` block under `infra/` must include a `default_tags` block declaring all four required keys: `Project`, `Environment`, `ManagedBy`, and `Owner`.
2. **CloudWatch Log Retention:** Every `resource "aws_cloudwatch_log_group"` block under `infra/` must explicitly declare `retention_in_days` (unless annotated with an explicit `# finops:ignore=retention` justification comment).
3. **No Legacy `gp2` Storage:** No `.tf` file under `infra/` may hardcode `volume_type = "gp2"` or `storage_type = "gp2"` (must use `gp3` or another current-generation type).
4. **No Legacy Instance Families:** No `.tf` file under `infra/` may hardcode previous-generation EC2 or RDS instance types (`t2.*`, `m4.*`, `c4.*`, `r4.*`, `db.t2.*`, `db.m4.*`) in `instance_type` or `instance_class` attributes.
5. **Fail-Closed & Actionable:** Violations emit `::error::` annotations in GitHub Actions with file path and remediation guidance and exit non-zero in `--scope unit` (and `--scope all`), without requiring AWS credentials or external CLI tools.

## Verification Strategy
- **Phase 2:** `pytest -q tests/test_terraform_finops.py` and `python3 scripts/verify.py` (unit tests for each of the 4 rules, opt-out comment for log retention, and clean pass cases).
- **Phase 3:** `python3 scripts/verify.py --scope all` including black-box subprocess tests in `tests/integration/test_terraform_finops_e2e.py` verifying fail-closed exit codes and `::error::` annotations on synthetic Terraform roots.

## Rollback Steps
1. Revert the Phase 2–4 commits to remove `validate_terraform_finops` from `scripts/verify.py` and restore the prior baseline documentation.
2. Re-run `python3 scripts/verify.py --scope all` to confirm clean rollback.
