# Change Plan: Enforce Container Base Image `@sha256:` Digest Pinning in `scripts/verify.py`

## Goal & Motivation
Although `skills/container-supply-chain-guardrails/SKILL.md` mandates immutable `@sha256:` digest pinning for container base images, `validate_dockerfile()` in `scripts/verify.py` currently checks only `.dockerignore` presence and a non-root final `USER`. As a result, mutable base image tags such as `FROM python:3.12-slim` or `FROM ubuntu:latest` pass local hooks and CI without error, exposing builds to silent upstream tag mutation and supply-chain drift. This slice strengthens `validate_dockerfile()` in `scripts/verify.py` to fail closed whenever any external `FROM` base image lacks a 64-character `@sha256:<hex>` digest (while permitting `FROM scratch` and references to earlier `AS <stage>` build stages).

## Target Files Across Phases
- **Phase 1 (Preamble):**
  - `specs/changes/verify-dockerfile-digest-pinning.md`
- **Phase 2 (Implementation + Unit Tests):**
  - `scripts/verify.py` (extend `validate_dockerfile()` to require `@sha256:[0-9a-f]{64}` on every external `FROM` image while allowing `scratch` and intra-Dockerfile `AS <stage>` references; serialized behind `verify-terraform-test-autodiscovery` Phase 2 on `scripts/verify.py`)
  - `tests/test_dockerfile_pinning.py`
- **Phase 3 (Higher-Scope E2E Tests):**
  - `tests/integration/test_dockerfile_pinning_e2e.py` (black-box subprocess E2E test verifying `scripts/verify.py --scope hook` and `--scope unit` fail closed on unpinned `FROM` images and pass with `@sha256:` pinned multi-stage Dockerfiles)
- **Phase 4 (Contracts & Living Baseline):**
  - `specs/capabilities/agent-harness.md`
  - `docs/SECURITY_CONTROLS.md`
  - Archive `specs/changes/verify-dockerfile-digest-pinning.md` → `specs/changes/archive/verify-dockerfile-digest-pinning.md`

## Invariants
1. **Immutable Base Images:** Every external `FROM [--platform=...] <image> [AS <stage>]` instruction in `Dockerfile` must pin a 64-character lowercase hex `@sha256:` digest (e.g., `FROM python:3.12-slim@sha256:<64-hex>` or `FROM gcr.io/distroless/static-debian12@sha256:<64-hex>`).
2. **Valid Exemptions:** `FROM scratch` (case-insensitive) and references to previously declared `AS <stage>` aliases within the same `Dockerfile` are permitted without `@sha256:`.
3. **Sub-Second Enforcement:** Runs inside `validate_dockerfile()` during both `--scope hook` (`PostToolUse` / `pre-commit`) and `--scope unit` / CI.

## Verification Strategy
- **Phase 2:** `pytest -q tests/test_dockerfile_pinning.py` and `python3 scripts/verify.py`.
- **Phase 3:** `python3 scripts/verify.py --scope all` including `tests/integration/test_dockerfile_pinning_e2e.py`.

## Rollback Steps
1. Revert the Phase 2–4 commits to restore the prior `validate_dockerfile()` checks and living baseline.
2. Re-run `python3 scripts/verify.py --scope all`.
