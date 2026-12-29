# Change Plan: `.harness.toml` Security Hardening, Copier Smoke Coverage & Control Register Parity

## Goal & Motivation
A post-`v0.10.0` adversarial cross-cutting audit identified four concrete hardening gaps across the newly introduced `.harness.toml` extension point (`ADR-0016`), Fleet Copier Sync (`ADR-0007`), and Copier E2E test coverage:

1. **Untrusted Downstream `extra_gates` Execution in Central Fleet Sync (High — Security):** `scripts/fleet_sync.py` runs `scripts/verify.py --scope hook` inside cloned downstream repositories, which now executes downstream `[[verify.extra_gates]]` entries with `scope = "hook"` on the central `agent-harness` runner. Adding `VERIFY_SKIP_EXTRA_GATES=true` support in `scripts/verify.py` (skipping `extra_gates` with an explicit `[skip]` notice while still validating `.harness.toml` schema fail-closed) and setting it inside `build_scrubbed_verify_env()` in `scripts/fleet_sync.py` closes this execution vector while staying 100% backwards-compatible with older downstream `verify.py` copies.
2. **Path Traversal & Separator Validation in `.harness.toml` (Medium — Security):** `load_harness_config()` currently allows absolute paths or `..` traversal in `extra_json_configs` / `extra_toml_configs`, and allows `.`/`..` or path separators (`/`, `\`) in `extra_skip_dirs`. Tightening `load_harness_config()` to fail closed on all of these keeps `.harness.toml` strictly confined to repository-relative paths and single directory-name components.
3. **Copier E2E Smoke Coverage (Medium — Test Coverage):** `tests/integration/test_copier_template_e2e.py` does not yet assert that `scripts/_harness_constants.py` and `.harness.toml` are copied (and `.harness.toml` preserved across `copier update`), or that `docs/ARCHITECTURE.md` is excluded from downstream copies.
4. **Security Control Register Parity (Low — Docs):** `docs/SECURITY_CONTROLS.md` (`AH-SEC-03` and `AH-SEC-11`) should reflect `.harness.toml`, `docs/contracts/github-main-ruleset.json`, and `VERIFY_SKIP_EXTRA_GATES=true`.

## Target Files Across Phases
- **Phase 1 (Preamble):**
  - `specs/changes/harness-config-hardening-followup.md`
- **Phase 2 (Implementation + Unit Tests):**
  - `scripts/verify.py` (honor `VERIFY_SKIP_EXTRA_GATES=true` in `append_extra_gates()` with explicit `[skip]` notice; reject absolute paths / `..` segments in `extra_json_configs` & `extra_toml_configs`; reject `.`, `..`, `/`, `\` in `extra_skip_dirs`)
  - `scripts/fleet_sync.py` (set `VERIFY_SKIP_EXTRA_GATES="true"` inside `build_scrubbed_verify_env()`)
  - `tests/test_harness_config.py` (unit tests for `VERIFY_SKIP_EXTRA_GATES=true`, path-traversal rejection, and skip-dir separator rejection)
  - `tests/test_fleet_sync.py` (unit test asserting `build_scrubbed_verify_env()` sets `VERIFY_SKIP_EXTRA_GATES="true"`)
- **Phase 3 (Higher-Scope E2E Tests):**
  - `tests/integration/test_harness_config_e2e.py` (subprocess E2E tests for `VERIFY_SKIP_EXTRA_GATES=true` skipping hook extra gates while still validating `.harness.toml`, and path-traversal fail-closed rejection)
  - `tests/integration/test_copier_template_e2e.py` (assert `scripts/_harness_constants.py` and `.harness.toml` are copied, `.harness.toml` is preserved across `copier update`, and `docs/ARCHITECTURE.md` is excluded)
- **Phase 4 (Contracts & Living Baseline):**
  - `docs/SECURITY_CONTROLS.md` (update `AH-SEC-03` and `AH-SEC-11`)
  - `specs/capabilities/verification-gate.md` & `specs/capabilities/fleet-sync.md` (update test counts & `VERIFY_SKIP_EXTRA_GATES=true` note)
  - Archive `specs/changes/harness-config-hardening-followup.md` → `specs/changes/archive/harness-config-hardening-followup.md`

## Invariants
1. **Zero Untrusted Execution in Fleet Sync:** When `VERIFY_SKIP_EXTRA_GATES=true` is set, `scripts/verify.py` never executes any `[[verify.extra_gates]]` command in any scope, while still validating `.harness.toml` syntax and schema fail-closed.
2. **Repo-Root Confinement:** `extra_json_configs` and `extra_toml_configs` reject absolute paths and `..` path parts; `extra_skip_dirs` rejects `.`, `..`, `/`, and `\`.
3. **Backwards Compatibility:** Using an environment variable (`VERIFY_SKIP_EXTRA_GATES=true`) rather than a new CLI flag ensures `scripts/fleet_sync.py` remains compatible with older downstream `scripts/verify.py` versions.
4. **Stdlib-Only (`ADR-0015`):** Zero third-party imports in `scripts/*.py`.

## Verification Strategy
- **Phase 2:** `pytest -q tests/test_harness_config.py tests/test_fleet_sync.py` and `python3 scripts/verify.py`.
- **Phase 3:** `python3 scripts/verify.py --scope all`.

## Rollback Steps
1. Revert the Phase 2–4 commits to restore the prior `v0.10.0` behavior.
2. Re-run `python3 scripts/verify.py --scope all`.
