# Living Capability Baseline: Agent Harness

## Overview
`agent-harness` is a framework-free, spec-driven repository template and Copier v9 blueprint for AI coding agents (`agy` / Gemini CLI and Claude Code). It enforces deterministic, fail-closed verification gates, progressive-disclosure domain guardrails, and an approval-gated vertical-slice delivery cadence.

## Core Capabilities & Contracts

### 1. Root Engineering Contract (`AGENTS.md`)
- Single source of truth (<150 lines) symlinked to `CLAUDE.md` and `GEMINI.md`.
- Enforces 8 operating rules:
  1. **Plan Before Edit** (`specs/changes/<slug>.md`)
  2. **Spec & ADR Discipline** (`docs/adr/INDEX.md`, immutable accepted ADRs)
  3. **Fail-Closed Verification** (`python3 scripts/verify.py`)
  4. **Least Privilege, Tagging & Safety** (OIDC federation, no static keys, standard `default_tags`)
  5. **Draft Pull Requests** (`--draft` default)
  6. **Portability & No Hardcoded Personal Identity** (generic defaults, dynamic CI context)
  7. **Vertical Slices Only** (single deployable feature per slice; exceptions require explicit prior approval)
  8. **Phased, Gated PR Cadence** (four sequential, approval-gated draft PRs: Preamble → Implementation + File/Function-Scoped Tests → Higher-Scope Tests → Contracts & Living Baseline)

### 2. PR Governance Contract (`.github/pull_request_template.md`)
- Shipped to all downstream repositories via Copier.
- Declares vertical slice scope, single active spec (`specs/changes/<slug>.md`), gating PR reference, active slice phase (Phases 1–4), and verification checks (`python3 scripts/verify.py`, Rules 4 & 6).

### 3. Pre/Post-Tool Guardrail Hooks
- `.gemini/hooks.json` (`agy` / Gemini CLI) and `.claude/settings.json` (Claude Code) maintain exact parity:
  - **PreToolUse:** Exit code `2` blocking `terraform apply -auto-approve`, `terraform destroy -auto-approve`, `rm -rf /`, `aws iam create-access-key`, and `aws organizations close-account`.
  - **PostToolUse:** Runs `python3 scripts/verify.py` automatically after file writes/edits.

### 4. Deterministic Verification Gate (`scripts/verify.py` & `.github/workflows/verify.yml`)
- Executes fail-closed checks cheapest-first:
  - Hardcoded secret scan (`AKIA*`, `ASIA*`, `aws_secret_access_key`, `ghp_*`, `github_pat_*`)
  - JSON syntax validation (`.gemini/hooks.json`, `.claude/settings.json`)
  - Dockerfile hardening validation (`.dockerignore` presence, non-root final `USER`)
  - ADR index presence (`docs/adr/INDEX.md`)
  - `pytest` discovery under `tests/` (`test_*.py`, `*_test.py`)
  - Semgrep SAST (`p/python`, `p/owasp-top-ten`) when `app/` or `src/` contains `.py` files
  - Trivy config scanning (`CRITICAL,HIGH`) when `Dockerfile` exists
  - Terraform format, `init -backend=false`, `validate` (per `infra/envs/<env>/`), optional TFLint (when `.tflint.hcl` exists), and Checkov policy scanning when `infra/` contains `.tf` files
- Emits GitHub Actions `::error` annotations when `GITHUB_ACTIONS=true`.

### 5. Progressive-Disclosure Skills (`skills/`)
- `skills/terraform-guardrails/SKILL.md`: AWS/Terraform IAM, OIDC, S3/SG hardening, Checkov, TFLint, portability.
- `skills/python-fastapi-guardrails/SKILL.md`: Parameterized SQL, Pydantic `extra="forbid"`, fail-closed config, security headers, Semgrep remediation.
- `skills/container-supply-chain-guardrails/SKILL.md`: Multi-stage distroless/scratch images, non-root UID, read-only rootfs, `.dockerignore`, `@sha256:` pinning, Syft SBOM, Trivy, Cosign, SLSA.

### 6. Copier Template & Sync Contract (`copier.yaml`)
- `_min_copier_version: "9.0.0"`, `_preserve_symlinks: true`.
- Renders `.copier-answers.yml` via `{{_copier_conf.answers_file}}.jinja`, clean `docs/adr/INDEX.md` via `docs/adr/INDEX.md.jinja`, and starter `docs/SECURITY_CONTROLS.md` via `docs/SECURITY_CONTROLS.md.jinja`.
- Excludes template-internal artifacts (`copier.yaml`, `/specs/changes/`, `/specs/capabilities/`, `/tests/`, `/docs/adr/ADR-*.md` except `ADR-0001-harness.md`, and `/skills/terraform-guardrails/` when `include_terraform` is `false`).
- Protects downstream project-owned files via `_skip_if_exists`: `README.md`, `docs/adr/INDEX.md`, `docs/SECURITY_CONTROLS.md`.

### 7. Verification Inventory (Template Self-Tests)
- **File/Function-Scoped Unit Tests:** `tests/test_harness_contract.py` (7 tests covering contract rules, symlinks, PR template, hook parity, Copier config, and `verify.py` helpers).
- **Higher-Scope E2E Tests:** `tests/integration/test_verify_e2e.py` (14 black-box subprocess tests validating `scripts/verify.py` and both `PreToolUse` hooks end-to-end).

## Related Decisions
- `docs/adr/ADR-0001-harness.md`
- `docs/adr/ADR-0002-copier-template-sync.md`
- `docs/adr/ADR-0003-python-docker-security-guardrails.md`
- `docs/adr/ADR-0004-vertical-slices-and-pr-cadence.md`
