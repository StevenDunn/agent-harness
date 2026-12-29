# Living Capability Baseline: Agent Harness

## Overview
`agent-harness` is a framework-free, spec-driven repository template and Copier v9 blueprint for AI coding agents (`agy` / Gemini CLI and Claude Code). It enforces deterministic, fail-closed verification gates, progressive-disclosure domain guardrails, and an approval-gated vertical-slice delivery cadence.

## Core Capabilities & Contracts

### 1. Root Engineering Contract (`AGENTS.md`)
- Single source of truth (<150 lines) symlinked to `CLAUDE.md` and `GEMINI.md`.
- Enforces 8 operating rules:
  1. **Plan Before Edit** (`specs/changes/<slug>.md`)
  2. **Spec & ADR Discipline** (`docs/adr/INDEX.md`, immutable accepted ADRs)
  3. **Fail-Closed Verification** (`python3 scripts/verify.py`)
  4. **Least Privilege, Tagging & Safety** (OIDC federation splitting read-only Plan/Drift `AWS_PLAN_ROLE_ARN` from protected-branch/environment Write Apply `AWS_APPLY_ROLE_ARN`, no static keys, standard `default_tags`)
  5. **Draft Pull Requests** (`--draft` default)
  6. **Portability & No Hardcoded Personal Identity** (generic defaults, dynamic CI context)
  7. **Vertical Slices Only (Parallel by Default)** (single deployable feature per slice; independent slices execute concurrently on isolated branches from `main` with disjoint file ownership while per-slice Phase 1→4 gates remain sequential; exceptions require explicit prior approval)
  8. **Phased, Gated PR Cadence** (four sequential, approval-gated draft PRs: Preamble → Implementation + File/Function-Scoped Tests → Higher-Scope Tests → Contracts & Living Baseline)

### 2. PR Governance Contract (`.github/pull_request_template.md`, `scripts/check_pr_governance.py`, `.github/workflows/pr-governance.yml`)
- Shipped to all downstream repositories via Copier.
- Declares human-readable motivation (`## Why / Motivation`), vertical slice scope, single active spec (`specs/changes/<slug>.md`, archived to `specs/changes/archive/<slug>.md` in Phase 4), gating PR reference, active slice phase (Phases 1–4), and verification checks (`python3 scripts/verify.py`, Rules 4 & 6).
- Enforced automatically on pull requests (`opened`, `edited`, `reopened`, `synchronize`, `ready_for_review`) by least-privilege `.github/workflows/pr-governance.yml` (`contents: read`, `pull-requests: read`) invoking `scripts/check_pr_governance.py --verify-gating-pr`: validates single-phase checkbox selection, phase-to-path boundaries (including rejecting `specs/changes/archive/` in Phase 1 while allowing Phase 4 archival moves and allowing recognized Phase 4 config contracts like `*.tfvars.example` and `.env.example` under `infra/`/`app/`/`src/` while blocking runtime code), substantive human-readable `## Why / Motivation` prose on Phase 1 PRs (rejecting empty placeholders or bare file-path lists), `MERGED` state of referenced gating PRs (Phases 2–4), auditable Rule 7 exception markers (`<!-- rule-7-exception: ... -->`), optional `vars.PORTABILITY_DENYLIST` scanning (Rule 6), and a least-privilege dependency-bot allowlist (defaulting to `dependabot[bot]`, configurable or disabled via `vars.ALLOWED_DEPENDENCY_BOTS=none`) fenced strictly to recognized dependency, CI workflow, container, and Terraform manifests while still running Rule 6 portability scans.

