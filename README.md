# Agent Harness

A framework-free, spec-driven repository template for AI coding agents (`agy` / Gemini CLI and Claude Code) with deterministic, fail-closed verification gates.

## Repository Structure

```text
.
├── .gitignore                       # Starter ignore rules (Python, Terraform, .env*, scan outputs)
├── AGENTS.md                        # Root engineering contract (<150 lines)
├── CLAUDE.md -> AGENTS.md           # Symlink for Claude Code
├── GEMINI.md -> AGENTS.md           # Symlink for agy / Gemini CLI
├── .gemini/
│   └── hooks.json                   # Pre/post-tool guardrail hooks for agy
├── .claude/
│   └── settings.json                # Mirror permissions & hooks for Claude Code
├── .githooks/
│   ├── pre-commit                   # Editor-agnostic Git hook running --scope hook
│   └── pre-push                     # Editor-agnostic Git hook running --scope unit
├── .devcontainer/
│   ├── devcontainer.json            # Non-root Ubuntu 24.04 Dev Container delegating to mise.toml
│   └── devcontainer.json.jinja      # Renders project name & conditional Terraform extension
├── .github/
│   ├── CODEOWNERS                   # Starter code ownership blueprint (protected via _skip_if_exists)
│   ├── dependabot.yml               # Weekly Dependabot updates for GitHub Actions (opt-in pip)
│   ├── pull_request_template.md     # 4-phase vertical-slice PR checklist & gating PR link
│   └── workflows/
│       ├── verify.yml               # Always-on file/function-scoped gate (scripts/verify.py)
│       ├── higher-scope-tests.yml   # Decoupled integration/E2E/security workflow (--scope integration)
│       ├── pr-governance.yml        # Automated PR phase, gating-PR & Rule 6 portability checks
│       ├── fleet-sync.yml           # Template-only central fleet Copier sync (excluded by Copier)
│       └── template-test.yml        # Template-only Copier v9 smoke test (excluded by Copier)
├── skills/                          # Progressive-disclosure domain workflows (agentskills.io)
│   ├── container-supply-chain-guardrails/
│   │   └── SKILL.md
│   ├── python-fastapi-guardrails/
│   │   └── SKILL.md
│   └── terraform-guardrails/
│       └── SKILL.md
├── specs/
│   ├── capabilities/                # Living system baselines (template-only excluded by Copier)
│   │   └── INDEX.md
│   └── changes/                     # Active delta specs & execution plans (template-only excluded)
│       └── archive/                 # Completed slice plans archived in Phase 4
├── docs/
│   ├── ARCHITECTURE.md              # System architecture & ownership boundary map (excluded by Copier)
│   ├── SECURITY_CONTROLS.md         # Living security control register
│   ├── SECURITY_CONTROLS.md.jinja   # Starter control register rendered for new repos
│   ├── contracts/
│   │   └── github-main-ruleset.json # Portable UI/API-importable default-branch ruleset contract
│   ├── runbooks/
│   │   ├── branch-protection.md     # Operator runbook for CODEOWNERS & GitHub Rulesets
│   │   └── fleet-copier-sync.md     # Template-only operator runbook for fleet sync (excluded)
│   └── adr/
│       ├── INDEX.md                 # Append-only Architecture Decision Record index
│       ├── INDEX.md.jinja           # Renders clean ADR-0001-only INDEX.md for new repos
│       ├── ADR-0001-harness.md      # Shared baseline ADR copied to downstream repos
│       ├── ADR-0002-copier-template-sync.md          # Template-only ADR (excluded by Copier)
│       ├── ADR-0003-python-docker-security-guardrails.md  # Template-only ADR (excluded by Copier)
│       ├── ADR-0004-vertical-slices-and-pr-cadence.md     # Template-only ADR (excluded by Copier)
│       ├── ADR-0005-decoupled-test-scopes.md              # Template-only ADR (excluded by Copier)
│       ├── ADR-0006-pr-governance-ci.md                   # Template-only ADR (excluded by Copier)
│       ├── ADR-0007-fleet-copier-sync.md                  # Template-only ADR (excluded by Copier)
│       ├── ADR-0008-pinned-toolchain-mise-devcontainer.md # Template-only ADR (excluded by Copier)
│       ├── ADR-0009-fast-hook-verification-scope.md       # Template-only ADR (excluded by Copier)
│       ├── ADR-0010-ci-supply-chain-pinning.md            # Template-only ADR (excluded by Copier)
│       ├── ADR-0011-editor-agnostic-git-hooks.md          # Template-only ADR (excluded by Copier)
│       ├── ADR-0012-github-repository-governance-blueprint.md # Template-only ADR (excluded by Copier)
│       └── ADR-0013-parallel-vertical-slices.md           # Template-only ADR (excluded by Copier)
├── scripts/
│   ├── _harness_constants.py        # Shared stdlib-only constants for verify.py & fleet_sync.py
│   ├── check_command.py             # Shared regex PreToolUse command guardrail (Gemini + Claude)
│   ├── check_pr_governance.py       # Fail-closed PR governance & Rule 6 portability validator
│   ├── fleet_sync.py                # Template-only central fleet drift/sync CLI (excluded)
│   ├── scaffold.py                  # Stdlib-only slice & ADR scaffolding CLI
│   └── verify.py                    # Single-command deterministic verification gate
├── mise.toml                        # Pinned local & Dev Container toolchain versions + tasks
├── mise.toml.jinja                  # Renders conditional Terraform/TFLint pins for new repos
├── ruff.toml                        # Starter Python 3.12 Ruff lint configuration
├── .harness.toml                    # Optional additive-only verify.py config (_skip_if_exists)
├── README.md.jinja                  # Renders clean downstream starter README.md (_skip_if_exists)
├── copier.yaml                      # Copier template config (excluded from generated repos)
├── {{_copier_conf.answers_file}}.jinja  # Renders .copier-answers.yml for copier update
├── infra/                           # Terraform environments & modules
└── tests/                           # Automated test suite (pytest; template self-tests excluded)
```

