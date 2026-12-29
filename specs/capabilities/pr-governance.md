# Capability Baseline: PR Governance, Engineering Contract & Repository Blueprint

## 1. Root Engineering Contract (`AGENTS.md`)
- Single source of truth (<150 lines) symlinked to `CLAUDE.md` and `GEMINI.md`.
- Enforces 8 operating rules:
  1. **Plan Before Edit** (`specs/changes/<slug>.md`)
  2. **Spec & ADR Discipline** (`docs/adr/INDEX.md`, immutable accepted ADRs)
  3. **Fail-Closed Verification** (`python3 scripts/verify.py`)
  4. **Least Privilege, Tagging & Safety** (OIDC federation splitting read-only Plan/Drift `AWS_PLAN_ROLE_ARN` from protected-branch/environment Write Apply `AWS_APPLY_ROLE_ARN`, no static keys, standard `default_tags`)
  5. **Draft Pull Requests** (`--draft` default)
  6. **Portability & No Hardcoded Personal Identity** (generic defaults, dynamic CI context)
  7. **Vertical Slices Only (Parallel by Default)** (single deployable feature per slice; independent slices execute concurrently on isolated branches from `main` with disjoint file ownership while per-slice Phase 1→4 gates remain sequential; exceptions require explicit prior approval)
  8. **Phased, Gated PR Cadence** (four sequential, approval-gated draft PRs: Preamble → Implementation + File/Function-Scoped Tests → Higher-Scope Tests → Contracts & Living Baseline)

## 2. PR Governance Contract (`.github/pull_request_template.md`, `scripts/check_pr_governance.py`, `.github/workflows/pr-governance.yml`)
- Shipped to all downstream repositories via Copier.
- Declares human-readable motivation (`## Why / Motivation`), vertical slice scope, single active spec (`specs/changes/<slug>.md`, archived to `specs/changes/archive/<slug>.md` in Phase 4), gating PR reference, active slice phase (Phases 1–4), and verification checks (`python3 scripts/verify.py`, Rules 4 & 6).
- Enforced automatically on pull requests (`opened`, `edited`, `reopened`, `synchronize`, `ready_for_review`, `labeled`, `unlabeled`) by least-privilege `.github/workflows/pr-governance.yml` (`contents: read`, `pull-requests: read`, `persist-credentials: false`), which fetches the trusted base-branch copy of `scripts/check_pr_governance.py` (`?ref=${BASE_REF}`) into `/tmp/check_pr_governance.py` (with bootstrap fallback only if not yet on the base branch) so a PR cannot self-bypass governance by modifying its own validator, and invokes `python3 /tmp/check_pr_governance.py --verify-gating-pr`: validates single-phase checkbox selection, phase-to-path boundaries (including rejecting `specs/changes/archive/` in Phase 1 while allowing Phase 4 archival moves, `docs/ARCHITECTURE.md` system-map updates, and recognized Phase 4 config contracts like `*.tfvars.example` and `.env.example` under `infra/`/`app/`/`src/` while blocking runtime code), substantive human-readable `## Why / Motivation` prose on Phase 1 PRs (rejecting empty placeholders or bare file-path lists), `MERGED` state of referenced gating PRs (Phases 2–4), auditable Rule 7 exception markers (`<!-- rule-7-exception: ... -->`, honored only when the maintainer-applied `rule-7-approved` PR label is present via `PR_LABELS` or when the PR author is explicitly listed in `vars.ALLOWED_RULE7_BOTS`), optional `vars.PORTABILITY_DENYLIST` scanning (Rule 6), and a least-privilege dependency-bot allowlist (defaulting to `dependabot[bot]`, configurable or disabled via `vars.ALLOWED_DEPENDENCY_BOTS=none`) fenced strictly to recognized dependency, CI workflow, container, and Terraform manifests while still running Rule 6 portability scans.

- Supports local pre-flight validation via `python3 scripts/check_pr_governance.py --git-diff-base origin/main --phase {1,2,3,4}` (auto-discovering changed files via `git diff --name-only <ref>...HEAD` and checking phase-to-path boundaries + Rule 6 portability without weakening CI's full PR-body and gating-PR enforcement).

## 3. GitHub Repository Governance Blueprint (`.github/CODEOWNERS`, `docs/contracts/github-main-ruleset.json`, `docs/runbooks/branch-protection.md`)
- Starter `.github/CODEOWNERS` (commented template with generic `@<org>/<team>` placeholders, protected via `_skip_if_exists`) covers control-plane paths (`AGENTS.md`, `.github/workflows/`, `.github/CODEOWNERS`, `.gemini/`, `.claude/`, `.githooks/`, `scripts/`, `docs/SECURITY_CONTROLS.md`, `infra/`).
- Portable UI/API-importable `docs/contracts/github-main-ruleset.json` (syntax-validated fail-closed by `scripts/verify.py`) targets `~DEFAULT_BRANCH` with deletion and force-push blocks, PR review/code-owner/thread-resolution rules, and required status checks (`verify`, `pr-governance`).
- Downstream-distributed `docs/runbooks/branch-protection.md` documents `CODEOWNERS` customization, UI/`gh api` ruleset import, and solo-maintainer adjustments.
- Stdlib-only `scripts/scaffold.py` (`slice <slug>` and `adr <slug>`) scaffolds standardized 4-phase change plans under `specs/changes/` and auto-numbered ADRs registered in `docs/adr/INDEX.md` non-destructively (refusing to overwrite existing plans/ADRs or invalid slugs).

## 4. Verification Inventory
- **Unit (`--scope unit`):**
  - `tests/test_pr_governance.py` (19 tests)
  - `tests/test_governance_blueprint.py` (3 tests)
  - `tests/test_capabilities_index.py` (1 test enforcing `specs/capabilities/INDEX.md` completeness and zero broken links)
  - `tests/test_scaffold.py` (3 tests for `scripts/scaffold.py`)
- **Higher-Scope E2E (`--scope integration`):**
  - `tests/integration/test_pr_governance_e2e.py` (16 black-box subprocess tests)
  - `tests/integration/test_scaffold_e2e.py` (1 black-box subprocess test)

## Related Decisions
- `docs/adr/ADR-0001-harness.md`
- `docs/adr/ADR-0004-vertical-slices-and-pr-cadence.md`
- `docs/adr/ADR-0006-pr-governance-ci.md`
- `docs/adr/ADR-0012-github-repository-governance-blueprint.md`
- `docs/adr/ADR-0013-parallel-vertical-slices.md`
