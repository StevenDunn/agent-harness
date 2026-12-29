---
name: terraform-guardrails
description: Author, review, or modify Terraform infrastructure modules, IAM policies, OIDC federation, and CI/CD policy gates for AWS. Use whenever creating or editing `.tf` files, infrastructure plans, or deployment workflows.
---

# Terraform & AWS Guardrails Workflow

## Non-Negotiable Constraints (Anti-Patterns)
- **No static credentials & split Plan/Apply OIDC roles:** Never generate `aws_iam_access_key` resources or hardcode `AKIA...`/`ASIA...` keys, account IDs, or secrets in `.tf`, `.tfvars`, or workflow files. Authenticate CI/CD exclusively via GitHub Actions OIDC (`token.actions.githubusercontent.com`) with **split IAM roles** (ADR-0014): a read-only **Plan/Drift role** (`AWS_PLAN_ROLE_ARN`, trusting `repo:<owner>/<repo>:pull_request` or `repo:<owner>/<repo>:*` with scoped read-only permissions — **never** attach bare AWS-managed `ReadOnlyAccess`; always attach an explicit `Deny` statement blocking data-plane secret reads `secretsmanager:GetSecretValue`, `ssm:GetParameter*`, and `kms:Decrypt` outside the Terraform remote-state KMS key) and a write **Apply role** (`AWS_APPLY_ROLE_ARN`, restricted strictly to `repo:<owner>/<repo>:ref:refs/heads/main` or `repo:<owner>/<repo>:environment:<env>`, optionally paired with `repository_owner_id`/`repository_id` custom claims).
- **No wildcard IAM actions or resources:** Reject `Action = "*"` or `Resource = "*"` unless an AWS service action genuinely does not support resource-level permissions (document the exact exception inline).
- **No public ingress or storage:** S3 buckets must enforce `aws_s3_bucket_public_access_block` (all four flags `true`), SSE-KMS or AES256 default encryption, and TLS-only bucket policies. Security groups must not expose `0.0.0.0/0` or `::/0` on management/data ports (`22`, `3389`, `5432`, `6379`, `3306`, `27017`).
- **No unapproved applies:** Never run `terraform apply -auto-approve` or `terraform destroy -auto-approve`. Produce a saved plan (`terraform plan -out=tfplan`) and pause for explicit human review.
- **Pinned versions & tagging:** Pin required Terraform and provider versions in `versions.tf` using pessimistic constraints (`~>`). Apply standard `default_tags` (`Project`, `Environment`, `ManagedBy = "terraform"`, `Owner`) at the provider level.
- **Provider lockfile discipline (`.terraform.lock.hcl`):** Commit `.terraform.lock.hcl` in every Terraform root directory (`infra/envs/<env>/`, `infra/bootstrap/`, or flat `infra/`) with multi-platform hashes (`terraform -chdir=<root> providers lock -platform=linux_amd64 -platform=darwin_arm64`), and **never** commit `.terraform.lock.hcl` inside reusable `infra/modules/` directories (enforced fail-closed by `scripts/verify.py`).
- **Portable, generic defaults:** Never hardcode personal usernames, GitHub org/repo IDs, or personal `owner` names as Terraform variable defaults; default identity inputs to `""` (or generic `"platform-engineering"`) and supply account/repo-specific values via gitignored `terraform.tfvars` or CI variables.

## Execution Workflow
1. **Plan First:** Confirm an active delta spec exists in `specs/changes/<slug>.md` listing target AWS resources, IAM boundaries, and teardown steps before creating or editing `.tf` files.
2. **Module Structure:** Separate root environments (`infra/envs/<env>/`) from reusable, opinionated modules (`infra/modules/<name>/`). Every module requires `versions.tf`, `variables.tf` (with `description`, `type`, and `validation` blocks), `outputs.tf`, and `main.tf`.
3. **Format, Lint & Validate:**
   ```bash
   terraform fmt -recursive infra/
   terraform -chdir=infra/envs/dev init -backend=false
   terraform -chdir=infra/envs/dev validate
   tflint --init && tflint --recursive
   ```

