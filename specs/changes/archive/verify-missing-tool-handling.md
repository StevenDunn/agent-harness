# Change Plan: Graceful Missing-Tool Handling in `scripts/verify.py` (Fail-Closed in CI)

## Goal
Prevent `scripts/verify.py` from crashing with an unhandled Python `FileNotFoundError` traceback when an optional toolchain CLI (`terraform`, `checkov`, `semgrep`, `trivy`, `tflint`, `pytest`) is absent from local `PATH`, while remaining strictly fail-closed in CI (`GITHUB_ACTIONS=true`) so a broken workflow installation step can never silently skip a security or IaC gate.

## Phased Delivery Plan for This Vertical Slice

### Phase 1 — Preamble PR (This PR — Draft)
- `specs/changes/verify-missing-tool-handling.md` (add — this single slice plan covering all 4 phases; refines `docs/adr/ADR-0001-harness.md` & `docs/adr/ADR-0009-fast-hook-verification-scope.md`)
- **Gate:** Requires user approval/merge before Phase 2 starts.

### Phase 2 — Implementation + File/Function-Scoped Tests PR (Gated on Phase 1)
- `scripts/verify.py` (edit — add `is_ci()` helper checking `os.environ.get("GITHUB_ACTIONS", "").lower() == "true"`; handle `FileNotFoundError` cleanly inside `run_cmd()` with `[FAIL]` + `::error::`; guard optional external tool gates (`terraform`, `checkov`, `semgrep`, `trivy`, `tflint`) via a shared helper that prints `[skip] <Tool>: <binary> not found on PATH (enforced in CI)` locally and fails closed in CI when `GITHUB_ACTIONS=true`)
- `tests/test_harness_contract.py` (edit — add unit tests verifying `run_cmd` handles missing binaries without raising `FileNotFoundError` and `is_ci()` / optional tool guard skips locally while failing closed under `GITHUB_ACTIONS=true`)
- **Gate:** Requires user approval/merge before Phase 3 starts.

### Phase 3 — Higher-Scope Tests PR (Gated on Phase 2)
- `tests/integration/test_verify_e2e.py` (edit — add black-box subprocess E2E test with `infra/envs/dev/main.tf` and a `PATH` lacking `terraform`/`checkov`: assert `scripts/verify.py` exits `0` locally with `[skip]` notices and zero Python tracebacks, and exits `1` fail-closed with `[FAIL]` / `::error::` when `GITHUB_ACTIONS=true`)
- **Gate:** Requires user approval/merge before Phase 4 starts.

### Phase 4 — Contracts & Living Baseline PR (Gated on Phases 1–3)
- `specs/capabilities/agent-harness.md` & `docs/SECURITY_CONTROLS.md` (edit — document clean local missing-tool skips with strict fail-closed enforcement under `GITHUB_ACTIONS=true`, and update test counts)
- `specs/changes/verify-missing-tool-handling.md` → `specs/changes/archive/verify-missing-tool-handling.md` (move — archive completed plan)

## Invariants
1. `scripts/verify.py` never emits an unhandled `FileNotFoundError` traceback for any missing CLI binary.
2. Under `GITHUB_ACTIONS=true`, missing required toolchain binaries for detected repo surfaces (`infra/`, `Dockerfile`, `app/`/`src/`, `tests/`) always fail closed with exit code `1` and a `::error::` annotation.
3. Locally (`GITHUB_ACTIONS != "true"`), missing optional CLIs print an explicit `[skip]` notice rather than crashing, while all available gates still run fail-closed.
4. `python3 scripts/verify.py --scope all` exits `0` at every phase.

## Rollback Steps
1. Close the active draft PR without merging, or revert the merged commit(s) on `main` via `git revert <commit-sha>`.
2. Re-run `python3 scripts/verify.py --scope all` to confirm baseline state.
