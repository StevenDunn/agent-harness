# Change Plan: Sub-Second `PostToolUse` Hook Verification Scope (`--scope hook`)

## Goal
Eliminate the 20–60 second per-edit latency trap in real downstream repositories (where `mise.toml` installs `gitleaks`, `trivy`, `terraform`, and `tflint` locally) by adding a dedicated sub-second `--scope hook` execution mode to `scripts/verify.py` and wiring `.gemini/hooks.json` and `.claude/settings.json` `PostToolUse` hooks to invoke `python3 scripts/verify.py --scope hook`, while keeping full `--scope unit` mandatory before committing and in `.github/workflows/verify.yml`.

## Phased Delivery Plan for This Vertical Slice

### Phase 1 — Preamble PR (This PR — Draft)
- `specs/changes/fast-hook-verification-scope.md` (add — this single slice plan covering all 4 phases)
- `docs/adr/ADR-0009-fast-hook-verification-scope.md` (add — architectural decision for `--scope hook`)
- `docs/adr/INDEX.md` (edit — register ADR-0009)
- **Gate:** Requires user approval/merge before Phase 2 starts.

### Phase 2 — Implementation + File/Function-Scoped Tests PR (Gated on Phase 1)
- `scripts/verify.py` (edit — add `"hook"` to `--scope {hook,unit,integration,all}` running only sub-second local checks: `scan_secrets`, `validate_json_configs`, `validate_toml_configs`, `validate_dockerfile`, `ADR Index Check`, and fast `terraform fmt -check` if `infra/*.tf` and `terraform` exist, logging an explicit `[skip]` notice for deferred heavy gates)
- `.gemini/hooks.json` & `.claude/settings.json` (edit — update `PostToolUse` command to `python3 scripts/verify.py --scope hook`)
- `AGENTS.md` (edit — list `python3 scripts/verify.py --scope hook` under `## Commands`, keeping Rule 3 at full `python3 scripts/verify.py`)
- `mise.toml` & `mise.toml.jinja` (edit — add `[tasks.verify-hook]` shortcut)
- `tests/test_harness_contract.py` (edit — add unit tests for `--scope hook` parsing, hook config parity asserting `python3 scripts/verify.py --scope hook`, and `AGENTS.md` command reference)
- **Gate:** Requires user approval/merge before Phase 3 starts.

### Phase 3 — Higher-Scope Tests PR (Gated on Phase 2)
- `tests/integration/test_verify_e2e.py` (edit — add black-box subprocess E2E tests verifying `--scope hook` fails closed on hardcoded secrets, malformed JSON/TOML, and root Dockerfiles, while skipping heavy scanners like `gitleaks` and `pytest` with an explicit `[skip]` notice)
- `tests/integration/test_copier_template_e2e.py` (edit — assert `ADR-0009` is excluded and generated repos pass `python3 scripts/verify.py --scope hook`)
- **Gate:** Requires user approval/merge before Phase 4 starts.

### Phase 4 — Contracts & Living Baseline PR (Gated on Phases 1–3)
- `specs/capabilities/agent-harness.md` (edit — document `--scope hook` tier, updated `PostToolUse` hooks, updated test inventory, and `ADR-0009`)
- `docs/SECURITY_CONTROLS.md` & `docs/SECURITY_CONTROLS.md.jinja` (edit — update `AH-SEC-09` and `BASE-01` to reflect the tiered `--scope hook` vs `--scope unit` verification boundary)
- `README.md` (edit — add `ADR-0009`, `python3 scripts/verify.py --scope hook`, and `mise run verify-hook`)

## Invariants
1. Default `python3 scripts/verify.py` (no flags) remains `--scope unit` so Rule 3 and `.github/workflows/verify.yml` stay unchanged and fail-closed.
2. Both `.gemini/hooks.json` and `.claude/settings.json` stay valid JSON and invoke identical `PostToolUse` (`python3 scripts/verify.py --scope hook`) commands.
3. `--scope hook` still fails closed on hardcoded secrets, malformed JSON/TOML configs, root/missing-`.dockerignore` Dockerfiles, and missing `docs/adr/INDEX.md`, while skipping heavy scanners (`gitleaks`, `pytest`, `semgrep`, `trivy`, `terraform init/validate`, `tflint`, `checkov`).
4. `AGENTS.md` remains `< 150` lines and symlinked to `CLAUDE.md` and `GEMINI.md`.
5. No hardcoded credentials, secrets, or personal identity are introduced (Rules 4 & 6).
6. `python3 scripts/verify.py --scope all` exits `0` at every phase.

## Rollback Steps
1. Close the active draft PR without merging, or revert the merged commit(s) on `main` via `git revert <commit-sha>`.
2. Re-run `python3 scripts/verify.py --scope all` to confirm baseline state.
