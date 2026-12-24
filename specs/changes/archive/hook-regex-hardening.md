# Change Plan: Pre-Tool Hook Regex Hardening (`scripts/check_command.py`)

## Goal
Replace fragile substring matching in `.gemini/hooks.json` and `.claude/settings.json` with regex-based command guardrails consolidated in a single shared script (`scripts/check_command.py`). This prevents drift between Gemini CLI and Claude Code and catches accidental flag-reordered, OpenTofu, and environment-variable variants (e.g., `terraform -chdir=infra/envs/dev apply -auto-approve`, `tofu destroy --auto-approve`, `TF_CLI_ARGS_apply=-auto-approve`, `aws --profile prod iam create-access-key`, `rm -fr /`) without blocking safe paths like `rm -rf /tmp/scratch`.

## Phased Delivery Plan for This Vertical Slice

### Phase 1 — Preamble PR (This PR — Draft)
- `specs/changes/hook-regex-hardening.md` (add — this single slice plan covering all 4 phases; extends ADR-0001's pre-tool guardrail hooks)
- **Gate:** Requires user approval/merge before Phase 2 starts.

### Phase 2 — Implementation + File/Function-Scoped Tests PR (Gated on Phase 1)
- `scripts/check_command.py` (add — zero-dependency Python regex guardrail supporting `--gemini` reading `TOOL_INPUT` env var and `--claude` reading `tool_input.command` from `stdin` JSON; exits `2` with a clear stderr reason on match, `0` otherwise)
- `.gemini/hooks.json` (edit — invoke `python3 scripts/check_command.py --gemini`)
- `.claude/settings.json` (edit — invoke `python3 scripts/check_command.py --claude`, preserving `permissions.deny`)
- `tests/test_harness_contract.py` (edit — update hook parity test to verify both configs invoke `scripts/check_command.py` and add unit tests for `is_blocked_command` across standard, flag-reordered, OpenTofu, `TF_CLI_ARGS`, `aws --profile`/`--region`, `rm -fr /`, and safe commands)
- **Gate:** Requires user approval/merge before Phase 3 starts.

### Phase 3 — Higher-Scope Tests PR (Gated on Phase 2)
- `tests/integration/test_verify_e2e.py` (edit — expand `test_pre_tool_use_hooks_enforce_command_blocking_e2e` with flag-reordered Terraform/OpenTofu commands, `TF_CLI_ARGS`, `aws --profile`, `rm -fr /`, `rm -rf /*`, and safe `rm -rf /tmp/scratch` executed end-to-end through both `.gemini/hooks.json` and `.claude/settings.json`)
- **Gate:** Requires user approval/merge before Phase 4 starts.

### Phase 4 — Contracts & Living Baseline PR (Gated on Phases 1–3)
- `specs/capabilities/agent-harness.md` (edit — document `scripts/check_command.py` single-source regex guardrails and updated test inventory)
- `docs/SECURITY_CONTROLS.md` & `docs/SECURITY_CONTROLS.md.jinja` (edit — update `AH-SEC-02` and `BASE-02` to reference `scripts/check_command.py` regex patterns and note that IAM/OIDC & branch protection remain the hard security boundary)
- `README.md` (edit — list `scripts/check_command.py` in repository structure tree)

## Invariants
1. Both `.gemini/hooks.json` and `.claude/settings.json` remain valid JSON and share a single source of truth (`scripts/check_command.py`).
2. Blocked commands exit with status code `2`; safe commands exit with `0`.
3. `scripts/check_command.py` uses Python stdlib only and is automatically distributed to downstream repos by Copier.
4. No hardcoded credentials, secrets, or personal identity are introduced (Rules 4 & 6).
5. `python3 scripts/verify.py --scope all` exits `0` at every phase.

## Rollback Steps
1. Close the active draft PR without merging, or revert the merged commit(s) on `main` via `git revert <commit-sha>`.
2. Re-run `python3 scripts/verify.py --scope all` to confirm baseline state.
