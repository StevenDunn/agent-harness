# Capability Baseline: Verification Gate, Hooks & Stdlib-Only Control Plane

## 1. Pre/Post-Tool Guardrail Hooks & Editor-Agnostic Git Hooks
- `.gemini/hooks.json` (`agy` / Gemini CLI) and `.claude/settings.json` (Claude Code) delegate `PreToolUse` shell checks to a single shared regex guardrail (`scripts/check_command.py --gemini|--claude`), alongside `.claude/settings.json` `permissions.deny` (including static `Bash(gh *rule-7-approved*)`):
  - **PreToolUse:** Normalizes shell line continuations (`\\\r?\n`) before matching and exits `2` blocking flag-reordered Terraform/OpenTofu auto-approve (`apply`/`destroy`), `TF_CLI_ARGS*=-auto-approve`, root filesystem deletion (`rm -rf /`, `rm -fr /`, `rm -rf /*`), `aws ... iam create-access-key`, `aws ... organizations close-account`, and unauthorized agent self-labeling of `rule-7-approved` via mutating `gh` CLI commands (`gh pr/issue create|edit`, `gh api .../labels`), while permitting safe paths like `rm -rf /tmp/scratch` and benign labels.
  - **PostToolUse:** Runs `python3 scripts/verify.py --scope hook` automatically after file writes/edits for sub-second feedback without stalling on heavyweight scanners.
- `.githooks/pre-commit` (`--scope hook`) and `.githooks/pre-push` (`--scope unit`) extend identical fail-closed local checks to every editor, IDE, and coding agent via native Git `core.hooksPath` (activated via `mise run setup-hooks` or `git config core.hooksPath .githooks`, and enabled automatically in Dev Containers).

## 2. Deterministic Verification Gate (`scripts/verify.py`)
- Strictly Python 3.12 stdlib-only control plane (`ADR-0015`), sharing control-plane constants (`SKIP_DIRS`, `DECOUPLED_TEST_DIRS`, `VERIFY_SCOPES`, `HOOK_SCOPE`, `ADR_INDEX_PATH`, `HARNESS_CONFIG_PATH`, `REQUIRED_AWS_DEFAULT_TAGS`) with `scripts/fleet_sync.py` via `scripts/_harness_constants.py` while keeping `scripts/check_pr_governance.py` strictly single-file standalone.
- Supports an optional, strictly additive-only `.harness.toml` downstream extension point (`ADR-0016`, protected under `_skip_if_exists` in `copier.yaml`) parsed via stdlib `tomllib` with fail-closed schema validation (`[verify].extra_skip_dirs` rejecting `.`/`..`/path separators, repo-relative `extra_json_configs`/`extra_toml_configs` rejecting absolute paths and `..` traversal, and `[[verify.extra_gates]]` executed with `shell=False`, optional `scope`/`required_tool`, and `VERIFY_SKIP_EXTRA_GATES=true` opt-out for untrusted runners like Fleet Sync), enabling downstream customization without editing `scripts/verify.py` or weakening built-in security gates.
- Executes fail-closed checks cheapest-first with `--scope {hook,unit,integration,all}` (default `unit`), running offline static checks via a declarative `StaticCheck` registry (`STATIC_CHECKS` + `run_static_checks()`) that aggregates all failures in a single pass with uniform `::error title=Verification Gate Failed::<label>` annotations when `GITHUB_ACTIONS=true`:
  - `--scope hook` (sub-second `PostToolUse` hook tier): hardcoded secret scan (`AKIA*`, `ASIA*`, `aws_secret_access_key`, `gh[pousr]_*`, `github_pat_*`, PEM private key headers), JSON syntax validation (`.gemini/hooks.json`, `.claude/settings.json`, `.devcontainer/devcontainer.json`, `docs/contracts/github-main-ruleset.json`), TOML syntax validation (`mise.toml`, `ruff.toml`, `.harness.toml`), Dockerfile hardening validation (`.dockerignore` presence, immutable `@sha256:<64-hex>` pinning on external `FROM` base images allowing `scratch` and `AS <stage>` aliases, non-root final `USER` rejecting `root`, `root:<group>`, `0`, `0:<group>`, and inline-commented root variants), ADR index presence (`docs/adr/INDEX.md`), `Ruff Python Lint` (`ruff check .`, pinned `0.17.8` in CI/mise, graceful `[skip]` when absent locally), and fast `terraform fmt -check` (when `infra/*.tf` and `terraform` exist), explicitly deferring heavyweight scanners and test runners to `--scope unit`.
  - `--scope unit` (default before commit/push and always-on in `.github/workflows/verify.yml`): all `--scope hook` checks plus Gitleaks secret scan (`gitleaks dir --no-banner --redact --exit-code 1 .`, pinned `v8.30.1` in CI, graceful `[skip]` when absent locally), file-/function-scoped `pytest` under `tests/` (ignoring decoupled `tests/integration/`, `tests/e2e/`, `tests/security/` with an explicit `[skip]` notice), Semgrep SAST (`p/python`, `p/owasp-top-ten`), Trivy config scanning (`CRITICAL,HIGH`), and Terraform lockfile hygiene (`.terraform.lock.hcl` required on roots declaring `required_providers`, forbidden under `infra/modules/`) + offline FinOps cost-hygiene checks (`provider "aws"` `default_tags`, `aws_cloudwatch_log_group` `retention_in_days`, blocking legacy `gp2` volumes and `t2`/`m4`/`c4`/`r4` instance families) + format / multi-root `init -backend=false` + `validate` across `infra/envs/*`, sibling roots like `infra/bootstrap/`, and flat `infra/*.tf` (excluding `infra/modules/`) + auto-discovered native `terraform test` (`*.tftest.hcl`) across roots and reusable modules / optional TFLint / Checkov.
  - `--scope integration` (dedicated `.github/workflows/higher-scope-tests.yml` with independently tunable triggers/schedule): runs only decoupled `pytest` suites under `tests/integration/`, `tests/e2e/`, and `tests/security/`.
  - `--scope all`: runs both `--scope unit` deterministic gates and decoupled higher-scope suites.