### 3. Pre/Post-Tool Guardrail Hooks & Editor-Agnostic Git Hooks
- `.gemini/hooks.json` (`agy` / Gemini CLI) and `.claude/settings.json` (Claude Code) delegate `PreToolUse` shell checks to a single shared regex guardrail (`scripts/check_command.py --gemini|--claude`), alongside `.claude/settings.json` `permissions.deny`:
  - **PreToolUse:** Exit code `2` blocking flag-reordered Terraform/OpenTofu auto-approve (`apply`/`destroy`), `TF_CLI_ARGS*=-auto-approve`, root filesystem deletion (`rm -rf /`, `rm -fr /`, `rm -rf /*`), `aws ... iam create-access-key`, and `aws ... organizations close-account` while permitting safe paths like `rm -rf /tmp/scratch`.
  - **PostToolUse:** Runs `python3 scripts/verify.py --scope hook` automatically after file writes/edits for sub-second feedback without stalling on heavyweight scanners.
- `.githooks/pre-commit` (`--scope hook`) and `.githooks/pre-push` (`--scope unit`) extend identical fail-closed local checks to every editor, IDE, and coding agent via native Git `core.hooksPath` (activated via `mise run setup-hooks` or `git config core.hooksPath .githooks`, and enabled automatically in Dev Containers).

### 4. Deterministic Verification Gate (`scripts/verify.py` & CI Workflows)
- Executes fail-closed checks cheapest-first with `--scope {hook,unit,integration,all}` (default `unit`):
  - `--scope hook` (sub-second `PostToolUse` hook tier): hardcoded secret scan (`AKIA*`, `ASIA*`, `aws_secret_access_key`, `ghp_*`, `github_pat_*`), JSON syntax validation (`.gemini/hooks.json`, `.claude/settings.json`, `.devcontainer/devcontainer.json`), TOML syntax validation (`mise.toml`, `ruff.toml`), Dockerfile hardening validation (`.dockerignore` presence, non-root final `USER`), ADR index presence (`docs/adr/INDEX.md`), `Ruff Python Lint` (`ruff check .`, pinned `0.17.8` in CI/mise, graceful `[skip]` when absent locally), and fast `terraform fmt -check` (when `infra/*.tf` and `terraform` exist), explicitly deferring heavyweight scanners and test runners to `--scope unit`.
  - `--scope unit` (default before commit/push and always-on in `.github/workflows/verify.yml`): all `--scope hook` checks plus Gitleaks secret scan (`gitleaks dir --no-banner --redact --exit-code 1 .`, pinned `v8.30.1` in CI, graceful `[skip]` when absent locally), file-/function-scoped `pytest` under `tests/` (ignoring decoupled `tests/integration/`, `tests/e2e/`, `tests/security/` with an explicit `[skip]` notice), Semgrep SAST (`p/python`, `p/owasp-top-ten`), Trivy config scanning (`CRITICAL,HIGH`), and Terraform lockfile hygiene (`.terraform.lock.hcl` required on roots declaring `required_providers`, forbidden under `infra/modules/`) + offline FinOps cost-hygiene checks (`provider "aws"` `default_tags`, `aws_cloudwatch_log_group` `retention_in_days`, blocking legacy `gp2` volumes and `t2`/`m4`/`c4`/`r4` instance families) + format / multi-root `init -backend=false` + `validate` across `infra/envs/*`, sibling roots like `infra/bootstrap/`, and flat `infra/*.tf` (excluding `infra/modules/`) + auto-discovered native `terraform test` (`*.tftest.hcl`) across roots and reusable modules / optional TFLint / Checkov.
  - `--scope integration` (dedicated `.github/workflows/higher-scope-tests.yml` with independently tunable triggers/schedule): runs only decoupled `pytest` suites under `tests/integration/`, `tests/e2e/`, and `tests/security/`.
  - `--scope all`: runs both `--scope unit` deterministic gates and decoupled higher-scope suites.
- Emits GitHub Actions `::error` annotations when `GITHUB_ACTIONS=true`, handles missing optional CLI binaries (`ruff`, `gitleaks`, `semgrep`, `trivy`, `terraform`, `tflint`, `checkov`) cleanly locally with explicit `[skip]` notices (zero unhandled `FileNotFoundError` tracebacks), and fails closed in CI via `VERIFY_STRICT_TOOLS: "true"` in `.github/workflows/verify.yml`.

