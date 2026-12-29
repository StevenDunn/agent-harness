# Change Plan: Static Check Registry & Aggregated Diagnostics in `scripts/verify.py`

## Goal & Motivation
In `scripts/verify.py`, offline static checks (`scan_secrets`, `validate_json_configs`, `validate_toml_configs`, `validate_dockerfile`, `validate_terraform_lockfiles`, `validate_terraform_finops`) are currently hand-wired in `main()` as sequential early-exit `if errors: return 1` blocks. When a repository has multiple static violations (e.g., both malformed JSON and a Dockerfile issue, or both a lockfile violation and a FinOps violation), `verify.py` aborts on the first check and hides the remaining failures—forcing extra agent/CI round-trips. In addition, GitHub Actions `::error::` annotations are emitted inconsistently across static checks. This slice introduces a declarative `StaticCheck` registry and an aggregated `run_static_checks()` runner so all applicable static checks execute and report every failure in a single pass with consistent `::error::` annotations.

## Target Files Across Phases
- **Phase 1 (Preamble):**
  - `specs/changes/verify-static-check-registry.md`
- **Phase 2 (Implementation + Unit Tests):**
  - `scripts/verify.py` (introduce `StaticCheck` dataclass/namedtuple, `STATIC_CHECKS` registry for `hook`/`unit` tiers, and `run_static_checks(checks)` runner that aggregates all failures and emits uniform `::error title=Verification Gate Failed::` annotations when `GITHUB_ACTIONS=true`, while preserving exact existing `[FAIL] <Check Label>:` header formats for backwards compatibility)
  - `tests/test_verify_registry.py` (unit tests verifying `run_static_checks()` aggregates failures across multiple checks in one pass, emits GHA `::error::` annotations consistently, and respects scope filtering)
- **Phase 3 (Higher-Scope E2E Tests):**
  - `tests/integration/test_verify_e2e.py` (black-box subprocess E2E test verifying `scripts/verify.py --scope hook` reports both a JSON error and a Dockerfile error in the same invocation without early-exiting on the first)
- **Phase 4 (Contracts & Living Baseline):**
  - `specs/capabilities/` (update verification-gate capability doc & test inventory)
  - Archive `specs/changes/verify-static-check-registry.md` → `specs/changes/archive/verify-static-check-registry.md`

## Invariants
1. **Aggregated Reporting:** When multiple static checks fail in the same tier (e.g., secret scan + JSON + TOML + Dockerfile, or Terraform lockfile + Terraform FinOps), `scripts/verify.py` reports **all** of them before returning exit code `1`.
2. **Consistent CI Annotations:** Every failing static check emits `::error title=Verification Gate Failed::<label>` when `GITHUB_ACTIONS=true`.
3. **Backwards-Compatible Diagnostics:** Existing `[FAIL] Secret scan failed:`, `[FAIL] JSON config validation failed:`, `[FAIL] TOML config validation failed:`, `[FAIL] Dockerfile hardening validation failed:`, `[FAIL] Terraform lockfile validation failed:`, and `[FAIL] Terraform FinOps static validation failed:` headers remain unchanged.
4. **Stdlib-Only (`ADR-0015`):** Uses only Python 3.12 stdlib (`dataclasses`, `typing`).

## Verification Strategy
- **Phase 2:** `pytest -q tests/test_verify_registry.py` and `python3 scripts/verify.py`.
- **Phase 3:** `python3 scripts/verify.py --scope all`.

## Rollback Steps
1. Revert the Phase 2–4 commits to restore the prior sequential `if errors: return 1` blocks in `scripts/verify.py`.
2. Re-run `python3 scripts/verify.py --scope all`.
