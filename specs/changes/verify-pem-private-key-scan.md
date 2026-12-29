# Change Plan: Block Committed PEM Private Keys in Fast `scripts/verify.py` Secret Scan

## Goal & Motivation
In `--scope hook` (`PostToolUse` and `.githooks/pre-commit`) and on developer machines without `gitleaks` installed, `scan_secrets()` in `scripts/verify.py` is the primary sub-second secret-leak guardrail. Currently `SECRET_PATTERNS` catches AWS access keys (`AKIA*`/`ASIA*`), `aws_secret_access_key`, and GitHub PATs (`ghp_*`/`github_pat_*`), but does **not** detect PEM private key headers (`-----BEGIN ... PRIVATE KEY-----`) such as GitHub App `.pem` keys, SSH keys, or TLS private keys. This slice adds PEM private key detection to `SECRET_PATTERNS` so committed private keys fail closed immediately at sub-second `--scope hook` time.

## Target Files Across Phases
- **Phase 1 (Preamble):**
  - `specs/changes/verify-pem-private-key-scan.md`
- **Phase 2 (Implementation + Unit Tests):**
  - `scripts/verify.py` (add `-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----` regex to `SECRET_PATTERNS`, ensuring `scripts/verify.py` itself does not false-positive on its own regex literal)
  - `tests/test_pem_secret_scan.py` (unit tests covering RSA, EC, OPENSSH, PKCS#8 private key headers and confirming clean files pass)
- **Phase 3 (Higher-Scope E2E Tests):**
  - `tests/integration/test_pem_secret_scan_e2e.py` (black-box subprocess E2E test verifying `scripts/verify.py --scope hook` fails closed on committed PEM private keys)
- **Phase 4 (Contracts & Living Baseline):**
  - `specs/capabilities/agent-harness.md`
  - `docs/SECURITY_CONTROLS.md`
  - Archive `specs/changes/verify-pem-private-key-scan.md` → `specs/changes/archive/verify-pem-private-key-scan.md`

## Invariants
1. **Zero Self-Triggering:** The regex pattern in `scripts/verify.py` (and test fixtures in `tests/`) must not trigger `scan_secrets()` on the repository itself (e.g., construct the header via string concatenation or character classes that do not match the literal regex).
2. **Broad PEM Coverage:** Catches `RSA PRIVATE KEY`, `EC PRIVATE KEY`, `OPENSSH PRIVATE KEY`, `DSA PRIVATE KEY`, `ENCRYPTED PRIVATE KEY`, and generic `PRIVATE KEY` headers in both `--scope hook` and `--scope unit`.

## Verification Strategy
- **Phase 2:** `pytest -q tests/test_pem_secret_scan.py` and `python3 scripts/verify.py`.
- **Phase 3:** `python3 scripts/verify.py --scope all`.

## Rollback Steps
1. Revert the Phase 2–4 commits to remove the PEM pattern from `SECRET_PATTERNS`.
2. Re-run `python3 scripts/verify.py --scope all`.
