# ADR-0010: CI Supply-Chain Pinning & Automated Dependabot Maintenance

- **Status:** Accepted
- **Date:** 2026-12-24
- **Deciders:** Platform Engineering

## Context
Every repository bootstrapped from `agent-harness` inherits GitHub Actions workflows (`.github/workflows/verify.yml`, `higher-scope-tests.yml`, `pr-governance.yml`) while the template itself also runs `template-test.yml` and `fleet-sync.yml`. Previously, these workflows carried three supply-chain exposures:

1. **Mutable Action tags (`@v7`, `@v4`, `@v6`, `@v2`):** GitHub Action major-version tags are mutable git refs; if an upstream maintainer account or CI token is compromised, a tag can be re-pointed to malicious code silently executed inside CI.
2. **Unverified tarball pipes (`curl ... | tar -xz`):** Trivy (`v0.77.0`) and Gitleaks (`v8.30.1`) were streamed directly from GitHub Releases into `tar` without verifying the release asset's SHA-256 digest before extraction.
3. **Unpinned Python tooling (`pip install pytest`, `checkov`, `semgrep`, `copier>=9.0.0`):** Floating installs expose CI runs to sudden breaking changes or compromised transitive releases.

At the same time, pinning Actions to 40-character commit SHAs without automation causes versions to rot and miss security fixes. Now that `scripts/check_pr_governance.py` supports a least-privilege `dependabot[bot]` manifest allowlist, we can pair strict immutable pinning with automated weekly Dependabot update PRs.

## Decision
1. **Immutable 40-char SHA Pinning for All GitHub Actions:** Every `uses:` entry across all `.github/workflows/*.yml` files must pin an immutable 40-character lowercase hex commit SHA with an inline version tag comment (e.g., `actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1`).
2. **SHA-256 Checksum Verification for Binary Tarballs:** In `.github/workflows/verify.yml`, download Trivy (`v0.77.0`) and Gitleaks (`v8.30.1`) tarballs to `/tmp`, verify their official release SHA-256 digests via `sha256sum -c -` before extracting, and remove temporary archives after install.
3. **Pinned Python Tool Installs in CI:** Pin `pytest`, `checkov`, `semgrep`, and `copier` alongside `ruff==0.17.8` to exact tested versions in CI workflows.
4. **Ship Starter `.github/dependabot.yml`:** Add `.github/dependabot.yml` tracking `github-actions` and `pip` on a weekly cadence so pinned Action SHAs and Python manifests stay fresh automatically. Protect `.github/dependabot.yml` via `_skip_if_exists` in `copier.yaml` so downstream repositories can add project-specific ecosystems (`docker`, `terraform`, `npm`, `gomod`) without `copier update` overwriting their configuration.
5. **Fail-Closed Contract Enforcement:** Add unit tests (`tests/test_supply_chain.py`) enforcing that zero floating Action tags exist in `.github/workflows/*.yml`, binary downloads verify SHA-256 checksums, `pip` tool installs are pinned, and `.github/dependabot.yml` is valid and protected in `copier.yaml`.

## Consequences
- **Positive:** Closes floating-tag supply-chain attacks (SLSA / GitHub Actions hardening best practice), guarantees tamper-evident binary downloads in CI, prevents silent CI drift from unpinned PyPI installs, and keeps pinned versions automatically patched via Dependabot PRs that pass `pr-governance.yml` cleanly.
- **Negative / Trade-offs:** Upgrading Trivy or Gitleaks versions in `verify.yml` requires updating both the version tag and its SHA-256 digest (and keeping `mise.toml` in lockstep, enforced by `tests/test_toolchain.py`).
- **Portability (Rule 6):** `.github/dependabot.yml` and all workflow pins contain zero personal identities, tokens, or repository-specific identifiers.
