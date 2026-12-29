# Change Plan: Additive-Only `.harness.toml` Downstream Extension Point

## Goal & Motivation
Downstream repositories synced from `agent-harness` via Copier (`scripts/fleet_sync.py`) inherit `scripts/verify.py` as a template-managed control-plane file. Currently, any downstream repository that needs to validate extra JSON/TOML config files, skip extra build/vendor directories, or run stack-specific verification commands (e.g., `go test`, `npm run lint`, or custom schema validators) has to edit `scripts/verify.py` directly—creating recurring 3-way merge conflicts on every Fleet Copier Sync update.

Per `ADR-0016`, this vertical slice separates the template-owned verification engine (`scripts/verify.py`) from repository-owned configuration (`.harness.toml`, protected under `_skip_if_exists` in `copier.yaml`), using Python 3.12 stdlib `tomllib` with strict fail-closed schema validation and strictly additive-only extension semantics.

## Target Files Across Phases
- **Phase 1 (Preamble):**
  - `docs/adr/ADR-0016-harness-toml-downstream-config.md`
  - `docs/adr/INDEX.md`
  - `specs/changes/verify-harness-toml-config.md`
- **Phase 2 (Implementation + Unit Tests):**
  - `.harness.toml` (commented starter configuration template documenting `[verify]` and `[[verify.extra_gates]]`)
  - `copier.yaml` (add `.harness.toml` to `_skip_if_exists` so downstream customizations are preserved across `copier update`)
  - `scripts/_harness_constants.py` (add `HARNESS_CONFIG_PATH = Path(".harness.toml")`)
  - `scripts/verify.py` (add `HarnessConfig` & `ExtraGate` dataclasses, fail-closed `load_harness_config()` with strict schema/type validation, merge `extra_skip_dirs`/`extra_json_configs`/`extra_toml_configs`, execute scoped `[[verify.extra_gates]]` with `shell=False` and `required_tool` support, and include `.harness.toml` in `TOML_CONFIG_FILES`)
  - `tests/test_harness_config.py` (unit tests for absent `.harness.toml`, valid additive config, unknown-key rejection, malformed-type rejection, invalid-scope rejection, and `copier.yaml` `_skip_if_exists` protection)
- **Phase 3 (Higher-Scope E2E Tests):**
  - `tests/integration/test_harness_config_e2e.py` (black-box subprocess E2E tests invoking `scripts/verify.py` on temp repos with `.harness.toml`: passing & failing `extra_gates`, `extra_json_configs` failure, `extra_skip_dirs` behavior, malformed `.harness.toml` fail-closed exit, and `required_tool` local skip vs. `VERIFY_STRICT_TOOLS=true` fail-closed behavior)
- **Phase 4 (Contracts & Living Baseline):**
  - `specs/capabilities/verification-gate.md` (document `.harness.toml` extension point & test inventory)
  - `specs/capabilities/fleet-sync.md` (note `.harness.toml` in `_skip_if_exists`)
  - `docs/ARCHITECTURE.md` (add `.harness.toml` to the ownership boundary table)
  - `README.md` (add `.harness.toml` to Repository Structure)
  - Archive `specs/changes/verify-harness-toml-config.md` → `specs/changes/archive/verify-harness-toml-config.md`

## Invariants
1. **Additive-Only Security Boundary:** `.harness.toml` cannot disable, weaken, or bypass any built-in gate (secret scan, Gitleaks, Dockerfile hardening, FinOps, Terraform lockfiles, Checkov, Trivy, Semgrep, ADR index).
2. **Fail-Closed Validation:** Unknown top-level/nested keys, invalid scopes, malformed TOML, or empty `command` arrays fail closed with exit code `1` and an actionable `[FAIL]` message.
3. **No Shell Execution:** All `[[verify.extra_gates]]` commands execute via `subprocess.run(argv, shell=False)`.
4. **Stdlib-Only (`ADR-0015`):** Uses only Python 3.12 stdlib (`tomllib`, `dataclasses`, `pathlib`, `subprocess`).
5. **Backwards Compatible:** Repositories without `.harness.toml` continue to pass with zero behavior change.

## Verification Strategy
- **Phase 2:** `pytest -q tests/test_harness_config.py` and `python3 scripts/verify.py`.
- **Phase 3:** `python3 scripts/verify.py --scope all`.

## Rollback Steps
1. Revert the Phase 2–4 commits to remove `.harness.toml` loading and `_skip_if_exists` entry.
2. Supersede `ADR-0016` if the decision is reversed (never overwrite accepted ADRs).
3. Re-run `python3 scripts/verify.py --scope all`.
