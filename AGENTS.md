# Project Engineering Contract

## Operating Rules
1. **Plan Before Edit:** Before modifying files, write or update the active plan in `specs/changes/<slug>.md` with target files, invariants, and rollback steps.
2. **Spec & ADR Discipline:** Architectural choices require an entry in `docs/adr/INDEX.md` before implementation. Never overwrite accepted ADRs; append a superseding ADR.
3. **Fail-Closed Verification:** Run `python3 scripts/verify.py` before finishing any task. Do not bypass linters, policy checks, or secret scans.
4. **Least Privilege, Tagging & Safety:** Never hardcode AWS credentials, account IDs, or long-lived IAM keys. Use OIDC federation (splitting read-only Plan/Drift roles such as `AWS_PLAN_ROLE_ARN` from protected-branch/environment Write Apply roles such as `AWS_APPLY_ROLE_ARN`), least-privilege IAM policies, and standard provider `default_tags` (`Project`, `Environment`, `ManagedBy`, `Owner`).
5. **Draft Pull Requests:** Open all pull requests as drafts (`--draft`) by default unless explicitly asked to mark them ready for review.
6. **Portability & No Hardcoded Personal Identity:** Always assume this repository can be forked or deployed by someone else. Never hardcode personal usernames, GitHub org/repo IDs, or owner defaults into committed code, workflows, or Terraform variable defaults; use dynamic context (`${GITHUB_REPOSITORY}`), generic defaults (`"platform-engineering"`, `""`), and gitignored `terraform.tfvars` / GitHub Environment variables.
7. **Vertical Slices Only (Parallel by Default):** Always build in vertical slices that each deliver a single deployable feature. Work on multiple independent vertical slices concurrently by default (one isolated branch and Phase 1→4 PR chain per slice from `main`, keeping file ownership disjoint so agents do not step on one another), while preserving strict sequential Phase 1→4 gates within each slice; serialize only slices with explicit file or contract dependencies. Exceptions (e.g., cross-cutting refactors or multi-feature batches) are permitted only when brought to the user's attention and explicitly approved beforehand.
8. **Phased, Gated PR Cadence:** Deliver every vertical slice as four sequential, approval-gated draft PRs (never bundle phases into one PR):
   - **PR 1 — Preamble:** A single delta change plan (`specs/changes/<slug>.md`) covering all four phases of the slice, ADRs (`docs/adr/`), and design preamble; approval gates PR 2. The PR description must include a `## Why / Motivation` section written for human comprehension explaining the problem context (from the ADR) and goal (from the spec), not merely a list of changed files. PRs 2–4 reference this plan rather than creating separate per-phase plan files.
   - **PR 2 — Implementation + File/Function-Scoped Tests:** Feature implementation together with its tightly coupled unit tests, linting, and other file- or function-level checks so they always execute in the same CI/CD workflow as the files they cover; gated on PR 1 approval, and its approval gates PR 3.
   - **PR 3 — Higher-Scope Tests:** Integration, security, E2E, and other higher-scope tests decoupled from individual files (allowing independent CI/CD execution cadence as the project evolves) in their own PR; gated on PR 2 approval, and its approval gates PR 4 (if N/A for a slice, state why in PR 1 for explicit approval).
   - **PR 4 — Contracts & Living Baseline:** Living capability baseline (`specs/capabilities/<slice>.md`), living security control register (`docs/SECURITY_CONTROLS.md`), architecture map (`docs/ARCHITECTURE.md`, when system boundaries or flows change), applicable interface/config contracts (OpenAPI/JSON schemas, `*.tfvars.example`, `.env.example`, `docs/runbooks/`), `README.md` updates, and archiving the completed change plan from `specs/changes/<slug>.md` to `specs/changes/archive/<slug>.md`; always required and gated on approval of PRs 1–3.

## Commands
- Verify fast PostToolUse hook gates (sub-second): `python3 scripts/verify.py --scope hook`
- Verify file/function-scoped gates (default): `python3 scripts/verify.py`
- Verify decoupled higher-scope suites (`tests/integration/`, `tests/e2e/`, `tests/security/`): `python3 scripts/verify.py --scope integration`
- Verify all gates and higher-scope suites: `python3 scripts/verify.py --scope all`
- Terraform check: `terraform fmt -check -recursive && terraform validate`
- Lint check (when `.tflint.hcl` exists): `tflint --init && tflint --recursive`
- Policy check: `checkov -d infra/ --framework terraform --compact`

## Progressive Context
- Current capabilities: `specs/capabilities/`
- Security control register: `docs/SECURITY_CONTROLS.md`
- Domain workflows: `skills/<skill-name>/SKILL.md` (read only when task matches)
- Decisions: `docs/adr/INDEX.md`