- Supports read-only workstation readiness diagnostics via `python3 scripts/verify.py --doctor` (and `mise run doctor`), checking Python `>= 3.12`, `docs/adr/INDEX.md`, `.harness.toml` validity, Git `core.hooksPath == .githooks`, and `mise.toml` pinned tool availability with copy-pasteable remediation hints.
- Emits per-gate wall-clock durations (`[PASS] <label> (0.XXs)`), total gate elapsed summary, actionable one-line `Hint:` remediation guidance on common static-check and CLI-gate failures, and GitHub Actions `::error` annotations when `GITHUB_ACTIONS=true`; handles missing optional CLI binaries (`ruff`, `gitleaks`, `semgrep`, `trivy`, `terraform`, `tflint`, `checkov`) cleanly locally with explicit `[skip]` notices (zero unhandled `FileNotFoundError` tracebacks), and fails closed in CI via `VERIFY_STRICT_TOOLS: "true"` in `.github/workflows/verify.yml`.

## 3. Verification Inventory
- **Unit (`--scope unit`):**
  - `tests/test_harness_contract.py` (root contract, symlink, README, and active Markdown link hygiene checks)
  - `tests/test_stdlib_only_scripts.py` (AST contract checks enforcing `ADR-0015`)
  - `tests/test_shared_constants.py` (shared `scripts/_harness_constants.py` import checks)
  - `tests/test_verify_registry.py` (`StaticCheck` registry & aggregated diagnostics)
  - `tests/test_verify_doctor.py` (`--doctor` workstation diagnostics & `mise` task)
  - `tests/test_verify_timing_hints.py` (per-gate wall-clock timing & actionable fix hints)
  - `tests/test_harness_config.py` (additive-only `.harness.toml` loader, path confinement & `VERIFY_SKIP_EXTRA_GATES`)
  - `tests/test_terraform_lockfile.py`, `tests/test_terraform_finops.py`, `tests/test_terraform_test_discovery.py` (Terraform lockfile, FinOps, and `*.tftest.hcl` discovery checks)
  - `tests/test_dockerfile_pinning.py` & `tests/test_pem_secret_scan.py` (Dockerfile `@sha256:` pinning and PEM private key scanning)
  - `tests/test_check_command_unit.py` & `tests/test_verify_coverage.py` (100% unit statement coverage for `check_command.py` and `verify.py`)
- **Higher-Scope E2E (`--scope integration`):**
  - `tests/_e2e_helpers.py` + `tests/integration/conftest.py` (canonical repo seeding, `VERIFY_STRICT_TOOLS` isolation, and `run_verify` fixtures shared across E2E suites)
  - `tests/integration/test_verify_e2e.py`, `test_verify_doctor_e2e.py`, `test_harness_config_e2e.py` (black-box subprocess verification, `--doctor`, and `.harness.toml` suites)
  - `tests/integration/test_terraform_lockfile_e2e.py`, `test_terraform_finops_e2e.py`, `test_terraform_test_discovery_e2e.py`, `test_terraform_parallel_and_skip_e2e.py` (Terraform E2E guardrails, sequential `init` → parallel `validate`/`test`, and `--skip-terraform`)
  - `tests/integration/test_dockerfile_pinning_e2e.py` & `test_pem_secret_scan_e2e.py` (container & secret-scan E2E guardrails)
  - `tests/integration/test_unit_coverage_e2e.py` (stdlib `dis.findlinestarts` + `trace` gate permanently enforcing **100.0%** unit statement coverage across every file in `scripts/*.py`)

## Related Decisions
- `docs/adr/ADR-0001-harness.md`
- `docs/adr/ADR-0003-python-docker-security-guardrails.md`
- `docs/adr/ADR-0005-decoupled-test-scopes.md`
- `docs/adr/ADR-0009-fast-hook-verification-scope.md`
- `docs/adr/ADR-0011-editor-agnostic-git-hooks.md`
- `docs/adr/ADR-0015-stdlib-only-control-plane.md`
- `docs/adr/ADR-0016-harness-toml-downstream-config.md`
- `docs/adr/ADR-0017-parallel-terraform-gates-and-smart-ci-path-skip.md`
