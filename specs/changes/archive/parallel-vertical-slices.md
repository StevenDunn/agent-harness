# Change Plan: Concurrent Multi-Slice Execution as Default Behavior (`AGENTS.md` Rule 7)

## Goal
Codify parallel execution of independent vertical slices as the default operating behavior in `AGENTS.md` Rule 7 (propagated to `CLAUDE.md`, `GEMINI.md`, and all downstream repositories via Copier) so multiple agents — or one agent managing multiple isolated branches — advance independent features simultaneously without waiting serially on unrelated PR review gates, while preserving strict per-slice Phase 1→4 gating (Rule 8).

## Phased Delivery Plan for This Vertical Slice

### Phase 1 — Preamble PR (This PR — Draft)
- `docs/adr/ADR-0013-parallel-vertical-slices.md` (add — architectural decision extending `ADR-0004` to make concurrent independent vertical slices the default)
- `docs/adr/INDEX.md` (edit — register `ADR-0013`)
- `specs/changes/parallel-vertical-slices.md` (add — this single slice plan covering all 4 phases)
- **Gate:** Requires user approval/merge before Phase 2 starts.

### Phase 2 — Implementation + File/Function-Scoped Tests PR (Gated on Phase 1)
- `AGENTS.md` (edit — update Rule 7 to specify concurrent execution of independent vertical slices by default, branching each from `main` with disjoint file ownership, preserving per-slice sequential Phase 1→4 gates, and serializing only explicit dependencies)
- `.github/pull_request_template.md` (edit — note that independent slices run concurrently on isolated branches while per-slice phases remain sequential)
- `tests/test_harness_contract.py` (edit — assert updated Rule 7 parallel-by-default language in `AGENTS.md` and keep `AGENTS.md` well under the 150-line budget)
- **Gate:** Requires user approval/merge before Phase 3 starts.

### Phase 3 — Higher-Scope Tests PR (Gated on Phase 2)
- `tests/integration/test_copier_template_e2e.py` (edit — assert template-only `ADR-0013` does not leak into Copier-generated repositories)
- **Gate:** Requires user approval/merge before Phase 4 starts.

### Phase 4 — Contracts & Living Baseline PR (Gated on Phases 1–3)
- `specs/capabilities/agent-harness.md` (edit — document parallel-by-default vertical slices under Rule 7 and register `ADR-0013`)
- `docs/SECURITY_CONTROLS.md` & `docs/SECURITY_CONTROLS.md.jinja` (edit — note in `AH-SEC-08` and `BASE-03` that independent vertical slices execute concurrently while per-slice phase gates remain strictly sequential)
- `README.md` (edit — update `Vertical Slices Only` principle and repository tree with `ADR-0013`)
- `specs/changes/parallel-vertical-slices.md` → `specs/changes/archive/parallel-vertical-slices.md` (move — archive completed plan)

## Invariants
1. `AGENTS.md` remains `< 150` lines and `CLAUDE.md` / `GEMINI.md` remain symlinks to `AGENTS.md`.
2. Per-slice Phase 1→4 sequential gating (Rule 8) is never weakened; concurrency applies strictly across independent slices.
3. Accepted `ADR-0004` is never overwritten; `ADR-0013` is appended cleanly.
4. No hardcoded credentials, secrets, or personal identity are introduced (Rules 4 & 6).
5. `python3 scripts/verify.py --scope all` exits `0` at every phase.

## Rollback Steps
1. Close the active draft PR without merging, or revert the merged commit(s) on `main` via `git revert <commit-sha>`.
2. Re-run `python3 scripts/verify.py --scope all` to confirm baseline state.
