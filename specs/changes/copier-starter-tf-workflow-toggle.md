# Change Plan: Add `include_starter_terraform_workflow` Copier Toggle

- **Slug:** `copier-starter-tf-workflow-toggle`
- **ADR:** Conforms to [ADR-0002](../../docs/adr/ADR-0002-copier-template-sync.md) (Copier Template Distribution & Downstream Sync); no new ADR required.

## Goal
Add an `include_starter_terraform_workflow` boolean question (default `true`, shown when `include_terraform` is `true`) to `copier.yaml` so downstream Terraform repositories with custom CI workflows (such as `platform-guardrails-aws`) can opt out cleanly and prevent `copier update` from re-creating `.github/workflows/terraform.yml` on future template releases.

## Target Files by Phase
- **Phase 1 — Preamble:**
  - `specs/changes/copier-starter-tf-workflow-toggle.md`
- **Phase 2 — Implementation + File/Function-Scoped Tests:**
  - `copier.yaml` (add `include_starter_terraform_workflow` question with `default: true`, `when: "{{ include_terraform }}"`, and update `_exclude` to `{% if not include_terraform or not include_starter_terraform_workflow %}/.github/workflows/terraform.yml*{% endif %}`)
  - `tests/test_starter_terraform_workflow.py` (assert `include_starter_terraform_workflow` question and `_exclude` rule in `copier.yaml`)
- **Phase 3 — Higher-Scope Tests:**
  - `tests/integration/test_terraform_workflow_env_e2e.py` (add `@pytest.mark.copier` E2E test verifying `copier copy` with `include_starter_terraform_workflow=false` omits `.github/workflows/terraform.yml` while keeping `skills/terraform-guardrails/`)
- **Phase 4 — Contracts & Living Baseline:**
  - `specs/capabilities/ci-and-toolchains.md` (document the `include_starter_terraform_workflow` Copier toggle)
  - Archive `specs/changes/copier-starter-tf-workflow-toggle.md` -> `specs/changes/archive/copier-starter-tf-workflow-toggle.md`

## Invariants
1. Default behavior is unchanged (`include_starter_terraform_workflow` defaults to `true` when `include_terraform: true`), so all existing Copier tests and newly scaffolded repos continue to receive `.github/workflows/terraform.yml` by default.
2. When `include_starter_terraform_workflow: false`, Copier excludes `.github/workflows/terraform.yml` on both `copier copy` and `copier update` while still propagating `skills/terraform-guardrails/`.
3. `python3 scripts/verify.py --scope all` passes cleanly.

## Rollback Steps
1. Revert Phase 2–4 commits via `git revert <sha>`.
2. Re-run `python3 scripts/verify.py --scope all`.
