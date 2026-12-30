# ADR-0017: Parallel Terraform Validation/Tests & Smart Path-Aware CI Skip in `verify.yml`

- **Status:** Accepted
- **Date:** 2026-12-30

## Context
As downstream multi-account Terraform repositories (such as `platform-guardrails-aws`) grow to 8+ root environments and 10+ native `*.tftest.hcl` module suites, running every Terraform gate sequentially in `scripts/verify.py` causes `verify.yml` to take 4+ minutes on every PR—even on pure documentation, spec, or Python-only PRs (such as Phase 1 preambles and Phase 4 living baselines).

Adding `on.pull_request.paths:` directly to `.github/workflows/verify.yml` is unsafe when `verify` is a required status check in GitHub branch rulesets, because skipped workflows leave the required check permanently pending and block merges. Meanwhile, running `terraform init` concurrently against a shared `TF_PLUGIN_CACHE_DIR` triggers known HashiCorp plugin-cache race conditions (`text file busy` / corrupt unzip).

## Decision
1. **Safe Terraform Parallelism in `scripts/verify.py`:**
   - Keep `terraform init -backend=false` strictly sequential across discovered roots and `*.tftest.hcl` test directories to remain 100% safe with shared `TF_PLUGIN_CACHE_DIR`.
   - Execute all `terraform validate` and `terraform test` commands concurrently using stdlib `concurrent.futures.ThreadPoolExecutor` (bounded worker pool, deterministic output ordering, fail-closed aggregation on any non-zero exit).
2. **Smart Path-Aware Terraform Skip in `verify.yml` (Without Breaking Required Checks):**
   - Add an explicit `--skip-terraform` CLI flag to `scripts/verify.py` that skips Terraform/TFLint/Checkov gates (while still running ADR Index, secret scans, Gitleaks, Ruff, Pytest, TOML/JSON/Dockerfile checks).
   - Keep `verify.yml` running on every PR so the required `verify` status check always reports green, but compute `has_infra` dynamically in `Detect optional toolchains`:
     - On `push` (e.g., `main`) and `workflow_dispatch`, `has_infra=true` whenever `infra/` exists (full verification always runs).
     - On `pull_request`, `has_infra=true` only when `infra/` exists AND the PR diff against the base commit touches `infra/`, `.tflint.hcl`, `.harness.toml`, `scripts/verify.py`, `scripts/_harness_constants.py`, or `.github/workflows/verify.yml` (failing closed to `has_infra=true` if `git diff` fails).
     - When `has_infra=false`, `verify.yml` skips Terraform/TFLint/Checkov installation and invokes `python3 scripts/verify.py --skip-terraform`.

## Consequences
- **Positive:** Pure docs/spec/Python PRs complete `verify` in ~20–30 seconds instead of 4+ minutes without stalling required status checks; Terraform PRs and `main` builds validate and test all roots/modules concurrently with zero plugin-cache race conditions.
- **Trade-offs:** Slightly more branching in `verify.yml`'s toolchain detection step; mitigated by failing closed to `has_infra=true` on any git diff error and covering both paths in unit and higher-scope E2E tests.