### 5. Progressive-Disclosure Skills (`skills/`)
- `skills/terraform-guardrails/SKILL.md`: AWS/Terraform IAM, split Plan/Apply OIDC roles (`AWS_PLAN_ROLE_ARN` vs. `AWS_APPLY_ROLE_ARN`) with valid `repo:<org>/<repo>:...` `sub` claims, S3/SG hardening, Checkov, TFLint, `.terraform.lock.hcl` discipline, portability, `FinOps & Cost Hygiene` (Gateway VPC Endpoints, Graviton/`gp3`, Terraform Phase 1 `## Cost Impact`, AWS Budgets 50%/80%/100%, Cost Anomaly Detection, Cost Allocation Tags), and `Remote State, Locking & Stateful Resource Protection` (native S3 `use_lockfile = true`, `lifecycle { prevent_destroy = true }`, `deletion_protection = true`, backup retention).
- `skills/python-fastapi-guardrails/SKILL.md`: Parameterized SQL, Pydantic `extra="forbid"`, fail-closed config, security headers, Semgrep remediation.
- `skills/container-supply-chain-guardrails/SKILL.md`: Multi-stage distroless/scratch images, non-root UID, read-only rootfs, `.dockerignore`, `@sha256:` pinning, Syft SBOM, Trivy, Cosign, SLSA.

### 6. Copier Template & Sync Contract (`copier.yaml`)
- `_min_copier_version: "9.0.0"`, `_preserve_symlinks: true`.
- Renders `.copier-answers.yml` via `{{_copier_conf.answers_file}}.jinja`, clean `docs/adr/INDEX.md` via `docs/adr/INDEX.md.jinja`, starter `docs/SECURITY_CONTROLS.md` via `docs/SECURITY_CONTROLS.md.jinja`, conditional `mise.toml` via `mise.toml.jinja`, conditional `.devcontainer/devcontainer.json` via `.devcontainer/devcontainer.json.jinja`, and opt-in `.github/workflows/terraform.yml` via `.github/workflows/terraform.yml.jinja` (rendered when `include_terraform` is `true`, omitted when `false`, targeting `environment: prod` on `apply`, configurable job-level `vars.TF_WORKING_DIR`, and an opt-in `infracost` PR cost-estimate + hard monthly cap job gated on `vars.ENABLE_INFRACOST == 'true'`).
- Excludes template-internal artifacts (`copier.yaml`, `.github/workflows/template-test.yml`, `.github/workflows/fleet-sync.yml`, `/scripts/fleet_sync.py`, `/docs/runbooks/fleet-copier-sync.md`, `/specs/changes/`, `/specs/capabilities/`, `/tests/`, `/docs/adr/ADR-*.md` except `ADR-0001-harness.md`, and `/skills/terraform-guardrails/` + `/.github/workflows/terraform.yml*` when `include_terraform` is `false`).
- Protects downstream project-owned files via `_skip_if_exists`: `.gitignore`, `README.md`, `docs/adr/INDEX.md`, `docs/SECURITY_CONTROLS.md`, `.github/workflows/higher-scope-tests.yml`, `.github/workflows/terraform.yml`, `.github/dependabot.yml`, `.github/CODEOWNERS`, `mise.toml`, `.devcontainer/devcontainer.json`, `ruff.toml`.
- Smoke-tested on every PR and push to `main` via `.github/workflows/template-test.yml` (template-only, excluded from downstream repos).

