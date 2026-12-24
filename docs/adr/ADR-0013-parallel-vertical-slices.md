# ADR-0013: Concurrent Multi-Slice Execution as Default Agent Behavior

- **Status:** Accepted
- **Date:** 2026-12-24
- **Deciders:** Platform Engineering

## Context
`ADR-0004` established Vertical Slices Only (Rule 7) and the Phased, Approval-Gated PR Cadence (Rule 8) so each feature ships independently across four reviewable PRs (Preamble → Implementation + Unit Tests → Higher-Scope Tests → Contracts & Living Baseline). However, neither `AGENTS.md` nor `ADR-0004` stated whether multiple independent slices should be worked sequentially or concurrently. In practice, agents defaulted to finishing all four phases of one slice before starting the next — idling on human PR review gates even when other independent slices had disjoint file ownership and could be progressed in parallel.

The core architectural benefit of vertical slices is independent deployability and parallel throughput: multiple agents (or one agent managing multiple branches) can advance independent slices simultaneously without stepping on one another.

## Decision
1. **Parallel Vertical Slices by Default (Rule 7 Extension):** Update `AGENTS.md` Rule 7 to specify that agents should work on multiple independent vertical slices concurrently by default whenever multiple independent slices are queued or requested, branching each slice from `main` with its own isolated branch/PR chain (`spec/<slug>`, `feat/<slug>`, `test/<slug>`, `docs/<slug>`) and disjoint file ownership.
2. **Preserve Per-Slice Sequential Phase Gates (Rule 8 Unchanged):** Concurrency applies **across** independent slices, never **within** a single slice. Each individual slice still enforces its own strict sequential approval gates (Phase 1 → Phase 2 → Phase 3 → Phase 4) and its own `specs/changes/<slug>.md` plan.
3. **Serialize Only Explicit Dependencies & Shared-File Contention:** Serialize two slices only when one explicitly depends on the other's contract/API or modifies the same core implementation files. For shared append-only governance files (`docs/adr/INDEX.md`, `specs/capabilities/*.md`, `docs/SECURITY_CONTROLS.md`, `README.md`), coordinate non-overlapping ADR numbers across concurrent Phase 1 PRs and rebase cleanly against `main` as sibling PRs merge.
4. **Update PR Template & Contract Tests:** Clarify in `.github/pull_request_template.md` that independent slices may run concurrently in isolated branches, and enforce the updated Rule 7 contract in `tests/test_harness_contract.py`.

## Consequences
- **Positive:** Maximizes human-in-the-loop review throughput (reviewers can batch-review Phase 1 or Phase 2 PRs across multiple independent slices instead of waiting one-by-one), unlocks multi-agent parallelism cleanly, and keeps every slice strictly isolated and independently revertible.
- **Negative / Trade-offs:** Shared append-only files (`docs/adr/INDEX.md`, `README.md`, `specs/capabilities/`, `docs/SECURITY_CONTROLS.md`) require occasional lightweight rebases when parallel Phase 1 or Phase 4 PRs merge back-to-back.
- **Immutability (Rule 2):** Extends `ADR-0004` by appending `ADR-0013` without modifying the accepted `ADR-0004` record.
