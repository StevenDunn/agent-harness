# Runbook: Server-Side Branch Protection & `CODEOWNERS` Setup

Local agent hooks (`.gemini/hooks.json`, `.claude/settings.json`), local Git hooks (`.githooks/`), and CI workflows (`verify.yml`, `pr-governance.yml`) provide fast deterministic feedback, but GitHub repository settings are the **authoritative enforcement boundary** that blocks direct pushes, force-pushes, and merges with failing checks.

Follow this runbook once after creating a new repository from `agent-harness`.

## 1. Activate `.github/CODEOWNERS`

`.github/CODEOWNERS` ships with commented starter ownership rules covering the harness control plane (`AGENTS.md`, `.github/workflows/`, `.github/CODEOWNERS`, `.gemini/`, `.claude/`, `.githooks/`, `scripts/`, `docs/SECURITY_CONTROLS.md`, `infra/`).

1. Open `.github/CODEOWNERS` and replace `@<org>/<team>`, `@<org>/<platform-team>`, and `@<org>/<security-team>` with your real GitHub team slugs or handles.
2. Uncomment the rules you want to enforce.
3. Commit the change on a branch and open a PR. Because `.github/CODEOWNERS` is protected under `_skip_if_exists` in `copier.yaml`, future `copier update` runs will preserve your ownership assignments.

## 2. Apply the Default-Branch Ruleset (`docs/contracts/github-main-ruleset.json`)

`docs/contracts/github-main-ruleset.json` targets `~DEFAULT_BRANCH` and enforces:
- Block branch deletion (`deletion`) and force-pushes (`non_fast_forward`).
- Require pull requests with approving review, stale-review dismissal on push, code-owner review, and resolved review threads (`pull_request`).
- Require strict up-to-date status checks: `verify` and `pr-governance` (`required_status_checks`).

### Option A — Apply via GitHub CLI (`gh api`)

```bash
gh api \
  --method POST \
  -H "Accept: application/vnd.github+json" \
  "repos/<owner>/<repo>/rulesets" \
  --input docs/contracts/github-main-ruleset.json
```

### Option B — Import via GitHub Web UI

1. Navigate to **Settings → Rules → Rulesets** in your GitHub repository.
2. Click **New ruleset → Import a ruleset** and select `docs/contracts/github-main-ruleset.json`.
3. Review the target (`~DEFAULT_BRANCH`) and required checks (`verify`, `pr-governance`), then click **Create**.

## 3. Solo-Maintainer Adjustment (Optional)

GitHub does not allow PR authors to approve their own pull requests. If you maintain a repository solo:
- Set `required_approving_review_count` to `0` (while keeping `pull_request` enabled and `verify` + `pr-governance` required status checks active), **or**
- Add the **Repository Admin** role (`actor_id: 5`, `actor_type: "RepositoryRole"`, `bypass_mode: "pull_request"`) to `bypass_actors` in GitHub Settings after importing so direct pushes remain blocked while you can merge your own green PRs.

## 4. Verification

Confirm the ruleset is active:

```bash
gh api "repos/<owner>/<repo>/rulesets" --jq '.[] | {id, name, enforcement}'
```