## Using Checkov Effectively
1. **Run scoped & readable checks:** Execute Checkov against the target Terraform directory using `--framework terraform --compact --quiet` so output highlights only failed checks without wall-of-text snippets.
2. **Fix real risks first:** Prioritize and resolve findings around public ingress, missing S3 public-access blocks, unencrypted storage/databases, IMDSv2 enforcement, and wildcard IAM permissions before touching anything else.
3. **Never blanket-skip to pass:** Do not add broad skips or suppress checks merely to force a passing exit code. Fix the underlying Terraform configuration whenever practical.
4. **Document narrow exceptions only:** Only add an inline `#checkov:skip=<ID>:<justification>` comment when a control is structurally inapplicable (such as an access-log target bucket needing logging itself), and record the exception in `specs/changes/<slug>.md`.

## If Validation, TFLint, or Checkov Fail
1. Read the exact rule ID (e.g., `CKV_AWS_18` or `terraform_required_providers`) and resource address.
2. Fix the root security or quality control in Terraform rather than adding skip annotations.

## FinOps & Cost Hygiene
- **Design-time cost defaults:**
  - Prefer free **Gateway VPC Endpoints** (S3, DynamoDB) over NAT Gateways or paid Interface VPC Endpoints whenever traffic allows. Use a single NAT Gateway in non-prod and justify multi-AZ NAT explicitly in prod.
  - Default to current-generation **Graviton** compute (`arm64`, `t4g`, `m7g`, `c7g`, `r7g`), `gp3` EBS/RDS storage (never legacy `gp2` or `t2`/`m4`/`c4`/`r4` families), and serverless/on-demand billing (`PAY_PER_REQUEST` DynamoDB, Lambda/Fargate) for spiky or low-traffic workloads.
  - Always set explicit `retention_in_days` on every `aws_cloudwatch_log_group` (`14`–`30` days for non-prod, `90`+ days for prod) and avoid avoidable per-resource fixed costs (redundant KMS CMKs at $1/mo each, unattached EIPs, idle dev RDS instances).
- **Mandatory Phase 1 `## Cost Impact` for Terraform slices:** Whenever a Terraform Phase 1 spec (`specs/changes/<slug>.md`) introduces new recurring fixed-cost resources (e.g., NAT Gateways, RDS, EKS, KMS CMKs, Interface VPC Endpoints, provisioned capacity), include a brief `## Cost Impact` section estimating the recurring cost drivers before Phase 1 approval.
- **Account-level runtime FinOps baseline:** Every AWS account governance repository (e.g., platform guardrails) should provision **AWS Budgets** (actual and forecasted spend alerts at `50%`, `80%`, and `100%`), **AWS Cost Anomaly Detection** (monitor + alert subscription), and activate **Cost Allocation Tags** (`Project`, `Environment`, `Owner`) in AWS Billing so `default_tags` appear in Cost Explorer.

## Remote State, Locking & Stateful Resource Protection
- **Native S3 state locking (`use_lockfile = true`):** Always configure remote Terraform state on an encrypted (SSE-KMS or AES256), versioned, public-access-blocked S3 bucket using Terraform 1.10+ native S3 locking (`use_lockfile = true`). Do **not** provision legacy DynamoDB lock tables for greenfield backends.
- **Stateful resource protection (`prevent_destroy` & `deletion_protection`):** Require `lifecycle { prevent_destroy = true }` on stateful resources (S3 state/data buckets, KMS CMKs, RDS/Aurora databases, DynamoDB tables) so refactoring a Terraform address cannot silently destroy production data. Enable `deletion_protection = true` wherever supported (RDS, ALB, DynamoDB).
- **Backup & recovery defaults:** Enable S3 bucket versioning (with noncurrent version lifecycle expiration) and automated database backup retention (`backup_retention_period >= 7` for prod RDS) on stateful resources.
