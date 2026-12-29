# Change Plan: Enforce `persist-credentials: false` on All `actions/checkout` Steps

## Goal & Motivation
By default, `actions/checkout` persists the job's `GITHUB_TOKEN` (base64-encoded) in `.git/config` on disk for the duration of the job. In workflows that run third-party tools (`pytest`, `checkov`, `semgrep`, `terraform`, `infracost`) or hold write-scoped permissions (`pull-requests: write` in `plan`/`infracost`, `issues: write` in `drift`), any compromised dependency or script can read `.git/config` and exfiltrate the token. None of the workflows in `agent-harness` rely on persisted checkout credentials (all GitHub API/git operations inject `GH_TOKEN` explicitly per step or use scoped `GIT_CONFIG_*` auth). This slice sets `persist-credentials: false` on every `actions/checkout` step across all workflows and enforces it via unit and E2E contract tests.

## Target Files Across Phases
- **Phase 1 (Preamble):**
  - `specs/changes/ci-checkout-no-persist-credentials.md`
- **Phase 2 (Implementation + Unit Tests):**
  - `.github/workflows/verify.yml`, `.github/workflows/higher-scope-tests.yml`, `.github/workflows/template-test.yml`, `.github/workflows/fleet-sync.yml`, `.github/workflows/terraform.yml.jinja` (add `persist-credentials: false` to every `actions/checkout` step; `.github/workflows/pr-governance.yml` is updated in parallel by `pr-governance-trusted-base-script`)
  - `tests/test_supply_chain.py` (enforce `persist-credentials: false` on every `actions/checkout` step across `.github/workflows/*.yml` and `.github/workflows/terraform.yml.jinja`)
- **Phase 3 (Higher-Scope E2E Tests):**
  - `tests/integration/test_ci_hygiene_e2e.py` (verify downstream-propagated workflows preserve `persist-credentials: false` on every `actions/checkout` step)
- **Phase 4 (Contracts & Living Baseline):**
  - `specs/capabilities/agent-harness.md`
  - `docs/SECURITY_CONTROLS.md`
  - Archive `specs/changes/ci-checkout-no-persist-credentials.md` → `specs/changes/archive/ci-checkout-no-persist-credentials.md`

## Invariants
1. **No Persisted Checkout Tokens:** Every `actions/checkout@<sha>` step in every workflow (`.github/workflows/*.yml` and `.github/workflows/terraform.yml.jinja`) explicitly sets `persist-credentials: false`.
2. **Automated Regression Gate:** `tests/test_supply_chain.py` fails closed if any future `actions/checkout` step omits `persist-credentials: false`.

## Verification Strategy
- **Phase 2:** `pytest -q tests/test_supply_chain.py` and `python3 scripts/verify.py`.
- **Phase 3:** `python3 scripts/verify.py --scope all`.

## Rollback Steps
1. Revert the Phase 2–4 commits to remove `persist-credentials: false` and the supply-chain assertion.
2. Re-run `python3 scripts/verify.py --scope all`.
