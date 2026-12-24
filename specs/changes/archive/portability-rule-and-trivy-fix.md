# Delta Plan: Backport Rule 6 (Portability) and Trivy v0.77.0 CI Fix

## Goal
Backport Rule 6 (**Portability & No Hardcoded Personal Identity**) into `AGENTS.md` and `skills/terraform-guardrails/SKILL.md`, and backport the verified Trivy `v0.77.0` GitHub Release tarball installer and `Dockerfile`-scoped `trivy config` gate discovered in downstream CI.

## Target Files
- `specs/changes/portability-rule-and-trivy-fix.md` (this delta plan)
- `AGENTS.md`
- `skills/terraform-guardrails/SKILL.md`
- `scripts/verify.py`
- `.github/workflows/verify.yml`

## Invariants
1. `AGENTS.md` stays concise (<150 lines) and symlinked to `CLAUDE.md` and `GEMINI.md`.
2. `python3 scripts/verify.py` passes cleanly.

## Rollback Steps
1. Close the draft PR or revert the commit on `main`.
