## Why / Motivation
<!-- Required for Phase 1 (Preamble) PRs; recommended for all PRs.
Explain the human-readable motivation — the problem context (from the ADR) and goal (from the spec) — not just a list of files changed. -->

## Vertical Slice
- **Feature / Slice:** <!-- Single deployable feature (independent slices run concurrently on isolated branches from main; or link to user-approved exception) -->
- **Active Spec / ADR:** <!-- Single slice plan: specs/changes/<slug>.md (created in Phase 1; referenced by Phases 2–4), docs/adr/ADR-NNNN-*.md -->
- **Gating PR (if Phase 2–4):** <!-- e.g., Requires approval/merge of #<pr-number> -->

## Slice Phase (Select One — Do Not Bundle Phases)
- [ ] **Phase 1 — Preamble:** Single slice change plan (`specs/changes/<slug>.md`), ADRs (`docs/adr/`), and design preamble *(gates Phase 2)*
- [ ] **Phase 2 — Implementation + File/Function-Scoped Tests:** Production code with tightly coupled unit tests, linting, and file-/function-level checks that always run together in CI *(gated on Phase 1; gates Phase 3)*
- [ ] **Phase 3 — Higher-Scope Tests:** Integration, security, E2E, and other higher-scope tests decoupled from individual files so execution cadence can vary independently *(gated on Phase 2; gates Phase 4)*
- [ ] **Phase 4 — Contracts & Living Baseline:** Living capability baseline (`specs/capabilities/<slice>.md`), living security control register (`docs/SECURITY_CONTROLS.md`), architecture map (`docs/ARCHITECTURE.md`), applicable interface/config contracts (OpenAPI/JSON schemas, `*.tfvars.example`, `.env.example`, `docs/runbooks/`), `README.md`, and archive completed plan to `specs/changes/archive/<slug>.md` *(always required; gated on Phases 1–3)*

## Summary
<!-- Concise summary of what changed -->

## Verification
- [ ] `python3 scripts/verify.py` passed locally
- [ ] No hardcoded credentials, secrets, or personal identity (Rules 4 & 6)
