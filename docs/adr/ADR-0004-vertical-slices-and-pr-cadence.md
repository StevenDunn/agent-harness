# ADR-0004: Vertical Slices & Phased, Approval-Gated PR Cadence

- **Status:** Accepted
- **Date:** 2026-12-23
- **Deciders:** Platform Engineering

## Context
In earlier downstream projects built with `agent-harness`, PR granularity varied across sessions: some efforts naturally separated specs/ADRs, feature implementation, verification suites, and living capability baselines into sequential PRs, whereas others bundled specs, implementation, integration tests, and docs into oversized multi-concern PRs or skipped capability baselines altogether. Bundled PRs weaken human review gates—design mistakes are caught only after implementation is written, higher-scope tests obscure code review diffs, and living baselines (`specs/capabilities/`) and contract files drift or are forgotten.

## Decision
1. **Vertical Slices Only (Single Deployable Feature):**
   - Agents must scope all work into vertical slices that each produce a single deployable feature.
   - Exceptions (e.g., cross-cutting refactors or multi-feature batches) are permitted only when surfaced to the user and explicitly approved before work begins.
2. **Mandatory Four-Phase, Approval-Gated PR Cadence:**
   Every vertical slice must be delivered across four distinct, sequential draft PRs (never bundled into a single PR):
   - **Phase 1 — Preamble PR (Spec & ADR):** Contains delta change plans (`specs/changes/<slug>.md`), ADRs (`docs/adr/ADR-NNNN-*.md` + `docs/adr/INDEX.md`), and any design preamble documents. **Approval of Phase 1 is a mandatory gate before starting Phase 2.**
   - **Phase 2 — Implementation + Unit Tests PR:** Contains the production implementation together with its co-located unit tests and file-/function-level tests in the same PR. **Gated on Phase 1 approval; approval of Phase 2 gates Phase 3.**
   - **Phase 3 — Higher-Scope Tests PR (Integration / E2E):** Contains integration tests, end-to-end tests, and cross-component or system-level verification tests in their own PR. **Gated on Phase 2 approval; approval of Phase 3 gates Phase 4.** *(If a slice genuinely has no higher-scope test surface, the agent must explain why in Phase 1 and receive explicit user approval to mark Phase 3 N/A.)*
   - **Phase 4 — Contracts & Living Baseline PR:** Always produced; contains updated living capability baselines (`specs/capabilities/`), contract/control artifacts (schemas, control catalogs, runbooks), and operator documentation (`README.md`). **Gated on approval of all preceding PRs (Phases 1–3).**
3. **Contract & Template Enforcement:**
   - Codify Vertical Slices (Rule 7) and Phased, Gated PR Cadence (Rule 8) directly in `AGENTS.md` (symlinked to `CLAUDE.md` and `GEMINI.md`) so every agent session loads them unconditionally while staying well below the `<150`-line root contract budget.
   - Ship a lightweight `.github/pull_request_template.md` declaring the slice phase and prerequisite gating PR link so phase boundaries are visible during every GitHub PR review and propagate to downstream repos via `copier update`.
   - Exclude `agent-harness`'s own `/specs/capabilities/` and `/tests/` directories in `copier.yaml` so template self-tests and harness baselines do not leak into downstream projects.

## Consequences
- **Positive:** Human reviewers approve architectural intent before code is written; implementation diffs stay tightly paired with unit tests; higher-scope integration/E2E tests get focused review without muddying feature diffs; living baselines and contract files are guaranteed to be produced for every feature.
- **Negative:** Adds sequential PR round-trips per vertical slice compared to a single monolithic PR, requiring intentional slice scoping so each feature stays small and fast to review.
- **Alternatives Rejected:**
  - *Single PR per feature containing spec + code + E2E + baseline:* Removes pre-implementation review gate and produces noisy diffs where capability baselines and contract docs are easily overlooked.
  - *Putting PR cadence rules only in an optional skill:* Progressive-disclosure skills are not loaded on every turn, allowing agents to drift back into monolithic PRs.
