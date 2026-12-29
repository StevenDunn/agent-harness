# Change Plan: QA CI Copier Marker Enforcement, Strict Tools, and Pytest Config

## Goal & Motivation
A QA audit of `v0.11.0` surfaced three high/medium CI and test-harness reliability gaps:
1. Four Copier E2E tests (`test_finops_skill_e2e.py`, `test_infracost_workflow_e2e.py`, `test_state_resilience_skill_e2e.py`, and `test_terraform_workflow_env_e2e.py`) silently fall back to reading raw source templates when `copier` is absent from `PATH`. Because `higher-scope-tests.yml` does not install `copier` and `template-test.yml` runs only `test_copier_template_e2e.py`, those four `copier copy` code paths never execute in CI.
2. `higher-scope-tests.yml` omits `VERIFY_STRICT_TOOLS: "true"`, allowing missing tools or `.harness.toml` extra-gate binaries to silently skip in CI, while `template-test.yml` retains a fail-open `if [ -f ... ] else echo "[skip]"` bootstrap guard.
3. The repository has no `pytest.ini` (`--strict-markers`, `--strict-config`), allowing typos in pytest markers to pass silently.

This slice registers a `copier` pytest marker in a template-only `pytest.ini` (excluded via `copier.yaml`), hardens `higher-scope-tests.yml` and `template-test.yml` to fail closed and run all `@pytest.mark.copier` E2E tests in CI, and replaces silent fallbacks with explicit `pytest.mark.skipif` markers.

## Target Files Across Phases
- **Phase 1 (Preamble):**
  - `specs/changes/qa-ci-copier-strict-gates.md`
- **Phase 2 (Implementation + Unit Tests):**
  - `pytest.ini`
  - `copier.yaml` (exclude `pytest.ini` from downstream repos)
  - `.github/workflows/higher-scope-tests.yml` (set `VERIFY_STRICT_TOOLS: "true"`)
  - `.github/workflows/template-test.yml` (remove fail-open skip guard, install `pyyaml==6.0.2`, run `pytest -v -m copier tests/integration/`)
  - `tests/test_pytest_config.py`
  - `tests/test_ci_hygiene.py`
- **Phase 3 (Higher-Scope E2E Tests):**
  - `tests/integration/test_copier_template_e2e.py` (add `@pytest.mark.copier` and assert `pytest.ini` does not leak)
  - `tests/integration/test_finops_skill_e2e.py` (mark `@pytest.mark.copier`, skip explicitly when `copier` absent)
  - `tests/integration/test_infracost_workflow_e2e.py` (mark `@pytest.mark.copier`, skip explicitly when `copier` absent)
  - `tests/integration/test_state_resilience_skill_e2e.py` (mark `@pytest.mark.copier`, skip explicitly when `copier` absent)
  - `tests/integration/test_terraform_workflow_env_e2e.py` (mark `@pytest.mark.copier`, skip explicitly when `copier` absent)
- **Phase 4 (Contracts & Living Baseline):**
  - `specs/capabilities/ci-and-toolchains.md`
  - Archive `specs/changes/qa-ci-copier-strict-gates.md` → `specs/changes/archive/qa-ci-copier-strict-gates.md`

## Invariants
1. `pytest.ini` enforces `--strict-markers --strict-config` and is excluded from downstream Copier repos via `copier.yaml`.
2. `higher-scope-tests.yml` always runs `scripts/verify.py --scope integration` with `VERIFY_STRICT_TOOLS: "true"`.
3. `template-test.yml` fails closed (no `if/else` skip guard) and executes every `@pytest.mark.copier` test under `tests/integration/`.
4. Zero Copier E2E tests silently report `PASSED` when `copier` is missing from `PATH`.

## Verification Strategy
- **Phase 2:** `python3 scripts/verify.py`
- **Phase 3:** `python3 scripts/verify.py --scope all` and CI `template-test` workflow execution

## Rollback Steps
1. Revert the Phase 2–4 commits.
2. Re-run `python3 scripts/verify.py --scope all`.
