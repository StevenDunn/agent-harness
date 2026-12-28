# Change Plan: Make Dependabot `pip` Ecosystem Opt-In (`.github/dependabot.yml`)

## Goal
Eliminate failing `Dependabot Updates` (`pip in /.`) workflow runs on `agent-harness` and newly bootstrapped non-Python / Terraform-only repositories by keeping `github-actions` active in `.github/dependabot.yml` while shipping the `pip` block commented out as an opt-in starter snippet (uncommented once a repository adds `requirements.txt` or `pyproject.toml`, and preserved across `copier update` via `_skip_if_exists`).

## Phased Delivery Plan for This Vertical Slice

### Phase 1 — Preamble PR (This PR — Draft)
- `specs/changes/dependabot-pip-opt-in.md` (add — this single slice plan covering all 4 phases; refines `ADR-0010`)
- **Gate:** Requires user approval/merge before Phase 2 starts.

### Phase 2 — Implementation + File/Function-Scoped Tests PR (Gated on Phase 1)
- `.github/dependabot.yml` (edit — keep `github-actions` weekly updates active; comment out the `pip` block with inline instructions to uncomment when `requirements.txt` or `pyproject.toml` is added)
- `tests/test_supply_chain.py` (edit — update `test_dependabot_config_and_copier_protection` to assert `github-actions` is active and `pip` is shipped commented out as an opt-in template, while `.github/dependabot.yml` remains protected under `_skip_if_exists`)
- **Gate:** Requires user approval/merge before Phase 3 starts.

### Phase 3 — Higher-Scope Tests PR (Gated on Phase 2)
- `tests/integration/test_copier_template_e2e.py` (edit — assert the Copier-copied `.github/dependabot.yml` has `github-actions` active and `pip` commented out so fresh non-Python repos do not trigger failing Dependabot runs)
- **Gate:** Requires user approval/merge before Phase 4 starts.

### Phase 4 — Contracts & Living Baseline PR (Gated on Phases 1–3)
- `specs/capabilities/agent-harness.md` (edit — clarify `.github/dependabot.yml` runs `github-actions` weekly by default with commented opt-in `pip`)
- `docs/SECURITY_CONTROLS.md` & `docs/SECURITY_CONTROLS.md.jinja` (edit — clarify `AH-SEC-13` and `BASE-05` reflect active `github-actions` and opt-in `pip`)
- `README.md` (edit — clarify `.github/dependabot.yml` tracks `github-actions` by default with opt-in `pip` once a Python manifest is added)
- `specs/changes/dependabot-pip-opt-in.md` → `specs/changes/archive/dependabot-pip-opt-in.md` (move — archive completed plan)

## Invariants
1. `github-actions` weekly Dependabot updates remain active in `.github/dependabot.yml`.
2. No active `package-ecosystem: "pip"` entry exists in the starter `.github/dependabot.yml`, preventing `dependency_file_not_found` failures on repos without root Python manifests.
3. `.github/dependabot.yml` remains protected under `_skip_if_exists` in `copier.yaml`.
4. No hardcoded credentials, secrets, or personal identity are introduced (Rules 4 & 6).
5. `python3 scripts/verify.py --scope all` exits `0` at every phase.

## Rollback Steps
1. Close the active draft PR without merging, or revert the merged commit(s) on `main` via `git revert <commit-sha>`.
2. Re-run `python3 scripts/verify.py --scope all` to confirm baseline state.
