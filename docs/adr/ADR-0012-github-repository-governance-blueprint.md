# ADR-0012: GitHub Repository Governance Blueprint (`CODEOWNERS` & Default-Branch Ruleset)

- **Status:** Accepted
- **Date:** 2026-12-24
- **Deciders:** Platform Engineering

## Context
Local guardrails (`.gemini/hooks.json`, `.claude/settings.json`, `.githooks/`) and CI workflows (`.github/workflows/verify.yml`, `.github/workflows/pr-governance.yml`) provide strong deterministic feedback, but they are only **authoritative security boundaries** when GitHub itself blocks direct pushes, force-pushes, branch deletion, and merges without green status checks and human code-owner review.

Because GitHub branch rulesets live in repository settings outside Git history, newly bootstrapped downstream repositories often ship without branch protection or review ownership on high-leverage control-plane files (`AGENTS.md`, `.github/workflows/`, `scripts/`, `docs/SECURITY_CONTROLS.md`). At the same time, Rule 6 prohibits hardcoding personal usernames or organization-specific team handles into the template.

## Decision
1. **Starter `.github/CODEOWNERS` (Protected via `_skip_if_exists`):** Ship a commented, portable `.github/CODEOWNERS` blueprint covering default ownership and high-leverage governance paths (`AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `.github/workflows/`, `.github/CODEOWNERS`, `.gemini/`, `.claude/`, `.githooks/`, `scripts/`, `docs/SECURITY_CONTROLS.md`, `infra/`) using generic placeholders (`@<org>/<team>`). Using commented template entries prevents GitHub CODEOWNERS syntax errors on fresh forks while making ownership activation a two-minute find-and-replace. Protect `.github/CODEOWNERS` via `_skip_if_exists` in `copier.yaml` so downstream teams own it permanently across `copier update`.
2. **Portable GitHub Ruleset Contract (`docs/contracts/github-main-ruleset.json`):** Ship an API- and UI-importable strict-JSON GitHub Repository Ruleset targeting `~DEFAULT_BRANCH` that enforces:
   - Block branch deletion (`deletion`) and force-pushes (`non_fast_forward`).
   - Require pull requests with approving review, stale-review dismissal on push, code-owner review, and review-thread resolution (`pull_request`).
   - Require strict up-to-date status checks `verify` and `pr-governance` (`required_status_checks`).
3. **Fail-Closed JSON Integrity:** Register `docs/contracts/github-main-ruleset.json` in `scripts/verify.py` `JSON_CONFIG_FILES` so malformed edits fail closed in both `--scope hook` and `--scope unit`.
4. **Operator Runbook (`docs/runbooks/branch-protection.md`):** Ship a downstream-distributed runbook explaining how to activate `.github/CODEOWNERS` and import `docs/contracts/github-main-ruleset.json` via the GitHub UI or `gh api`, including guidance for solo maintainers vs. multi-engineer teams.

## Consequences
- **Positive:** Completes defense-in-depth by closing the gap between client-side/CI guardrails and server-side GitHub merge enforcement, using portable, version-controlled contracts distributed to every Copier-bootstrapped repository.
- **Negative / Trade-offs:** Applying a GitHub Ruleset still requires a one-time repository-admin action (via GitHub UI, `gh api`, or Terraform GitHub provider) after repo creation because Git cannot self-configure GitHub API settings.
- **Portability (Rule 6):** Zero personal handles, repository slugs, or numeric org/actor IDs are committed.
