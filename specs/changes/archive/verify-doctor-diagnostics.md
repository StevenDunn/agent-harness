# Change Plan: Environment Readiness Diagnostics (`scripts/verify.py --doctor` & `mise run doctor`)

## Goal & Motivation
When a developer clones a repository built on `agent-harness`, they have no single command to verify whether their workstation is ready: whether `git config core.hooksPath` is set to `.githooks`, whether Python `>= 3.12` is active, whether `.harness.toml` parses cleanly, or which pinned tools from `mise.toml` (`ruff`, `gitleaks`, `trivy`, `terraform`, `tflint`, `checkov`, `gh`) are present vs. missing. Today, missing tools only appear as scattered `[skip]` lines mixed into verification output, and inactive `.githooks/` go completely unnoticed.

This slice adds `python3 scripts/verify.py --doctor` (and `[tasks.doctor]` in `mise.toml` / `mise.toml.jinja`) to print a clear, read-only workstation readiness checklist with exact copy-pasteable fix commands (`mise install`, `mise run setup-hooks`, etc.), exiting `0` when all core checks pass and `1` only on hard configuration/runtime errors (e.g., Python `< 3.12` or invalid `.harness.toml`).

## Target Files Across Phases
- **Phase 1 (Preamble):**
  - `specs/changes/verify-doctor-diagnostics.md`
- **Phase 2 (Implementation + Unit Tests):**
  - `scripts/verify.py` (add `--doctor` CLI flag and `run_doctor()` checking Python version, Git `core.hooksPath == .githooks`, `.harness.toml` validity, `docs/adr/INDEX.md`, and `mise.toml` tool availability on `PATH`, with actionable remediation hints)
  - `mise.toml` & `mise.toml.jinja` (add `[tasks.doctor]` running `python3 scripts/verify.py --doctor`)
  - `tests/test_verify_doctor.py` (unit tests for `run_doctor()` covering healthy env, missing Git hooks hint, missing optional tools, invalid `.harness.toml` failing closed, and `[tasks.doctor]` in `mise.toml` / `mise.toml.jinja`)
- **Phase 3 (Higher-Scope E2E Tests):**
  - `tests/integration/test_verify_doctor_e2e.py` (black-box subprocess E2E tests invoking `scripts/verify.py --doctor` on temp git repos with/without `core.hooksPath=.githooks` and with valid/invalid `.harness.toml`)
- **Phase 4 (Contracts & Living Baseline):**
  - `specs/capabilities/verification-gate.md` & `specs/capabilities/ci-and-toolchains.md` (document `--doctor` & `mise run doctor` + test inventory)
  - Archive `specs/changes/verify-doctor-diagnostics.md` → `specs/changes/archive/verify-doctor-diagnostics.md`

## Invariants
1. **Read-Only & Fast:** `--doctor` never mutates repository files or Git config; it inspects and prints remediation commands.
2. **Fail-Closed on Broken Config:** Invalid `.harness.toml` or malformed `mise.toml` causes `--doctor` to exit `1` with actionable diagnostics; missing optional CLI binaries print `[WARN]` + `mise install` hint without crashing.
3. **Stdlib-Only (`ADR-0015`):** Uses only Python 3.12 stdlib (`shutil`, `subprocess`, `sys`, `tomllib`).

## Verification Strategy
- **Phase 2:** `pytest -q tests/test_verify_doctor.py` and `python3 scripts/verify.py`.
- **Phase 3:** `python3 scripts/verify.py --scope all`.

## Rollback Steps
1. Revert Phase 2–4 commits to remove `--doctor` and `[tasks.doctor]`.
2. Re-run `python3 scripts/verify.py --scope all`.
