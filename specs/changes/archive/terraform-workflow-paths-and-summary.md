# Change Plan: Broaden Starter Terraform Workflow `infra/**` Paths & Add `apply` Step Summary

## Goal & Motivation
Now that `.github/workflows/terraform.yml.jinja` supports a configurable `vars.TF_WORKING_DIR` (e.g., `infra`, `infra/bootstrap`, or `infra/envs/prod`), its `on.pull_request.paths` and `on.push.paths` filters still watch only `infra/envs/**` and `infra/modules/**` — meaning repositories using non-`envs/` roots never trigger `terraform.yml`. Additionally, while `plan:` posts a sticky PR comment and `drift:` manages GitHub Issues, the `apply:` job writes nothing to `$GITHUB_STEP_SUMMARY`, forcing operators to inspect raw job logs after merges to `main`. This slice broadens both path filters to `"infra/**"` and publishes a concise Markdown summary of `terraform apply` results to `$GITHUB_STEP_SUMMARY`.

## Target Files Across Phases
- **Phase 1 (Preamble):**
  - `specs/changes/terraform-workflow-paths-and-summary.md`
- **Phase 2 (Implementation + Unit Tests):**
  - `.github/workflows/terraform.yml.jinja` (broaden `on.pull_request.paths` and `on.push.paths` to `"infra/**"`; capture `terraform apply` output and write a concise Markdown summary to `$GITHUB_STEP_SUMMARY`)
  - `tests/test_starter_terraform_workflow.py` (assert `"infra/**"` path filters and `$GITHUB_STEP_SUMMARY` in `apply:`)
- **Phase 3 (Higher-Scope E2E Tests):**
  - `tests/integration/test_terraform_workflow_env_e2e.py` (extend E2E assertions for `"infra/**"` path filters and `GITHUB_STEP_SUMMARY` in Copier-rendered `.github/workflows/terraform.yml`)
- **Phase 4 (Contracts & Living Baseline):**
  - `specs/capabilities/agent-harness.md`
  - `docs/SECURITY_CONTROLS.md`
  - Archive `specs/changes/terraform-workflow-paths-and-summary.md` → `specs/changes/archive/terraform-workflow-paths-and-summary.md`

## Invariants
1. **Universal `infra/**` Trigger:** Both `pull_request` and `push` path filters include `"infra/**"` alongside `".github/workflows/terraform.yml"`, covering `infra/envs/**`, `infra/modules/**`, `infra/bootstrap/**`, and flat `infra/*.tf`.
2. **Apply Observability:** The `apply:` job writes a Markdown summary (working directory, apply exit status, and truncated output) to `$GITHUB_STEP_SUMMARY` even on failure (`if: always() && steps.config.outputs.ready == 'true'`).
3. **Preserved Hygiene:** All 40-char SHA pins, `timeout-minutes: 10`, `environment: prod`, split OIDC roles, and opt-in Infracost cap remain unchanged.

## Verification Strategy
- **Phase 2:** `pytest -q tests/test_starter_terraform_workflow.py` and `python3 scripts/verify.py`.
- **Phase 3:** `python3 scripts/verify.py --scope all`.

## Rollback Steps
1. Revert the Phase 2–4 commits to restore prior path filters and `apply:` step.
2. Re-run `python3 scripts/verify.py --scope all`.
