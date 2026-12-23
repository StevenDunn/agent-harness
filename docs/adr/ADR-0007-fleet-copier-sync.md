# ADR-0007: Central Fleet Copier Sync Orchestrator (Option A — Central Fan-Out)

- **Status:** Accepted
- **Date:** 2026-12-23
- **Deciders:** Platform Engineering

## Context
ADR-0002 adopted Copier v9 with `.copier-answers.yml` so downstream repositories can pull harness upgrades via `copier update`. As the number of downstream repositories grows, running `copier update` manually in each repository does not scale, creates version drift across the fleet, and makes it hard to tell which repositories are behind the latest harness SemVer release. We need an automated, portable, least-privilege mechanism to detect drift and open draft update pull requests across downstream repositories without duplicating scheduling boilerplate or secrets in every downstream repo.

## Decision
Adopt **Option A — Central Fleet Fan-Out** hosted solely in the template repository (`agent-harness`) and excluded from downstream copies:

1. **Zero-Dependency Orchestrator CLI (`scripts/fleet_sync.py`):**
   - Supports two modes:
     - `--mode drift`: Discovers opted-in downstream repositories dynamically (via explicit `--repos` list or GitHub repository topic search scoped to `--owner` + `--topic`, defaulting to `agent-harness`, excluding the template repo itself), inspects each repo's `.copier-answers.yml` (`_commit`), compares against the target SemVer release tag (`vX.Y.Z`), checks for open `chore/copier-update-*` PRs, and renders a Markdown **Fleet Drift Ledger** (printed to stdout and optional `--summary-file` for `$GITHUB_STEP_SUMMARY`).
     - `--mode sync` (with `--dry-run` support): For each outdated repository, clones into an isolated temporary workspace, creates/updates branch `chore/copier-update-<tag>`, runs `copier update --defaults --skip-answered --conflict inline --vcs-ref <tag>`, executes `python3 scripts/verify.py` (capturing verification status and any inline conflict markers), pushes the branch, and opens or updates a **draft pull request** (`--draft`, `AGENTS.md` Rule 5).
   - **Compatibility with Downstream PR Governance (ADR-0006):** Generated sync draft PR bodies include an auditable `<!-- rule-7-exception: Automated Copier harness sync to <tag> -->` marker so downstream `.github/workflows/pr-governance.yml` passes without requiring a prior downstream Phase 1 PR while still enforcing Rule 6 portability scanning and human review.
2. **Central GitHub Actions Workflow (`.github/workflows/fleet-sync.yml`):**
   - Triggers on pushed SemVer tags (`v*`), weekly `schedule`, and `workflow_dispatch` (`mode: drift|sync`, `dry_run: true|false`, optional `repos` CSV, optional `target_version`).
   - Authenticates via a scoped **GitHub App installation token** (`actions/create-github-app-token@v2` using repository/environment secrets `FLEET_SYNC_APP_ID` and `FLEET_SYNC_APP_PRIVATE_KEY`) rather than a long-lived personal access token (Rule 4).
   - Uses dynamic context (`${{ github.repository_owner }}`, `${{ github.repository }}`) and optional repo variable `FLEET_SYNC_TOPIC` (default `"agent-harness"`) so zero personal handles or repository names are hardcoded (Rule 6).
   - Publishes the drift ledger to `$GITHUB_STEP_SUMMARY`.
3. **Strict Template-Only Exclusion (`copier.yaml`):**
   - Exclude `.github/workflows/fleet-sync.yml`, `/scripts/fleet_sync.py`, and `/docs/runbooks/fleet-copier-sync.md` in `copier.yaml` `_exclude` so downstream repositories never inherit the central orchestrator.

## Consequences
- **Positive:** Single place to manage credentials, schedule, and fleet-wide drift visibility; zero secret distribution to downstream repos; every downstream upgrade arrives as a verified, human-reviewed draft PR preserving `_skip_if_exists` files.
- **Negative:** Requires one-time operator setup of a least-privilege GitHub App (`contents: write`, `pull_requests: write`, `workflows: write`, `metadata: read`) and tagging opted-in downstream repositories with the configured topic (default `agent-harness`).
- **Alternatives Rejected:**
  - *Option B — Downstream Pull Workflow (workflow copied into every repo):* Duplicates scheduled Actions runs across every downstream repo and complicates token/workflow-permission management when updates modify `.github/workflows/`.
  - *Personal Access Token (PAT) authentication:* Ties fleet automation to an individual user identity with overly broad repository scope, violating Rules 4 and 6.
