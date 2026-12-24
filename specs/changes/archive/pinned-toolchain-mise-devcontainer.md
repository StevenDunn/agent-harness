# Change Plan: Reproducible Pinned Toolchains (`mise.toml` + `.devcontainer`)

## Goal
Provide a single-source-of-truth pinned local toolchain (`mise.toml`) and a matching non-root Dev Container (`.devcontainer/devcontainer.json`) that delegates tool installation to `mise`, conditionally omits Terraform tooling when `include_terraform` is `false` via Copier `.jinja` templates, protects downstream customizations via `_skip_if_exists`, and validates both config files fail-closed in `scripts/verify.py`.

## Phased Delivery Plan for This Vertical Slice

### Phase 1 — Preamble PR (This PR — Draft)
- `specs/changes/pinned-toolchain-mise-devcontainer.md` (add — this single slice plan covering all 4 phases)
- `docs/adr/ADR-0008-pinned-toolchain-mise-devcontainer.md` (add — architectural decision for `mise.toml` + `.devcontainer` and `_skip_if_exists` ownership)
- `docs/adr/INDEX.md` (edit — register ADR-0008)
- **Gate:** Requires user approval/merge before Phase 2 starts.

### Phase 2 — Implementation + File/Function-Scoped Tests PR (Gated on Phase 1)
- `mise.toml` & `mise.toml.jinja` (add — pinned `python`, `gitleaks`, `trivy`, conditional `terraform` & `tflint`, plus `verify` / `verify-integration` / `verify-all` tasks)
- `.devcontainer/devcontainer.json` & `.devcontainer/devcontainer.json.jinja` (add — strict-JSON Ubuntu 24.04 Dev Container running as non-root `vscode` with `github-cli` and `mise` features, `postCreateCommand` running `mise trust && mise install`, and conditional Terraform VS Code extension)
- `copier.yaml` (edit — add `mise.toml` and `.devcontainer/devcontainer.json` to `_skip_if_exists`)
- `scripts/verify.py` (edit — validate `.devcontainer/devcontainer.json` JSON syntax when present and validate `mise.toml` TOML syntax via Python 3.12 stdlib `tomllib` when present)
- `tests/test_toolchain.py` (add — unit and contract tests verifying valid TOML/JSON parsing, non-root `remoteUser`, version parity between `mise.toml` / `mise.toml.jinja` and `.github/workflows/verify.yml`, `copier.yaml` `_skip_if_exists` protection, and `scripts/verify.py` fail-closed helpers on malformed TOML/JSON)
- **Gate:** Requires user approval/merge before Phase 3 starts.

### Phase 3 — Higher-Scope Tests PR (Gated on Phase 2)
- `tests/integration/test_verify_e2e.py` (edit — add black-box subprocess E2E tests verifying `scripts/verify.py` fails closed on malformed `mise.toml` and malformed `.devcontainer/devcontainer.json` and passes on valid configs)
- `tests/integration/test_copier_template_e2e.py` (edit — assert `mise.toml` and `.devcontainer/devcontainer.json` are rendered cleanly with Terraform tools/extension present when `include_terraform=true` and omitted when `include_terraform=false`, `.jinja` sources do not leak, `ADR-0008` is excluded, and customizations to both files survive `copier update`)
- **Gate:** Requires user approval/merge before Phase 4 starts.

### Phase 4 — Contracts & Living Baseline PR (Gated on Phases 1–3)
- `specs/capabilities/agent-harness.md` (edit — document `mise.toml` + `.devcontainer` toolchain capability, updated `_skip_if_exists` list, updated test inventory, and `ADR-0008`)
- `docs/SECURITY_CONTROLS.md` & `docs/SECURITY_CONTROLS.md.jinja` (edit — add/update security control entries for pinned toolchain parity, non-root Dev Container, and fail-closed TOML/JSON validation)
- `README.md` (edit — document `mise.toml`, `.devcontainer/devcontainer.json`, `ADR-0008`, and local/Dev Container quickstart commands)

## Invariants
1. `mise.toml` and `mise.toml.jinja` pin identical `gitleaks` (`8.30.1`) and `trivy` (`0.77.0`) versions as `.github/workflows/verify.yml`.
2. `.devcontainer/devcontainer.json` is valid strict JSON (no comments), uses non-root `remoteUser: "vscode"`, and delegates tool pinning to `mise.toml`.
3. `scripts/verify.py` validates `mise.toml` and `.devcontainer/devcontainer.json` fail-closed using Python stdlib (`tomllib`, `json`) with zero external dependencies.
4. `mise.toml` and `.devcontainer/devcontainer.json` are protected via `_skip_if_exists` in `copier.yaml`; sibling `.jinja` files never leak into generated repositories.
5. No hardcoded credentials, secrets, or personal identity are introduced (Rules 4 & 6).
6. `python3 scripts/verify.py --scope all` exits `0` at every phase.

## Rollback Steps
1. Close the active draft PR without merging, or revert the merged commit(s) on `main` via `git revert <commit-sha>`.
2. Re-run `python3 scripts/verify.py --scope all` to confirm baseline state.
