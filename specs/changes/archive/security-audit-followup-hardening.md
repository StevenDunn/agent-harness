# Change Plan: Follow-Up Security Audit Defense-in-Depth Hardening

## Goal & Motivation
A follow-up defensive security audit after the initial 6 security remediations identified 4 remaining defense-in-depth gaps across the local `PreToolUse` guardrail, offline `verify.py` scanners, Claude static deny list, and central Fleet Sync commit step (explicitly approved by the maintainer to be delivered as a single hardening slice):
1. **Multiline `PreToolUse` bypass (`scripts/check_command.py`):** Multi-token regexes in `BLOCKED_PATTERNS` do not collapse shell line continuations (`\\\n`) or match across newlines, allowing `terraform apply \\\n -auto-approve` or `gh pr edit 42 \\\n --add-label rule-7-approved` to bypass `find_violation()`.
2. **Dockerfile `USER root:root` / inline comment bypass (`scripts/verify.py`):** `ROOT_USER_RE` only allows a `:group` suffix on `0`, not `root`, and does not ignore trailing `# ...` comments, so `USER root:root` or `USER root # comment` silently passes as a non-root user.
3. **GitHub token prefix coverage (`scripts/verify.py`):** Offline `SECRET_PATTERNS` catches `ghp_` and `github_pat_`, but misses `gho_`, `ghu_`, `ghs_`, and `ghr_` tokens when `gitleaks` is absent locally.
4. **Defense-in-depth parity (`scripts/fleet_sync.py` & `.claude/settings.json`):** `fleet_sync.py` runs `git commit` inside cloned downstream repos without `--no-verify` or a scrubbed env, and `.claude/settings.json` `permissions.deny` does not yet mirror the new `rule-7-approved` self-labeling block.

## Target Files Across Phases
- **Phase 1 (Preamble):**
  - `specs/changes/security-audit-followup-hardening.md`
- **Phase 2 (Implementation + Unit Tests):**
  - `scripts/check_command.py` (collapse `\\\r?\n` line continuations in `find_violation()` so multiline shell commands cannot bypass `BLOCKED_PATTERNS`)
  - `scripts/verify.py` (fix `ROOT_USER_RE` to catch `USER root:root` and trailing `# ...` comments on `USER root`/`USER 0`; widen GitHub token regex to `\bgh[pousr]_[A-Za-z0-9]{36}\b`)
  - `scripts/fleet_sync.py` (pass `--no-verify` and `build_scrubbed_verify_env()` to `git commit` in `sync_repository()`)
  - `.claude/settings.json` (add `"Bash(gh *rule-7-approved*)"` to `permissions.deny`)
  - `tests/test_harness_contract.py` (unit tests for multiline `check_command.py` bypasses, `.claude/settings.json` deny parity, `USER root:root` / comment rejection, and `gho_`/`ghu_`/`ghs_`/`ghr_` secret detection)
  - `tests/test_fleet_sync.py` (unit assertion that `sync_repository()` passes `--no-verify` and scrubbed env to `git commit`)
- **Phase 3 (Higher-Scope E2E Tests):**
  - `tests/integration/test_verify_e2e.py` (black-box subprocess E2E tests for multiline `check_command.py`, `USER root:root` in `verify.py`, and `ghs_`/`gho_` token detection in `--scope hook`)
  - `tests/integration/test_fleet_sync_e2e.py` (verify `git commit` in live sync does not execute a malicious downstream `pre-commit` hook)
- **Phase 4 (Contracts & Living Baseline):**
  - `specs/capabilities/agent-harness.md`
  - `docs/SECURITY_CONTROLS.md`
  - Archive `specs/changes/security-audit-followup-hardening.md` → `specs/changes/archive/security-audit-followup-hardening.md`

## Invariants
1. **Multiline Guardrail Parity:** `scripts/check_command.py` blocks shell-continued (`\\\n`) variants of every blocked command while preserving all allowed commands.
2. **Strict Non-Root Dockerfile Enforcement:** `scripts/verify.py` rejects `USER root`, `USER root:root`, `USER 0`, `USER 0:0`, and inline-commented variants (`USER root # ...`).
3. **Complete GitHub Token Prefix Coverage:** `scripts/verify.py` `--scope hook` detects `ghp_`, `gho_`, `ghu_`, `ghs_`, `ghr_`, and `github_pat_` tokens.
4. **Hook-Safe Fleet Sync Commits & Claude Deny Parity:** `scripts/fleet_sync.py` invokes `git commit --no-verify` with scrubbed env, and `.claude/settings.json` mirrors `Bash(gh *rule-7-approved*)`.

## Verification Strategy
- **Phase 2:** `python3 scripts/verify.py`.
- **Phase 3:** `python3 scripts/verify.py --scope all`.

## Rollback Steps
1. Revert the Phase 2–4 commits to restore prior regexes, `.claude/settings.json`, and `fleet_sync.py` commit call.
2. Re-run `python3 scripts/verify.py --scope all`.
