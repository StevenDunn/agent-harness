# Change Plan: Enable Copier Update Syncing

## Summary
Configure `agent-harness` as a full Copier v9 template supporting `copier copy`, `copier check-update`, and `copier update` so future harness improvements can be synced cleanly into downstream repositories without clobbering project-specific files.

## Target Files
- `specs/changes/copier-update-sync.md` (add — this change plan)
- `docs/adr/ADR-0002-copier-template-sync.md` (add — architectural decision recording Copier as the template distribution and update-sync mechanism)
- `docs/adr/INDEX.md` (edit — append ADR-0002 entry)
- `{{_copier_conf.answers_file}}.jinja` (add — renders `.copier-answers.yml` in generated projects to record template source, version, and answers)
- `copier.yaml` (edit — enable `_preserve_symlinks: true`, refine `_exclude` to omit template-only change specs and optional Terraform skill when `include_terraform` is false, and add `_skip_if_exists` for project-owned `README.md` and `docs/adr/INDEX.md`)
- `README.md` (edit — document `copier copy`, `copier update`, release tagging, and adopting Copier in existing repos)

## Invariants
- `AGENTS.md`, `CLAUDE.md -> AGENTS.md`, and `GEMINI.md -> AGENTS.md` remain intact; Copier preserves symlinks (`_preserve_symlinks: true`) in generated repos.
- Running `copier copy` creates `.copier-answers.yml`, excludes `copier.yaml` and `/specs/changes/`, and conditionally excludes `/skills/terraform-guardrails/` when `include_terraform` is `false`.
- Running `copier update` propagates harness updates (`.gemini/hooks.json`, `.claude/settings.json`, `.github/workflows/verify.yml`, `AGENTS.md`, `scripts/verify.py`, `skills/`, `docs/adr/ADR-0001-*.md`, `docs/adr/ADR-0002-*.md`) without overwriting downstream `README.md` or `docs/adr/INDEX.md`.
- Accepted ADR-0001 is untouched; ADR-0002 is appended to `docs/adr/INDEX.md`.
- `python3 scripts/verify.py` exits `0`.

## Verification
- Run `python3 scripts/verify.py` and confirm exit code `0`.
- Validate `copier.yaml` YAML syntax and Jinja expressions in `copier.yaml` and `{{_copier_conf.answers_file}}.jinja`.
- After merging to `main` and tagging `v0.1.0`, verify `copier copy` and `copier update` against a downstream repo.

## Rollback Steps
1. Revert the merge commit (or commit(s) on `feat/copier-update-sync`) via `git revert <commit-sha>` or close the PR without merging.
2. Re-run `python3 scripts/verify.py` to confirm baseline state.
