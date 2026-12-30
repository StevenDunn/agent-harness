# Capability Baseline: CI Supply Chain, Workflow Hygiene & Pinned Toolchains

## 1. Reproducible Pinned Toolchains (`mise.toml`, `ruff.toml`, & `.devcontainer/devcontainer.json`)
- `mise.toml` (and Copier sibling `mise.toml.jinja`) acts as the single source of truth for pinned local and container tool versions (`python = "3.12"`, `ruff = "0.17.8"`, `gitleaks = "8.30.1"`, `trivy = "0.77.0"`, conditional `terraform = "1.10"` & `tflint = "0.55.0"`) kept in verified lockstep with `.github/workflows/verify.yml`, plus `[tasks]` shortcuts (`verify-hook`, `verify`, `verify-integration`, `verify-all`, `setup-hooks`, `doctor`, `new-slice`, `new-adr`, `check-pr`).
- `ruff.toml` provides a portable Python 3.12 lint baseline (`E`, `F`, `W`, `UP`, `B`, ignoring `E501`) protected by `_skip_if_exists`.
- `.devcontainer/devcontainer.json` (and Copier sibling `.devcontainer/devcontainer.json.jinja`) provides a strict-JSON Ubuntu 24.04 Dev Container running as non-root `vscode` with `github-cli` and `mise` features and `postCreateCommand` delegating to `mise trust && mise install` and auto-enabling `core.hooksPath .githooks`.

## 2. CI Supply-Chain Hardening, Workflow Hygiene & Dependabot (`.github/workflows/*.yml`, `.github/dependabot.yml`)
- Every `uses:` Action reference across all workflows is pinned to an immutable 40-character lowercase hex commit SHA (zero floating `@vN` tags), and every `actions/checkout` step explicitly sets `persist-credentials: false` so `GITHUB_TOKEN` is never persisted in `.git/config`.
- Every workflow job enforces `timeout-minutes: 10` and workflow-level `concurrency` with `cancel-in-progress: ${{ github.event_name == 'pull_request' }}` (keeping `main` push/schedule runs serialized while cancelling superseded PR runs).
- Binary tarball downloads in `.github/workflows/verify.yml` (`trivy_0.77.0_Linux-64bit.tar.gz`, `gitleaks_8.30.1_linux_x64.tar.gz`) download to `/tmp`, verify their official release SHA-256 digests via `sha256sum -c -` prior to `tar -xzf` extraction, and remove temporary archives.
- CI tool installs use exact pins (`tflint_version: "v0.55.0"` locked to `mise.toml`, exact `==` Python `pip` pins including test-only `pyyaml==6.0.2` alongside `pytest==9.2.0` in `verify.yml`, `higher-scope-tests.yml`, and `template-test.yml`) and SHA-pinned `actions/cache` for `~/.cache/pip` (in `verify.yml`, `higher-scope-tests.yml`, and `template-test.yml`) and `TF_PLUGIN_CACHE_DIR` (`/tmp/terraform-plugin-cache`). Both `verify.yml` and `higher-scope-tests.yml` set `VERIFY_STRICT_TOOLS: "true"` to fail closed on missing binaries; `template-test.yml` fails closed running `pytest -v -m copier tests/integration/`. `scripts/scaffold.py` sanitizes Markdown pipe (`|`) and newline characters when appending rows to `docs/adr/INDEX.md`.
- Template-only `pytest.ini` (excluded via `copier.yaml`) enforces `--strict-markers --strict-config` and registers the `copier` marker so Copier-requiring E2E tests skip explicitly rather than silently falling back when `copier` is absent locally.
- Workflow contract and E2E tests (`tests/test_supply_chain.py`, `tests/test_ci_hygiene.py`, `tests/integration/test_ci_hygiene_e2e.py`) parse `.github/workflows/*.yml` and `terraform.yml.jinja` using a shared test-only `PyYAML` helper (`tests/_yaml_helpers.py` via `yaml.safe_load`), keeping `scripts/*.py` strictly stdlib-only (`ADR-0015`).
- Starter `.github/dependabot.yml` schedules weekly updates for `github-actions` by default (with a commented opt-in `pip` block for repositories that add `requirements.txt` or `pyproject.toml`) and is protected under `_skip_if_exists` in `copier.yaml` so downstream repos can enable `pip` or add other ecosystems safely.
- `.github/workflows/verify.yml` uses `fetch-depth: 0` on `pull_request` (preserving `persist-credentials: false`) and fail-closed PR diff detection to skip Terraform/TFLint/Checkov setup and invoke `scripts/verify.py --skip-terraform` on pure docs/Python PRs without stalling required status checks (`ADR-0017`), caches `~/.tflint.d/plugins` keyed on `.tflint.hcl`, and passes `GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}` so `tflint --init` avoids unauthenticated GitHub API rate limits.
- Opt-in `.github/workflows/terraform.yml.jinja` (controlled via the `include_starter_terraform_workflow` Copier toggle, default `true` when `include_terraform: true`) renders a complete Terraform GitOps + FinOps starter workflow (`"infra/**"` triggers, `environment: prod` + `$GITHUB_STEP_SUMMARY` on `apply`, configurable job-level `vars.TF_WORKING_DIR`, split `AWS_PLAN_ROLE_ARN`/`AWS_APPLY_ROLE_ARN` OIDC roles, opt-in Infracost PR diff + hard monthly cap, and detect-only daily drift alerting). Downstream repos with custom Terraform workflows can set `include_starter_terraform_workflow: false` in `.copier-answers.yml` to opt out permanently.

## 3. Verification Inventory
- **Shared Test Helpers:**
  - `tests/_yaml_helpers.py` (`load_workflow_yaml`, `iter_workflow_steps` via `yaml.safe_load`)
- **Unit (`--scope unit`):**
  - `tests/test_toolchain.py` (pinned `mise.toml` / Dev Container / task parity)
  - `tests/test_supply_chain.py` (40-char SHA Action pinning, `persist-credentials: false`, SHA-256 tarball checks)
  - `tests/test_ci_hygiene.py` (workflow timeouts, concurrency, pip/plugin caching, `VERIFY_STRICT_TOOLS`, fail-closed `template-test.yml`)
  - `tests/test_pytest_config.py` (`pytest.ini` strict markers/config & `copier.yaml` exclusion)
  - `tests/test_starter_terraform_workflow.py` (opt-in `terraform.yml.jinja` GitOps & FinOps contract)
- **Higher-Scope E2E (`--scope integration` & `template-test.yml`):**
  - `tests/integration/test_ci_hygiene_e2e.py` (end-to-end downstream workflow hygiene & `--scope hook` check)
  - `tests/integration/test_infracost_workflow_e2e.py` (Copier-rendered Infracost PR gate & monthly cap)
  - `tests/integration/test_terraform_workflow_env_e2e.py` (Copier-rendered `environment: prod` & `vars.TF_WORKING_DIR`)

## Related Decisions
- `docs/adr/ADR-0008-pinned-toolchain-mise-devcontainer.md`
- `docs/adr/ADR-0010-ci-supply-chain-pinning.md`
- `docs/adr/ADR-0014-oidc-plan-apply-role-split.md`
- `docs/adr/ADR-0017-parallel-terraform-gates-and-smart-ci-path-skip.md`
