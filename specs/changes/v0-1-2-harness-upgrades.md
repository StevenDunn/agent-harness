# Change Plan: Harness v0.1.2 Upgrades (TFLint, Node 24 Actions, Expanded Secret Scan & Org Guardrails)

## Goal
Back-propagate field-tested engineering guardrails into `agent-harness` ahead of tagging `v0.1.2`:
1. Sync `AGENTS.md` (and symlinked `GEMINI.md`/`CLAUDE.md`) with Rule #5 (Draft PRs by default), explicit provider `default_tags` schema enforcement, and `tflint` command guidance.
2. Add optional `.tflint.hcl`-triggered `tflint --init` + `tflint --recursive` gates and expanded secret scanning (`ASIA...` temporary AWS keys, GitHub `ghp_`/`github_pat_` tokens) in `scripts/verify.py`.
3. Upgrade `.github/workflows/verify.yml` to Node 24-compatible action majors (`actions/checkout@v7`, `actions/setup-python@v7`, `hashicorp/setup-terraform@v4`) and conditionally install `terraform-linters/setup-tflint@v6` when `.tflint.hcl` is present.
4. Block `aws organizations close-account` in `.gemini/hooks.json` and `.claude/settings.json`.
5. Fix the unclosed code fence and spelling typo in `skills/terraform-guardrails/SKILL.md` and document immutable OIDC subject claims + `tflint`.

## Target Files
- `specs/changes/v0-1-2-harness-upgrades.md` (add — this change plan; excluded from downstream copies by `copier.yaml`)
- `AGENTS.md` (edit — add Rule #5 Draft PRs, tag schema in Rule #4, `tflint` command)
- `scripts/verify.py` (edit — expand `SECRET_PATTERNS`, add optional `.tflint.hcl`-gated `tflint --init` & `tflint --recursive`)
- `.github/workflows/verify.yml` (edit — bump to Node 24 action majors, detect `.tflint.hcl`, conditionally setup `tflint`)
- `.gemini/hooks.json` (edit — add `aws organizations close-account` block)
- `.claude/settings.json` (edit — add `aws organizations close-account` deny & hook block)
- `skills/terraform-guardrails/SKILL.md` (edit — close fenced code block, fix `justification` typo, document immutable/environment OIDC claims and `tflint`)

## Invariants
- Existing repos without `.tflint.hcl` skip `tflint` cleanly with zero regressions.
- `scripts/verify.py` retains `scan_secrets()`, `validate_json_configs()`, and `SKIP_DIRS` signatures for downstream unit-test compatibility.
- Both `.gemini/hooks.json` and `.claude/settings.json` remain valid JSON.
- `python3 scripts/verify.py` passes cleanly inside `agent-harness`.

## Rollback Steps
1. Revert the commit or close the draft PR without merging.
2. Delete local branch `feat/v0-1-2-harness-upgrades`.
