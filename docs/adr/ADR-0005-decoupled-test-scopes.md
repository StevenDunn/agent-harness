# ADR-0005: Decoupled Test Scopes in `scripts/verify.py` & Independent CI Cadence

- **Status:** Accepted
- **Date:** 2026-12-23
- **Deciders:** Platform Engineering

## Context
Following ADR-0004, `AGENTS.md` Rule 8 separates tightly coupled file-/function-scoped tests (PR 2, which must always run in the same CI/CD workflow as the files they cover) from higher-scope integration, security, and E2E tests (PR 3, which are decoupled from individual files and may run on an independent CI/CD cadence as a project matures). However, `scripts/verify.py` currently invokes bare `pytest -q`, causing slower integration, security, and E2E suites under `tests/` to execute on every local file edit (`PostToolUse` hook) and unconditionally inside `.github/workflows/verify.yml`.

## Decision
1. **Conventions for Decoupled Higher-Scope Test Directories:**
   - Standardize higher-scope test suites under `tests/integration/`, `tests/e2e/`, and `tests/security/`.
   - Keep tightly coupled unit and file-/function-scoped tests elsewhere under `tests/` (e.g., `tests/test_*.py` or `tests/unit/`).
2. **Scoped Execution Modes in `scripts/verify.py`:**
   - Add a `--scope {unit,integration,all}` CLI option defaulting to `unit`:
     - `--scope unit` (default): runs all fast deterministic gates (secret scan, JSON config validation, Dockerfile static hardening, ADR index check, Semgrep, Trivy config, Terraform fmt/validate/TFLint/Checkov) plus `pytest -q` ignoring existing decoupled directories (`tests/integration`, `tests/e2e`, `tests/security`). Logs an explicit `[skip]` notice when decoupled directories are present.
     - `--scope integration`: runs only higher-scope `pytest -q` suites discovered under `tests/integration/`, `tests/e2e/`, and `tests/security/` (skipping cleanly if none exist).
     - `--scope all`: runs all `--scope unit` deterministic gates plus all higher-scope suites.
3. **Separate Higher-Scope CI Workflow (`.github/workflows/higher-scope-tests.yml`):**
   - Keep `.github/workflows/verify.yml` focused on always-on file-/function-scoped verification (`python3 scripts/verify.py`).
   - Ship `.github/workflows/higher-scope-tests.yml` running `python3 scripts/verify.py --scope integration` with its own workflow triggers (`pull_request`, `push` to `main`, `workflow_dispatch`, plus a commented `schedule:` example) and add it to `_skip_if_exists` in `copier.yaml` so downstream projects can independently adjust its cadence without `copier update` conflicts.

## Consequences
- **Positive:** Local `PostToolUse` hooks and `.github/workflows/verify.yml` remain fast and strictly coupled to file-/function-scoped checks; downstream teams can adjust integration/security/E2E CI triggers (per-PR, merge queue, nightly, or pre-release) in a single dedicated workflow file; backwards-compatible with existing repositories.
- **Negative:** Adds a second workflow file (`.github/workflows/higher-scope-tests.yml`) and relies on directory naming (`tests/integration/`, `tests/e2e/`, `tests/security/`) for scope separation.
- **Alternatives Rejected:**
  - *Keep bare `pytest -q` for everything:* Forces slow integration/container/live-cloud tests into every local file edit hook and prevents tuning higher-scope cadence independently.
  - *Require custom `pytest.ini` markers in every repo:* Adds extra boilerplate config files and fails if a test author forgets a decorator, whereas directory conventions work with zero configuration.
