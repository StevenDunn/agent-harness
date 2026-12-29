# Capability Baseline: Progressive-Disclosure Domain Skills (`skills/`)

## 1. Domain Guardrail Skills
- `skills/terraform-guardrails/SKILL.md`: AWS/Terraform IAM, split Plan/Apply OIDC roles (`AWS_PLAN_ROLE_ARN` vs. `AWS_APPLY_ROLE_ARN`) with valid `repo:<org>/<repo>:...` `sub` claims (prohibiting bare AWS-managed `ReadOnlyAccess` on `AWS_PLAN_ROLE_ARN` and mandating explicit `Deny` on `secretsmanager:GetSecretValue`, `ssm:GetParameter*`, and `kms:Decrypt` outside the Terraform remote-state KMS key), S3/SG hardening, Checkov, TFLint, `.terraform.lock.hcl` discipline, portability, `FinOps & Cost Hygiene` (Gateway VPC Endpoints, Graviton/`gp3`, Terraform Phase 1 `## Cost Impact`, AWS Budgets 50%/80%/100%, Cost Anomaly Detection, Cost Allocation Tags), and `Remote State, Locking & Stateful Resource Protection` (native S3 `use_lockfile = true`, `lifecycle { prevent_destroy = true }`, `deletion_protection = true`, backup retention).
- `skills/python-fastapi-guardrails/SKILL.md`: Parameterized SQL, Pydantic `extra="forbid"`, fail-closed config, security headers, Semgrep remediation.
- `skills/container-supply-chain-guardrails/SKILL.md`: Multi-stage distroless/scratch images, non-root UID, read-only rootfs, `.dockerignore`, `@sha256:` pinning, Syft SBOM, Trivy, Cosign, SLSA.

## 2. Verification Inventory
- **Unit (`--scope unit`):**
  - `tests/test_oidc_split_roles.py` (2 tests)
  - `tests/test_finops_skill.py` (1 test)
  - `tests/test_state_resilience_skill.py` (1 test)
- **Higher-Scope E2E (`--scope integration`):**
  - `tests/integration/test_oidc_split_roles_e2e.py` (1 test)
  - `tests/integration/test_finops_skill_e2e.py` (1 test)
  - `tests/integration/test_state_resilience_skill_e2e.py` (1 test)

## Related Decisions
- `docs/adr/ADR-0001-harness.md`
- `docs/adr/ADR-0003-python-docker-security-guardrails.md`
- `docs/adr/ADR-0014-oidc-plan-apply-role-split.md`
