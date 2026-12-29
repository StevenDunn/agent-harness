# Architecture — Agent Harness

`agent-harness` is a framework-free, spec-driven repository template and Copier v9 blueprint for AI coding agents (`agy` / Gemini CLI and Claude Code). All control-plane scripts (`scripts/*.py`) are strictly Python 3.12 stdlib-only (`ADR-0015`) so local hooks and minimal CI workflows run with zero dependency installation.

## 1. Template vs. Downstream Ownership Boundaries

```mermaid
flowchart LR
  AH["agent-harness (Template Repo)"] -->|"Copier v9 copy / update"| DR["Downstream Repository"]
  AH -.->|"Excluded (Template-Only)"| TO["copier.yaml, pytest.ini, fleet_sync.py,<br/>template-test.yml, fleet-sync.yml,<br/>specs/changes/, specs/capabilities/,<br/>tests/, docs/ARCHITECTURE.md"]
  DR --> CM["Copier-Managed (Upgraded on Sync)<br/>AGENTS.md, scripts/verify.py,<br/>scripts/check_command.py, .githooks/,<br/>scripts/check_pr_governance.py,<br/>verify.yml, pr-governance.yml, skills/"]
  DR --> SO["Downstream-Owned (_skip_if_exists)<br/>README.md, .gitignore, .harness.toml,<br/>mise.toml, ruff.toml, .devcontainer/,<br/>CODEOWNERS, dependabot.yml,<br/>higher-scope-tests.yml, terraform.yml"]
```

| Ownership Tier | Behavior on `copier update` | Representative Files |
| :--- | :--- | :--- |
| **Copier-Managed** | Centrally upgraded via Fleet Sync draft PRs | `AGENTS.md` (symlinked to `CLAUDE.md`/`GEMINI.md`), `scripts/verify.py`, `scripts/_harness_constants.py`, `scripts/check_command.py`, `scripts/check_pr_governance.py`, `scripts/scaffold.py`, `.githooks/`, `.gemini/`, `.claude/`, `.github/workflows/verify.yml`, `.github/workflows/pr-governance.yml`, `skills/` |
| **Downstream-Owned (`_skip_if_exists`)** | Seeded once on `copier copy`; never overwritten on update | `README.md`, `.gitignore`, `.harness.toml`, `docs/adr/INDEX.md`, `docs/SECURITY_CONTROLS.md`, `.github/CODEOWNERS`, `.github/dependabot.yml`, `.github/workflows/higher-scope-tests.yml`, `.github/workflows/terraform.yml`, `mise.toml`, `ruff.toml`, `.devcontainer/devcontainer.json` |
| **Template-Only (`_exclude`)** | Never copied into downstream repositories | `copier.yaml`, `pytest.ini`, `scripts/fleet_sync.py`, `.github/workflows/fleet-sync.yml`, `.github/workflows/template-test.yml`, `docs/runbooks/fleet-copier-sync.md`, `docs/ARCHITECTURE.md`, `specs/changes/`, `specs/capabilities/`, `tests/`, template-internal `docs/adr/ADR-*.md` |

## 2. Four-Tier Fail-Closed Verification Pipeline

```mermaid
flowchart TD
  A["Tier 0: PreToolUse Hook<br/>scripts/check_command.py"] -->|"Blocks auto-approve, rm -rf /,<br/>IAM keys, rule-7-approved self-label"| B["Tier 1: --scope hook<br/>PostToolUse & .githooks/pre-commit"]
  B -->|"Sub-second: secrets (AWS/GH/PEM),<br/>JSON/TOML, Dockerfile, Ruff, tf fmt"| C["Tier 2: --scope unit (default)<br/>.githooks/pre-push & verify.yml"]
  C -->|"Gitleaks, unit pytest, Semgrep, Trivy,<br/>tf lockfile/FinOps/validate/test, Checkov"| D["Tier 3: --scope integration<br/>higher-scope-tests.yml"]
  D -->|"Decoupled tests/integration/,<br/>tests/e2e/, tests/security/"| E["Merge to main<br/>(Ruleset: verify + pr-governance)"]
```

## 3. Trusted-Base PR Governance & Option C Authorization

```mermaid
sequenceDiagram
  participant PR as Pull Request (Untrusted Head)
  participant WF as pr-governance.yml
  participant Base as Base Branch (main)
  participant Maint as Human Maintainer

  PR->>WF: opened / edited / synchronize / labeled / unlabeled
  WF->>Base: gh api contents/scripts/check_pr_governance.py?ref=BASE_REF
  Base-->>WF: Trusted validator written to /tmp/check_pr_governance.py
  WF->>WF: Run /tmp/check_pr_governance.py --verify-gating-pr
  Note over WF: Validates single Phase 1-4 checkbox,<br/>phase-to-path boundaries, Phase 1 Why/Motivation,<br/>MERGED gating PR, Rule 6 portability denylist
  alt Rule 7 Exception Declared
    Maint->>PR: Apply rule-7-approved label (blocked for agents via PreToolUse)
    WF->>WF: Authorize only via rule-7-approved label or vars.ALLOWED_RULE7_BOTS
  end
```

## 4. Central Fleet Copier Sync Topology

```mermaid
flowchart LR
  Tag["Tag push v* / Weekly / Dispatch"] --> FSW["fleet-sync.yml<br/>(GitHub App Token)"]
  FSW --> FS["scripts/fleet_sync.py"]
  FS -->|"GET /installation/repositories"| Disc["Discover Opted-In Repos<br/>(topic: agent-harness)"]
  Disc -->|"Scoped GIT_CONFIG_* auth"| Clone["Clone + copier update (no --trust)"]
  Clone -->|"Scrubbed env + --scope hook"| Ver["Downstream scripts/verify.py"]
  Ver -->|"Scrubbed env + --no-verify"| PR["Open --draft Sync PR<br/>(Downstream CI runs full verify)"]
```
