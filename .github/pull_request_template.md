## Vertical Slice
- **Feature / Slice:** <!-- Single deployable feature (or link to user-approved exception) -->
- **Active Spec / ADR:** <!-- e.g., specs/changes/<slug>.md, docs/adr/ADR-NNNN-*.md -->
- **Gating PR (if Phase 2–4):** <!-- e.g., Requires approval/merge of #<pr-number> -->

## Slice Phase (Select One — Do Not Bundle Phases)
- [ ] **Phase 1 — Preamble:** Change plan (`specs/changes/`), ADRs (`docs/adr/`), and design preamble *(gates Phase 2)*
- [ ] **Phase 2 — Implementation + Unit Tests:** Production implementation and co-located unit / file- / function-level tests *(gated on Phase 1; gates Phase 3)*
- [ ] **Phase 3 — Higher-Scope Tests:** Integration, E2E, or cross-component verification tests *(gated on Phase 2; gates Phase 4)*
- [ ] **Phase 4 — Contracts & Living Baseline:** Living capability baseline (`specs/capabilities/`), contract/control artifacts, and operator docs *(always required; gated on Phases 1–3)*

## Summary
<!-- Concise summary of what changed and why -->

## Verification
- [ ] `python3 scripts/verify.py` passed locally
- [ ] No hardcoded credentials, secrets, or personal identity (Rules 4 & 6)
