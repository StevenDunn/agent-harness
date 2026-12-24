# Change Plan: Require Human-Readable Motivation ("Why") in Phase 1 Preamble PRs

## Goal
Ensure every Phase 1 (Preamble) pull request clearly communicates the **why** behind the proposed vertical slice — written for human comprehension using the problem context (from the ADR) and goal (from the spec), rather than merely listing files added or changed. Codify this expectation across `AGENTS.md`, `.github/pull_request_template.md`, and the automated `.github/workflows/pr-governance.yml` CI gate (`scripts/check_pr_governance.py`) so human reviewers can evaluate intent and trade-offs directly in the PR description before approving Phase 2 implementation.

## Phased Delivery Plan for This Vertical Slice

### Phase 1 — Preamble PR (This PR — Draft)
- `specs/changes/phase1-pr-motivation.md` (add — this single slice plan covering all 4 phases; extends ADR-0004 and ADR-0006)
- **Gate:** Requires user approval/merge before Phase 2 starts.

### Phase 2 — Implementation + File/Function-Scoped Tests PR (Gated on Phase 1)
- `AGENTS.md` (edit — update Rule 8's **PR 1 — Preamble** requirement so PR 1 descriptions must include a human-readable `## Why / Motivation` narrative covering the problem context and goal, not merely a bullet list of changed files)
- `.github/pull_request_template.md` (edit — add a prominent `## Why / Motivation` section above `## Summary` instructing authors/agents to explain the problem context and goal for human reviewers, required on Phase 1 PRs)
- `scripts/check_pr_governance.py` (edit — enforce on Phase 1 PRs that the PR description contains a `## Why` / `## Why / Motivation` / `## Motivation` heading with substantive human-readable prose after stripping HTML comments, rejecting empty placeholders or bare file-path lists)
- `tests/test_pr_governance.py` & `tests/test_harness_contract.py` (edit — add unit and contract tests covering `## Why / Motivation` parsing, rejection of missing/comment-only/file-list-only motivation on Phase 1, non-regression for Phases 2–4, PR template section presence, and `AGENTS.md` Rule 8 wording)
- **Gate:** Requires user approval/merge before Phase 3 starts.

### Phase 3 — Higher-Scope Tests PR (Gated on Phase 2)
- `tests/integration/test_pr_governance_e2e.py` (edit — add black-box subprocess E2E tests verifying `scripts/check_pr_governance.py` fails closed on Phase 1 PRs lacking substantive `## Why / Motivation` prose and passes when a clear human-readable motivation is provided)
- **Gate:** Requires user approval/merge before Phase 4 starts.

### Phase 4 — Contracts & Living Baseline PR (Gated on Phases 1–3)
- `specs/capabilities/agent-harness.md` (edit — document the Phase 1 `## Why / Motivation` requirement in PR Governance Contract and update test counts)
- `docs/SECURITY_CONTROLS.md` & `docs/SECURITY_CONTROLS.md.jinja` (edit — update `AH-SEC-08` and `BASE-03` to include human-readable Phase 1 rationale enforcement)
- `README.md` (edit — note the required `## Why / Motivation` narrative in Core Operating Principles and Automated PR Governance)

## Invariants
1. `AGENTS.md` remains `< 150` lines and stays symlinked to `CLAUDE.md` and `GEMINI.md`.
2. `.github/pull_request_template.md` and `scripts/check_pr_governance.py` stay synchronized and propagate to downstream repos via Copier.
3. Phase 1 PRs fail closed in `scripts/check_pr_governance.py` if `## Why / Motivation` is missing, comment-only, too terse (< 40 non-whitespace characters of prose), or consists solely of bare file paths; Phases 2–4 remain backwards-compatible if they omit the section.
4. No hardcoded credentials, secrets, or personal identity are introduced (Rules 4 & 6).
5. `python3 scripts/verify.py --scope all` exits `0` at every phase.

## Rollback Steps
1. Close the active draft PR without merging, or revert the merged commit(s) on `main` via `git revert <commit-sha>`.
2. Re-run `python3 scripts/verify.py --scope all` to confirm baseline state.
