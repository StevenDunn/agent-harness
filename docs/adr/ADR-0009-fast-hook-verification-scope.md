# ADR-0009: Sub-Second `PostToolUse` Hook Verification Scope (`--scope hook`)

- **Status:** Accepted
- **Date:** 2026-12-23
- **Deciders:** Platform Engineering

## Context
ADR-0005 introduced `--scope {unit,integration,all}` in `scripts/verify.py`, with `--scope unit` as the default invoked both before committing/in CI (`.github/workflows/verify.yml`) and automatically after every agent file edit via `.gemini/hooks.json` and `.claude/settings.json` (`PostToolUse`). Now that `mise.toml` and `.devcontainer/devcontainer.json` (ADR-0008) install `gitleaks`, `trivy`, `terraform`, and `tflint` locally, running full `--scope unit` on every individual file edit in a downstream repository with `infra/`, `app/`, and `Dockerfile` executes `gitleaks dir`, `semgrep`, `trivy config`, `terraform init -backend=false`, `terraform validate`, `tflint --init`, `checkov`, and `pytest` synchronously after every tool call. That adds 20–60 seconds of latency per file write, degrading agent iteration speed without catching issues any earlier than running `--scope unit` before commit and in CI.

## Decision
1. **Add `--scope hook` to `scripts/verify.py`:**
   - Extend `--scope` choices to `{hook,unit,integration,all}` (keeping `unit` as the default for explicit runs and CI).
   - `--scope hook` executes only sub-second, deterministic, local-only checks suitable for `PostToolUse` hooks:
     - Built-in regex secret scan (`scan_secrets`)
     - JSON config syntax validation (`.gemini/hooks.json`, `.claude/settings.json`, `.devcontainer/devcontainer.json`)
     - TOML config syntax validation (`mise.toml`)
     - Static Dockerfile hardening validation (`.dockerignore` presence, non-root final `USER`)
     - ADR index existence (`docs/adr/INDEX.md`)
     - Fast `terraform fmt -check -recursive infra` when `infra/*.tf` files exist and `terraform` is available on `PATH`
   - Heavyweight scanners and test runners (`gitleaks`, `pytest`, `semgrep`, `trivy`, `terraform init/validate`, `tflint`, `checkov`) are explicitly deferred in `--scope hook` with a clear `[skip]` notice pointing to `python3 scripts/verify.py` (full `--scope unit`) before finishing a task and in CI.
2. **Switch `PostToolUse` Hooks to `--scope hook`:**
   - Update both `.gemini/hooks.json` and `.claude/settings.json` `PostToolUse` commands from `python3 scripts/verify.py` to `python3 scripts/verify.py --scope hook`.
   - Keep `AGENTS.md` Rule 3 requiring full `python3 scripts/verify.py` before finishing any task, and keep `.github/workflows/verify.yml` running full `python3 scripts/verify.py` (`--scope unit`).

## Consequences
- **Positive:** Keeps every agent file edit sub-second even in full-stack Terraform + Python + Docker repositories with `mise install` active; preserves immediate fail-closed protection against hardcoded secrets, corrupted hook/toolchain configs, and root Dockerfiles on every edit; keeps full static analysis and unit tests mandatory before commit and in CI.
- **Negative:** Issues caught only by `gitleaks`, `semgrep`, `trivy`, `checkov`, or `pytest` surface when the agent runs `python3 scripts/verify.py` before committing rather than on intermediate edits.
- **Alternatives Rejected:**
  - *Keep running full `--scope unit` in `PostToolUse`:* Causes 20–60s stalls per edit once `mise.toml` installs local scanners, incentivizing developers or agents to disable hooks altogether.
  - *Remove `PostToolUse` hooks completely:* Loses instant sub-second feedback on accidentally pasted secrets or malformed `.gemini/hooks.json` / `.claude/settings.json` / `mise.toml`.
