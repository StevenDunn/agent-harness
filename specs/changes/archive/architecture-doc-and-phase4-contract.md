# Change Plan: `docs/ARCHITECTURE.md` System Map & Phase 4 Contract Integration

## Goal & Motivation
Contributors and operators currently have to synthesize how `agent-harness` works by reading `README.md`, `AGENTS.md`, `copier.yaml`, and six workflow files. There is no single bird's-eye architecture document visualizing template vs. downstream file ownership, the four verification tiers, the trusted-base PR governance flow, and the Fleet Copier Sync fan-out topology. This slice introduces `docs/ARCHITECTURE.md` (excluded from downstream copies in `copier.yaml` so downstream repos don't inherit template-internal diagrams), links it from `README.md`, and folds `docs/ARCHITECTURE.md` updates directly into the Phase 4 living-baseline contract (`AGENTS.md`, `.github/pull_request_template.md`, and `scripts/check_pr_governance.py`).

## Target Files Across Phases
- **Phase 1 (Preamble):**
  - `specs/changes/architecture-doc-and-phase4-contract.md`
- **Phase 2 (Implementation + Unit Tests):**
  - `docs/ARCHITECTURE.md` (system architecture Mermaid diagrams, ownership boundary table, verification tiers, PR governance trusted-base & Option C flow, and Fleet Sync topology)
  - `copier.yaml` (exclude template-specific `/docs/ARCHITECTURE.md` from downstream copies)
  - `AGENTS.md` (fold `docs/ARCHITECTURE.md` into Rule 8 PR 4 — Contracts & Living Baseline)
  - `.github/pull_request_template.md` (include `docs/ARCHITECTURE.md` in Phase 4 checkbox description)
  - `scripts/check_pr_governance.py` (add `"docs/ARCHITECTURE.md"` to `PHASE4_BASELINE_EXACT`)
  - `tests/test_pr_governance.py` & `tests/test_harness_contract.py` (unit tests verifying `docs/ARCHITECTURE.md` is accepted in Phase 4, referenced in `AGENTS.md` and `.github/pull_request_template.md`, present in the repo, and excluded in `copier.yaml`)
- **Phase 3 (Higher-Scope E2E Tests):**
  - `tests/integration/test_pr_governance_e2e.py` (verify a Phase 4 PR updating `docs/ARCHITECTURE.md` passes governance)
- **Phase 4 (Contracts & Living Baseline):**
  - `README.md` (link to `docs/ARCHITECTURE.md`)
  - `specs/capabilities/` (update living capability baseline & test inventory)
  - Archive `specs/changes/architecture-doc-and-phase4-contract.md` → `specs/changes/archive/architecture-doc-and-phase4-contract.md`

## Invariants
1. **First-Class Phase 4 Baseline Artifact:** `docs/ARCHITECTURE.md` is listed in `AGENTS.md` Rule 8 (PR 4), `.github/pull_request_template.md`, and `scripts/check_pr_governance.py` (`PHASE4_BASELINE_EXACT`), so both `agent-harness` and downstream repos keep architecture docs in sync during Phase 4.
2. **Template-Only Exclusion:** `copier.yaml` excludes `/docs/ARCHITECTURE.md` so downstream repositories do not receive `agent-harness`'s internal architecture diagram.
3. **AGENTS.md Brevity:** `AGENTS.md` stays well under its 150-line budget.

## Verification Strategy
- **Phase 2:** `pytest -q tests/test_pr_governance.py tests/test_harness_contract.py` and `python3 scripts/verify.py`.
- **Phase 3:** `python3 scripts/verify.py --scope all`.

## Rollback Steps
1. Revert the Phase 2–4 commits to remove `docs/ARCHITECTURE.md` and the Phase 4 contract references.
2. Re-run `python3 scripts/verify.py --scope all`.
