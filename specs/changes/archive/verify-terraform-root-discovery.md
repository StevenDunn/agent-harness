# Change Plan: Validate All Terraform Root Directories Under `infra/` in `scripts/verify.py`

## Goal
Update Terraform root discovery in `scripts/verify.py` so repositories containing both `infra/envs/<env>/` and sibling Terraform root directories (such as `infra/bootstrap/`) have `terraform init -backend=false` and `terraform validate` executed on **every** Terraform root under `infra/` (excluding reusable modules under `infra/modules/`), instead of skipping `infra/bootstrap/` whenever `infra/envs/` exists.

## Phased Delivery Plan for This Vertical Slice

### Phase 1 — Preamble PR (This PR — Draft)
- `specs/changes/verify-terraform-root-discovery.md` (add — this single slice plan covering all 4 phases; refines `docs/adr/ADR-0001-harness.md`)
- **Gate:** Requires user approval/merge before Phase 2 starts.

### Phase 2 — Implementation + File/Function-Scoped Tests PR (Gated on Phase 1)
- `scripts/verify.py` (edit — add `discover_terraform_roots(infra_dir: Path) -> list[Path]` returning sorted unique root directories: `infra/` itself if it contains `*.tf`, every subdirectory of `infra/envs/` containing `*.tf`, and any direct subdirectory of `infra/` other than `envs` and `modules` containing `*.tf` such as `infra/bootstrap/`)
- `tests/test_harness_contract.py` (edit — add unit tests verifying `discover_terraform_roots()` discovers `infra/bootstrap/` alongside `infra/envs/dev/` and `infra/envs/prod/`, ignores `infra/modules/`, and handles flat `infra/*.tf` layouts)
- **Gate:** Requires user approval/merge before Phase 3 starts.

### Phase 3 — Higher-Scope Tests PR (Gated on Phase 2)
- `tests/integration/test_verify_e2e.py` (edit — add black-box subprocess E2E test with a stubbed `terraform` binary verifying `scripts/verify.py` runs `init -backend=false` and `validate` on both `infra/bootstrap` and `infra/envs/prod` while never running `init`/`validate` on `infra/modules/sample`)
- **Gate:** Requires user approval/merge before Phase 4 starts.

### Phase 4 — Contracts & Living Baseline PR (Gated on Phases 1–3)
- `specs/capabilities/agent-harness.md` (edit — document multi-root Terraform discovery covering `infra/envs/*` and sibling roots like `infra/bootstrap/` while excluding `infra/modules/`, and update test counts)
- `specs/changes/verify-terraform-root-discovery.md` → `specs/changes/archive/verify-terraform-root-discovery.md` (move — archive completed plan)

## Invariants
1. Every Terraform root under `infra/envs/<env>/` and sibling roots like `infra/bootstrap/` is validated with `terraform init -backend=false -input=false` and `terraform validate`.
2. Reusable modules under `infra/modules/` are never treated as standalone Terraform roots.
3. Flat `infra/*.tf` repositories continue to work unchanged.
4. `python3 scripts/verify.py --scope all` exits `0` at every phase.

## Rollback Steps
1. Close the active draft PR without merging, or revert the merged commit(s) on `main` via `git revert <commit-sha>`.
2. Re-run `python3 scripts/verify.py --scope all` to confirm baseline state.
