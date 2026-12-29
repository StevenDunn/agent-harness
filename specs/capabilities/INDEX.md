# Living Capability Baseline Index — Agent Harness

`agent-harness` is a framework-free, spec-driven repository template and Copier v9 blueprint for AI coding agents (`agy` / Gemini CLI and Claude Code). Its living capability baseline is organized into per-domain documents so parallel vertical slices can update Phase 4 baselines without merge conflicts and agents can load only the domain relevant to their task.

| Domain | Capability Document | Scope |
| :--- | :--- | :--- |
| **PR Governance & Contract** | [pr-governance.md](pr-governance.md) | `AGENTS.md`, PR template, `scripts/check_pr_governance.py`, `pr-governance.yml`, `CODEOWNERS`, GitHub Ruleset |
| **Verification Gate & Hooks** | [verification-gate.md](verification-gate.md) | `scripts/verify.py`, `scripts/check_command.py`, `.gemini/hooks.json`, `.claude/settings.json`, `.githooks/`, `ADR-0015` stdlib-only invariant |
| **CI Supply Chain & Toolchains** | [ci-and-toolchains.md](ci-and-toolchains.md) | `.github/workflows/*.yml`, `terraform.yml.jinja`, `mise.toml`, `ruff.toml`, `.devcontainer/`, `.github/dependabot.yml` |
| **Copier Template & Fleet Sync** | [fleet-sync.md](fleet-sync.md) | `copier.yaml`, `scripts/fleet_sync.py`, `fleet-sync.yml`, `template-test.yml`, `docs/runbooks/fleet-copier-sync.md` |
| **Progressive-Disclosure Skills** | [skills.md](skills.md) | `skills/terraform-guardrails/`, `skills/python-fastapi-guardrails/`, `skills/container-supply-chain-guardrails/` |

## Related Decisions & Maps
- `docs/ARCHITECTURE.md` (system architecture, trust boundaries, and template-vs-downstream ownership map)
- `docs/adr/INDEX.md` (`ADR-0001` through `ADR-0015`)
- `docs/SECURITY_CONTROLS.md` (`AH-SEC-01` through `AH-SEC-17`)
