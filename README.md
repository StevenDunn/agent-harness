# Agent Harness

**Guardrails, verification, and PR discipline for repositories built with AI coding agents.**

`agent-harness` is a reusable [Copier](https://copier.readthedocs.io/) template for teams using AI coding tools (`agy` / Gemini CLI and Claude Code). Instead of hoping an agent remembers your rules, the repository enforces them automatically through shared instructions (`AGENTS.md`), local Git hooks, a single-command verification gate (`scripts/verify.py`), and GitHub Actions workflows.

All control-plane scripts under `scripts/` use **Python 3.12 stdlib only** — no extra runtime dependencies required.

---

## Quick Start

### 1. Create a New Repository from This Template

Install [Copier](https://copier.readthedocs.io/) (`>= 9.0.0`) and scaffold your project (use Copier rather than GitHub's "Use this template" button so template-only files are excluded and `.copier-answers.yml` is created for future updates):

```bash
copier copy gh:<owner>/agent-harness <new-repo-name>
cd <new-repo-name>
git init && git add -A && git commit -m "Initial commit from agent-harness"
gh repo create <new-repo-name> --private --source=. --remote=origin --push
```

### 2. Set Up Your Workstation

Install the pinned toolchain via [`mise`](https://mise.jdx.dev/), enable local Git hooks, and verify everything is ready:

```bash
mise install
mise run setup-hooks
mise run doctor
```

> **No `mise`?** Activate the native Git hooks with `git config core.hooksPath .githooks` and run `python3 scripts/verify.py --doctor`.
> **Prefer containers?** Open the repo in VS Code Dev Containers or GitHub Codespaces — `.devcontainer/devcontainer.json` installs `mise`, pinned tools, and Git hooks automatically as non-root `vscode`.

---

## Day-to-Day Commands

| Task | With `mise` | Without `mise` |
| :--- | :--- | :--- |
| Check workstation health | `mise run doctor` | `python3 scripts/verify.py --doctor` |
| Start a new feature plan | `mise run new-slice -- <slug>` | `python3 scripts/scaffold.py slice <slug>` |
| Create a numbered ADR | `mise run new-adr -- <slug>` | `python3 scripts/scaffold.py adr <slug>` |
| Fast pre-commit checks | `mise run verify-hook` | `python3 scripts/verify.py --scope hook` |
| Default unit & lint gate | `mise run verify` | `python3 scripts/verify.py` |
| Full suite (unit + E2E) | `mise run verify-all` | `python3 scripts/verify.py --scope all` |
| Pre-flight PR governance | `mise run check-pr -- --phase <1-4>` | `python3 scripts/check_pr_governance.py --git-diff-base main --phase <1-4>` |

---

## How Changes Ship (4-Phase Vertical Slices)

Every feature is delivered as a small vertical slice across **four approval-gated draft PRs** (defined in [`AGENTS.md`](AGENTS.md) and enforced automatically by `.github/workflows/pr-governance.yml`):

| Phase | What Goes in the PR | Why It's Separate |
| :--- | :--- | :--- |
| **1 — Plan** | `specs/changes/<slug>.md` (and any ADRs under `docs/adr/`) + a human-readable `## Why / Motivation` section | Agree on the design and problem context before any code is written |
| **2 — Implementation** | Production code + tightly coupled unit tests and linting | Fast, focused review of behavior and unit checks |
| **3 — Higher-Scope Tests** | Integration, E2E, or security tests (`tests/integration/`, `tests/e2e/`, `tests/security/`) | Decoupled suites that can run on their own CI cadence |
| **4 — Baseline & Archive** | Living docs (`specs/capabilities/`, `docs/SECURITY_CONTROLS.md`, `docs/ARCHITECTURE.md`, `README.md`) + archive the plan | Keeps documentation accurate once code and tests are merged |

Independent slices run in parallel on separate branches from `main`. Cross-cutting exceptions require an explicit `<!-- rule-7-exception: <reason> -->` comment authorized by a maintainer applying the `rule-7-approved` label.

---

## What the Guardrails Protect You From

- **Dangerous shell commands (before execution):** `scripts/check_command.py` blocks unapproved `terraform apply`/`destroy -auto-approve`, `rm -rf /`, static AWS IAM key creation, AWS account closure, and agent self-labeling of `rule-7-approved`.
- **Leaked secrets & broken configs (sub-second):** `--scope hook` scans for AWS/GitHub/PEM secrets, validates JSON/TOML configs, checks Dockerfile digest pinning and non-root `USER`, and runs `ruff` and `terraform fmt`.
- **Policy, security, and FinOps regressions (pre-push & CI):** `--scope unit` adds Gitleaks, unit `pytest`, Semgrep SAST, Trivy, Terraform lockfile/FinOps/validate/`terraform test`, TFLint, and Checkov — automatically skipping optional toolchains until matching files exist.
- **CI supply-chain tampering:** All GitHub Actions are pinned to 40-char commit SHAs with `persist-credentials: false`, `timeout-minutes: 10`, SHA-256 tarball verification, and weekly Dependabot updates.
- **Bypassing review rules:** `.github/workflows/pr-governance.yml` fetches `scripts/check_pr_governance.py` from the trusted base branch, enforces phase boundaries and merged gating PRs, scans optional `PORTABILITY_DENYLIST` terms (Rule 6), and pairs with `docs/contracts/github-main-ruleset.json` (see [docs/runbooks/branch-protection.md](docs/runbooks/branch-protection.md)).

---

### Customizing Verification (`.harness.toml`)

Downstream repositories never need to edit `scripts/verify.py` (which stays Copier-managed). Instead, add stack-specific checks, skip directories, or extra JSON/TOML config paths in `.harness.toml` (strictly **additive-only**, parsed with stdlib `tomllib`, and executed with `shell=False`):

```toml
[verify]
extra_skip_dirs = ["node_modules", "dist"]
extra_json_configs = ["config/settings.json"]
extra_toml_configs = ["pyproject.toml"]

[[verify.extra_gates]]
name = "Go Unit Tests"
command = ["go", "test", "./..."]
scope = "unit"        # "hook" | "unit" (default) | "integration"
required_tool = "go"  # optional: skips locally if missing, fails closed in CI
```

---

## Keeping Downstream Repos Up to Date

### Pull Updates Manually

Whenever a new SemVer tag is pushed to `agent-harness`, pull updates into any downstream repo with a clean working tree:

```bash
copier check-update
copier update
python3 scripts/verify.py
```

Your project-owned files are protected via `_skip_if_exists` and will never be overwritten on update: `.gitignore`, `README.md`, `docs/adr/INDEX.md`, `docs/SECURITY_CONTROLS.md`, `.github/workflows/higher-scope-tests.yml`, `.github/workflows/terraform.yml`, `.github/dependabot.yml`, `.github/CODEOWNERS`, `mise.toml`, `.devcontainer/devcontainer.json`, `ruff.toml`, and `.harness.toml`.

> **Adopting Copier in an existing repo?** Run `copier copy gh:<owner>/agent-harness .` once to generate `.copier-answers.yml` and commit it.

### Automated Fleet Sync (Template Repo Only)

Pushing a new SemVer tag (e.g., `git tag -a v0.12.0 -m "Release v0.12.0" && git push origin v0.12.0`) triggers `.github/workflows/fleet-sync.yml` (`scripts/fleet_sync.py`), which discovers opted-in repositories tagged with topic `agent-harness` (configurable via `vars.FLEET_SYNC_TOPIC`), audits drift, and opens draft `copier update` PRs. See [docs/runbooks/fleet-copier-sync.md](docs/runbooks/fleet-copier-sync.md) for GitHub App setup and dry-run usage.

---

## Repository Structure

```text
.
├── AGENTS.md                        # Shared engineering contract (symlinked by CLAUDE.md & GEMINI.md)
├── .gemini/ & .claude/              # Agent PreToolUse / PostToolUse hook wiring
├── .githooks/                       # Editor-agnostic pre-commit (--scope hook) & pre-push (--scope unit)
├── .devcontainer/                   # Non-root Ubuntu 24.04 Dev Container delegating to mise.toml
├── .github/workflows/               # verify, higher-scope-tests, pr-governance, terraform.yml.jinja, template-only sync/smoke
├── scripts/                         # Stdlib-only control plane: verify.py, scaffold.py, check_command.py, check_pr_governance.py, fleet_sync.py
├── skills/                          # Progressive-disclosure domain guides (Terraform, Python/FastAPI, Containers)
├── docs/                            # ARCHITECTURE.md, SECURITY_CONTROLS.md, adr/INDEX.md, contracts/, runbooks/
├── specs/                           # Template-only living capability baselines (capabilities/) & slice plans (changes/)
├── tests/                           # Unit & higher-scope E2E suites (template-only; 100% unit statement coverage on scripts/*.py)
├── mise.toml & ruff.toml            # Pinned local/CI tool versions, task shortcuts, and Python 3.12 lint config
├── .harness.toml                    # Optional additive-only downstream verification config
├── copier.yaml & *.jinja            # Copier v9 template definition and starter templates (README, mise, workflows, docs)
└── pytest.ini                       # Template-only strict pytest configuration (excluded by Copier)
```

### Further Reading
- **System boundaries & diagrams:** [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- **Architectural decisions (ADRs):** [docs/adr/INDEX.md](docs/adr/INDEX.md)
- **Security control register:** [docs/SECURITY_CONTROLS.md](docs/SECURITY_CONTROLS.md)
- **Living capability baselines:** [specs/capabilities/INDEX.md](specs/capabilities/INDEX.md)
- **Branch protection runbook:** [docs/runbooks/branch-protection.md](docs/runbooks/branch-protection.md)
- **Fleet Copier sync runbook:** [docs/runbooks/fleet-copier-sync.md](docs/runbooks/fleet-copier-sync.md)