# Runbook: Central Fleet Copier Sync Orchestrator

This runbook describes how to configure and operate `.github/workflows/fleet-sync.yml` and `scripts/fleet_sync.py` (Option A — Central Fan-Out, ADR-0007) to audit Copier drift and roll out `agent-harness` updates across opted-in downstream repositories via draft pull requests.

> **Template-only:** This runbook, `.github/workflows/fleet-sync.yml`, and `scripts/fleet_sync.py` are excluded in `copier.yaml` and are never copied into downstream repositories.

## 1. Prerequisites

1. Downstream repositories must have a committed `.copier-answers.yml` (created via `copier copy gh:<owner>/agent-harness <repo>`).
2. Add the GitHub repository topic `agent-harness` (or your custom `FLEET_SYNC_TOPIC` value) to every downstream repository you want included in automated discovery. When authenticated with a GitHub App installation token, `scripts/fleet_sync.py` queries `GET /installation/repositories --paginate` first (discovering both private and public opted-in repositories immediately with zero search-index lag) and falls back automatically to `GET /search/repositories` for non-App personal tokens used locally.
3. Releases in `agent-harness` must be tagged with SemVer tags (`vX.Y.Z`, e.g., `v0.4.0`).

## 2. Create a Least-Privilege GitHub App (No Personal PATs)

To satisfy `AGENTS.md` Rules 4 and 6, authenticate fleet sync with a dedicated GitHub App rather than a personal access token:

1. In GitHub **Settings → Developer settings → GitHub Apps → New GitHub App**, create an app (e.g., `<org>-agent-harness-sync`).
2. Disable webhooks (not needed).
3. Grant the minimum repository permissions:
   - **Contents:** Read & write (create sync branches and commit updated harness files)
   - **Pull requests:** Read & write (open/update `--draft` sync PRs)
   - **Workflows:** Read & write (required when harness upgrades modify `.github/workflows/*.yml`)
   - **Metadata:** Read-only (mandatory default)
4. Note the **Client ID** (or numeric **App ID**) on the **General** page, then open **Credentials → Key pairs → New key** to download a private key (`.pem`).
5. Install the GitHub App on your account/organization, scoping access strictly to the opted-in downstream repositories (or all opted-in repos managed by the harness).

## 3. Configure Repository Secrets & Variables on `agent-harness`

In your `agent-harness` repository (**Settings → Secrets and variables → Actions**):

| Type | Name | Value | Required |
| :--- | :--- | :--- | :--- |
| Secret | `FLEET_SYNC_APP_CLIENT_ID` | GitHub App Client ID (`Iv...`) — preferred (`FLEET_SYNC_APP_ID` is also supported as a backwards-compatible fallback) | Required for live `--mode sync` and private repo discovery |
| Secret | `FLEET_SYNC_APP_PRIVATE_KEY` | Full PEM private key contents | Required for live `--mode sync` and private repo discovery |
| Variable | `FLEET_SYNC_TOPIC` | Topic used to discover downstream repos (default: `agent-harness`) | Optional |

> If `FLEET_SYNC_APP_CLIENT_ID` / `FLEET_SYNC_APP_ID` or `FLEET_SYNC_APP_PRIVATE_KEY` are unset, `.github/workflows/fleet-sync.yml` emits a warning and safely falls back to a read-only drift audit instead of failing tag pushes.

## 4. Operating Procedures

### Audit Drift (Read-Only)
- Trigger **Actions → Fleet Copier Sync → Run workflow** with `mode=drift` (default), or wait for the weekly Monday 14:00 UTC schedule.
- Inspect the **Fleet Copier Drift Ledger** table in the GitHub Actions Job Summary (`$GITHUB_STEP_SUMMARY`).

### Plan a Rollout (Dry-Run Sync)
- Trigger **Actions → Fleet Copier Sync → Run workflow** with `mode=sync`, `dry_run=true` (and optional `repos` CSV or `target_version`).
- Verify which repositories are marked `outdated` and would receive `chore/copier-update-<tag>` draft PRs.

### Roll Out a New Harness Release
- Push a SemVer tag (`git tag v0.4.0 && git push origin v0.4.0`), or dispatch `mode=sync` with `dry_run=false`.
- For each outdated repository, `scripts/fleet_sync.py` (using scoped `GIT_CONFIG_*` env vars to delegate HTTPS auth to `gh auth git-credential` with `GIT_TERMINAL_PROMPT=0`, never mutating `~/.gitconfig`):
  1. Clones into an isolated temporary directory and checks out `chore/copier-update-<tag>`.
  2. Runs `copier update --defaults --skip-answered --conflict inline --vcs-ref <tag>`.
  3. Automatically generates missing cross-platform (`linux_amd64`, `darwin_arm64`) `.terraform.lock.hcl` files for any Terraform root declaring `required_providers` without a lockfile (and removes temporary `.terraform/` directories).
  4. Runs `python3 scripts/verify.py --scope hook` (with scrubbed credentials) and checks for `<<<<<<<` inline conflict markers.
  5. Pushes the branch and opens (or updates) a **draft PR** (`--draft`) carrying `<!-- rule-7-exception: Automated Copier harness sync to <tag> -->` so downstream `.github/workflows/pr-governance.yml` validates cleanly while keeping human review mandatory.

### Local CLI Usage
No global `gh auth setup-git` is required — as long as `gh` is authenticated (or `GH_TOKEN` is exported), `scripts/fleet_sync.py` scopes git credential auth per subprocess automatically:
```bash
# Read-only drift check against specific repos
python3 scripts/fleet_sync.py --mode drift --repos <owner>/<repo-a>,<owner>/<repo-b>

# Dry-run sync plan against topic-discovered repos
python3 scripts/fleet_sync.py --mode sync --dry-run --owner <owner> --topic agent-harness
```

## 5. Rollback / Troubleshooting
- **Inline conflict markers (`<<<<<<<`) in a sync draft PR:** Check out the `chore/copier-update-<tag>` branch locally, resolve conflicts, run `python3 scripts/verify.py`, push, and mark ready for review.
- **Unwanted rollout:** Close the draft PRs and delete `chore/copier-update-<tag>` branches in downstream repos; no changes are ever auto-merged.
- **Revoking access:** Uninstall the GitHub App or rotate `FLEET_SYNC_APP_PRIVATE_KEY` immediately in GitHub App settings.
