# Change Plan: Execute Trusted Base-Branch `check_pr_governance.py` in `pr-governance.yml`

## Goal & Motivation
`.github/workflows/pr-governance.yml` checks out the pull request's untrusted head/merge commit and immediately executes `python3 scripts/check_pr_governance.py` from that same checkout. Any PR author or rogue agent can modify `scripts/check_pr_governance.py` within the PR to return `0` and bypass all phase boundaries, gating-PR checks, and Rule 6 portability scans on that PR. This slice updates `.github/workflows/pr-governance.yml` to fetch `scripts/check_pr_governance.py` from the trusted base branch (`origin/${GITHUB_BASE_REF}`) into `/tmp/check_pr_governance.py` before running it (falling back with a `::warning::` only on initial bootstrap PRs where the file does not yet exist on the base branch), and sets `persist-credentials: false` on `actions/checkout`.

## Target Files Across Phases
- **Phase 1 (Preamble):**
  - `specs/changes/pr-governance-trusted-base-script.md`
- **Phase 2 (Implementation + Unit Tests):**
  - `.github/workflows/pr-governance.yml` (set `persist-credentials: false` on `actions/checkout`; extract `scripts/check_pr_governance.py` from `origin/${GITHUB_BASE_REF}` into `/tmp/check_pr_governance.py` and execute that trusted copy)
  - `tests/test_pr_governance.py` (unit contract test verifying `pr-governance.yml` uses `persist-credentials: false`, fetches `origin/${GITHUB_BASE_REF}:scripts/check_pr_governance.py`, and executes `/tmp/check_pr_governance.py`)
- **Phase 3 (Higher-Scope E2E Tests):**
  - `tests/integration/test_pr_governance_e2e.py` (E2E check verifying `pr-governance.yml` executes the trusted base-branch copy rather than untrusted PR-head `scripts/check_pr_governance.py`)
- **Phase 4 (Contracts & Living Baseline):**
  - `specs/capabilities/agent-harness.md`
  - `docs/SECURITY_CONTROLS.md`
  - Archive `specs/changes/pr-governance-trusted-base-script.md` → `specs/changes/archive/pr-governance-trusted-base-script.md`

## Invariants
1. **No Self-Bypass:** `pr-governance.yml` extracts `origin/${GITHUB_BASE_REF}:scripts/check_pr_governance.py` into `/tmp/check_pr_governance.py` and runs it against the PR checkout (`--repo-root .`).
2. **Safe Initial Bootstrap:** Only if `scripts/check_pr_governance.py` does not yet exist on `origin/${GITHUB_BASE_REF}` (first bootstrap PR), emit `::warning::` and fall back to `./scripts/check_pr_governance.py`.
3. **No Persisted Checkout Token:** `actions/checkout` sets `persist-credentials: false` and fetches the base ref explicitly via `gh`/`git` with `GH_TOKEN` scoped only to the fetch step.

## Verification Strategy
- **Phase 2:** `pytest -q tests/test_pr_governance.py` and `python3 scripts/verify.py`.
- **Phase 3:** `python3 scripts/verify.py --scope all`.

## Rollback Steps
1. Revert the Phase 2–4 commits to restore the prior `.github/workflows/pr-governance.yml`.
2. Re-run `python3 scripts/verify.py --scope all`.
