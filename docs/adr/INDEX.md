# Architecture Decision Records

| ID | Status | Title | Date | 
| :--- | :--- | :--- | :--- |
| [ADR-0001](ADR-0001-harness.md) | Accepted | Shared Spec-Driven Agent Harness & Fail-Closed Gates | 2026-12-11 |
| [ADR-0002](ADR-0002-copier-template-sync.md) | Accepted | Copier Template Distribution & Downstream Sync | 2026-12-14 |
| [ADR-0003](ADR-0003-python-docker-security-guardrails.md) | Accepted | Python/FastAPI, Container Supply-Chain, Trivy & Semgrep Guardrails | 2026-12-22 |
| [ADR-0004](ADR-0004-vertical-slices-and-pr-cadence.md) | Accepted | Vertical Slices & Phased, Approval-Gated PR Cadence | 2026-12-23 |
| [ADR-0005](ADR-0005-decoupled-test-scopes.md) | Accepted | Decoupled Test Scopes in `scripts/verify.py` & Independent CI Cadence | 2026-12-23 |
| [ADR-0006](ADR-0006-pr-governance-ci.md) | Accepted | Automated PR Governance CI Workflow | 2026-12-23 |
| [ADR-0007](ADR-0007-fleet-copier-sync.md) | Accepted | Central Fleet Copier Sync Orchestrator (Option A — Central Fan-Out) | 2026-12-23 |
| [ADR-0008](ADR-0008-pinned-toolchain-mise-devcontainer.md) | Accepted | Reproducible Pinned Toolchains (`mise.toml` + `.devcontainer`) | 2026-12-23 |
| [ADR-0009](ADR-0009-fast-hook-verification-scope.md) | Accepted | Sub-Second `PostToolUse` Hook Verification Scope (`--scope hook`) | 2026-12-23 |
| [ADR-0010](ADR-0010-ci-supply-chain-pinning.md) | Accepted | CI Supply-Chain Pinning & Automated Dependabot Maintenance | 2026-12-24 |
| [ADR-0011](ADR-0011-editor-agnostic-git-hooks.md) | Accepted | Editor-Agnostic Local Git Hooks (`.githooks/`) | 2026-12-24 |
| [ADR-0012](ADR-0012-github-repository-governance-blueprint.md) | Accepted | GitHub Repository Governance Blueprint (`CODEOWNERS` & Default-Branch Ruleset) | 2026-12-24 |
| [ADR-0013](ADR-0013-parallel-vertical-slices.md) | Accepted | Concurrent Multi-Slice Execution as Default Agent Behavior | 2026-12-24 |
| [ADR-0014](ADR-0014-oidc-plan-apply-role-split.md) | Accepted | Split Read-Only Plan & Write Apply OIDC Roles for Terraform CI | 2026-12-28 |
| [ADR-0015](ADR-0015-stdlib-only-control-plane.md) | Accepted | Stdlib-Only Control Plane (`scripts/*.py`) | 2026-12-29 |
| [ADR-0016](ADR-0016-harness-toml-downstream-config.md) | Accepted | Additive-Only `.harness.toml` Downstream Extension Point | 2026-12-29 |
| [ADR-0017](ADR-0017-parallel-terraform-gates-and-smart-ci-path-skip.md) | Accepted | Parallel Terraform Validation/Tests & Smart Path-Aware CI Skip in `verify.yml` | 2026-12-30 |
