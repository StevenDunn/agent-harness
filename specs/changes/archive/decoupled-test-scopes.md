# Change Plan: Decoupled Test Scopes in `scripts/verify.py` & CI

## Goal
Align `scripts/verify.py` and GitHub Actions CI with Rule 8's distinction between tightly coupled file-/function-scoped tests (which must always execute alongside the files they cover on every edit and PR) and higher-scope tests (`tests/integration/`, `tests/e2e/`, `tests/security/`) whose CI execution cadence can be tuned independently as a project evolves.

## Phased Delivery Plan for This Vertical Slice

### Phase 1 — Preamble PR (This PR — Draft)
- `specs/changes/decoupled-test-scopes.md` (add — this single slice plan covering Phases 1–4)
- `docs/adr/ADR-0005-decoupled-test-scopes.md` (add — architectural decision record)
- `docs/adr/INDEX.md` (edit — append ADR-0005)
- **Gate:** Requires user approval/merge before Phase 2 starts.

### Phase 2 — Implementation + File/Function-Scoped Tests PR (Gated on Phase 1)
- `scripts/verify.py` (edit — add `--scope {unit,integration,all}` CLI flag defaulting to `unit`; define `DECOUPLED_TEST_DIRS = ("integration", "e2e", "security")`; `--scope unit` runs all file-/function-scoped gates and ignores decoupled test directories when invoking `pytest`; `--scope integration` runs only higher-scope suites under decoupled directories; `--scope all` runs both)
- `.github/workflows/higher-scope-tests.yml` (add — dedicated workflow running `python3 scripts/verify.py --scope integration` with independently customizable triggers/schedule)
- `copier.yaml` (edit — add `.github/workflows/higher-scope-tests.yml` to `_skip_if_exists` so downstream repos can tune higher-scope CI triggers without `copier update` overwriting them)
- `tests/test_harness_contract.py` (edit — add co-located unit tests covering `discover_unit_tests`, `discover_higher_scope_tests`, `--scope` CLI parsing, workflow presence, and `copier.yaml` protection)
- **Gate:** Requires user approval/merge before Phase 3 starts.

### Phase 3 — Higher-Scope Tests PR (Gated on Phase 2)
- `tests/integration/test_verify_e2e.py` (edit — add black-box subprocess E2E tests verifying `--scope unit` ignores `tests/integration/`, `tests/e2e/`, `tests/security/`, `--scope integration` runs only decoupled suites and fails closed on failures, and `--scope all` executes both unit and higher-scope suites)
- **Gate:** Requires user approval/merge before Phase 4 starts.

### Phase 4 — Contracts & Living Baseline PR (Gated on Phases 1–3)
- `AGENTS.md` (edit — document `python3 scripts/verify.py --scope integration` and `--scope all` under `## Commands`)
- `specs/capabilities/agent-harness.md` (edit — update verification gate & independent CI cadence baseline)
- `docs/SECURITY_CONTROLS.md` (edit — update `AH-SEC-01`–`AH-SEC-08` verification cadence notes)
- `README.md` (edit — document test directory conventions, `--scope` modes, and `.github/workflows/higher-scope-tests.yml`)

## Invariants
1. Default `python3 scripts/verify.py` remains backwards-compatible (`--scope unit`), fast for `PostToolUse` hooks, and fail-closed.
2. Repositories without `tests/integration/`, `tests/e2e/`, or `tests/security/` see identical behavior to before.
3. Higher-scope test directories are never silently skipped: `--scope unit` prints an explicit `[skip]` notice pointing to `--scope integration` / `--scope all`, and `--scope integration` exits `0` with `[skip]` when no higher-scope tests exist yet.
4. Accepted ADRs (`ADR-0001`–`ADR-0004`) remain untouched; `ADR-0005` is excluded from downstream repos by `copier.yaml`.
5. No hardcoded credentials, secrets, or personal identity are introduced (Rules 4 & 6).
6. `python3 scripts/verify.py` (and `--scope all`) exits `0` at every phase.

## Rollback Steps
1. Close the active draft PR without merging, or revert the merged phase commit(s) on `main` via `git revert <commit-sha>`.
2. Re-run `python3 scripts/verify.py` to confirm baseline state.
