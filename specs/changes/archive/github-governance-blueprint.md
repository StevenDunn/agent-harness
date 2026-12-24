# Change Plan: GitHub Repository Governance Blueprint (`CODEOWNERS` + Default-Branch Ruleset)

## Goal
Ship a portable, server-side GitHub repository governance blueprint — starter `.github/CODEOWNERS` (protected via `_skip_if_exists`), an API/UI-importable `docs/contracts/github-main-ruleset.json` requiring `verify` and `pr-governance` status checks and PR reviews on `~DEFAULT_BRANCH`, fail-closed JSON validation in `scripts/verify.py`, and an operator runbook (`docs/runbooks/branch-protection.md`) — so every downstream repository can enforce the harness as a real GitHub merge boundary without hardcoding personal or org identities.

## Phased Delivery Plan for This Vertical Slice

### Phase 1 — Preamble PR (This PR — Draft)
- `docs/adr/ADR-0012-github-repository-governance-blueprint.md` (add — architectural decision for starter `.github/CODEOWNERS` and importable GitHub Ruleset contract)
- `docs/adr/INDEX.md` (edit — register `ADR-0012`)
- `specs/changes/github-governance-blueprint.md` (add — this single slice plan covering all 4 phases)
- **Gate:** Requires user approval/merge before Phase 2 starts.

### Phase 2 — Implementation + File/Function-Scoped Tests PR (Gated on Phase 1)
- `.github/CODEOWNERS` (add — commented starter ownership template covering default repo ownership and high-leverage governance paths using generic Rule 6 placeholders `@<org>/<team>`)
- `docs/contracts/github-main-ruleset.json` (add — strict-JSON portable GitHub Repository Ruleset targeting `~DEFAULT_BRANCH`, blocking deletion and non-fast-forward pushes, requiring PR reviews with code-owner review and stale-review dismissal, and requiring `verify` and `pr-governance` status checks)
- `scripts/verify.py` (edit — register `Path("docs/contracts/github-main-ruleset.json")` in `JSON_CONFIG_FILES` for fail-closed JSON syntax validation)
- `copier.yaml` (edit — add `.github/CODEOWNERS` to `_skip_if_exists` so downstream teams own it permanently across `copier update`)
- `tests/test_governance_blueprint.py` (add — unit/contract tests validating strict JSON ruleset structure, `~DEFAULT_BRANCH` targeting, required rules and `verify`/`pr-governance` status checks, starter `.github/CODEOWNERS` governance paths & Rule 6 placeholder compliance, `copier.yaml` `_skip_if_exists` protection, and `scripts/verify.py` fail-closed JSON check on `docs/contracts/github-main-ruleset.json`)
- **Gate:** Requires user approval/merge before Phase 3 starts.

### Phase 3 — Higher-Scope Tests PR (Gated on Phase 2)
- `tests/integration/test_copier_template_e2e.py` (edit — assert `.github/CODEOWNERS` and `docs/contracts/github-main-ruleset.json` are copied into generated repos, custom `.github/CODEOWNERS` survives `copier update` via `_skip_if_exists`, and template-only `ADR-0012` does not leak)
- **Gate:** Requires user approval/merge before Phase 4 starts.

### Phase 4 — Contracts & Living Baseline PR (Gated on Phases 1–3)
- `docs/runbooks/branch-protection.md` (add — downstream-distributed operator runbook detailing `.github/CODEOWNERS` customization and applying `docs/contracts/github-main-ruleset.json` via GitHub UI or `gh api`, plus solo-maintainer bypass notes)
- `specs/capabilities/agent-harness.md` (edit — document GitHub Repository Governance Blueprint, `ADR-0012`, `_skip_if_exists`, and updated test counts)
- `docs/SECURITY_CONTROLS.md` & `docs/SECURITY_CONTROLS.md.jinja` (edit — add `AH-SEC-14` / `BASE-06` for Server-Side Branch Protection & Code Ownership Blueprint)
- `README.md` (edit — update repository tree, `_skip_if_exists` list, and link `docs/runbooks/branch-protection.md`)
- `specs/changes/github-governance-blueprint.md` → `specs/changes/archive/github-governance-blueprint.md` (move — archive completed plan)

## Invariants
1. `.github/CODEOWNERS` contains zero hardcoded personal handles or real org/team slugs (Rule 6), covers all high-leverage control-plane paths, and is listed under `_skip_if_exists` in `copier.yaml`.
2. `docs/contracts/github-main-ruleset.json` is valid strict JSON (validated by `scripts/verify.py`), targets `~DEFAULT_BRANCH`, requires `verify` and `pr-governance` status checks, and contains zero hardcoded repo/org/actor IDs.
3. `docs/runbooks/branch-protection.md` is distributed to downstream repos (NOT excluded in `copier.yaml`).
4. `python3 scripts/verify.py --scope all` exits `0` at every phase.

## Rollback Steps
1. Close the active draft PR without merging, or revert the merged commit(s) on `main` via `git revert <commit-sha>`.
2. Re-run `python3 scripts/verify.py --scope all` to confirm baseline state.
