# ADR-0008: Reproducible Pinned Toolchains (`mise.toml` + `.devcontainer`)

- **Status:** Accepted
- **Date:** 2026-12-23
- **Deciders:** Platform Engineering

## Context
`.github/workflows/verify.yml` pins specific tool versions in CI (Python `3.12`, Terraform `~1.10`, Gitleaks `v8.30.1`, Trivy `v0.77.0`), but local workstations and remote AI coding sandboxes currently rely on whatever tool binaries happen to be installed on `PATH`. When a local tool is missing or on a different version than CI, `scripts/verify.py` either skips checks locally (e.g., Gitleaks) or produces subtle version drift between local edits and GitHub Actions. Contributors and agents need both a lightweight native toolchain manager (`mise.toml`) for fast local shells and a reproducible containerized environment (`.devcontainer/devcontainer.json`) that delegates tool pinning to the exact same `mise.toml`.

## Decision
1. **Single Source of Truth for Pinned Tool Versions (`mise.toml` & `mise.toml.jinja`):**
   - Ship `mise.toml` pinning `python = "3.12"`, `gitleaks = "8.30.1"`, `trivy = "0.77.0"`, `terraform = "1.10"`, and `tflint = "0.55"`, along with `[tasks]` shortcuts (`verify`, `verify-integration`, `verify-all`).
   - Ship sibling `mise.toml.jinja` so Copier renders `terraform` and `tflint` only when `include_terraform` is `true`, keeping non-Terraform downstream repositories lean.
   - Keep `gitleaks` and `trivy` versions in `mise.toml` / `mise.toml.jinja` in verified lockstep with `.github/workflows/verify.yml` via unit contract tests.
2. **Reproducible Container Environment (`.devcontainer/devcontainer.json` & `.devcontainer/devcontainer.json.jinja`):**
   - Ship a strict-JSON (no comments) `.devcontainer/devcontainer.json` based on `mcr.microsoft.com/devcontainers/base:ubuntu-24.04` running as non-root `remoteUser: "vscode"`.
   - Install `github-cli` and `mise` via Dev Container features and run `postCreateCommand` (`mise trust && mise install && python3 -m pip install --quiet pytest`) with `MISE_YES=1` so the container automatically installs the exact toolchain declared in `mise.toml`.
   - Ship sibling `.devcontainer/devcontainer.json.jinja` substituting `{{ project_name }}` and conditionally including the HashiCorp Terraform VS Code extension only when `include_terraform` is `true`.
3. **Fail-Closed Config Validation in `scripts/verify.py`:**
   - Extend `scripts/verify.py` (using Python 3.12 stdlib `json` and `tomllib` — zero added dependencies) to validate `mise.toml` TOML syntax and `.devcontainer/devcontainer.json` JSON syntax whenever those files are present.
4. **Copier `_skip_if_exists` Ownership Protection:**
   - Add `mise.toml` and `.devcontainer/devcontainer.json` to `_skip_if_exists` in `copier.yaml` so downstream teams can add service-specific runtimes (e.g., Node, Go, Rust) and editor extensions without `copier update` overwriting project customizations.

## Consequences
- **Positive:** Eliminates local-vs-CI tool version drift; supports both fast native shells (`mise install`) and zero-setup Dev Containers / GitHub Codespaces using one version manifest; validates config syntax fail-closed in `scripts/verify.py`; preserves downstream customization autonomy via `_skip_if_exists`.
- **Negative:** Downstream repos that customize `mise.toml` or `.devcontainer/devcontainer.json` will not automatically receive bumped harness tool pins inside those two files via `copier update` (though `.github/workflows/verify.yml` continues to update automatically and acts as the authoritative CI gate).
- **Alternatives Rejected:**
  - *Hardcode tool download `curl | sh` commands inside `.devcontainer/devcontainer.json`:* Duplicates version pins across two files and weakens supply-chain maintainability.
  - *Overwrite `mise.toml` on every `copier update`:* Would clobber downstream project runtimes (Node, Go, Rust, UV, etc.) and break downstream builds.