### 7. Central Fleet Copier Sync Orchestrator (Template-Only, Option A)
- Hosted exclusively in `agent-harness` (`scripts/fleet_sync.py`, `.github/workflows/fleet-sync.yml`, `docs/runbooks/fleet-copier-sync.md`) and excluded from downstream copies.
- Triggers on `v*` tag pushes, weekly schedule, and `workflow_dispatch` (`mode: drift|sync`, `dry_run`, optional `repos` and `target_version`).
- Authenticates cross-repo updates via a scoped GitHub App token (SHA-pinned `actions/create-github-app-token` using `client-id` with `FLEET_SYNC_APP_CLIENT_ID` or backwards-compatible `FLEET_SYNC_APP_ID` + `FLEET_SYNC_APP_PRIVATE_KEY`, never a personal PAT), injects scoped per-subprocess `GIT_CONFIG_*` auth (`credential.https://github.com.helper = !gh auth git-credential`, `GIT_TERMINAL_PROMPT=0`) without mutating `~/.gitconfig`, discovers opted-in repos via `GET /installation/repositories --paginate` first (covering both private and public installed repos with zero search-index lag, filtered by `${{ github.repository_owner }}`, `not archived`, and `vars.FLEET_SYNC_TOPIC`, default `agent-harness`) with automatic fallback to `GET /search/repositories` for non-App tokens, publishes a Markdown drift ledger to `$GITHUB_STEP_SUMMARY`, and opens `--draft` update PRs compatible with downstream `.github/workflows/pr-governance.yml`.

### 8. Reproducible Pinned Toolchains (`mise.toml`, `ruff.toml`, & `.devcontainer/devcontainer.json`)
- `mise.toml` (and Copier sibling `mise.toml.jinja`) acts as the single source of truth for pinned local and container tool versions (`python = "3.12"`, `ruff = "0.17.8"`, `gitleaks = "8.30.1"`, `trivy = "0.77.0"`, conditional `terraform = "1.10"` & `tflint = "0.55.0"`) kept in verified lockstep with `.github/workflows/verify.yml`, plus `[tasks]` shortcuts (`verify-hook`, `verify`, `verify-integration`, `verify-all`, `setup-hooks`).
- `ruff.toml` provides a portable Python 3.12 lint baseline (`E`, `F`, `W`, `UP`, `B`, ignoring `E501`) protected by `_skip_if_exists`.
- `.devcontainer/devcontainer.json` (and Copier sibling `.devcontainer/devcontainer.json.jinja`) provides a strict-JSON Ubuntu 24.04 Dev Container running as non-root `vscode` with `github-cli` and `mise` features and `postCreateCommand` delegating to `mise trust && mise install` and auto-enabling `core.hooksPath .githooks`.

### 9. CI Supply-Chain Hardening, Workflow Hygiene & Dependabot (`.github/workflows/*.yml`, `.github/dependabot.yml`)
- Every `uses:` Action reference across all workflows is pinned to an immutable 40-character lowercase hex commit SHA (zero floating `@vN` tags).
- Every workflow job enforces `timeout-minutes: 10` and workflow-level `concurrency` with `cancel-in-progress: ${{ github.event_name == 'pull_request' }}` (keeping `main` push/schedule runs serialized while cancelling superseded PR runs).
- Binary tarball downloads in `.github/workflows/verify.yml` (`trivy_0.77.0_Linux-64bit.tar.gz`, `gitleaks_8.30.1_linux_x64.tar.gz`) download to `/tmp`, verify their official release SHA-256 digests via `sha256sum -c -` prior to `tar -xzf` extraction, and remove temporary archives.
- CI tool installs use exact pins (`tflint_version: "v0.55.0"` locked to `mise.toml`, exact `==` Python `pip` pins) and SHA-pinned `actions/cache` for `~/.cache/pip` and `TF_PLUGIN_CACHE_DIR` (`/tmp/terraform-plugin-cache`).
- Starter `.github/dependabot.yml` schedules weekly updates for `github-actions` by default (with a commented opt-in `pip` block for repositories that add `requirements.txt` or `pyproject.toml`) and is protected under `_skip_if_exists` in `copier.yaml` so downstream repos can enable `pip` or add other ecosystems safely.

