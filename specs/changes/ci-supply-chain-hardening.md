# Change Plan: CI Supply-Chain Hardening (SHA-Pinned Actions, Checksummed Binaries, Pinned `pip` & Dependabot)

## Goal
Eliminate mutable supply-chain inputs across all GitHub Actions workflows by pinning every Action to an immutable 40-character commit SHA, verifying official SHA-256 checksums before extracting Trivy and Gitleaks tarballs, pinning CI `pip install` tool versions, and shipping a starter `.github/dependabot.yml` (protected via `_skip_if_exists` in `copier.yaml`) so pinned dependencies stay continuously patched without manual churn.

## Phased Delivery Plan for This Vertical Slice

### Phase 1 — Preamble PR (This PR — Draft)
- `docs/adr/ADR-0010-ci-supply-chain-pinning.md` (add — architectural decision for SHA pinning, tarball checksum verification, pinned CI `pip` installs, and `.github/dependabot.yml`)
- `docs/adr/INDEX.md` (edit — register `ADR-0010`)
- `specs/changes/ci-supply-chain-hardening.md` (add — this single slice plan covering all 4 phases)
- **Gate:** Requires user approval/merge before Phase 2 starts.

### Phase 2 — Implementation + File/Function-Scoped Tests PR (Gated on Phase 1)
- `.github/workflows/verify.yml` (edit — pin `actions/checkout`, `actions/setup-python`, `hashicorp/setup-terraform`, `terraform-linters/setup-tflint` to 40-char commit SHAs; verify official SHA-256 digests with `sha256sum -c -` before extracting `trivy_0.77.0_Linux-64bit.tar.gz` and `gitleaks_8.30.1_linux_x64.tar.gz`; pin `pytest==9.2.0`, `checkov==3.4.16`, `semgrep==1.190.0` alongside `ruff==0.17.8`)
- `.github/workflows/higher-scope-tests.yml` (edit — SHA-pin `actions/checkout`, `actions/setup-python`; pin `pytest==9.2.0`)
- `.github/workflows/pr-governance.yml` (edit — SHA-pin `actions/checkout`, `actions/setup-python`)
- `.github/workflows/template-test.yml` (edit — SHA-pin `actions/checkout`, `actions/setup-python`; pin `copier==9.19.2` and `pytest==9.2.0`)
- `.github/workflows/fleet-sync.yml` (edit — SHA-pin `actions/checkout`, `actions/setup-python`, `actions/create-github-app-token`; pin `copier==9.19.2`)
- `.github/dependabot.yml` (add — weekly Dependabot updates for `github-actions` and `pip`)
- `copier.yaml` (edit — add `.github/dependabot.yml` to `_skip_if_exists` so downstream repos can extend ecosystems safely)
- `tests/test_supply_chain.py` (add — unit/contract tests enforcing 40-char SHA pinning on every `uses:` across all `.github/workflows/*.yml`, `sha256sum -c` verification on Trivy & Gitleaks downloads, exact `==` pinning on CI `pip install` tools, and valid/protected `.github/dependabot.yml`)
- `tests/test_fleet_sync.py` & `tests/test_harness_contract.py` (edit — align Action/Copier pin assertions with SHA-pinned `actions/create-github-app-token@<40-char-sha>` and `copier==9.19.2`)
- **Gate:** Requires user approval/merge before Phase 3 starts.

### Phase 3 — Higher-Scope Tests PR (Gated on Phase 2)
- `tests/integration/test_copier_template_e2e.py` (edit — assert `.github/dependabot.yml` is copied into new repos, survives `copier update` via `_skip_if_exists`, and template-only `ADR-0010` does not leak)
- **Gate:** Requires user approval/merge before Phase 4 starts.

### Phase 4 — Contracts & Living Baseline PR (Gated on Phases 1–3)
- `specs/capabilities/agent-harness.md` (edit — document CI supply-chain pinning, `.github/dependabot.yml`, `ADR-0010`, and updated verification counts)
- `docs/SECURITY_CONTROLS.md` & `docs/SECURITY_CONTROLS.md.jinja` (edit — add `AH-SEC-13` / `BASE-05` for CI Supply-Chain Integrity & Automated Dependency Patching)
- `README.md` (edit — document `.github/dependabot.yml`, `_skip_if_exists` protection, `ADR-0010`, and SHA-pinned CI workflows)
- `specs/changes/ci-supply-chain-hardening.md` → `specs/changes/archive/ci-supply-chain-hardening.md` (move — archive completed plan)

## Invariants
1. Zero floating Action tags (`@vN`, `@main`, `@master`) remain in any `.github/workflows/*.yml` file; every `uses:` target uses a 40-character lowercase hex commit SHA.
2. Trivy (`v0.77.0`) and Gitleaks (`v8.30.1`) tarballs are downloaded to `/tmp`, verified with `sha256sum -c -` against their official release digests before extraction, and remain version-lockstepped with `mise.toml` / `mise.toml.jinja`.
3. Every `pip install` of CI tooling (`ruff`, `pytest`, `checkov`, `semgrep`, `copier`) uses an exact `==` version pin.
4. `.github/dependabot.yml` covers `github-actions` and `pip` only (no Renovate), contains zero hardcoded personal identity (Rule 6), and is listed under `_skip_if_exists` in `copier.yaml`.
5. `python3 scripts/verify.py --scope all` exits `0` at every phase.

## Rollback Steps
1. Close the active draft PR without merging, or revert the merged commit(s) on `main` via `git revert <commit-sha>`.
2. Re-run `python3 scripts/verify.py --scope all` to confirm baseline state.
