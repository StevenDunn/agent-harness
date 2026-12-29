# Change Plan: `README.md` `.harness.toml` Customization Guide & `_skip_if_exists` Parity

## Goal & Motivation
`agent-harness` `v0.10.0` introduced `.harness.toml` (`ADR-0016`) as the strictly additive-only downstream extension point for `scripts/verify.py`, and `v0.7.0` added `.github/workflows/terraform.yml` under `_skip_if_exists`. However, `README.md` still omits both files from its `_skip_if_exists` prose list and lacks a concise "Customizing Verification (`.harness.toml`)" section showing downstream developers how to add stack-specific gates (e.g., `go test` or `npm run lint`), extra JSON/TOML configs, or extra skip directories without editing `scripts/verify.py`.

This slice adds that customization guide to `README.md`, syncs the `_skip_if_exists` list in `README.md` with `copier.yaml`, and adds a unit contract test verifying `README.md` documents `.harness.toml`.

## Target Files Across Phases
- **Phase 1 (Preamble):**
  - `specs/changes/readme-harness-toml-guide.md`
- **Phase 2 (Implementation + Unit Tests):**
  - `README.md` (add concise `### Customizing Verification (.harness.toml)` section with copy-pasteable TOML example, sync `_skip_if_exists` prose list with `copier.yaml`, and update `scripts/` tree with `_harness_constants.py`)
  - `tests/test_harness_contract.py` (add assertion verifying `README.md` documents `.harness.toml` customization)
- **Phase 3 (Higher-Scope E2E Tests):**
  - **N/A** — pure documentation and unit contract assertion; `.harness.toml` runtime behavior is already covered by `tests/integration/test_harness_config_e2e.py` and `tests/integration/test_copier_template_e2e.py`.
- **Phase 4 (Contracts & Living Baseline):**
  - `specs/capabilities/fleet-sync.md` (verify baseline alignment)
  - Archive `specs/changes/readme-harness-toml-guide.md` → `specs/changes/archive/readme-harness-toml-guide.md`

## Invariants
1. **Parity with `copier.yaml`:** Every file listed in `copier.yaml`'s `_skip_if_exists` appears accurately in `README.md`.
2. **Portability (Rule 6):** Zero hardcoded usernames, org names, or account IDs.

## Verification Strategy
- **Phase 2:** `pytest -q tests/test_harness_contract.py` and `python3 scripts/verify.py`.

## Rollback Steps
1. Revert Phase 2–4 commits to restore the prior `README.md` text.
2. Re-run `python3 scripts/verify.py`.
