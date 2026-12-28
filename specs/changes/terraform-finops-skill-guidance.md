# Change Plan: Terraform FinOps Skill Guidance & Account-Level Cost Baseline

## Goal & Motivation
Static checks and PR cost gates catch mistakes after an agent has already written HCL, but the highest-leverage FinOps control is shaping architectural decisions before implementation begins. Without explicit design-time guidance, AI agents routinely introduce avoidable recurring fixed costs (multi-AZ NAT Gateways in non-prod, Interface VPC Endpoints where free Gateway Endpoints suffice, extra KMS CMKs at \$1/mo each, or provisioned capacity for idle dev workloads) and omit account-level runtime safety nets (AWS Budgets and Cost Anomaly Detection). This slice adds a `## FinOps & Cost Hygiene` section to `skills/terraform-guardrails/SKILL.md` covering design-time cost hygiene, a mandatory `## Cost Impact` note in Terraform Phase 1 specs for new recurring fixed-cost resources, and the required AWS account-level runtime FinOps baseline (AWS Budgets 50%/80%/100%, AWS Cost Anomaly Detection, and Cost Allocation Tag activation).

## Target Files Across Phases
- **Phase 1 (Preamble):**
  - `specs/changes/terraform-finops-skill-guidance.md`
- **Phase 2 (Implementation + Unit Tests):**
  - `skills/terraform-guardrails/SKILL.md` (add `## FinOps & Cost Hygiene` section covering design-time defaults, Phase 1 `## Cost Impact` requirement for Terraform slices introducing recurring fixed-cost resources, and account-level runtime FinOps guardrails: AWS Budgets 50%/80%/100%, AWS Cost Anomaly Detection, and Cost Allocation Tag activation)
  - `tests/test_finops_skill.py` (unit contract tests verifying all FinOps guidance requirements remain present in `skills/terraform-guardrails/SKILL.md`)
- **Phase 3 (Higher-Scope E2E Tests):**
  - `tests/integration/test_finops_skill_e2e.py` (Copier-rendered `skills/terraform-guardrails/SKILL.md` E2E check when `include_terraform=true`)
- **Phase 4 (Contracts & Living Baseline):**
  - `specs/capabilities/agent-harness.md`
  - `docs/SECURITY_CONTROLS.md`
  - Archive `specs/changes/terraform-finops-skill-guidance.md` → `specs/changes/archive/terraform-finops-skill-guidance.md`

## Invariants
1. **Design-Time Cost Hygiene:** `skills/terraform-guardrails/SKILL.md` documents Gateway VPC Endpoints (S3/DynamoDB, free) over NAT/Interface Endpoints, single-NAT for non-prod vs. explicit justification for multi-AZ NAT, Graviton (`arm64`/`t4g`/`m7g`), `gp3` storage, `PAY_PER_REQUEST`/serverless defaults for spiky workloads, explicit CloudWatch log retention, and avoiding unnecessary per-resource fixed costs (extra KMS CMKs, unattached EIPs, idle dev RDS).
2. **Phase 1 `## Cost Impact` for Terraform Slices:** `skills/terraform-guardrails/SKILL.md` requires Terraform Phase 1 specs (`specs/changes/<slug>.md`) to include a `## Cost Impact` section calling out any new recurring fixed-cost resources before Phase 1 approval, keeping non-Terraform repositories lean.
3. **Account-Level Runtime Baseline:** `skills/terraform-guardrails/SKILL.md` documents the required AWS account baseline for downstream AWS account repositories: AWS Budgets (actual and forecasted alerts at 50%/80%/100%), AWS Cost Anomaly Detection, and Cost Allocation Tag activation (`Project`, `Environment`, `Owner`).
4. **Copier Propagation:** Downstream repositories with `include_terraform=true` receive the updated `skills/terraform-guardrails/SKILL.md` automatically.

## Verification Strategy
- **Phase 2:** `pytest -q tests/test_finops_skill.py` and `python3 scripts/verify.py`.
- **Phase 3:** `python3 scripts/verify.py --scope all` including `tests/integration/test_finops_skill_e2e.py` and CI `template-test.yml`.

## Rollback Steps
1. Revert the Phase 2–4 commits to remove the `## FinOps & Cost Hygiene` section from `skills/terraform-guardrails/SKILL.md` and restore the prior baseline documentation.
2. Re-run `python3 scripts/verify.py --scope all` to confirm clean rollback.