### 10. GitHub Repository Governance Blueprint (`.github/CODEOWNERS`, `docs/contracts/github-main-ruleset.json`, `docs/runbooks/branch-protection.md`)
- Starter `.github/CODEOWNERS` (commented template with generic `@<org>/<team>` placeholders, protected via `_skip_if_exists`) covers control-plane paths (`AGENTS.md`, `.github/workflows/`, `.github/CODEOWNERS`, `.gemini/`, `.claude/`, `.githooks/`, `scripts/`, `docs/SECURITY_CONTROLS.md`, `infra/`).
- Portable UI/API-importable `docs/contracts/github-main-ruleset.json` (syntax-validated fail-closed by `scripts/verify.py`) targets `~DEFAULT_BRANCH` with deletion and force-push blocks, PR review/code-owner/thread-resolution rules, and required status checks (`verify`, `pr-governance`).
- Downstream-distributed `docs/runbooks/branch-protection.md` documents `CODEOWNERS` customization, UI/`gh api` ruleset import, and solo-maintainer adjustments.

### 11. Verification Inventory (Template Self-Tests)
- **File/Function-Scoped Unit Tests (`--scope unit`):**
  - `tests/test_harness_contract.py` (16 tests covering contract rules, symlinks, PR template, hook parity, `scripts/check_command.py` regex rules, Copier config, starter `.gitignore`, `higher-scope-tests.yml`, `template-test.yml`, Gitleaks gate/CI pin, `--scope` parsing/discovery, missing-binary `run_cmd` / `VERIFY_STRICT_TOOLS` handling, multi-root `discover_terraform_roots`, and `verify.py` helpers).
  - `tests/test_pr_governance.py` (15 tests covering phase checkbox parsing, phase-to-path boundaries for Phases 1–4 including `specs/changes/archive/` and Phase 4 example config contracts under runtime prefixes, Phase 1 human-readable `## Why / Motivation` prose validation, gating PR checks, Rule 7 exception auditing, `PORTABILITY_DENYLIST` scanning, `dependabot[bot]` allowlist + manifest path fence + `none` opt-out, and `.github/workflows/pr-governance.yml` contract).
  - `tests/test_fleet_sync.py` (7 tests covering SemVer tag selection, `.copier-answers.yml` parsing, drift classification, Markdown ledger & draft PR body generation, scoped `GIT_CONFIG_*` auth injection, `installation/repositories` discovery with `search/repositories` fallback, `.github/workflows/fleet-sync.yml` contract, and `copier.yaml` exclusions).
  - `tests/test_toolchain.py` (6 tests covering `mise.toml` / `mise.toml.jinja` CI version lockstep including `ruff` and `setup-hooks`, `ruff.toml` contract, strict-JSON non-root `.devcontainer/devcontainer.json` with Git hook activation, `.githooks/` executable contract, Copier `_skip_if_exists` protection, and `scripts/verify.py` TOML/JSON fail-closed validation).
  - `tests/test_supply_chain.py` (4 tests enforcing 40-char commit SHA pinning across all `.github/workflows/*.yml`, `sha256sum -c -` verification preceding tarball extraction, exact `==` CI `pip` pins, and valid/protected `.github/dependabot.yml`).
  - `tests/test_governance_blueprint.py` (3 tests validating `docs/contracts/github-main-ruleset.json` schema and required status checks, starter `.github/CODEOWNERS` portability and Copier `_skip_if_exists` protection, and fail-closed `scripts/verify.py` JSON validation).
  - `tests/test_terraform_lockfile.py` (2 tests enforcing `.terraform.lock.hcl` presence on Terraform roots with `required_providers`, rejection under `infra/modules/`, and `skills/terraform-guardrails/SKILL.md` documentation).
  - `tests/test_oidc_split_roles.py` (1 test enforcing split `AWS_PLAN_ROLE_ARN`/`AWS_APPLY_ROLE_ARN` OIDC role rules in `AGENTS.md` and `skills/terraform-guardrails/SKILL.md`, plus rejecting invalid `@ORG_ID`/`@REPO_ID` `sub` claim syntax).
  - `tests/test_ci_hygiene.py` (2 tests enforcing `timeout-minutes: 10`, PR `cancel-in-progress` concurrency, `tflint_version: "v0.55.0"` lockstep with `mise.toml`/`mise.toml.jinja`, SHA-pinned `actions/cache` for pip & `TF_PLUGIN_CACHE_DIR`, and no `runner.temp` in job `env:` blocks).
  - `tests/test_starter_terraform_workflow.py` (4 tests validating `.github/workflows/terraform.yml.jinja` 40-char SHA pins, `timeout-minutes: 10`, PR `cancel-in-progress`, split `AWS_PLAN_ROLE_ARN`/`AWS_APPLY_ROLE_ARN` OIDC roles, `environment: prod` on `apply`, configurable job-level `vars.TF_WORKING_DIR`, sticky PR plan comments, opt-in Infracost PR comment + hard monthly cap, serialized `main` apply, detect-only drift, and `copier.yaml` conditional inclusion + `_skip_if_exists` protection).
  - `tests/test_terraform_finops.py` (3 tests validating `validate_terraform_finops` in `scripts/verify.py` for AWS `default_tags`, CloudWatch `retention_in_days` + `# finops:ignore=retention`, `gp2` blocking, legacy `t2`/`m4`/`c4`/`r4` blocking, and comment stripping).
  - `tests/test_finops_skill.py` (1 test validating `## FinOps & Cost Hygiene`, Gateway VPC Endpoints, Graviton/`gp3`, Terraform Phase 1 `## Cost Impact`, AWS Budgets 50%/80%/100%, AWS Cost Anomaly Detection, and Cost Allocation Tags in `skills/terraform-guardrails/SKILL.md`).
  - `tests/test_state_resilience_skill.py` (1 test validating native S3 `use_lockfile = true`, `lifecycle { prevent_destroy = true }`, `deletion_protection = true`, and backup retention defaults in `skills/terraform-guardrails/SKILL.md`).
  - `tests/test_terraform_test_discovery.py` (2 tests validating `discover_terraform_test_dirs` across roots, reusable modules, sibling roots, `.terraform/` exclusion, and empty `infra/`).
