# ADR-0014: Split Read-Only Plan & Write Apply OIDC Roles for Terraform CI

- **Status:** Accepted
- **Date:** 2026-12-28
- **Deciders:** Platform Engineering

## Context
A single AWS IAM OIDC role trusted by `repo:<owner>/<repo>:*` grants pull-request branches the exact same write permissions as the protected `main` branch. If a PR workflow or untrusted change executes on a branch, it should never be able to assume an IAM role capable of mutating cloud infrastructure or overwriting production Terraform state.

Additionally, `skills/terraform-guardrails/SKILL.md` previously documented a non-standard OIDC `sub` claim syntax (`repo:ORG@ORG_ID/REPO@REPO_ID:...`) instead of GitHub's actual OIDC token claims (`sub` with `repo:<owner>/<repo>:ref:refs/heads/main`, `repo:<owner>/<repo>:pull_request`, or `repo:<owner>/<repo>:environment:<env>`, optionally combined with `repository_owner_id` / `repository_id`).

## Decision
1. **Mandatory Plan/Apply OIDC Role Split:** Codify in `AGENTS.md` (Rule 4) and `skills/terraform-guardrails/SKILL.md` that CI/CD infrastructure pipelines must split IAM OIDC roles by privilege level:
   - **Plan / Drift Role (Read-Only):** Trusted by `pull_request` / `repo:<owner>/<repo>:*` (for PR plans and scheduled detect-only drift checks), granted read-only cloud permissions and read-only state access (plus S3 lockfile write only if Terraform locking requires it).
   - **Apply Role (Write):** Trusted **strictly** by `repo:<owner>/<repo>:ref:refs/heads/main` or `repo:<owner>/<repo>:environment:<env>` (never wildcard `:*`), granted the minimum write permissions needed to apply reviewed changes.
2. **Accurate GitHub OIDC Claim Documentation:** Replace the invalid `repo:ORG@ORG_ID/REPO@REPO_ID:...` example in `skills/terraform-guardrails/SKILL.md` with GitHub's actual `sub` claim formats (`repo:<owner>/<repo>:ref:refs/heads/main`, `repo:<owner>/<repo>:pull_request`, `repo:<owner>/<repo>:environment:<env>`).
3. **Contract Enforcement:** Enforce the split-role requirement and valid OIDC `sub` claim documentation via automated contract tests in `agent-harness` and in the opt-in starter Terraform workflow (`AWS_PLAN_ROLE_ARN` vs. `AWS_APPLY_ROLE_ARN`).

## Consequences
- **Positive:** Eliminates PR-branch write blast radius; enforces least privilege at the AWS IAM trust boundary; ensures every downstream project generated from `agent-harness` inherits accurate OIDC claim patterns.
- **Negative / Trade-offs:** Bootstrap templates create two IAM roles (`*-plan` and `*-apply`) instead of one, and repositories configure two non-secret Actions variables (`AWS_PLAN_ROLE_ARN` and `AWS_APPLY_ROLE_ARN`).
