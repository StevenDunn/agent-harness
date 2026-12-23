# Change Plan: Starter `.gitignore` with Copier `_skip_if_exists`

## Goal
Ship a portable, security-conscious starter `.gitignore` in `agent-harness` so Python/pytest caches, Terraform state/plans/variable files, local `.env` files, OS/editor noise, and local scan outputs stay untracked out of the box—while protecting existing downstream `.gitignore` files via `_skip_if_exists` in `copier.yaml`.

## Phased Delivery Plan for This Vertical Slice

### Phase 1 — Preamble PR (This PR — Draft)
- `specs/changes/starter-gitignore.md` (add — this single slice plan covering all phases; no new ADR required since this follows ADR-0002's `_skip_if_exists` convention)
- **Gate:** Requires user approval/merge before Phase 2 starts (including explicit approval of **Phase 3 N/A** below).

### Phase 2 — Implementation + File/Function-Scoped Tests PR (Gated on Phase 1)
- `.gitignore` (add — ignores Python/pytest caches & venvs, Terraform `.terraform/` / `*.tfstate*` / `*.tfvars` / `tfplan` while preserving `*.tfvars.example`, `.env` / `.env.*` while preserving `.env.example`, OS/editor noise `.DS_Store`, and local security scan outputs `*.sarif` / `sbom*.json`)
- `copier.yaml` (edit — add `".gitignore"` to `_skip_if_exists` so existing downstream repos keep customized `.gitignore` files untouched during `copier update`)
- `tests/test_harness_contract.py` (edit — add co-located unit tests verifying `.gitignore` covers required secret-bearing/cache patterns, does not ignore `.env.example` or `terraform.tfvars.example`, and is protected in `copier.yaml`)
- **Gate:** Requires user approval/merge before Phase 4 starts.

### Phase 3 — Higher-Scope Tests (Proposed N/A — Requires Explicit Approval in Phase 1)
- **N/A Rationale:** `.gitignore` is a static repository hygiene file with no runtime service, API, container, or cross-component integration surface beyond pattern matching and `copier.yaml` configuration, both of which are verified deterministically in Phase 2 unit tests (`tests/test_harness_contract.py`).

### Phase 4 — Contracts & Living Baseline PR (Gated on Phases 1–2)
- `specs/capabilities/agent-harness.md` (edit — add `.gitignore` to Copier `_skip_if_exists` contract and updated unit test inventory)
- `docs/SECURITY_CONTROLS.md` (edit — note `.gitignore` prevention of accidental `.env` / `*.tfvars` / `*.tfstate` commits under `AH-SEC-01`)
- `README.md` (edit — document `.gitignore` in structure tree and `_skip_if_exists` list)

## Invariants
1. Secret-bearing local files (`.env`, `.env.local`, `terraform.tfvars`, `*.tfstate`, `tfplan`) and local caches (`.pytest_cache/`, `__pycache__/`, `.terraform/`, `.venv/`) are ignored by default.
2. Safe example templates (`.env.example`, `terraform.tfvars.example`) remain trackable (not ignored).
3. Existing downstream repos keep their customized `.gitignore` untouched on `copier update` (`_skip_if_exists`).
4. No hardcoded credentials, secrets, or personal identity are introduced (Rules 4 & 6).
5. `python3 scripts/verify.py` exits `0` at every phase.

## Rollback Steps
1. Close the active draft PR without merging, or revert the merged commit(s) on `main` via `git revert <commit-sha>`.
2. Re-run `python3 scripts/verify.py` to confirm baseline state.
