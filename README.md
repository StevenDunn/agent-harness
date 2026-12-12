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
