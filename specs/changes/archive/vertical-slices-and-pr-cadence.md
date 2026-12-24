# Change Plan: Vertical Slices & Phased, Gated PR Cadence

## Goal
Codify two mandatory agent delivery behaviors in `agent-harness` so every downstream repository consistently builds in single-feature vertical slices and separates work into four approval-gated pull requests rather than bundling specs, implementation, higher-scope tests, and baselines together:
1. **Vertical Slices Only:** Every body of work delivers a single deployable feature end-to-end. Exceptions are permitted only when brought to the user's attention and explicitly approved beforehand.
2. **Phased, Gated PR Cadence:** Every vertical slice progresses through four sequential, approval-gated draft PRs:
   - **PR 1 — Preamble (Spec & ADR):** Delta change plan (`specs/changes/<slug>.md`), ADRs (`docs/adr/ADR-NNNN-*.md` + `docs/adr/INDEX.md`), and design preamble. Approval gates PR 2.
   - **PR 2 — Implementation + Unit Tests:** Feature implementation travelling together with its unit tests and file-/function-level tests in the same PR. Gated on PR 1 approval; approval gates PR 3.
   - **PR 3 — Higher-Scope Tests (Integration / E2E):** Integration tests, end-to-end tests, and cross-component/system-level verification in a dedicated PR. Gated on PR 2 approval; approval gates PR 4. *(If a slice has no higher-scope test surface, note why in PR 1 and obtain explicit approval to mark PR 3 N/A.)*
   - **PR 4 — Contracts & Living Baseline:** Living capability baselines (`specs/capabilities/`), contract/control files, and operator documentation (`README.md`, runbooks). Always produced, and gated on approval of PRs 1–3.

## Phased Delivery Plan for This Vertical Slice

### Phase 1 — Preamble PR (This PR — Draft)
- `specs/changes/vertical-slices-and-pr-cadence.md` (add — this change plan)
- `docs/adr/ADR-0004-vertical-slices-and-pr-cadence.md` (add — architectural decision record)
- `docs/adr/INDEX.md` (edit — register ADR-0004)
- **Gate:** Requires user approval/merge before Phase 2 starts.

### Phase 2 — Implementation + Unit Tests PR (Gated on Phase 1)
- `AGENTS.md` (edit — add Rule 7 **Vertical Slices Only** and Rule 8 **Phased, Gated PR Cadence**; stays well under the `<150`-line root contract budget and symlinked to `CLAUDE.md` and `GEMINI.md`)
- `.github/pull_request_template.md` (add — lightweight PR checklist declaring slice phase, gating PR link, vertical-slice check, and `scripts/verify.py` verification)
- `copier.yaml` (edit — exclude `/specs/capabilities/` and `/tests/` so `agent-harness`'s own capability baselines and harness self-tests are not copied into downstream repos)
- `tests/test_harness_contract.py` (add — unit tests validating `AGENTS.md` operating rules/symlinks, `.gemini/hooks.json` & `.claude/settings.json` parity, `copier.yaml` exclusions, and `scripts/verify.py` helper functions)
- **Gate:** Requires user approval/merge before Phase 3 starts.

### Phase 3 — Higher-Scope Tests PR (Gated on Phase 2)
- `tests/integration/test_verify_e2e.py` (add — end-to-end subprocess tests invoking `python3 scripts/verify.py` against realistic temporary repository fixtures: valid baseline, malformed JSON, secret detection, Dockerfile hardening failures, `tests/*_test.py` discovery, and `infra/envs/<env>/` layout)
- **Gate:** Requires user approval/merge before Phase 4 starts.

### Phase 4 — Contracts & Living Baseline PR (Gated on Phases 1–3)
- `specs/capabilities/agent-harness.md` (add — living capability baseline & harness contract catalog covering rules, hooks, skills, Copier sync boundaries, and verification gates)
- `README.md` (edit — document vertical slicing, 4-PR gated cadence, PR template, `ADR-0004`, and living baseline)

## Invariants
1. `AGENTS.md` remains `<150` lines and symlinked to `CLAUDE.md` and `GEMINI.md`.
2. Accepted ADRs (`ADR-0001` through `ADR-0003`) are never modified; `ADR-0004` is appended to `docs/adr/INDEX.md` and automatically excluded from downstream repos by `copier.yaml` (`/docs/adr/ADR-*.md` + `!/docs/adr/ADR-0001-harness.md`).
3. No hardcoded personal usernames, GitHub org/repo IDs, credentials, or secrets are introduced (Rule 6).
4. All PRs are opened as drafts (`--draft`) by default (Rule 5) and strictly respect phase gating.
5. `python3 scripts/verify.py` exits `0` at every phase.

## Rollback Steps
1. Close the draft PR for the active phase without merging, or revert the merged phase commit(s) on `main` via `git revert <commit-sha>`.
2. Re-run `python3 scripts/verify.py` to confirm baseline state.