- **Higher-Scope E2E Tests (`--scope integration` & `template-test.yml`):**
  - `tests/integration/test_verify_e2e.py` (38 black-box subprocess tests validating `scripts/verify.py` across `--scope hook|unit|integration|all`, `Ruff Python Lint`, Gitleaks invocation/skip, graceful local missing-tool skips vs. `VERIFY_STRICT_TOOLS=true` fail-closed CI mode, multi-root Terraform discovery including `infra/bootstrap/`, `mise.toml`/`ruff.toml`/`.devcontainer/devcontainer.json` syntax gates, regex `PreToolUse` hooks, and live `.githooks/pre-commit` Git commit blocking end-to-end).
  - `tests/integration/test_pr_governance_e2e.py` (12 black-box subprocess tests validating `scripts/check_pr_governance.py` against PR bodies, Phase 1 `## Why / Motivation` prose rules, `specs/changes/archive/` boundaries, Phase 4 example config contracts under runtime prefixes, changed-file lists, mocked `gh` CLI gating-PR checks, `PORTABILITY_DENYLIST`, and `dependabot[bot]` allowlist/path-fence/opt-out flows).
  - `tests/integration/test_fleet_sync_e2e.py` (4 black-box subprocess tests validating `scripts/fleet_sync.py` in `--mode drift`, `--mode sync --dry-run`, live `--mode sync` with scoped `GIT_CONFIG_*` auth against a local bare remote, and `installation/repositories` private-repo discovery with `search/repositories` fallback).
  - `tests/integration/test_terraform_lockfile_e2e.py` (1 black-box subprocess test verifying `scripts/verify.py` fails closed on missing root `.terraform.lock.hcl` with a GHA `::error::` annotation, passes with valid root lockfile, and fails closed on forbidden module lockfiles).
  - `tests/integration/test_oidc_split_roles_e2e.py` (1 E2E test verifying Copier renders `AGENTS.md`, `CLAUDE.md`/`GEMINI.md`, and `skills/terraform-guardrails/SKILL.md` with split Plan/Apply OIDC rules and valid `sub` claim syntax intact).
  - `tests/integration/test_ci_hygiene_e2e.py` (1 E2E test verifying Copier-rendered downstream workflows preserve `timeout-minutes: 10`, PR `cancel-in-progress`, `tflint_version: "v0.55.0"` lockstep, SHA-pinned `actions/cache`, and zero `runner.temp` in `env:`).
  - `tests/integration/test_terraform_finops_e2e.py` (1 black-box subprocess test verifying `scripts/verify.py` fails closed with a GHA `::error::` annotation on all 4 FinOps cost traps and passes cleanly after remediation).
  - `tests/integration/test_infracost_workflow_e2e.py` (1 E2E test verifying Copier-rendered `.github/workflows/terraform.yml` preserves the opt-in `infracost` job, SHA pins, `timeout-minutes: 10`, sticky PR comment, and fail-closed `vars.INFRACOST_MAX_MONTHLY_DIFF` cap).
  - `tests/integration/test_terraform_workflow_env_e2e.py` (1 E2E test verifying Copier-rendered `.github/workflows/terraform.yml` preserves `environment: prod` on `apply` and configurable job-level `vars.TF_WORKING_DIR`).
  - `tests/integration/test_finops_skill_e2e.py` (1 E2E test verifying Copier-rendered `skills/terraform-guardrails/SKILL.md` preserves all FinOps design defaults, Phase 1 `## Cost Impact`, and AWS account baseline rules).
  - `tests/integration/test_state_resilience_skill_e2e.py` (1 E2E test verifying Copier-rendered `skills/terraform-guardrails/SKILL.md` preserves native S3 `use_lockfile = true` and stateful resource protection rules).
  - `tests/integration/test_terraform_test_discovery_e2e.py` (1 black-box subprocess test with a stub `terraform` binary verifying `scripts/verify.py` auto-discovers, initializes modules, runs `terraform test`, and fails closed on non-zero exit).
  - `tests/integration/test_copier_template_e2e.py` (3 live Copier v9 E2E smoke tests exercising `copier copy` with Terraform enabled/disabled including executable `.githooks/`, `.github/CODEOWNERS`, `docs/contracts/github-main-ruleset.json`, opt-in `.github/workflows/terraform.yml`, and `copier update` `_skip_if_exists` preservation; enforced in CI via `.github/workflows/template-test.yml`).

## Related Decisions
- `docs/adr/ADR-0001-harness.md`
- `docs/adr/ADR-0002-copier-template-sync.md`
- `docs/adr/ADR-0003-python-docker-security-guardrails.md`
- `docs/adr/ADR-0004-vertical-slices-and-pr-cadence.md`
- `docs/adr/ADR-0005-decoupled-test-scopes.md`
- `docs/adr/ADR-0006-pr-governance-ci.md`
- `docs/adr/ADR-0007-fleet-copier-sync.md`
- `docs/adr/ADR-0008-pinned-toolchain-mise-devcontainer.md`
- `docs/adr/ADR-0009-fast-hook-verification-scope.md`
- `docs/adr/ADR-0010-ci-supply-chain-pinning.md`
- `docs/adr/ADR-0011-editor-agnostic-git-hooks.md`
- `docs/adr/ADR-0012-github-repository-governance-blueprint.md`
- `docs/adr/ADR-0013-parallel-vertical-slices.md`
- `docs/adr/ADR-0014-oidc-plan-apply-role-split.md`
