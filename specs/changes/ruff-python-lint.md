# Change Plan: Add Pinned Ruff Python Linting (`ruff.toml`, `scripts/verify.py`, `mise.toml`, CI)

## Goal
Close the Python static-linting gap in `agent-harness` so Python code (`scripts/`, `tests/`, `app/`, `src/`) gets fast, deterministic lint checks comparable to Terraform's `fmt` + `tflint` + `checkov` pipeline. Ship a portable starter `ruff.toml` (protected via `_skip_if_exists` in `copier.yaml`), pin `ruff = "0.17.8"` in `mise.toml` / `mise.toml.jinja` and `.github/workflows/verify.yml` in verified lockstep, validate `ruff.toml` syntax fail-closed in `scripts/verify.py`, and run `ruff check .` in both `--scope hook` (sub-second `PostToolUse`) and `--scope unit` (pre-commit & CI) with graceful local `[skip]` when `ruff` is not installed.

## Phased Delivery Plan for This Vertical Slice

### Phase 1 — Preamble PR (This PR — Draft)
- `specs/changes/ruff-python-lint.md` (add — this single slice plan covering all 4 phases; extends ADR-0001, ADR-0008, and ADR-0009)
- **Gate:** Requires user approval/merge before Phase 2 starts.

### Phase 2 — Implementation + File/Function-Scoped Tests PR (Gated on Phase 1)
- `ruff.toml` (add — starter Ruff config targeting Python 3.12 with `select = ["E", "F", "W", "UP", "B"]`, `ignore = ["E501"]`)
- `copier.yaml` (edit — add `ruff.toml` to `_skip_if_exists` so downstream projects can customize lint rules without `copier update` clobbering them)
- `mise.toml` & `mise.toml.jinja` (edit — pin `ruff = "0.17.8"` in `[tools]`)
- `.github/workflows/verify.yml` (edit — install pinned `ruff==0.17.8` so CI always runs Ruff fail-closed)
- `scripts/verify.py` (edit — add `Path("ruff.toml")` to `TOML_CONFIG_FILES`, and run `Ruff Python Lint` (`ruff check .`) in both `--scope hook` and `--scope unit` whenever `*.py` files exist and `ruff` is on `PATH`, logging an explicit `[skip]` when absent locally)
- `tests/test_toolchain.py` & `tests/test_harness_contract.py` (edit — verify `ruff.toml` TOML validity, CI/`mise.toml`/`mise.toml.jinja` version lockstep for `ruff`, `copier.yaml` `_skip_if_exists` protection, and `scripts/verify.py` Ruff gate configuration)
- **Gate:** Requires user approval/merge before Phase 3 starts.

### Phase 3 — Higher-Scope Tests PR (Gated on Phase 2)
- `tests/integration/test_verify_e2e.py` (edit — add black-box subprocess E2E tests verifying `Ruff Python Lint` executes in both `--scope hook` and `--scope unit`, fails closed on Python lint errors, and skips gracefully when `ruff` is absent from `PATH`, plus fails closed on malformed `ruff.toml`)
- `tests/integration/test_copier_template_e2e.py` (edit — assert `ruff.toml` is copied to generated downstream repos and survives `copier update` when customized)
- **Gate:** Requires user approval/merge before Phase 4 starts.

### Phase 4 — Contracts & Living Baseline PR (Gated on Phases 1–3)
- `specs/capabilities/agent-harness.md` (edit — document `ruff.toml`, `Ruff Python Lint` gate in `--scope hook` and `--scope unit`, pinned `ruff = "0.17.8"` in `mise.toml`, `_skip_if_exists` protection, and updated test counts)
- `docs/SECURITY_CONTROLS.md` & `docs/SECURITY_CONTROLS.md.jinja` (edit — note `ruff.toml` TOML validation in `AH-SEC-03` and `ruff check` in `AH-SEC-05`/`AH-SEC-12`/`BASE-04`)
- `README.md` (edit — list `ruff.toml` in repository tree, `_skip_if_exists` list, and Verification Gate summary)

## Invariants
1. `mise.toml`, `mise.toml.jinja`, and `.github/workflows/verify.yml` pin the exact same `ruff` version (`0.17.8`), verified by unit tests.
2. `ruff check .` runs in sub-second time in both `--scope hook` and `--scope unit` when `ruff` is installed, and skips gracefully with a clear `[skip]` log if absent locally.
3. `ruff.toml` is validated fail-closed by `validate_toml_configs()` in `scripts/verify.py` and protected via `_skip_if_exists` in `copier.yaml`.
4. All Python files in `agent-harness` pass `ruff check .` with exit code `0`.
5. No hardcoded credentials, secrets, or personal identity are introduced (Rules 4 & 6).
6. `python3 scripts/verify.py --scope all` exits `0` at every phase.

## Rollback Steps
1. Close the active draft PR without merging, or revert the merged commit(s) on `main` via `git revert <commit-sha>`.
2. Re-run `python3 scripts/verify.py --scope all` to confirm baseline state.
