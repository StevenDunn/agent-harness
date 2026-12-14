# ADR-0002: Copier Template Distribution & Downstream Sync

- **Status:** Accepted
- **Date:** 2026-12-14
- **Deciders:** Steven Dunn

## Context
Creating child repositories via GitHub's native template copy (`gh repo create --template`) copies files once without version tracking, causing downstream projects (such as `platform-guardrails-aws`) to drift whenever bugs are fixed or guardrails are improved in `agent-harness`. We need a lightweight, versioned mechanism to scaffold new repositories and propagate harness updates without overwriting project-specific files.

## Decision
1. **Use Copier (>=9.0.0) for scaffolding and updates:** Maintain `copier.yaml` and a `{{_copier_conf.answers_file}}.jinja` template at the repository root so every generated project receives a `.copier-answers.yml` file recording the template source, Git tag, and answers.
2. **Release via SemVer Git tags:** Tag `agent-harness` releases (`vX.Y.Z`) on `main` so downstream repos can check and pull updates deterministically with `copier check-update` and `copier update`.
3. **Preserve harness invariants and project-owned files:**
   - Set `_preserve_symlinks: true` so `CLAUDE.md -> AGENTS.md` and `GEMINI.md -> AGENTS.md` remain symlinks rather than duplicated copies.
   - Exclude template-internal artifacts (`copier.yaml`, `specs/changes/`, `.github/workflows/template-test.yml`, Python/OS caches) and conditionally exclude `skills/terraform-guardrails` when `include_terraform` is `false`.
   - Protect project-owned files (`README.md`, `docs/adr/INDEX.md`) via `_skip_if_exists` so `copier update` never clobbers downstream documentation or appended ADRs.

## Consequences
- **Positive:** Harness fixes in `scripts/verify.py`, `.gemini/hooks.json`, `.claude/settings.json`, `.github/workflows/verify.yml`, `AGENTS.md`, and `skills/` propagate cleanly to downstream repositories via `copier update`; existing repos can adopt Copier by running `copier copy` once to seed `.copier-answers.yml`.
- **Negative:** Requires tagging releases on `main` and running `copier` locally (or via CI) when syncing downstream repositories.
- **Alternatives Rejected:**
  - *GitHub Repository Templates alone:* One-time copy with no update or three-way merge support.
  - *Git submodules for harness files:* Awkward DX for root-level files (`AGENTS.md`, `.gemini/`, `.claude/`, `.github/workflows/`) and friction with AI coding agents.
