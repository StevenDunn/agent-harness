# Delta Plan: Python/FastAPI, Docker, Trivy & Semgrep Guardrails

## Goal
Extend `agent-harness` with progressive-disclosure skills and auto-detected, fail-closed verification gates for Python/FastAPI applications, hardened multi-stage Docker containers, Trivy vulnerability/misconfiguration scanning, and Semgrep SAST.

## Target Files
- `specs/changes/python-docker-security-guardrails.md` (this delta plan)
- `docs/adr/ADR-0003-python-docker-security-guardrails.md`
- `docs/adr/INDEX.md` (append ADR-0003)
- `skills/python-fastapi-guardrails/SKILL.md`
- `skills/container-supply-chain-guardrails/SKILL.md`
- `scripts/verify.py` (auto-detect Dockerfile hardening checks, Trivy, and Semgrep when installed/applicable)
- `.github/workflows/verify.yml` (auto-install `requirements.txt`, Trivy, and Semgrep when Python/Dockerfile/infra files exist)
- `README.md` (document new skills and security gates)

## Invariants
1. Existing Terraform, Checkov, TFLint, pytest, secret-scan, JSON-hook, and ADR-index gates remain unchanged and fail-closed.
2. New skills follow the `agentskills.io` `SKILL.md` progressive-disclosure format and require no new interactive Copier prompts on `copier update`.
3. `scripts/verify.py` auto-detects `Dockerfile` and Python source directories (`app/`, `src/`), runs deterministic Dockerfile hardening checks unconditionally when a `Dockerfile` exists, and runs `trivy` / `semgrep` when installed on `PATH` (skipping cleanly with `[skip]` when absent locally, while CI installs and enforces them fail-closed).
4. `python3 scripts/verify.py` passes cleanly on `agent-harness` itself.

## Rollback Steps
1. Close the draft PR or revert the commit on `main`.
2. Remove `skills/python-fastapi-guardrails/`, `skills/container-supply-chain-guardrails/`, `docs/adr/ADR-0003-python-docker-security-guardrails.md`, and `specs/changes/python-docker-security-guardrails.md`, and restore `docs/adr/INDEX.md`, `scripts/verify.py`, `.github/workflows/verify.yml`, and `README.md`.
