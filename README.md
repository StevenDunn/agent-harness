# Agent Harness

A framework-free, spec-driven repository template for AI coding agents (`agy` / Gemini CLI and Claude Code) with deterministic, fail-closed verification gates.

## Repository Structure

```text
.
├── AGENTS.md                        # Root engineering contract (<150 lines)
├── CLAUDE.md -> AGENTS.md           # Symlink for Claude Code
├── GEMINI.md -> AGENTS.md           # Symlink for agy / Gemini CLI
├── .gemini/
│   └── hooks.json                   # Pre/post-tool guardrail hooks for agy
├── .claude/
│   └── settings.json                # Mirror permissions & hooks for Claude Code
├── .github/
│   └── workflows/
│       └── verify.yml               # CI enforcement running scripts/verify.py
├── skills/                          # Progressive-disclosure domain workflows (agentskills.io)
│   └── terraform-guardrails/
│       └── SKILL.md
├── specs/
│   ├── capabilities/                # Living system baselines
│   └── changes/                     # Active delta specs & execution plans
├── docs/
│   └── adr/
│       ├── INDEX.md                 # Append-only Architecture Decision Record index
│       └── ADR-0001-harness.md
├── scripts/
│   └── verify.py                    # Single-command deterministic verification gate
├── infra/                           # Terraform environments & modules
└── tests/                           # Automated test suite (pytest)
```

## Core Operating Principles

* **Single Root Contract (`AGENTS.md`):** Shared instructions symlinked to `CLAUDE.md` and `GEMINI.md` so both CLIs follow identical rules without duplicating context.
* **Plan Before Edit (`specs/`):** Write or update a delta spec in `specs/changes/<slug>.md` with target files, invariants, and teardown/rollback steps before modifying code.
* **Append-Only Decisions (`docs/adr/`):** Log architectural choices in `docs/adr/INDEX.md` before implementation. Accepted ADRs are immutable; supersede rather than overwrite.
* **Progressive Disclosure (`skills/`):** Keep domain-specific rules (such as `skills/terraform-guardrails/SKILL.md`) out of the root prompt until a task matches.
* **Fail-Closed Gates (`scripts/verify.py` + hooks):** Block destructive commands (`terraform apply -auto-approve`, static IAM key creation) pre-execution and run secret scans, ADR checks, `terraform fmt`/`validate`, `checkov`, and `pytest` automatically after edits and in CI.

## Bootstrapping a New Project

Create a new repository from this GitHub template and run the local verification gate:

```bash
gh repo create <new-repo-name> --template <your-username>/agent-harness --private --clone
cd <new-repo-name>
python3 scripts/verify.py
```

## Verification Gate

Run `python3 scripts/verify.py` locally at any time. Gates execute cheapest-first and skip optional toolchains (`infra/`, `tests/`) until files exist in those directories.