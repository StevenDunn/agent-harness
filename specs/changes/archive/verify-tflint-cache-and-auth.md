# Change Plan: Cache `~/.tflint.d/plugins` & Pass `GITHUB_TOKEN` for `tflint --init` in `verify.yml`

- **Slug:** `verify-tflint-cache-and-auth`
- **ADR:** Conforms to [ADR-0010](../../docs/adr/ADR-0010-ci-supply-chain-pinning.md) and [ADR-0017](../../docs/adr/ADR-0017-parallel-terraform-gates-and-smart-ci-path-skip.md); no new ADR required.

## Goal
Eliminate transient GitHub API rate-limit failures (`403 API rate limit exceeded`) during `tflint --init` in `.github/workflows/verify.yml` by caching `~/.tflint.d/plugins` with SHA-pinned `actions/cache` and passing `GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}` to the `Run fail-closed verification gate` step.

## Target Files by Phase
- **Phase 1 — Preamble:**
  - `specs/changes/verify-tflint-cache-and-auth.md`
- **Phase 2 — Implementation + File/Function-Scoped Tests:**
  - `.github/workflows/verify.yml` (add SHA-pinned `actions/cache` step for `~/.tflint.d/plugins` keyed on `.tflint.hcl`, and pass `GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}` in `Run fail-closed verification gate` env)
  - `tests/test_harness_contract.py` (assert `~/.tflint.d/plugins` cache step and `GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}` in `verify.yml`)
- **Phase 3 — Higher-Scope Tests:**
  - **N/A** — Caching `~/.tflint.d/plugins` and passing `GITHUB_TOKEN` in `verify.yml` are pure workflow configuration hardening verified deterministically by the Phase 2 contract test and `tests/integration/test_ci_hygiene_e2e.py`. Explicit approval of this N/A is requested in Phase 1.
- **Phase 4 — Contracts & Living Baseline:**
  - `specs/capabilities/ci-workflows-and-supply-chain.md` (document TFLint plugin caching and authenticated `tflint --init`)
  - Archive `specs/changes/verify-tflint-cache-and-auth.md` -> `specs/changes/archive/verify-tflint-cache-and-auth.md`

## Invariants
1. The new `actions/cache` step uses the same 40-char commit SHA as existing cache steps and is gated on `steps.detect.outputs.has_infra == 'true' && steps.detect.outputs.has_tflint == 'true'`.
2. Workflow permissions remain least-privilege (`contents: read`).
3. `python3 scripts/verify.py --scope all` passes cleanly.

## Rollback Steps
1. Revert Phase 2 and Phase 4 commits via `git revert <sha>`.
2. Re-run `python3 scripts/verify.py --scope all`.
