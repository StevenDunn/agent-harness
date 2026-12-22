# ADR-0003: Python/FastAPI, Container Supply-Chain, Trivy & Semgrep Guardrails

- **Status:** Accepted
- **Date:** 2026-12-22
- **Deciders:** Steven Dunn

## Context
Downstream application repositories seeded from `agent-harness` (such as `hardened-container-supply-chain`) build Python/FastAPI services packaged into hardened multi-stage containers with shift-left Trivy and Semgrep security gates. Previously, `agent-harness` only shipped `skills/terraform-guardrails/SKILL.md` and Terraform/Checkov/pytest gates in `scripts/verify.py`.

## Decision
1. **Add Two Progressive-Disclosure Skills:**
   - `skills/python-fastapi-guardrails/SKILL.md`: Enforces parameterized SQL, strict Pydantic `extra="forbid"` schemas, fail-closed database configuration outside `local`, hardened security response headers, disabled OpenAPI docs outside `local`, negative security tests, and Semgrep SAST remediation rules.
   - `skills/container-supply-chain-guardrails/SKILL.md`: Enforces multi-stage distroless / `FROM scratch` Dockerfiles, non-root execution (`USER 65532:65532`), read-only root filesystem compatibility, `<30 MiB` compressed transfer budgets, `.dockerignore` hygiene, immutable `@sha256:` digests, Syft CycloneDX SBOMs, Trivy `CRITICAL`/`HIGH` fail-closed scanning, keyless Sigstore Cosign signing/verification, and SLSA build provenance.
2. **Extend `scripts/verify.py` with Auto-Detected Security Gates:**
   - When `Dockerfile` exists: run a deterministic Python check verifying non-root `USER` in the final stage (no `USER root`/`USER 0`), and run `trivy config --severity CRITICAL,HIGH --exit-code 1 .` when `trivy` is on `PATH` (printing `[skip]` locally if not installed).
   - When Python application code exists (`app/` or `src/`): run `semgrep --config p/python --config p/owasp-top-ten --error --quiet` when `semgrep` is on `PATH` (printing `[skip]` locally if not installed).
3. **Wire CI Enforcement in `.github/workflows/verify.yml`:**
   - Install `requirements.txt` alongside `pytest` when both `tests/` and `requirements.txt` exist.
   - Install and run `trivy` when `Dockerfile` or `infra/` exists, and `semgrep` when `app/` or `src/` contains `.py` files, so CI enforces all security gates fail-closed without breaking local offline workflows.
4. **Zero-Prompt `copier update` Compatibility:**
   - Include both new skills directly under `skills/` without adding new Copier questionnaire prompts so downstream repos can run `copier update` non-interactively.

## Consequences
- **Positive:** Consistent shift-left Python, Docker, Trivy, and Semgrep standards across all downstream application repositories; zero context bloat until a task matches the skill; local offline runs remain fast while CI enforces full SAST/misconfiguration scanning.
- **Negative:** CI runs for repos with `app/` or `Dockerfile` take ~20–40s longer to install and execute Semgrep/Trivy.
- **Alternatives Rejected:**
  - *Hard-requiring `trivy` and `semgrep` binaries on every local machine:* Breaks offline/sandboxed agent environments where only Python/pytest are preinstalled.
  - *Embedding Python/Docker rules directly into `AGENTS.md`:* Bloats the root contract beyond 150 lines for Terraform-only repos.
