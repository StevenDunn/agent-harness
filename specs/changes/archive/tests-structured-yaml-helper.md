# Change Plan: Structured PyYAML Workflow Parser Helper in `tests/`

## Goal & Motivation
Contract tests in `tests/test_supply_chain.py` and `tests/test_ci_hygiene.py` currently validate GitHub Actions workflows (`.github/workflows/*.yml` and `terraform.yml.jinja`) using regexes and line-indentation heuristics. While functional, regex-based YAML inspection is brittle against valid YAML formatting variations (key ordering, comments, multi-line strings, or flow-style lists). Introducing a test-only `PyYAML` (`yaml.safe_load`) helper in `tests/_yaml_helpers.py`—pinned cleanly in CI (`pyyaml==6.0.2`) without touching the stdlib-only `scripts/*.py` control plane—replaces fragile indentation heuristics with structured dictionary assertions over parsed workflow jobs and steps.

## Target Files Across Phases
- **Phase 1 (Preamble):**
  - `specs/changes/tests-structured-yaml-helper.md`
- **Phase 2 (Implementation + Unit Tests):**
  - `.github/workflows/verify.yml` (pin `pyyaml==6.0.2` alongside `pytest==9.2.0` in `Install Pytest and App Dependencies`)
  - `.github/workflows/higher-scope-tests.yml` (pin `pyyaml==6.0.2` alongside `pytest==9.2.0`)
  - `tests/_yaml_helpers.py` (new test-only helper exposing `load_workflow_yaml(path)` supporting both `.yml` and `.yml.jinja` via Jinja tag stripping + `yaml.safe_load`, plus `iter_workflow_steps(data)`)
  - `tests/test_supply_chain.py` (migrate `actions/checkout` `persist-credentials: false` and 40-char SHA pinning assertions to structured `load_workflow_yaml()` + `iter_workflow_steps()`)
  - `tests/test_ci_hygiene.py` (migrate `timeout-minutes: 10` and `concurrency.cancel-in-progress` assertions to structured `load_workflow_yaml()`)
- **Phase 3 (Higher-Scope E2E Tests):**
  - `tests/integration/test_ci_hygiene_e2e.py` (use `load_workflow_yaml()` to verify structured workflow hygiene invariants across downstream-propagated workflows)
- **Phase 4 (Contracts & Living Baseline):**
  - `specs/capabilities/` (update CI/toolchains capability doc & test inventory)
  - Archive `specs/changes/tests-structured-yaml-helper.md` → `specs/changes/archive/tests-structured-yaml-helper.md`

## Invariants
1. **Test-Only Dependency (`ADR-0015`):** `pyyaml` is imported ONLY inside `tests/`, never in `scripts/*.py`.
2. **Exact Pinning (`AH-SEC-13`):** `pyyaml==6.0.2` is exact-pinned in `.github/workflows/verify.yml` and `.github/workflows/higher-scope-tests.yml` (verified by `test_ci_pip_tool_installs_are_exact_pinned`).
3. **Safe Parsing:** All YAML loading uses `yaml.safe_load` (never `yaml.load`).

## Verification Strategy
- **Phase 2:** `pytest -q tests/test_supply_chain.py tests/test_ci_hygiene.py` and `python3 scripts/verify.py`.
- **Phase 3:** `python3 scripts/verify.py --scope all`.

## Rollback Steps
1. Revert the Phase 2–4 commits to restore regex-based workflow assertions and remove `pyyaml==6.0.2` from CI.
2. Re-run `python3 scripts/verify.py --scope all`.
