# ADR-0011: Editor-Agnostic Local Git Hooks (`.githooks/`)

- **Status:** Accepted
- **Date:** 2026-12-24
- **Deciders:** Platform Engineering

## Context
`agent-harness` enforces deterministic verification automatically after AI edits via `.gemini/hooks.json` (Gemini CLI / `agy`) and `.claude/settings.json` (Claude Code). However, those hooks only run inside those two agent CLIs. Human engineers editing in VS Code, Neovim, JetBrains, Cursor, or other coding agents — or committing directly from a shell — receive zero local pre-commit or pre-push feedback until CI fails after a remote push, increasing the risk of pushing secrets or broken configs to a remote branch.

Third-party hook managers (`pre-commit`, `husky`, `lefthook`) introduce extra runtime dependencies and configuration ecosystems that conflict with `agent-harness`'s framework-free design (ADR-0001) and already-present single verification entrypoint (`scripts/verify.py`).

## Decision
1. **Versioned, Executable `.githooks/` Directory:** Ship two framework-free POSIX shell hooks under `.githooks/` (tracked with mode `0755`):
   - `.githooks/pre-commit`: invokes `python3 scripts/verify.py --scope hook` for sub-second fail-closed checks (secret scan, JSON/TOML config integrity, Dockerfile hardening, ADR index, Ruff lint, fast `terraform fmt -check`) so commits never stall.
   - `.githooks/pre-push`: invokes `python3 scripts/verify.py` (default `--scope unit`) before pushing to catch Gitleaks, unit `pytest`, Semgrep, Trivy, and Terraform validation failures before code leaves the developer workstation.
2. **One-Command Native Git Activation (`mise run setup-hooks`):** Add `[tasks.setup-hooks]` (`git config core.hooksPath .githooks`) to `mise.toml` and `mise.toml.jinja`. Developers without `mise` can run the same single `git config core.hooksPath .githooks` command directly.
3. **Automatic Dev Container Activation:** Append `[ -d .git ] && git config core.hooksPath .githooks || true` to `postCreateCommand` in `.devcontainer/devcontainer.json` and `.devcontainer/devcontainer.json.jinja` so Dev Containers and GitHub Codespaces activate hooks automatically on creation.
4. **Copier Distribution:** Distribute `.githooks/pre-commit` and `.githooks/pre-push` to all downstream repositories with executable permissions preserved.
5. **Defense-in-Depth Boundary:** Local Git hooks are developer-ergonomics and early-feedback guardrails (bypassable via `--no-verify`), never a security boundary; GitHub Actions CI (`verify.yml`, `pr-governance.yml`) and branch protection rulesets remain the authoritative enforcement boundary.

## Consequences
- **Positive:** Every contributor — regardless of editor, IDE, or AI agent — gets identical sub-second pre-commit and pre-push enforcement backed by the single `scripts/verify.py` gate, with zero extra dependencies to install.
- **Negative / Trade-offs:** Native Git does not auto-enable `.githooks/` on plain `git clone` for security reasons; local users outside Dev Containers must run `mise run setup-hooks` (or `git config core.hooksPath .githooks`) once per clone.
- **Portability (Rule 6):** Hook scripts use only POSIX `#!/usr/bin/env sh`, `git`, and `python3 scripts/verify.py` with zero personal identities or OS-specific paths.
