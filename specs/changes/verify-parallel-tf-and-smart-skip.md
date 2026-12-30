# Change Plan: Parallel Terraform Validation/Tests & Smart CI Path Skip

- **Slug:** `verify-parallel-tf-and-smart-skip`
- **ADR:** [ADR-0017](../../docs/adr/ADR-0017-parallel-terraform-gates-and-smart-ci-path-skip.md)

## Goal
Speed up `scripts/verify.py` and `.github/workflows/verify.yml` across the entire fleet by:
1. Running `terraform init -backend=false` sequentially (safe for shared `TF_PLUGIN_CACHE_DIR`) and fanning out `terraform validate` and `terraform test` in parallel via stdlib `concurrent.futures.ThreadPoolExecutor`.
2. Adding `--skip-terraform` to `scripts/verify.py` and smart PR diff path detection in `.github/workflows/verify.yml` so pure docs/Python PRs skip Terraform/TFLint/Checkov setup and execution while still reporting the required `verify` status check (failing closed to full Terraform verification on `main`, `workflow_dispatch`, any infra/harness file change, or any `git diff` error).

## Target Files by Phase
- **Phase 1 — Preamble:**
  - `docs/adr/ADR-0017-parallel-terraform-gates-and-smart-ci-path-skip.md`
  - `docs/adr/INDEX.md`
  - `specs/changes/verify-parallel-tf-and-smart-skip.md`
- **Phase 2 — Implementation + File/Function-Scoped Tests:**
  - `scripts/verify.py` (add `--skip-terraform` flag, keep `terraform init -backend=false` sequential, parallelize `terraform validate` and `terraform test` via `ThreadPoolExecutor` with deterministic reporting and fail-closed error handling)
  - `.github/workflows/verify.yml` (fetch PR base commit on `pull_request`, compute path-aware `has_infra` with fail-closed fallback, pass `--skip-terraform` when `has_infra=false`)
  - `tests/test_verify_coverage.py` (maintain 100.0% bytecode-line unit statement coverage across `scripts/verify.py`)
  - `tests/test_harness_contract.py` (assert `verify.yml` smart path detection, fail-closed fallback, and `--skip-terraform` wiring)
- **Phase 3 — Higher-Scope Tests:**
  - `tests/integration/test_terraform_parallel_and_skip_e2e.py` (end-to-end subprocess verification of parallel `terraform validate` + `terraform test` execution, fail-closed failure propagation when one parallel target fails, and `--skip-terraform` skipping Terraform/TFLint/Checkov while still enforcing ADR/secret/Ruff/Pytest gates)
- **Phase 4 — Contracts & Living Baseline:**
  - `specs/capabilities/verification-engine.md` (document parallel Terraform validate/test execution and `--skip-terraform`)
  - `specs/capabilities/ci-workflows-and-supply-chain.md` (document smart PR path-aware Terraform skip in `verify.yml`)
  - `docs/ARCHITECTURE.md` (update verification pipeline flow if boundaries change)
  - Archive `specs/changes/verify-parallel-tf-and-smart-skip.md` -> `specs/changes/archive/verify-parallel-tf-and-smart-skip.md`

## Invariants
1. `scripts/verify.py` remains 100% Python stdlib-only (`ADR-0015`) and maintains **100.0%** unit bytecode-line statement coverage (`tests/integration/test_unit_coverage_e2e.py`).
2. `terraform init -backend=false` NEVER runs concurrently against a shared `TF_PLUGIN_CACHE_DIR`.
3. `verify.yml` NEVER uses `on.pull_request.paths:` (so required status checks never stall) and ALWAYS fails closed to `has_infra=true` on `push`, `workflow_dispatch`, infra/harness changes, or git diff errors.
4. `--skip-terraform` NEVER skips ADR Index, secret scans, Gitleaks, Ruff, Pytest, or TOML/JSON/Dockerfile checks.

## Rollback Steps
1. Revert Phase 2–4 commits via `git revert <sha>`.
2. Run `python3 scripts/verify.py --scope all` to confirm all unit and integration gates pass.
