# Change Plan: CI Workflow Hygiene (`timeout-minutes`, Concurrency, Pinned TFLint, Caching)

## Goal
Harden and optimize every GitHub Actions workflow shipped by `agent-harness` (and codify these invariants so they propagate to every downstream project via Copier and are enforced by automated tests):
1. Enforce `timeout-minutes: 10` on every workflow job (eliminating GitHub's 360-minute default).
2. Add `concurrency` groups with `cancel-in-progress: ${{ github.event_name == 'pull_request' }}` so superseded PR runs cancel immediately while `main` runs never cancel mid-flight.
3. Pin `tflint_version` in `.github/workflows/verify.yml` in verified lockstep with `mise.toml` / `mise.toml.jinja` (eliminating silent local-vs-CI TFLint drift).
4. Enable `pip` caching (`cache: "pip"` / `actions/cache` for pip wheels) and Terraform plugin caching (`TF_PLUGIN_CACHE_DIR` via SHA-pinned `actions/cache`) in `.github/workflows/verify.yml`.

## Phased Delivery Plan for This Vertical Slice

### Phase 1 — Preamble PR (This PR — Draft)
- `specs/changes/ci-workflow-hygiene.md` (add — this single slice plan covering all 4 phases; refines `docs/adr/ADR-0008-pinned-toolchain-mise-devcontainer.md` & `docs/adr/ADR-0010-ci-supply-chain-pinning.md`)
- **Gate:** Requires user approval/merge before Phase 2 starts.

### Phase 2 — Implementation + File/Function-Scoped Tests PR (Gated on Phase 1)
- `.github/workflows/verify.yml` (edit — add `timeout-minutes: 10`, `concurrency` with PR `cancel-in-progress`, explicit `tflint_version: "0.55.0"` matching `mise.toml`, pip wheel caching, and SHA-pinned `actions/cache` for `TF_PLUGIN_CACHE_DIR`)
- `.github/workflows/pr-governance.yml`, `.github/workflows/higher-scope-tests.yml`, `.github/workflows/template-test.yml`, `.github/workflows/fleet-sync.yml` (edit — add `timeout-minutes: 10` and `concurrency` groups with PR `cancel-in-progress`)
- `mise.toml` & `mise.toml.jinja` (edit — align `tflint = "0.55.0"` exact pin with `verify.yml`)
- `tests/test_ci_hygiene.py` (add — unit contract tests enforcing `timeout-minutes: 10`, `concurrency`, `tflint_version` lockstep with `mise.toml`, SHA-pinned `actions/cache`, and `TF_PLUGIN_CACHE_DIR` across workflows)
- **Gate:** Requires user approval/merge before Phase 3 starts.

### Phase 3 — Higher-Scope Tests PR (Gated on Phase 2)
- `tests/integration/test_ci_hygiene_e2e.py` (add — E2E contract tests verifying downstream Copier-rendered workflows retain `timeout-minutes: 10`, `concurrency`, pinned `tflint_version`, and plugin caching)
- **Gate:** Requires user approval/merge before Phase 4 starts.

### Phase 4 — Contracts & Living Baseline PR (Gated on Phases 1–3)
- `specs/capabilities/agent-harness.md` & `docs/SECURITY_CONTROLS.md` (edit — document CI timeouts, PR concurrency cancellation, TFLint lockstep, and caching invariants; update test counts)
- `specs/changes/ci-workflow-hygiene.md` → `specs/changes/archive/ci-workflow-hygiene.md` (move — archive completed plan)

## Invariants
1. Every job in every `.github/workflows/*.yml` declares `timeout-minutes: 10`.
2. PR workflows cancel superseded in-flight runs (`cancel-in-progress: ${{ github.event_name == 'pull_request' }}`) without canceling `main` pushes.
3. `tflint_version` in `.github/workflows/verify.yml` matches `tflint` in `mise.toml` and `mise.toml.jinja`.
4. Every newly added Action (`actions/cache`) is pinned to an immutable 40-char lowercase commit SHA.
5. `python3 scripts/verify.py --scope all` exits `0` at every phase.

## Rollback Steps
1. Close the active draft PR without merging, or revert the merged commit(s) on `main` via `git revert <commit-sha>`.
2. Re-run `python3 scripts/verify.py --scope all` to confirm baseline state.
