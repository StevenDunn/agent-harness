# Change Plan: Human-Friendly README Rewrite and Living Capability Docs Polish

## Goal & Motivation
A Technical Writer audit of `main` (plus direct user feedback that `README.md` currently feels inscrutable) identified four documentation usability and maintainability issues:
1. `README.md` opens with an 80-line hardcoded ASCII directory tree before explaining what the repo does or how to use it in 60 seconds, and that tree is already stale (missing `ADR-0014`–`ADR-0016`, `pytest.ini`, and `terraform.yml.jinja`).
2. `README.md` reads like an internal spec dump (including a 62-word wall-of-text bullet) rather than a clear, welcoming guide for a human developer trying to understand what `agent-harness` is, how to bootstrap a repo, and what day-to-day commands to run.
3. `specs/capabilities/verification-gate.md`, `specs/capabilities/ci-and-toolchains.md`, and `specs/capabilities/fleet-sync.md` hardcode brittle per-file test counts (which rot on every PR), and `fleet-sync.md` contains a single 130-word bullet.

This slice rewrites `README.md` in plain, human-friendly language (putting "What Is This?" and "Quick Start" first, using scannable tables, and keeping an evergreen high-level layout), adds a lightweight doc-hygiene unit check, and cleans up the living capability baselines in Phase 4.

## Target Files Across Phases
- **Phase 1 (Preamble):**
  - `specs/changes/docs-human-friendly-readme-and-baselines.md`
- **Phase 2 (Implementation + Unit Tests):**
  - `README.md` (human-friendly rewrite preserving required `.harness.toml` and `_skip_if_exists` contract sections)
  - `tests/test_harness_contract.py` (verify Quick Start precedes Repository Structure and zero broken relative Markdown links across active docs)
- **Phase 3 (Higher-Scope Tests):**
  - **N/A** — pure Markdown documentation and static unit-level link/structure check; no runtime script or CI workflow behavior changes.
- **Phase 4 (Contracts & Living Baseline):**
  - `specs/capabilities/verification-gate.md` (replace brittle per-file test counts with concise contract descriptions)
  - `specs/capabilities/ci-and-toolchains.md` (replace brittle per-file test counts with concise contract descriptions)
  - `specs/capabilities/fleet-sync.md` (replace brittle per-file test counts and break the 130-word orchestrator bullet into scannable sub-bullets)
  - Archive `specs/changes/docs-human-friendly-readme-and-baselines.md` → `specs/changes/archive/docs-human-friendly-readme-and-baselines.md`

## Invariants
1. `README.md` preserves `### Customizing Verification (`.harness.toml`)`, `[[verify.extra_gates]]`, and all `_skip_if_exists` file names documented in `copier.yaml`.
2. Zero broken relative Markdown links across active `.md` files (excluding `specs/changes/archive/`).
3. Unit statement coverage across `scripts/*.py` remains pegged at 100.0%.

## Verification Strategy
- **Phase 2:** `python3 scripts/verify.py`
- **Phase 4:** `python3 scripts/verify.py --scope all`

## Rollback Steps
1. Revert the Phase 2 and Phase 4 commits.
2. Re-run `python3 scripts/verify.py --scope all`.
