# Change Plan: Dependabot Allowlist in PR Governance (`scripts/check_pr_governance.py` & `pr-governance.yml`)

## Goal
Allow automated dependency-update pull requests opened by `dependabot[bot]` to pass `.github/workflows/pr-governance.yml` without requiring manual Phase 1–4 checkboxes or a prior gating PR, while preserving least-privilege blast-radius controls: Dependabot PRs remain restricted to recognized dependency/CI manifest paths (blocking unexpected modifications to `AGENTS.md`, `scripts/`, `.gemini/`, `.claude/`, or `docs/SECURITY_CONTROLS.md`), still execute Rule 6 `PORTABILITY_DENYLIST` scanning, and still require `verify.yml` + human merge approval.

## Phased Delivery Plan for This Vertical Slice

### Phase 1 — Preamble PR (This PR — Draft)
- `specs/changes/dependabot-governance-allowlist.md` (add — this single slice plan covering all 4 phases; extends ADR-0006)
- **Gate:** Requires user approval/merge before Phase 2 starts.

### Phase 2 — Implementation + File/Function-Scoped Tests PR (Gated on Phase 1)
- `scripts/check_pr_governance.py` (edit — add `--pr-author` / `PR_AUTHOR` and `--allowed-bots` / `ALLOWED_DEPENDENCY_BOTS` defaulting to `dependabot[bot]` with explicit `none` opt-out; add `is_allowed_dependency_bot_file()` path fence restricting bot-bypassed PRs to dependency/CI/container/Terraform manifests while still enforcing `scan_portability_denylist()`)
- `.github/workflows/pr-governance.yml` (edit — pass `PR_AUTHOR: ${{ github.event.pull_request.user.login }}` and `ALLOWED_DEPENDENCY_BOTS: ${{ vars.ALLOWED_DEPENDENCY_BOTS }}` safely via `env:`)
- `tests/test_pr_governance.py` (edit — add unit tests covering `dependabot[bot]` bypass on allowed manifest paths, fail-closed rejection when `dependabot[bot]` touches non-manifest paths like `scripts/verify.py` or `AGENTS.md`, `PORTABILITY_DENYLIST` enforcement on bot PRs, `ALLOWED_DEPENDENCY_BOTS=none` opt-out, non-allowlisted authors still requiring Phase 1–4, and workflow `PR_AUTHOR` contract)
- **Gate:** Requires user approval/merge before Phase 3 starts.

### Phase 3 — Higher-Scope Tests PR (Gated on Phase 2)
- `tests/integration/test_pr_governance_e2e.py` (edit — add black-box subprocess E2E tests invoking `scripts/check_pr_governance.py` with `PR_AUTHOR=dependabot[bot]` on allowed workflow/requirements updates, disallowed `scripts/` paths, `PORTABILITY_DENYLIST` violations, and `ALLOWED_DEPENDENCY_BOTS=none`)
- **Gate:** Requires user approval/merge before Phase 4 starts.

### Phase 4 — Contracts & Living Baseline PR (Gated on Phases 1–3)
- `specs/capabilities/agent-harness.md` (edit — document Dependabot allowlist & manifest path fence in PR Governance Contract and update test counts)
- `docs/SECURITY_CONTROLS.md` & `docs/SECURITY_CONTROLS.md.jinja` (edit — document least-privilege `dependabot[bot]` allowlist and path fence in `AH-SEC-08` and `BASE-03`)
- `README.md` (edit — document `dependabot[bot]` allowlist and optional `ALLOWED_DEPENDENCY_BOTS` variable under Automated PR Governance)
- `specs/changes/dependabot-governance-allowlist.md` → `specs/changes/archive/dependabot-governance-allowlist.md` (move — archive completed plan)

## Invariants
1. Default allowed dependency bot list contains strictly `dependabot[bot]`; downstream repos can override or disable it via `vars.ALLOWED_DEPENDENCY_BOTS` (including `none`).
2. Bot-bypassed PRs cannot modify agent governance/control-plane files (`AGENTS.md`, `scripts/`, `.gemini/`, `.claude/`, `docs/SECURITY_CONTROLS.md`); any file outside recognized dependency/CI manifest paths fails closed.
3. Rule 6 `PORTABILITY_DENYLIST` scanning still executes on every bot-authored PR.
4. `PR_AUTHOR` is passed exclusively via environment variable in `.github/workflows/pr-governance.yml` (no shell expression interpolation).
5. No hardcoded credentials, secrets, or personal identity are introduced (Rules 4 & 6).
6. `python3 scripts/verify.py --scope all` exits `0` at every phase.

## Rollback Steps
1. Close the active draft PR without merging, or revert the merged commit(s) on `main` via `git revert <commit-sha>`.
2. Re-run `python3 scripts/verify.py --scope all` to confirm baseline state.
