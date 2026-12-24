# Change Plan: Automated Copier Template Smoke Test (`.github/workflows/template-test.yml`)

## Goal
Add a template-only GitHub Actions workflow (`.github/workflows/template-test.yml`, already excluded from downstream repos in `copier.yaml`) and a higher-scope Copier E2E test suite (`tests/integration/test_copier_template_e2e.py`) that exercise real `copier copy` and `copier update` operations on every PR and push to `main` in `agent-harness`.

## Phased Delivery Plan for This Vertical Slice

### Phase 1 — Preamble PR (This PR — Draft)
- `specs/changes/copier-template-smoke-test.md` (add — this single slice plan covering all 4 phases; realizes ADR-0002's existing `_exclude` placeholder `.github/workflows/template-test.yml`)
- **Gate:** Requires user approval/merge before Phase 2 starts.

### Phase 2 — Implementation + File/Function-Scoped Tests PR (Gated on Phase 1)
- `.github/workflows/template-test.yml` (add — template-only workflow with `permissions: contents: read` that installs `copier>=9.0.0` + `pytest`, verifies `copier --version`, and runs `tests/integration/test_copier_template_e2e.py` once present)
- `tests/test_harness_contract.py` (edit — add co-located unit test verifying `.github/workflows/template-test.yml` exists, enforces `contents: read`, installs `copier`, and remains excluded in `copier.yaml`)
- **Gate:** Requires user approval/merge before Phase 3 starts.

### Phase 3 — Higher-Scope Tests PR (Gated on Phase 2)
- `tests/integration/test_copier_template_e2e.py` (add — real Copier v9 E2E smoke tests covering:
  1. `copier copy` with `include_terraform=true`: verifies `.copier-answers.yml`, preserved `CLAUDE.md`/`GEMINI.md` symlinks, ADR-0001-only `docs/adr/INDEX.md`, rendered `docs/SECURITY_CONTROLS.md`, included `skills/terraform-guardrails/`, `.gitignore`, `.github/pull_request_template.md`, `.github/workflows/higher-scope-tests.yml`, excluded template-only paths (`copier.yaml`, `template-test.yml`, `specs/changes/`, `specs/capabilities/`, `tests/`, `ADR-0002+`), and passing `python3 scripts/verify.py` inside the generated repo.
  2. `copier copy` with `include_terraform=false`: verifies `skills/terraform-guardrails/` is excluded and `python3 scripts/verify.py` passes.
  3. `copier update` from a previous Git tag to `HEAD` with customized `_skip_if_exists` files (`.gitignore`, `README.md`, `docs/adr/INDEX.md`, `docs/SECURITY_CONTROLS.md`, `.github/workflows/higher-scope-tests.yml`): verifies customizations are preserved, symlinks stay intact, and `python3 scripts/verify.py` passes.
  4. Skips cleanly via `pytest.mark.skipif` when `copier` is absent in offline local sandboxes, while `.github/workflows/template-test.yml` guarantees `copier` is installed and requires non-zero collected/executed tests in CI.)
- **Gate:** Requires user approval/merge before Phase 4 starts.

### Phase 4 — Contracts & Living Baseline PR (Gated on Phases 1–3)
- `specs/capabilities/agent-harness.md` (edit — document `.github/workflows/template-test.yml` and Copier E2E smoke test inventory)
- `docs/SECURITY_CONTROLS.md` (edit — reference template smoke-test verification for Copier exclusion/symlink integrity)
- `README.md` (edit — list `.github/workflows/template-test.yml` as template-only in structure tree)

## Invariants
1. `.github/workflows/template-test.yml` stays listed in `copier.yaml` `_exclude` so downstream repositories never inherit it.
2. `.github/workflows/template-test.yml` uses least-privilege `permissions: contents: read` and runs only on `agent-harness` PRs / pushes to `main`.
3. Existing offline runs (`python3 scripts/verify.py` and `python3 scripts/verify.py --scope integration` without `copier` installed) remain green.
4. No hardcoded credentials, secrets, or personal identity are introduced (Rules 4 & 6).

## Rollback Steps
1. Close the active draft PR without merging, or revert the merged commit(s) on `main` via `git revert <commit-sha>`.
2. Re-run `python3 scripts/verify.py --scope all` to confirm baseline state.
