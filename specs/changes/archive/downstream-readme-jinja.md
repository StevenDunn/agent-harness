# Change Plan: Downstream Starter `README.md.jinja` Template

## Goal & Motivation
Every other project-owned starter file in `agent-harness` has a dedicated `.jinja` sibling (`docs/adr/INDEX.md.jinja`, `docs/SECURITY_CONTROLS.md.jinja`, `mise.toml.jinja`, `.devcontainer/devcontainer.json.jinja`, `.github/workflows/terraform.yml.jinja`), but `README.md` does not. As a result, every new repository scaffolded via `copier copy` inherits `agent-harness`'s 174-line meta-README—filled with template-internal workflows (`fleet-sync.yml`, `template-test.yml`), template-only ADRs, and Copier release instructions—forcing developers to manually delete and rewrite it on Day 1.

Adding a focused `README.md.jinja` (already protected under `_skip_if_exists` in `copier.yaml`) renders a clean, ready-to-use `{{ project_name }}` README with a 4-command quickstart (`mise install`, `mise run setup-hooks`, `mise run verify`), a pointer to `AGENTS.md` and `.harness.toml`, and conditional Terraform instructions when `include_terraform: true`, while keeping `agent-harness`'s own `README.md` intact.

## Target Files Across Phases
- **Phase 1 (Preamble):**
  - `specs/changes/downstream-readme-jinja.md`
- **Phase 2 (Implementation + Unit Tests):**
  - `README.md.jinja` (clean downstream starter README using `project_name`, `include_terraform`, and `aws_region`)
  - `tests/test_readme_jinja.py` (unit tests validating `README.md.jinja` syntax, Jinja placeholders, absence of template-internal references like `fleet-sync.yml`/`template-test.yml`, and `_skip_if_exists` protection in `copier.yaml`)
- **Phase 3 (Higher-Scope E2E Tests):**
  - `tests/integration/test_copier_template_e2e.py` (assert generated `README.md` contains `project_name`, omits template-only `fleet-sync.yml`, renders conditional Terraform section cleanly for both `include_terraform=true` and `false`, and does not leak `README.md.jinja`)
- **Phase 4 (Contracts & Living Baseline):**
  - `specs/capabilities/fleet-sync.md` (document `README.md.jinja` in Copier rendered files list & test inventory)
  - Archive `specs/changes/downstream-readme-jinja.md` → `specs/changes/archive/downstream-readme-jinja.md`

## Invariants
1. **Zero Template Leakage:** Downstream rendered `README.md` never references template-only files (`fleet-sync.yml`, `template-test.yml`, `copier.yaml`, `scripts/fleet_sync.py`) and `README.md.jinja` is never left behind in generated repos.
2. **Preserved Customizations:** `README.md` remains in `_skip_if_exists` in `copier.yaml` so `copier update` never overwrites a downstream repository's customized README.
3. **Portability (Rule 6):** Zero hardcoded usernames, org names, or account IDs.

## Verification Strategy
- **Phase 2:** `pytest -q tests/test_readme_jinja.py` and `python3 scripts/verify.py`.
- **Phase 3:** `python3 scripts/verify.py --scope all` and CI `template-test.yml`.

## Rollback Steps
1. Revert Phase 2–4 commits to remove `README.md.jinja`.
2. Re-run `python3 scripts/verify.py --scope all`.
