---
name: terraform-guardrails
description: Author, review, or modify Terraform infrastructure modules, IAM policies, OIDC federation, and CI/CD policy gates for AWS. Use whenever creating or editing `.tf` files, infrastructure plans, or deployment workflows.
---

# Terraform & AWS Guardrails Workflow

## Non-Negotiable Constraints (Anti-Patterns)
- **No static credentials:** Never generate `aws_iam_access_key` resources or hardcode `AKIA...` keys, account IDs, or secrets in `.tf`, `.tfvars`, or workflow files. Authenticate CI/CD exclusively via GitHub Actions OIDC (`token.actions.githubusercontent.com`) scoped to explicit `repo:ORG/REPO:ref:...` `sub` conditions.
- **No wildcard IAM actions or resources:** Reject `Action = "*"` or `Resource = "*"` unless an AWS service action genuinely does not support resource-level permissions (document the exact exception inline).
- **No public ingress or storage:** S3 buckets must enforce `aws_s3_bucket_public_access_block` (all four flags `true`), SSE-KMS or AES256 default encryption, and TLS-only bucket policies. Security groups must not expose `0.0.0.0/0` on management ports (`22`, `3389`, `5432`, `6379`).
- **No unapproved applies:** Never run `terraform apply -auto-approve` or `terraform destroy -auto-approve`. Produce a saved plan (`terraform plan -out=tfplan`) and pause for explicit human review.
- **Pinned versions & tagging:** Pin required Terraform and provider versions in `versions.tf` using pessimistic constraints (`~>`). Apply standard `default_tags` (`Project`, `Environment`, `ManagedBy = "terraform"`, `Owner`) at the provider level.

## Execution Workflow
1. **Plan First:** Confirm an active delta spec exists in `specs/changes/<slug>.md` listing target AWS resources, IAM boundaries, and teardown steps before creating or editing `.tf` files.
2. **Module Structure:** Separate root environments (`infra/envs/<env>/`) from reusable, opinionated modules (`infra/modules/<name>/`). Every module requires `variables.tf` (with `description`, `type`, and `validation` blocks), `outputs.tf`, and `main.tf`.
3. **Format & Validate:**
   ```bash
   terraform fmt -recursive infra/
   terraform -chdir=infra/envs/dev init -backend=false
   terraform -chdir=infra/envs/dev validate
