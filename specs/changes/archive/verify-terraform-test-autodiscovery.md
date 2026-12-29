# Change Plan: Offline Native `terraform test` (`*.tftest.hcl`) Auto-Discovery in `scripts/verify.py`

## Goal & Motivation
Terraform 1.7+ supports native unit and mock-provider tests (`*.tftest.hcl`) that execute completely offline with zero AWS credentials, validating module inputs, outputs, and `assert` blocks before any live plan or apply. Currently, `scripts/verify.py` runs `terraform fmt`, `init -backend=false`, and `validate`, but never discovers or executes `*.tftest.hcl` test suites. This slice adds automatic discovery of `*.tftest.hcl` files across Terraform roots and reusable modules under `infra/` in `scripts/verify.py` (`--scope unit` / `--scope all`), running `terraform -chdir=<dir> init -backend=false -input=false` (if not already initialized) and `terraform -chdir=<dir> test` fail-closed.

## Target Files Across Phases
- **Phase 1 (Preamble):**
  - `specs/changes/verify-terraform-test-autodiscovery.md`
- **Phase 2 (Implementation + Unit Tests):**
  - `scripts/verify.py` (add `discover_terraform_test_dirs(infra_dir)` discovering any directory under `infra/` containing `*.tftest.hcl` directly or under a `tests/` subdirectory, and append `Terraform Test (<dir>)` gates in `--scope unit` / `--scope all`)
  - `tests/test_terraform_test_discovery.py`
- **Phase 3 (Higher-Scope E2E Tests):**
  - `tests/integration/test_terraform_test_discovery_e2e.py` (black-box subprocess E2E test with a stub `terraform` binary verifying `terraform -chdir=<dir> test` is invoked and fails closed on non-zero exit)
- **Phase 4 (Contracts & Living Baseline):**
  - `specs/capabilities/agent-harness.md`
  - `docs/SECURITY_CONTROLS.md`
  - Archive `specs/changes/verify-terraform-test-autodiscovery.md` → `specs/changes/archive/verify-terraform-test-autodiscovery.md`

## Invariants
1. **Root & Module Discovery:** `discover_terraform_test_dirs(infra_dir)` discovers both Terraform roots (`infra/envs/*`, `infra/bootstrap`, flat `infra/`) and reusable modules (`infra/modules/*`) containing `*.tftest.hcl` files (either directly in the directory or in its `tests/` subdirectory).
2. **Init Before Test:** When a discovered test directory is a reusable module (not already in `discover_terraform_roots`), `scripts/verify.py` runs `terraform -chdir=<dir> init -backend=false -input=false` prior to `terraform -chdir=<dir> test`.
3. **Graceful Local Skip / CI Fail-Closed:** Respects `shutil.which("terraform") or strict_tools` and skips cleanly when no `*.tftest.hcl` files exist.

## Verification Strategy
- **Phase 2:** `pytest -q tests/test_terraform_test_discovery.py` and `python3 scripts/verify.py`.
- **Phase 3:** `python3 scripts/verify.py --scope all` including `tests/integration/test_terraform_test_discovery_e2e.py`.

## Rollback Steps
1. Revert the Phase 2–4 commits to remove `discover_terraform_test_dirs` from `scripts/verify.py` and restore the prior baseline.
2. Re-run `python3 scripts/verify.py --scope all`.
