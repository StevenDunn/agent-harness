# Change Plan: Per-Gate Timing, Summary & Actionable Fix Hints in `scripts/verify.py`

## Goal & Motivation
When `scripts/verify.py` runs today, it prints `[gate] <name>: <cmd>` and a final `[PASS] All deterministic gates succeeded.` without showing how long each gate took or how to quickly fix common failures. As a result, when a developer's `--scope hook` or `--scope unit` feels slow, they cannot see which gate is the bottleneck, and newcomers hitting a `Ruff Python Lint`, `Terraform Format`, or `Dockerfile hardening` failure have to look up the remediation command manually.

This slice adds per-gate wall-clock timing (`[PASS] <name> (0.14s)`), a concise elapsed-time summary (`[PASS] All deterministic gates succeeded (N gates in 1.23s).`), and actionable one-line `Hint:` messages on common static-check and CLI-gate failures—while preserving every existing `[FAIL]` and `[PASS] All deterministic gates succeeded` diagnostic string for full backwards compatibility.

## Target Files Across Phases
- **Phase 1 (Preamble):**
  - `specs/changes/verify-timing-and-fix-hints.md`
- **Phase 2 (Implementation + Unit Tests):**
  - `scripts/verify.py` (add optional `hint: str | None = None` to `StaticCheck` and a `GATE_FIX_HINTS` lookup for CLI gates in `run_gates()`, print per-gate elapsed seconds via `time.monotonic()`, and emit actionable `Hint:` lines on failure while keeping existing `[FAIL]`/`[PASS]` prefixes intact)
  - `tests/test_verify_timing_hints.py` (unit tests verifying `StaticCheck.hint` emission, `GATE_FIX_HINTS` emission on failing Ruff/Terraform Format gates, and per-gate timing output)
- **Phase 3 (Higher-Scope E2E Tests):**
  - `tests/integration/test_verify_e2e.py` (black-box subprocess E2E test verifying `scripts/verify.py --scope hook` prints per-gate timing on success and an actionable `Hint:` on Dockerfile/Ruff failure)
- **Phase 4 (Contracts & Living Baseline):**
  - `specs/capabilities/verification-gate.md` (document per-gate timing, summary, fix hints, and updated test counts)
  - Archive `specs/changes/verify-timing-and-fix-hints.md` → `specs/changes/archive/verify-timing-and-fix-hints.md`

## Invariants
1. **Backwards-Compatible Output:** Existing `[FAIL] <label>:`, `[FAIL] Gate failed: <name>`, `[skip] ...`, and `[PASS] All deterministic gates succeeded.` strings remain matched by all existing unit and E2E tests.
2. **Stdlib-Only (`ADR-0015`):** Uses only Python 3.12 stdlib (`time.monotonic`).
3. **Serialized with DevEx 2 (`verify-doctor-diagnostics`):** Phase 2 branches after `verify-doctor-diagnostics` merges to avoid conflicts in `scripts/verify.py`.

## Verification Strategy
- **Phase 2:** `pytest -q tests/test_verify_timing_hints.py tests/test_verify_registry.py` and `python3 scripts/verify.py`.
- **Phase 3:** `python3 scripts/verify.py --scope all`.

## Rollback Steps
1. Revert Phase 2–4 commits to restore the prior `run_gates()` and `StaticCheck` output.
2. Re-run `python3 scripts/verify.py --scope all`.
