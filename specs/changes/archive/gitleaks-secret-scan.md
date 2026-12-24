# Change Plan: Gitleaks Secret Scanning in `scripts/verify.py` & CI

## Goal
Close the secret-detection gap beyond the built-in zero-dependency regex patterns (`scan_secrets`) by integrating `gitleaks` (`gitleaks dir --no-banner --redact --exit-code 1 .`) into `scripts/verify.py` (with graceful local `[skip]` when absent on `PATH`, matching `semgrep` and `trivy`) and always installing pinned Gitleaks `v8.30.1` in `.github/workflows/verify.yml` so CI enforces broad secret scanning (PEM private keys, SaaS tokens, DB credentials, high-entropy secrets) fail-closed on every repository.

## Phased Delivery Plan for This Vertical Slice

### Phase 1 — Preamble PR (This PR — Draft)
- `specs/changes/gitleaks-secret-scan.md` (add — this single slice plan covering all 4 phases; extends ADR-0001/ADR-0003's optional-local / CI-enforced gate pattern)
- **Gate:** Requires user approval/merge before Phase 2 starts.

### Phase 2 — Implementation + File/Function-Scoped Tests PR (Gated on Phase 1)
- `scripts/verify.py` (edit — add `Gitleaks Secret Scan` gate in `--scope unit` / `--scope all` invoking `gitleaks dir --no-banner --redact --exit-code 1 .` when `gitleaks` is on `PATH`, or printing `[skip] Gitleaks Secret Scan: gitleaks binary not found on PATH (enforced in CI)`)
- `.github/workflows/verify.yml` (edit — install pinned Gitleaks `v8.30.1` from official GitHub Release tarball `gitleaks_8.30.1_linux_x64.tar.gz` before running `python3 scripts/verify.py`)
- `tests/test_harness_contract.py` (edit — add co-located unit tests verifying pinned Gitleaks installation in `.github/workflows/verify.yml` and `gitleaks` gate configuration in `scripts/verify.py`)
- **Gate:** Requires user approval/merge before Phase 3 starts.

### Phase 3 — Higher-Scope Tests PR (Gated on Phase 2)
- `tests/integration/test_verify_e2e.py` (edit — add black-box subprocess E2E tests verifying:
  1. `scripts/verify.py` invokes `gitleaks dir --no-banner --redact --exit-code 1 .` and passes on exit `0` / fails closed with `Gate failed: Gitleaks Secret Scan` on exit `1` using a PATH-injected stub executable.
  2. `scripts/verify.py` prints `[skip] Gitleaks Secret Scan` and passes when `gitleaks` is absent from `PATH`.)
- **Gate:** Requires user approval/merge before Phase 4 starts.

### Phase 4 — Contracts & Living Baseline PR (Gated on Phases 1–3)
- `specs/capabilities/agent-harness.md` (edit — document Gitleaks secret scanning gate and updated test inventory)
- `docs/SECURITY_CONTROLS.md` (edit — update `AH-SEC-01` to include Gitleaks)
- `docs/SECURITY_CONTROLS.md.jinja` (edit — update `BASE-01` to include Gitleaks)
- `README.md` (edit — include Gitleaks under Fail-Closed Gates)

## Invariants
1. Built-in `scan_secrets()` continues to run first with zero external dependencies so offline environments always catch AWS keys and GitHub PATs immediately.
2. `--redact` is always passed to `gitleaks` so accidentally committed secrets are never printed in plaintext to CI logs.
3. Local offline runs without `gitleaks` installed remain green (`[skip]`), while CI (`verify.yml`) always installs pinned `v8.30.1` and enforces fail-closed scanning.
4. No hardcoded credentials, secrets, or personal identity are introduced (Rules 4 & 6).
5. `python3 scripts/verify.py --scope all` exits `0` at every phase.

## Rollback Steps
1. Close the active draft PR without merging, or revert the merged commit(s) on `main` via `git revert <commit-sha>`.
2. Re-run `python3 scripts/verify.py --scope all` to confirm baseline state.
