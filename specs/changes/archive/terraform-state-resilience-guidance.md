# Change Plan: Terraform Remote State Locking (`use_lockfile`) & Stateful Resource Protection

## Goal & Motivation
Without explicit stateful-resource safeguards in `skills/terraform-guardrails/SKILL.md`, an AI agent refactoring a Terraform resource address can inadvertently plan a destroy-and-recreate of production databases, KMS keys, or S3 state buckets. Similarly, although the harness pins Terraform `~1.10`, `SKILL.md` does not yet codify Terraform 1.10+'s native S3 state locking (`use_lockfile = true`), causing agents to generate legacy DynamoDB state-lock tables. This slice codifies native S3 state locking (`use_lockfile = true`), mandatory `lifecycle { prevent_destroy = true }` + `deletion_protection = true` on stateful AWS resources, and automated backup/DR defaults in `skills/terraform-guardrails/SKILL.md`.

## Target Files Across Phases
- **Phase 1 (Preamble):**
  - `specs/changes/terraform-state-resilience-guidance.md`
- **Phase 2 (Implementation + Unit Tests):**
  - `skills/terraform-guardrails/SKILL.md` (add `## Remote State, Locking & Stateful Resource Protection` section covering native S3 `use_lockfile = true`, encrypted/versioned S3 state backend, `lifecycle { prevent_destroy = true }`, `deletion_protection = true`, and automated backups)
  - `tests/test_state_resilience_skill.py`
- **Phase 3 (Higher-Scope E2E Tests):**
  - `tests/integration/test_state_resilience_skill_e2e.py`
- **Phase 4 (Contracts & Living Baseline):**
  - `specs/capabilities/agent-harness.md`
  - `docs/SECURITY_CONTROLS.md`
  - Archive `specs/changes/terraform-state-resilience-guidance.md` → `specs/changes/archive/terraform-state-resilience-guidance.md`

## Invariants
1. **Native S3 State Locking:** `skills/terraform-guardrails/SKILL.md` mandates Terraform 1.10+ S3 backend native locking (`use_lockfile = true`) with SSE-KMS/AES256 encryption and S3 versioning, explicitly rejecting legacy DynamoDB lock tables for greenfield backends.
2. **Stateful Resource Protection:** `skills/terraform-guardrails/SKILL.md` requires `lifecycle { prevent_destroy = true }` on stateful resources (S3 state/data buckets, KMS CMKs, RDS/Aurora, DynamoDB tables) and `deletion_protection = true` where supported (RDS, ALB, DynamoDB), alongside automated backup retention.
3. **Copier Propagation:** Downstream repositories with `include_terraform=true` receive the updated `skills/terraform-guardrails/SKILL.md` automatically.

## Verification Strategy
- **Phase 2:** `pytest -q tests/test_state_resilience_skill.py` and `python3 scripts/verify.py`.
- **Phase 3:** `python3 scripts/verify.py --scope all` including `tests/integration/test_state_resilience_skill_e2e.py`.

## Rollback Steps
1. Revert the Phase 2–4 commits to remove the remote-state/resilience section from `skills/terraform-guardrails/SKILL.md` and restore the prior baseline.
2. Re-run `python3 scripts/verify.py --scope all`.
