# Change Plan: Local PR Governance Pre-Flight (`--git-diff-base` & `--phase`)

## Goal & Motivation
Developers currently discover PR governance violations—such as modifying a `tests/integration/` file in a Phase 2 branch, editing a runtime file in a Phase 4 branch, or tripping a Rule 6 portability term—only *after* pushing and opening a pull request on GitHub. Although `scripts/check_pr_governance.py` already runs locally, its CLI requires manually passing `--body-file` and repeating `--changed-file` flags, making local pre-flight checks impractical.

This slice adds `--git-diff-base <ref>` (auto-collecting changed files from `git diff --name-only <ref>...HEAD`) and `--phase {1,2,3,4}` (validating phase-to-path boundaries and optional Rule 6 portability without needing a full PR body file yet) to `scripts/check_pr_governance.py`, enabling sub-second local pre-flight governance checks before pushing.

## Target Files Across Phases
- **Phase 1 (Preamble):**
  - `specs/changes/pr-governance-local-preflight.md`
- **Phase 2 (Implementation + Unit Tests):**
  - `scripts/check_pr_governance.py` (add `--git-diff-base <ref>` helper using `git diff --name-only <ref>...HEAD` + `--phase {1,2,3,4}` local pre-flight mode that validates phase-to-path boundaries and Rule 6 portability without weakening CI PR-body validation when `--phase` is omitted)
  - `tests/test_pr_governance.py` (unit tests for `--phase` local pre-flight mode and `discover_changed_files_from_git()` helper)
- **Phase 3 (Higher-Scope E2E Tests):**
  - `tests/integration/test_pr_governance_e2e.py` (black-box subprocess E2E test running `scripts/check_pr_governance.py --git-diff-base main --phase 2` on a real temporary Git repo with both valid Phase 2 files and a disallowed `tests/integration/` file)
- **Phase 4 (Contracts & Living Baseline):**
  - `specs/capabilities/pr-governance.md` (document local pre-flight CLI flags & updated test counts)
  - Archive `specs/changes/pr-governance-local-preflight.md` → `specs/changes/archive/pr-governance-local-preflight.md`

## Invariants
1. **Zero CI Weakening:** When `--phase` is not passed (including `.github/workflows/pr-governance.yml`), full PR body, Phase 1 `## Why / Motivation`, Rule 7 label authorization, and `--verify-gating-pr` checks remain 100% unchanged.
2. **Single-File Standalone (`ADR-0015`):** `scripts/check_pr_governance.py` remains strictly single-file Python 3.12 stdlib-only.
3. **Fail-Closed Git Diff:** If `--git-diff-base` fails (e.g., invalid Git ref), exit non-zero with a clear diagnostic.

## Verification Strategy
- **Phase 2:** `pytest -q tests/test_pr_governance.py tests/test_stdlib_only_scripts.py` and `python3 scripts/verify.py`.
- **Phase 3:** `python3 scripts/verify.py --scope all`.

## Rollback Steps
1. Revert Phase 2–4 commits to remove `--git-diff-base` and `--phase` flags.
2. Re-run `python3 scripts/verify.py --scope all`.