## Core Operating Principles

* **Single Root Contract (`AGENTS.md`):** Shared instructions symlinked to `CLAUDE.md` and `GEMINI.md` so both CLIs follow identical rules without duplicating context.
* **Vertical Slices Only — Parallel by Default (Rule 7):** Build in vertical slices that each deliver a single deployable feature, working multiple independent slices concurrently on isolated branches from `main` with disjoint file ownership (serializing only explicit file/contract dependencies); exceptions require explicit user approval beforehand.
* **Phased, Approval-Gated PR Cadence (Rule 8):** Deliver every vertical slice as four sequential draft PRs (never bundled):
  1. **PR 1 — Preamble:** Single slice change plan (`specs/changes/<slug>.md`) covering all four phases, ADRs (`docs/adr/`), design preamble, and a human-readable `## Why / Motivation` narrative explaining the ADR context and spec goal *(approval gates PR 2)*.
  2. **PR 2 — Implementation + File/Function-Scoped Tests:** Production code with tightly coupled unit tests, linting, and file-/function-level checks that always execute in the same CI/CD workflow *(gated on PR 1; gates PR 3)*.
  3. **PR 3 — Higher-Scope Tests:** Integration, security, E2E, and other higher-scope tests decoupled from individual files so execution cadence can vary independently *(gated on PR 2; gates PR 4)*.
  4. **PR 4 — Contracts & Living Baseline:** Living capability baseline (`specs/capabilities/<slice>.md`), living security control register (`docs/SECURITY_CONTROLS.md`), system architecture map ([`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md), when system boundaries or flows change), applicable interface/config contracts, `README.md`, and archiving the completed change plan from `specs/changes/<slug>.md` to `specs/changes/archive/<slug>.md` *(always required; gated on PRs 1–3)*.
* **Append-Only Decisions (`docs/adr/`):** Log architectural choices in `docs/adr/INDEX.md` before implementation. Accepted ADRs are immutable; supersede rather than overwrite.
* **Progressive Disclosure (`skills/`):** Keep domain-specific rules (`terraform-guardrails`, `python-fastapi-guardrails`, `container-supply-chain-guardrails`) out of the root prompt until a task matches.
* **Fail-Closed Gates (`scripts/verify.py` + hooks):** Block destructive commands (`terraform apply -auto-approve`, `terraform destroy -auto-approve`, static IAM key creation, AWS org account closure) pre-execution and run secret scans (built-in regex + Gitleaks), JSON config validation, Dockerfile hardening checks, ADR checks, Semgrep SAST, Trivy config scans, `terraform fmt`/`validate`, `tflint`, `checkov`, and `pytest` automatically after edits and in CI.

## Bootstrapping a New Project

Install [Copier](https://copier.readthedocs.io/) (`>=9.0.0`), scaffold a new repository from `agent-harness` (instead of GitHub's "Use this template", so template-only files are excluded and `.copier-answers.yml` is generated), push it to GitHub, and run the local verification gate:

```bash
copier copy gh:<owner>/agent-harness <new-repo-name>
cd <new-repo-name>
git init && git add -A && git commit -m "Initial commit from agent-harness"
gh repo create <new-repo-name> --private --source=. --remote=origin --push
python3 scripts/verify.py
```

## Syncing Harness Updates

Copier records the template version and answers in `.copier-answers.yml`. Whenever a new SemVer tag (e.g., `v0.1.0`, `v0.2.0`, `v0.3.0`) is pushed to `agent-harness`, pull harness updates into any downstream repository with a clean working tree:

```bash
copier check-update
copier update
python3 scripts/verify.py
```

Project-owned files (`.gitignore`, `README.md`, `docs/adr/INDEX.md`, `docs/SECURITY_CONTROLS.md`, `.github/workflows/higher-scope-tests.yml`, `.github/workflows/terraform.yml`, `.github/dependabot.yml`, `.github/CODEOWNERS`, `mise.toml`, `.devcontainer/devcontainer.json`, `ruff.toml`, `.harness.toml`) are protected via `_skip_if_exists`, and `CLAUDE.md`/`GEMINI.md` symlinks are preserved automatically.

To adopt Copier in an existing repository created before `.copier-answers.yml` tracking (e.g., via GitHub Templates), run `copier copy gh:<owner>/agent-harness .` once inside the repo to generate `.copier-answers.yml` and commit it.

### Releasing a Harness Version

After merging changes to `main` in `agent-harness`, tag the release so `copier update` resolves it:

```bash
git tag v0.4.0
git push origin v0.4.0
```

### Automated Fleet Sync (Central Fan-Out)

`.github/workflows/fleet-sync.yml` and `scripts/fleet_sync.py` (template-only, excluded from downstream copies) audit Copier drift on a weekly schedule and open `--draft` `copier update` pull requests across opted-in downstream repositories tagged with topic `agent-harness` (configurable via `vars.FLEET_SYNC_TOPIC`) whenever a new `v*` tag is pushed. See [docs/runbooks/fleet-copier-sync.md](docs/runbooks/fleet-copier-sync.md) for least-privilege GitHub App setup and dry-run instructions.

## Reproducible Toolchain (`mise` & Dev Container)

`mise.toml` is the single source of truth for pinned local and container tool versions (kept in lockstep with `.github/workflows/verify.yml`):

```bash
mise install                        # Install pinned python, ruff, gitleaks, trivy (and terraform/tflint when enabled)
mise run setup-hooks                # Enable editor-agnostic local Git hooks (.githooks/pre-commit & pre-push)
mise run doctor                     # Verify workstation readiness (Python, hooks, .harness.toml, pinned tools)
mise run verify-hook                # Run sub-second PostToolUse hook gates
mise run verify                     # Run default file/function-scoped verification gates
mise run verify-all                 # Run all verification gates and higher-scope suites
mise run new-slice -- <slug>        # Scaffold specs/changes/<slug>.md
mise run new-adr -- <slug>          # Scaffold next docs/adr/ADR-NNNN-<slug>.md & register in INDEX.md
mise run check-pr -- --phase <1-4>  # Local PR phase & Rule 6 portability pre-flight before pushing
```

Without `mise`, enable the same native Git hooks directly via `git config core.hooksPath .githooks`. For zero-setup containerized environments (VS Code Dev Containers or GitHub Codespaces), `.devcontainer/devcontainer.json` launches a non-root (`vscode`) Ubuntu 24.04 container with `gh` and `mise`, runs `mise trust && mise install`, and activates `.githooks/` automatically. `mise.toml`, `ruff.toml`, and `.devcontainer/devcontainer.json` are all syntax-checked fail-closed by `scripts/verify.py`.

## Verification Gate & CI Supply-Chain Hardening

`scripts/verify.py` executes cheapest-first and separates sub-second `PostToolUse` checks, file-/function-scoped checks, and higher-scope test suites (`tests/integration/`, `tests/e2e/`, `tests/security/`):

```bash
python3 scripts/verify.py --scope hook         # Sub-second PostToolUse hook checks only
python3 scripts/verify.py                      # Default (--scope unit): full file/function-scoped gates
python3 scripts/verify.py --scope integration  # Decoupled integration/e2e/security suites only
python3 scripts/verify.py --scope all          # Everything
```

### Customizing Verification (`.harness.toml`)

Downstream repositories never need to edit `scripts/verify.py` (which stays Copier-managed). Instead, declare strictly **additive-only** skip directories, extra JSON/TOML config files, or stack-specific gates in `.harness.toml` (protected via `_skip_if_exists`, validated fail-closed via stdlib `tomllib`, and executed with `shell=False`):

```toml
[verify]
extra_skip_dirs = ["node_modules", "dist"]
extra_json_configs = ["config/settings.json"]
extra_toml_configs = ["pyproject.toml"]

[[verify.extra_gates]]
name = "Go Unit Tests"
command = ["go", "test", "./..."]
scope = "unit"        # "hook" | "unit" (default) | "integration"
required_tool = "go"  # optional: local [skip] if absent, fail-closed in CI
```

Optional toolchains (`infra/`, `tests/`, `Dockerfile`, `app/`/`src/`) are skipped automatically until matching files exist. Higher-scope tests run in `.github/workflows/higher-scope-tests.yml` so you can tune their CI triggers independently of `.github/workflows/verify.yml`. All GitHub Actions across `.github/workflows/*.yml` are pinned to immutable 40-character commit SHAs, Trivy and Gitleaks downloads are verified against official SHA-256 digests (`sha256sum -c -`) prior to extraction, CI `pip` tools are exact-pinned, and starter `.github/dependabot.yml` keeps `github-actions` patched weekly (with a commented opt-in `pip` block to uncomment once a repo adds `requirements.txt` or `pyproject.toml`).

## Automated PR Governance & Server-Side Branch Protection

`.github/workflows/pr-governance.yml` runs `scripts/check_pr_governance.py --verify-gating-pr` on every pull request (`opened`, `edited`, `reopened`, `synchronize`, `ready_for_review`) with read-only permissions (`contents: read`, `pull-requests: read`). It enforces:

- **Single-phase selection & path boundaries (Rule 8):** Exactly one `Phase 1..4` checkbox checked and changed files scoped to that phase.
- **Human-readable Phase 1 motivation (Rule 8):** Phase 1 (Preamble) PRs must include a substantive `## Why / Motivation` narrative explaining the problem context and goal (rejecting empty placeholders or bare file lists).
- **Merged gating PRs (Rule 8):** Phases 2–4 must reference `#<pr-number>` on the `Gating PR` line and each referenced PR must be `MERGED`.
- **Auditable exceptions (Rule 7):** User-approved cross-cutting exceptions may include `<!-- rule-7-exception: <reason> -->`.
- **Least-privilege dependency bot allowlist:** Automated PRs from `dependabot[bot]` bypass Phase 1–4 checkboxes strictly when modifying recognized dependency, CI workflow, container, or Terraform manifests (blocking `AGENTS.md`, `scripts/`, hooks, or security control edits) while still enforcing Rule 6 portability scanning. Override with a comma-separated list or disable via the `ALLOWED_DEPENDENCY_BOTS` Actions variable (`none`).
- **Optional Rule 6 portability denylist:** Set a comma-separated `PORTABILITY_DENYLIST` GitHub Actions repository/organization variable (empty by default so the template stays portable) to fail PRs containing personal handles or internal org identifiers.
- **Server-side branch protection & `CODEOWNERS`:** Activate the starter `.github/CODEOWNERS` blueprint and apply `docs/contracts/github-main-ruleset.json` (requiring `verify` and `pr-governance` status checks and PR reviews on `~DEFAULT_BRANCH`) via [docs/runbooks/branch-protection.md](docs/runbooks/branch-protection.md).