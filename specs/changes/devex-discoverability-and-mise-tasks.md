# Change Plan: DevEx Discoverability, `mise` Helper Tasks & Copier Smoke Parity

## Goal & Motivation
Because the six DevEx improvements (`README.md.jinja`, `verify.py --doctor`, `scripts/scaffold.py`, `check_pr_governance.py --git-diff-base`, per-gate timing/fix hints, and `README.md` `.harness.toml` guide) were delivered in parallel vertical slices, three small cross-slice discoverability gaps remained in the follow-up DevEx audit:

1. **Downstream & Root README Discoverability:** `README.md.jinja` and `README.md` do not yet surface `mise run doctor`, `scripts/scaffold.py`, or local PR governance pre-flight (`--git-diff-base`), and `README.md` omits `README.md.jinja` and `scripts/scaffold.py` from its repository tree.
2. **`mise` Task Ergonomics:** `mise.toml` and `mise.toml.jinja` expose `verify*`, `setup-hooks`, and `doctor`, but lack convenience tasks (`new-slice`, `new-adr`, `check-pr`) so `mise tasks` lists the complete daily developer workflow in one place.
3. **Copier Smoke Parity:** `tests/integration/test_copier_template_e2e.py` does not yet assert that `scripts/scaffold.py` is copied into generated downstream repositories.

This follow-up polish slice wires all three cleanly together before cutting `v0.11.0`.

## Target Files Across Phases
- **Phase 1 (Preamble):**
  - `specs/changes/devex-discoverability-and-mise-tasks.md`
- **Phase 2 (Implementation + Unit Tests):**
  - `mise.toml` & `mise.toml.jinja` (add `[tasks.new-slice]`, `[tasks.new-adr]`, and `[tasks.check-pr]`)
  - `README.md.jinja` (add `mise run doctor` to Quickstart and a 3-bullet Daily DevEx Helpers section)
  - `README.md` (add `README.md.jinja` and `scripts/scaffold.py` to tree; add `mise run doctor`, `new-slice`, `new-adr`, and `check-pr` to `mise` commands)
  - `tests/test_toolchain.py` & `tests/test_readme_jinja.py` (unit tests asserting `new-slice`, `new-adr`, `check-pr` tasks in `mise.toml`/`mise.toml.jinja` and DevEx command discoverability in `README.md.jinja`)
- **Phase 3 (Higher-Scope E2E Tests):**
  - `tests/integration/test_copier_template_e2e.py` (assert `scripts/scaffold.py` is copied and executable in generated repos, and `mise.toml` includes the new tasks)
- **Phase 4 (Contracts & Living Baseline):**
  - `specs/capabilities/ci-and-toolchains.md` (add `new-slice`, `new-adr`, `check-pr` to `mise.toml` tasks list)
  - Archive `specs/changes/devex-discoverability-and-mise-tasks.md` → `specs/changes/archive/devex-discoverability-and-mise-tasks.md`

## Invariants
1. **Parity Between `mise.toml` and `mise.toml.jinja`:** Both define identical `[tasks.*]` entries.
2. **Zero Template Leakage:** `README.md.jinja` continues to exclude template-internal references (`fleet-sync.yml`, `template-test.yml`, `copier.yaml`).
3. **Portability (Rule 6):** Zero hardcoded usernames, org names, or account IDs.

## Verification Strategy
- **Phase 2:** `pytest -q tests/test_toolchain.py tests/test_readme_jinja.py` and `python3 scripts/verify.py`.
- **Phase 3:** `python3 scripts/verify.py --scope all` and CI `template-test.yml`.

## Rollback Steps
1. Revert Phase 2–4 commits to restore the prior `mise.toml`, `README.md.jinja`, and `README.md`.
2. Re-run `python3 scripts/verify.py --scope all`.
