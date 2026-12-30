# Capability Baseline: Copier Template Distribution & Central Fleet Sync

## 1. Copier Template & Sync Contract (`copier.yaml`)
- `_min_copier_version: "9.0.0"`, `_preserve_symlinks: true`.
- Renders `.copier-answers.yml` via `{{_copier_conf.answers_file}}.jinja`, starter downstream `README.md` via `README.md.jinja`, clean `docs/adr/INDEX.md` via `docs/adr/INDEX.md.jinja`, starter `docs/SECURITY_CONTROLS.md` via `docs/SECURITY_CONTROLS.md.jinja`, conditional `mise.toml` via `mise.toml.jinja`, conditional `.devcontainer/devcontainer.json` via `.devcontainer/devcontainer.json.jinja`, and opt-in `.github/workflows/terraform.yml` via `.github/workflows/terraform.yml.jinja` (rendered when `include_terraform` is `true`, omitted when `false`).
- Excludes template-internal artifacts (`copier.yaml`, `.github/workflows/template-test.yml`, `.github/workflows/fleet-sync.yml`, `/scripts/fleet_sync.py`, `/docs/runbooks/fleet-copier-sync.md`, `/specs/changes/`, `/specs/capabilities/`, `/tests/`, `/docs/adr/ADR-*.md` except `ADR-0001-harness.md`, and `/skills/terraform-guardrails/` + `/.github/workflows/terraform.yml*` when `include_terraform` is `false`).
- Protects downstream project-owned files via `_skip_if_exists`: `.gitignore`, `README.md`, `docs/adr/INDEX.md`, `docs/SECURITY_CONTROLS.md`, `.github/workflows/higher-scope-tests.yml`, `.github/workflows/terraform.yml`, `.github/dependabot.yml`, `.github/CODEOWNERS`, `mise.toml`, `.devcontainer/devcontainer.json`, `ruff.toml`, `.harness.toml`.
- Smoke-tested on every PR and push to `main` via `.github/workflows/template-test.yml` (template-only, excluded from downstream repos).

## 2. Central Fleet Copier Sync Orchestrator (Template-Only, Option A)
- Hosted exclusively in `agent-harness` (`scripts/fleet_sync.py`, `.github/workflows/fleet-sync.yml`, `docs/runbooks/fleet-copier-sync.md`) and excluded from downstream copies.
- Triggers on `v*` tag pushes, weekly schedule, and `workflow_dispatch` (`mode: drift|sync`, `dry_run`, optional `repos` and `target_version`).
- **Least-privilege authentication:** Uses a short-lived GitHub App installation token (SHA-pinned `actions/create-github-app-token` with `client-id`, never a personal PAT) and scoped per-subprocess `GIT_CONFIG_*` auth (`!gh auth git-credential`, `GIT_TERMINAL_PROMPT=0`) without mutating `~/.gitconfig`.
- **Credential scrubbing & isolation:** Calls `build_scrubbed_verify_env()` (stripping `GH_TOKEN`, `GITHUB_TOKEN`, `GIT_CONFIG_*`, `FLEET_SYNC_*` and setting `VERIFY_SKIP_EXTRA_GATES=true`) before invoking downstream `scripts/verify.py --scope hook` and `git commit --no-verify`, ensuring untrusted downstream code, `.harness.toml` `extra_gates`, or local hooks never run with the App token.
- **Automatic Terraform lockfile generation:** Installs SHA-pinned `hashicorp/setup-terraform` in `.github/workflows/fleet-sync.yml` and runs `ensure_terraform_lockfiles()` after `copier update` to generate missing cross-platform (`linux_amd64`, `darwin_arm64`) `.terraform.lock.hcl` files for roots declaring `required_providers` (cleaning temporary `.terraform/` directories afterward).
- **Discovery & PR rollout:** Discovers opted-in repos via `GET /installation/repositories --paginate` (covering private and public installed repos filtered by `github.repository_owner`, `not archived`, and `vars.FLEET_SYNC_TOPIC`, default `agent-harness`) with automatic fallback to `GET /search/repositories`, writes a Markdown drift ledger to `$GITHUB_STEP_SUMMARY`, and opens `--draft` update PRs compatible with downstream `pr-governance.yml`.

## 3. Verification Inventory
- **Unit (`--scope unit`):**
  - `tests/test_fleet_sync.py` (100% unit statement coverage of `scripts/fleet_sync.py`, including conflict markers, discovery, and error paths)
  - `tests/test_readme_jinja.py` (downstream `README.md.jinja` starter template contract)
- **Higher-Scope E2E (`--scope integration` & `template-test.yml`):**
  - `tests/integration/test_fleet_sync_e2e.py` (black-box subprocess drift/sync, credential scrubbing, conflict-marker, and failed hook-verification suites)
  - `tests/integration/test_copier_template_e2e.py` (live Copier v9 `copy` and `update` smoke tests)

## Related Decisions
- `docs/adr/ADR-0002-copier-template-sync.md`
- `docs/adr/ADR-0007-fleet-copier-sync.md`
