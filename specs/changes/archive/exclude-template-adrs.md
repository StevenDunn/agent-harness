# Change Plan: Exclude Template-Only ADRs in Copier

## Summary
Prevent template-internal Architecture Decision Records (`ADR-0002+` in `agent-harness`) from being copied into downstream repositories by Copier, avoiding orphaned ADR files and `ADR-NNNN` numbering collisions with downstream project decisions. Also add `docs/adr/INDEX.md.jinja` so newly scaffolded projects start with a clean ADR index referencing only `ADR-0001-harness.md`.

## Target Files
- `specs/changes/exclude-template-adrs.md` (add — this change plan)
- `copier.yaml` (edit — add `/docs/adr/ADR-*.md` and `!/docs/adr/ADR-0001-harness.md` to `_exclude`)
- `docs/adr/INDEX.md.jinja` (add — templated sibling of `docs/adr/INDEX.md` containing only `ADR-0001-harness.md` for newly generated projects)
- `README.md` (edit — clarify template-only ADRs in repository structure tree)

## Invariants
- Accepted ADRs (`docs/adr/ADR-0001-harness.md` and `docs/adr/ADR-0002-copier-template-sync.md`) and `agent-harness`'s `docs/adr/INDEX.md` remain unmodified.
- Downstream projects receive `docs/adr/ADR-0001-harness.md` as the shared baseline, and never receive `ADR-0002+` from `agent-harness`.
- Newly scaffolded projects receive a clean `docs/adr/INDEX.md` (rendered from `docs/adr/INDEX.md.jinja`) referencing only `ADR-0001-harness.md` with no broken links.
- Existing downstream projects skip `docs/adr/INDEX.md` via `_skip_if_exists`.
- `python3 scripts/verify.py` exits `0`.

## Verification
- Run `python3 scripts/verify.py` and confirm exit code `0`.
- Verify `copier.yaml` exclusion patterns and `docs/adr/INDEX.md.jinja` contents.

## Rollback Steps
1. Revert the merge commit (or commit(s) on `fix/copier-exclude-template-adrs`) via `git revert <commit-sha>` or close the PR without merging.
2. Re-run `python3 scripts/verify.py` to confirm baseline state.
