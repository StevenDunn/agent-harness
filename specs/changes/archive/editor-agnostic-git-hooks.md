# Change Plan: Editor-Agnostic Local Git Hooks (`.githooks/` + `mise run setup-hooks` + Dev Container)

## Goal
Extend `agent-harness`'s fast fail-closed local verification beyond Gemini CLI and Claude Code hooks so every human engineer and AI agent — regardless of editor or CLI — gets sub-second `pre-commit` (`--scope hook`) and full `pre-push` (`--scope unit`) protection via native Git `core.hooksPath`, activated with a single `mise run setup-hooks` command and enabled automatically inside Dev Containers.

## Phased Delivery Plan for This Vertical Slice

### Phase 1 — Preamble PR (This PR — Draft)
- `docs/adr/ADR-0011-editor-agnostic-git-hooks.md` (add — architectural decision for native `.githooks/` over third-party hook frameworks)
- `docs/adr/INDEX.md` (edit — register `ADR-0011`)
- `specs/changes/editor-agnostic-git-hooks.md` (add — this single slice plan covering all 4 phases)
- **Gate:** Requires user approval/merge before Phase 2 starts.

### Phase 2 — Implementation + File/Function-Scoped Tests PR (Gated on Phase 1)
- `.githooks/pre-commit` (add, mode `0755` — POSIX shell hook delegating to `python3 scripts/verify.py --scope hook`)
- `.githooks/pre-push` (add, mode `0755` — POSIX shell hook delegating to `python3 scripts/verify.py`)
- `mise.toml` & `mise.toml.jinja` (edit — add `[tasks.setup-hooks]` running `git config core.hooksPath .githooks`)
- `.devcontainer/devcontainer.json` & `.devcontainer/devcontainer.json.jinja` (edit — auto-configure `core.hooksPath .githooks` inside `postCreateCommand` when `.git` exists)
- `tests/test_toolchain.py` (edit — add unit/contract tests verifying `.githooks/pre-commit` and `.githooks/pre-push` exist, are executable, invoke the expected `--scope` commands, `[tasks.setup-hooks]` matches in `mise.toml` & `mise.toml.jinja`, and `.devcontainer` `postCreateCommand` configures `core.hooksPath .githooks`)
- **Gate:** Requires user approval/merge before Phase 3 starts.

### Phase 3 — Higher-Scope Tests PR (Gated on Phase 2)
- `tests/integration/test_verify_e2e.py` (edit — add black-box E2E test initializing a temporary Git repo with `git config core.hooksPath .githooks`, verifying `git commit` fails closed when a synthetic secret is staged and succeeds on a clean commit)
- `tests/integration/test_copier_template_e2e.py` (edit — assert `.githooks/pre-commit` and `.githooks/pre-push` are copied with executable permissions and template-only `ADR-0011` does not leak)
- **Gate:** Requires user approval/merge before Phase 4 starts.

### Phase 4 — Contracts & Living Baseline PR (Gated on Phases 1–3)
- `specs/capabilities/agent-harness.md` (edit — document `.githooks/`, `mise run setup-hooks`, Dev Container auto-activation, `ADR-0011`, and updated test counts)
- `docs/SECURITY_CONTROLS.md` & `docs/SECURITY_CONTROLS.md.jinja` (edit — update `AH-SEC-09` and `BASE-04` to include `.githooks/` pre-commit/pre-push coverage)
- `README.md` (edit — document `.githooks/`, `mise run setup-hooks` / `git config core.hooksPath .githooks`, and `ADR-0011`)
- `specs/changes/editor-agnostic-git-hooks.md` → `specs/changes/archive/editor-agnostic-git-hooks.md` (move — archive completed plan)

## Invariants
1. `.githooks/pre-commit` and `.githooks/pre-push` are executable (`0755`), POSIX-compliant (`#!/usr/bin/env sh`, `set -eu`), and require zero external hook frameworks.
2. `.githooks/pre-commit` runs strictly `--scope hook` (sub-second); `.githooks/pre-push` runs default `--scope unit`.
3. `.devcontainer/devcontainer.json` remains valid strict JSON and guards `git config core.hooksPath .githooks` so non-git contexts never fail `postCreateCommand`.
4. No hardcoded credentials, secrets, or personal identity are introduced (Rules 4 & 6).
5. `python3 scripts/verify.py --scope all` exits `0` at every phase.

## Rollback Steps
1. Close the active draft PR without merging, or revert the merged commit(s) on `main` via `git revert <commit-sha>`.
2. Run `git config --unset core.hooksPath` locally if previously enabled, and re-run `python3 scripts/verify.py --scope all`.
