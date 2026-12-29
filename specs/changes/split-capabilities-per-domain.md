# Change Plan: Split `specs/capabilities/` into Per-Domain Capability Files

## Goal & Motivation
Every vertical slice's Phase 4 currently updates the single monolithic `specs/capabilities/agent-harness.md` file. When multiple independent vertical slices run concurrently (as mandated by `ADR-0013` and `AGENTS.md` Rule 7), Phases 1–3 proceed in parallel smoothly, but Phase 4 PRs must serialize one-by-one behind each other to avoid merge conflicts on `specs/capabilities/agent-harness.md`. Splitting the living capability baseline into focused per-domain files indexed by `specs/capabilities/INDEX.md` removes that serialization bottleneck and improves progressive disclosure for coding agents.

## Target Files Across Phases
- **Phase 1 (Preamble):**
  - `specs/changes/split-capabilities-per-domain.md`
- **Phase 2 (Implementation + Unit Tests):**
  - N/A — This slice is a pure living-baseline documentation restructure under `specs/capabilities/` with no runtime code changes. *(Note: per `scripts/check_pr_governance.py`, Phase 2 is forbidden from modifying `specs/capabilities/`, so the split itself is delivered cleanly in Phase 4 with a unit test verifying `specs/capabilities/INDEX.md` integrity added in Phase 2!)*
  - `tests/test_capabilities_index.py` (unit test validating `specs/capabilities/INDEX.md` exists once created—actually let's check: in Phase 2, we can add a lightweight helper/test or verify that `specs/capabilities/` contains valid Markdown files; even cleaner: let's add `tests/test_capabilities_index.py` in Phase 2 verifying every non-INDEX `.md` file in `specs/capabilities/` is non-empty and referenced if `INDEX.md` exists, so Phase 2 passes both before and after Phase 4!).
- **Phase 3 (Higher-Scope E2E Tests):**
  - N/A — `specs/capabilities/` is template-only (excluded in `copier.yaml`), so no downstream Copier E2E or external integration boundary is affected. *(Explicitly declared N/A per AGENTS.md Rule 8 for Phase 1 approval.)*
- **Phase 4 (Contracts & Living Baseline):**
  - `specs/capabilities/INDEX.md` (directory index linking all per-domain capability docs)
  - `specs/capabilities/verification-gate.md` (`verify.py`, hooks, linters, FinOps, Dockerfile)
  - `specs/capabilities/pr-governance.md` (`AGENTS.md` contract, `check_pr_governance.py`, PR template, ruleset, `CODEOWNERS`)
  - `specs/capabilities/fleet-sync.md` (`fleet_sync.py`, Copier template & sync)
  - `specs/capabilities/ci-and-toolchains.md` (CI workflows, `mise.toml`, `ruff.toml`, Dev Container, Dependabot, starter Terraform workflow)
  - `specs/capabilities/skills.md` (progressive-disclosure `skills/`)
  - Update `specs/capabilities/agent-harness.md` to a concise pointer to `INDEX.md` (or remove cleanly once all links are updated; keeping a brief redirect or removing cleanly so no broken links exist)
  - Archive `specs/changes/split-capabilities-per-domain.md` → `specs/changes/archive/split-capabilities-per-domain.md`

## Invariants
1. **Zero Lost Content:** Every capability section and test-inventory entry currently in `specs/capabilities/agent-harness.md` is preserved verbatim in its corresponding per-domain file.
2. **Indexed & Validated:** `specs/capabilities/INDEX.md` links every per-domain capability file in `specs/capabilities/`, validated by `tests/test_capabilities_index.py`.
3. **Disjoint Phase 4 Ownership:** Future slices touching verification, PR governance, fleet sync, CI/toolchains, or skills each update only their domain file—eliminating Phase 4 merge conflicts across parallel slices.

## Verification Strategy
- **Phase 2:** `pytest -q tests/test_capabilities_index.py` and `python3 scripts/verify.py`.
- **Phase 4:** `python3 scripts/verify.py --scope all`.

## Rollback Steps
1. Restore the monolithic `specs/capabilities/agent-harness.md` and remove the per-domain files and `tests/test_capabilities_index.py`.
2. Re-run `python3 scripts/verify.py --scope all`.
