# Change Plan: Auto-Generate Missing `.terraform.lock.hcl` in Fleet Copier Sync

- **Slug:** `fleet-sync-auto-tf-lockfiles`
- **ADR:** Conforms to [ADR-0007](../../docs/adr/ADR-0007-fleet-copier-sync.md) (Central Fleet Copier Sync Orchestrator) and [ADR-0015](../../docs/adr/ADR-0015-stdlib-only-control-plane.md); no new ADR required.

## Goal
Eliminate manual local `terraform providers lock` steps during Fleet Copier Sync upgrades (e.g., when upgrading pre-`v0.7.0` downstream repositories to the `.terraform.lock.hcl` guardrail) by installing `terraform` in `.github/workflows/fleet-sync.yml` and automatically generating cross-platform (`linux_amd64`, `darwin_arm64`) `.terraform.lock.hcl` files for any Terraform root declaring `required_providers` that lacks a lockfile inside `scripts/fleet_sync.py`.

## Target Files by Phase
- **Phase 1 — Preamble:**
  - `specs/changes/fleet-sync-auto-tf-lockfiles.md`
- **Phase 2 — Implementation + File/Function-Scoped Tests:**
  - `.github/workflows/fleet-sync.yml` (add SHA-pinned `hashicorp/setup-terraform` step with `terraform_version: "~1.10"`, `terraform_wrapper: false`)
  - `scripts/fleet_sync.py` (add `ensure_terraform_lockfiles(repo_dir: Path) -> list[str]` invoked after `copier update` and before `verify.py`, running `terraform -chdir=<root> init -backend=false -input=false` + `terraform -chdir=<root> providers lock -platform=linux_amd64 -platform=darwin_arm64` for any root declaring `required_providers` without `.terraform.lock.hcl`, cleaning `.terraform/` afterward, and returning any lockfile error cleanly)
  - `tests/test_fleet_sync.py` (maintain **100.0%** bytecode-line unit statement coverage across `scripts/fleet_sync.py` and assert `hashicorp/setup-terraform` in `fleet-sync.yml`)
- **Phase 3 — Higher-Scope Tests:**
  - `tests/integration/test_fleet_sync_e2e.py` (add E2E test with a stub `terraform` binary verifying `ensure_terraform_lockfiles` generates missing `.terraform.lock.hcl` for roots declaring `required_providers`, skips roots that already have one, and fails closed if `terraform providers lock` fails)
- **Phase 4 — Contracts & Living Baseline:**
  - `specs/capabilities/fleet-sync.md` (document automatic `.terraform.lock.hcl` generation during Fleet Copier Sync)
  - `docs/runbooks/fleet-copier-sync.md` (note automatic cross-platform lockfile generation)
  - Archive `specs/changes/fleet-sync-auto-tf-lockfiles.md` -> `specs/changes/archive/fleet-sync-auto-tf-lockfiles.md`

## Invariants
1. `scripts/fleet_sync.py` remains 100% stdlib-only (`ADR-0015`) and maintains **100.0%** unit bytecode-line statement coverage (`tests/integration/test_unit_coverage_e2e.py`).
2. Existing `.terraform.lock.hcl` files are never overwritten or regenerated unnecessarily.
3. Temporary `.terraform/` directories created during `init -backend=false` are removed before `git add -A` so no plugin binaries are ever committed.
4. `hashicorp/setup-terraform` in `.github/workflows/fleet-sync.yml` is pinned to the exact 40-char commit SHA used in `verify.yml`.

## Rollback Steps
1. Revert Phase 2–4 commits via `git revert <sha>`.
2. Run `python3 scripts/verify.py --scope all`.
