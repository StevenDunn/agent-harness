# Change Plan: Terraform Provider Lockfile (`.terraform.lock.hcl`) Guardrail

## Goal
Codify and deterministically enforce Terraform provider lockfile hygiene across every Terraform repository bootstrapped from `agent-harness`:
1. Document the `.terraform.lock.hcl` contract in `skills/terraform-guardrails/SKILL.md`: every Terraform root directory (`infra/envs/<env>/`, `infra/bootstrap/`, flat `infra/*.tf`) must commit `.terraform.lock.hcl` with multi-platform hashes (`terraform providers lock -platform=linux_amd64 -platform=darwin_arm64`), while reusable modules under `infra/modules/` must **never** commit `.terraform.lock.hcl`.
2. Enforce both rules fail-closed inside `scripts/verify.py` (`validate_terraform_lockfiles(infra_dir)`), emitting clear remediation commands when a root directory is missing `.terraform.lock.hcl` or a module directory contains one.

## Phased Delivery Plan for This Vertical Slice

### Phase 1 — Preamble PR (This PR — Draft)
- `specs/changes/terraform-lockfile-guardrail.md` (add — this single slice plan covering all 4 phases; refines `docs/adr/ADR-0001-harness.md` & `docs/adr/ADR-0010-ci-supply-chain-pinning.md`)
- **Gate:** Requires user approval/merge before Phase 2 starts.

### Phase 2 — Implementation + File/Function-Scoped Tests PR (Gated on Phase 1)
- `skills/terraform-guardrails/SKILL.md` (edit — add `.terraform.lock.hcl` constraint and `terraform providers lock` multi-platform command)
- `scripts/verify.py` (edit — add `validate_terraform_lockfiles(infra_dir: Path) -> list[str]` invoked in `--scope unit` when `infra/` contains `*.tf`: fails closed if any module under `infra/modules/` has `.terraform.lock.hcl`, or if any discovered root directory declaring `required_providers` is missing `.terraform.lock.hcl`)
- `tests/test_terraform_lockfile.py` (add — unit tests covering valid root lockfiles, missing root lockfile failure with actionable fix command, module lockfile rejection, and roots without `required_providers`)
- **Gate:** Requires user approval/merge before Phase 3 starts.

### Phase 3 — Higher-Scope Tests PR (Gated on Phase 2)
- `tests/integration/test_terraform_lockfile_e2e.py` (add — black-box subprocess E2E tests invoking `scripts/verify.py` against temporary repos with missing root `.terraform.lock.hcl`, forbidden `infra/modules/*/.terraform.lock.hcl`, and valid multi-root lockfiles)
- **Gate:** Requires user approval/merge before Phase 4 starts.

### Phase 4 — Contracts & Living Baseline PR (Gated on Phases 1–3)
- `specs/capabilities/agent-harness.md` & `docs/SECURITY_CONTROLS.md` (edit — document `.terraform.lock.hcl` verification gate and update test counts)
- `specs/changes/terraform-lockfile-guardrail.md` → `specs/changes/archive/terraform-lockfile-guardrail.md` (move — archive completed plan)

## Invariants
1. Reusable modules under `infra/modules/` containing `.terraform.lock.hcl` always fail `scripts/verify.py`.
2. Root directories under `infra/` declaring `required_providers` without a committed `.terraform.lock.hcl` fail `scripts/verify.py` with an actionable `terraform providers lock` remediation command.
3. Minimal `.tf` test fixtures without `required_providers` (e.g., `required_version` only) are not falsely rejected.
4. `python3 scripts/verify.py --scope all` exits `0` at every phase.

## Rollback Steps
1. Close the active draft PR without merging, or revert the merged commit(s) on `main` via `git revert <commit-sha>`.
2. Re-run `python3 scripts/verify.py --scope all` to confirm baseline state.
