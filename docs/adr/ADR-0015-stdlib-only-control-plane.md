# ADR-0015: Stdlib-Only Control Plane (`scripts/*.py`)

- **Status:** Accepted
- **Date:** 2026-12-29

## Context
Every repository generated from `agent-harness` runs control-plane Python scripts (`scripts/verify.py`, `scripts/check_pr_governance.py`, `scripts/check_command.py`, and template-only `scripts/fleet_sync.py`) inside latency-sensitive and bootstrap-sensitive environments:
- `PreToolUse` and `PostToolUse` agent hooks (`.gemini/hooks.json`, `.claude/settings.json`)
- Native Git hooks (`.githooks/pre-commit`, `.githooks/pre-push`)
- Minimal CI jobs like `.github/workflows/pr-governance.yml` (which intentionally run with zero `pip install` steps)

If any control-plane script imports a third-party Python package (e.g., `pyyaml`, `requests`, `pydantic`), local hooks and minimal CI workflows immediately fail with `ModuleNotFoundError` across every downstream repository that lacks a pre-warmed virtualenv.

## Decision
All Python scripts under `scripts/` MUST import exclusively from the Python 3.12 standard library (and internal stdlib-only helper modules under `scripts/` when appropriate, while keeping `scripts/check_pr_governance.py` strictly single-file self-contained so `.github/workflows/pr-governance.yml` can fetch and run it standalone from `base.ref`).

This invariant is enforced fail-closed by an AST-based unit test (`tests/test_stdlib_only_scripts.py`) that parses every `scripts/*.py` file and verifies every `import` / `from ... import` target belongs to `sys.stdlib_module_names` (or an explicitly allowed internal module under `scripts/`).

Third-party packages (such as `pytest`, `pyyaml`, `ruff`, `checkov`, `semgrep`, `copier`) remain permitted in `tests/`, application code (`app/`, `src/`), and pinned CI tool-install steps—never as runtime imports inside `scripts/*.py`.

## Consequences
- **Positive:** Local hooks (`PreToolUse`, `PostToolUse`, `.githooks/*`) and `pr-governance.yml` work out-of-the-box on any machine with Python 3.12 and zero dependency installation.
- **Negative / Trade-off:** Control-plane scripts must rely on stdlib modules (`tomllib`, `json`, `re`, `subprocess`, `argparse`, `pathlib`, `urllib`) rather than convenience third-party libraries.
