# ADR-0006: Automated PR Governance CI Workflow

- **Status:** Accepted
- **Date:** 2026-12-23
- **Deciders:** Platform Engineering

## Context
ADR-0004 codified the vertical-slice rule (`AGENTS.md` Rule 7) and the four-phase, approval-gated draft PR cadence (`AGENTS.md` Rule 8), supported by `.github/pull_request_template.md`. However, PR phase separation, gating PR references, and portability rules (Rule 6) are currently enforced only by human review and agent discipline. Without an automated CI check, an agent or contributor can accidentally bundle Phase 2 implementation with Phase 3 higher-scope tests, omit the phase selection in the PR description, open a Phase 2–4 PR before its gating PR has merged, or introduce hardcoded personal/org identifiers.

## Decision
1. **Shared Zero-Dependency Governance Validator (`scripts/check_pr_governance.py`):**
   - Implement a Python stdlib-only CLI validator that inspects a pull request body and its list of changed files and fails closed (exit code `1`) on policy violations:
     - **Single-Phase Selection (Rule 8):** Exactly one of the four phase checkboxes (`Phase 1` through `Phase 4`) in the PR description must be checked (`- [x]`). An explicit, auditable `<!-- rule-7-exception: <reason> -->` marker is permitted only for user-approved cross-cutting exceptions (Rule 7) and still runs portability checks.
     - **Phase-to-Path Enforcement (Rule 8):**
       - *Phase 1 (Preamble):* Changed files must be limited to `specs/changes/` and `docs/adr/`.
       - *Phase 2 (Implementation + File/Function-Scoped Tests):* Must not bundle decoupled higher-scope tests (`tests/integration/`, `tests/e2e/`, `tests/security/`) or living capability baselines (`specs/capabilities/`), and must include at least one non-preamble file.
       - *Phase 3 (Higher-Scope Tests):* Changed files must be limited to `tests/integration/`, `tests/e2e/`, and `tests/security/`.
       - *Phase 4 (Contracts & Living Baseline):* Must modify at least one baseline, contract, runbook, or documentation file (`specs/capabilities/`, `docs/SECURITY_CONTROLS.md*`, `docs/runbooks/`, `README.md`, `AGENTS.md`, `GEMINI.md`, `CLAUDE.md`, `*.example`, `openapi.*`, `schemas/`) and must not bundle decoupled higher-scope test suites or production runtime code under `scripts/`, `src/`, `app/`, or `infra/`.
     - **Gating PR Verification (Phases 2–4):** Phases 2–4 must declare at least one gating PR number (`#<digits>`) on the `Gating PR` line of the PR body. When `--verify-gating-pr` is enabled in CI, the validator verifies via GitHub CLI (`gh pr view`) that every referenced gating PR is in state `MERGED`.
     - **Configurable Rule 6 Portability Denylist:** Reads an optional comma-separated `PORTABILITY_DENYLIST` environment variable (populated in CI from `${{ vars.PORTABILITY_DENYLIST }}`, unset by default so the template contains zero hardcoded personal or organization identity) and fails if any denylisted token appears in modified text files.
2. **Dedicated Least-Privilege CI Workflow (`.github/workflows/pr-governance.yml`):**
   - Triggers on `pull_request` (`opened`, `edited`, `reopened`, `synchronize`, `ready_for_review`) so PR description edits immediately re-evaluate the check.
   - Runs with minimal permissions (`contents: read`, `pull-requests: read`), queries the PR's changed files via GitHub API, and invokes `python3 scripts/check_pr_governance.py --verify-gating-pr`.
3. **Copier Distribution:**
   - Both `scripts/check_pr_governance.py` and `.github/workflows/pr-governance.yml` are distributed by Copier (not excluded) so downstream repositories inherit automated PR governance and receive policy updates via `copier update`.

## Consequences
- **Positive:** Turns `AGENTS.md` Rules 6, 7, and 8 from prompt-only conventions into deterministic, fail-closed CI checks; re-runs automatically when PR descriptions are edited; preserves full template portability via `vars.PORTABILITY_DENYLIST`.
- **Negative:** Adds a lightweight CI workflow check on pull requests and requires contributors and agents to check the matching phase box and cite merged gating PRs before merging.
- **Alternatives Rejected:**
  - *Enforce governance inside `.github/workflows/verify.yml`:* `verify.yml` also runs on `push` to `main` and locally via `scripts/verify.py`, where PR metadata (body, gating PR state) does not exist. Keeping PR governance in its own `pull_request`-scoped workflow preserves clean separation of concerns.
  - *Hardcode maintainer usernames in the portability check:* Violates Rule 6 (no hardcoded personal identity in committed code) and breaks forks. Reading `vars.PORTABILITY_DENYLIST` at runtime keeps the repository completely portable.
