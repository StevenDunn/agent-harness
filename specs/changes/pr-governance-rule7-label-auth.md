# Change Plan: Authorize `rule-7-exception` via `rule-7-approved` Label & `PreToolUse` Guardrail (Option C)

## Goal & Motivation
Currently `scripts/check_pr_governance.py` honors any `<!-- rule-7-exception: ... -->` HTML comment written inside a pull request body. Because any PR author or AI coding agent can edit the PR description, a rogue or misbehaving agent can unilaterally self-approve a Rule 7 exception and bypass phase-boundary and gating-PR checks. This slice implements Option C (defense-in-depth):
1. `.github/workflows/pr-governance.yml` triggers on `labeled` and `unlabeled` PR events in addition to existing pull request events and passes the PR's current labels (`PR_LABELS`) and optional `vars.ALLOWED_RULE7_BOTS` into the trusted base-branch validator.
2. `scripts/check_pr_governance.py` refuses to honor `<!-- rule-7-exception: ... -->` unless the PR carries the `rule-7-approved` label (or the PR author is explicitly listed in `ALLOWED_RULE7_BOTS`, keeping Fleet Sync GitHub App bots portable per Rule 6 without hardcoding any personal App name).
3. `scripts/check_command.py` adds a `PreToolUse` hook rule blocking AI coding agents from applying the `rule-7-approved` label via `gh` CLI (`gh pr create`/`edit` `--label`/`--add-label` or `gh api .../labels`), ensuring only a human maintainer (or an explicitly configured automation bot) can authorize a Rule 7 exception.

## Target Files Across Phases
- **Phase 1 (Preamble):**
  - `specs/changes/pr-governance-rule7-label-auth.md`
- **Phase 2 (Implementation + Unit Tests):**
  - `scripts/check_pr_governance.py` (require `rule-7-approved` in `PR_LABELS` / `--labels` or PR author in `ALLOWED_RULE7_BOTS` before honoring `<!-- rule-7-exception: ... -->`; fail closed with an actionable message otherwise)
  - `.github/workflows/pr-governance.yml` (add `labeled`, `unlabeled` to `pull_request.types`; pass `PR_LABELS: ${{ join(github.event.pull_request.labels.*.name, ',') }}` and `ALLOWED_RULE7_BOTS: ${{ vars.ALLOWED_RULE7_BOTS }}`)
  - `scripts/check_command.py` (add `PreToolUse` regex blocking agents from adding `rule-7-approved` via `gh pr create`/`edit` or `gh api .../labels`)
  - `tests/test_pr_governance.py` (unit tests for unlabeled rejection, `rule-7-approved` label acceptance, `ALLOWED_RULE7_BOTS` acceptance, and `pr-governance.yml` trigger/env contract)
  - `tests/test_harness_contract.py` (unit tests verifying `scripts/check_command.py` blocks `gh` commands adding `rule-7-approved` while permitting benign labels)
- **Phase 3 (Higher-Scope E2E Tests):**
  - `tests/integration/test_pr_governance_e2e.py` (black-box subprocess E2E tests for unlabeled vs. `rule-7-approved` vs. `ALLOWED_RULE7_BOTS` Rule 7 exception flows)
  - `tests/integration/test_verify_e2e.py` (black-box subprocess E2E test verifying `scripts/check_command.py` exits `2` on `gh pr edit --add-label rule-7-approved`)
- **Phase 4 (Contracts & Living Baseline):**
  - `specs/capabilities/agent-harness.md`
  - `docs/SECURITY_CONTROLS.md`
  - Archive `specs/changes/pr-governance-rule7-label-auth.md` → `specs/changes/archive/pr-governance-rule7-label-auth.md`

## Invariants
1. **Fail-Closed Exception Authorization:** A PR body containing `<!-- rule-7-exception: ... -->` without the `rule-7-approved` label (and whose author is not in `ALLOWED_RULE7_BOTS`) fails PR governance with exit code `1`.
2. **Agent Self-Labeling Blocked Locally:** `scripts/check_command.py` exits `2` on any `gh` CLI invocation that attempts to attach `rule-7-approved` to a PR or issue.
3. **Portability (Rule 6):** No personal GitHub App slug or username is hardcoded; bot exemptions are configured exclusively via `vars.ALLOWED_RULE7_BOTS`.
4. **Live Re-Evaluation on Label Change:** `.github/workflows/pr-governance.yml` includes `labeled` and `unlabeled` in `on.pull_request.types` so applying or removing `rule-7-approved` immediately updates the required status check.

## Verification Strategy
- **Phase 2:** `pytest -q tests/test_pr_governance.py tests/test_harness_contract.py` and `python3 scripts/verify.py`.
- **Phase 3:** `python3 scripts/verify.py --scope all`.

## Rollback Steps
1. Revert the Phase 2–4 commits to restore the prior `rule-7-exception` behavior and `check_command.py` rules.
2. Re-run `python3 scripts/verify.py --scope all`.
