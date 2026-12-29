# Change Plan: Explicitly Deny Data-Plane Secret Reads on `AWS_PLAN_ROLE_ARN`

## Goal & Motivation
Although `ADR-0014` and `skills/terraform-guardrails/SKILL.md` split Terraform CI/CD into a read-only Plan/Drift role (`AWS_PLAN_ROLE_ARN`) and a write Apply role (`AWS_APPLY_ROLE_ARN`), attaching AWS-managed `ReadOnlyAccess` to `AWS_PLAN_ROLE_ARN` still permits PR plans to read sensitive data-plane secrets via `secretsmanager:GetSecretValue`, `ssm:GetParameter*`, and broad `kms:Decrypt`. Because `terraform plan` executes on untrusted pull request branches (including Terraform `data` sources and `external` providers), `AWS_PLAN_ROLE_ARN` must explicitly deny data-plane secret reads outside the Terraform state KMS key. This slice codifies that explicit deny requirement in `skills/terraform-guardrails/SKILL.md` with unit and Copier E2E verification.

## Target Files Across Phases
- **Phase 1 (Preamble):**
  - `specs/changes/terraform-plan-role-deny-secrets.md`
- **Phase 2 (Implementation + Unit Tests):**
  - `skills/terraform-guardrails/SKILL.md` (codify explicit deny of `secretsmanager:GetSecretValue`, `ssm:GetParameter*`, and broad `kms:Decrypt` outside the Terraform state KMS key on `AWS_PLAN_ROLE_ARN`, prohibiting bare AWS-managed `ReadOnlyAccess`)
  - `tests/test_oidc_split_roles.py` (extend unit contract assertions for the explicit data-plane secret read deny on `AWS_PLAN_ROLE_ARN`)
- **Phase 3 (Higher-Scope E2E Tests):**
  - `tests/integration/test_oidc_split_roles_e2e.py` (extend Copier E2E test to verify the explicit secret-read deny propagates into downstream `SKILL.md`)
- **Phase 4 (Contracts & Living Baseline):**
  - `specs/capabilities/agent-harness.md`
  - `docs/SECURITY_CONTROLS.md`
  - Archive `specs/changes/terraform-plan-role-deny-secrets.md` → `specs/changes/archive/terraform-plan-role-deny-secrets.md`

## Invariants
1. **Explicit Data-Plane Deny:** `skills/terraform-guardrails/SKILL.md` prohibits attaching bare AWS-managed `ReadOnlyAccess` to `AWS_PLAN_ROLE_ARN` and mandates an explicit `Deny` statement on `secretsmanager:GetSecretValue`, `ssm:GetParameter*`, and `kms:Decrypt` (except on the Terraform remote-state KMS key).
2. **ADR Immutability (Rule 2):** Accepted `docs/adr/ADR-0014-oidc-plan-apply-role-split.md` is left unmodified.

## Verification Strategy
- **Phase 2:** `pytest -q tests/test_oidc_split_roles.py` and `python3 scripts/verify.py`.
- **Phase 3:** `python3 scripts/verify.py --scope all`.

## Rollback Steps
1. Revert the Phase 2–4 commits to restore prior `skills/terraform-guardrails/SKILL.md` wording.
2. Re-run `python3 scripts/verify.py --scope all`.
