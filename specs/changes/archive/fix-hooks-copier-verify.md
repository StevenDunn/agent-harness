# Change Plan: Fix Hooks JSON, Copier Exclude, and Verification Gates

## Summary
Mirror the harness fixes from `StevenDunn/platform-guardrails-aws` PR #1 back into `agent-harness` and fix the Copier exclusion rule:
1. Repair invalid JSON syntax (stray leading `i`) in `.gemini/hooks.json` and align its blocked destructive command list with `.claude/settings.json` by adding `terraform destroy -auto-approve`.
2. Update `_exclude` in `copier.yaml` from `copier.yml` to `copier.yaml` so Copier does not copy the template definition into generated projects.
3. Update `scripts/verify.py` to match `platform-guardrails-aws` exactly: validate JSON syntax on existing `.gemini/hooks.json` and `.claude/settings.json`, decouple `pytest` test discovery from `infra/` (fixing the `_test.py` → `*_test.py` glob typo), run `terraform init -backend=false -input=false` + `validate` for root environments under `infra/envs/<env>/` (falling back to `infra/` if `infra/envs/` does not exist), and pass `--compact` to Checkov.

## Target Files
- `specs/changes/fix-hooks-copier-verify.md`
- `.gemini/hooks.json`
- `copier.yaml`
- `scripts/verify.py`

## Invariants
- Both `.gemini/hooks.json` and `.claude/settings.json` are valid JSON and block the same destructive shell commands (`terraform apply -auto-approve`, `terraform destroy -auto-approve`, `rm -rf /`, `aws iam create-access-key`).
- `copier.yaml` excludes itself (`copier.yaml`) so generated repositories do not inherit the template configuration file.
- `.gemini/hooks.json` and `scripts/verify.py` match `StevenDunn/platform-guardrails-aws` byte-for-byte.
- `python3 scripts/verify.py` exits `0` cleanly when `infra/` and `tests/` do not yet exist, and runs fail-closed gates automatically once matching files are added.
- No credentials, static AWS keys, or policy bypasses are introduced.

## Verification
- Run `python3 scripts/verify.py` and confirm exit code `0`.
- Confirm `git hash-object` for `.gemini/hooks.json` and `scripts/verify.py` matches `StevenDunn/platform-guardrails-aws`.

## Rollback Steps
1. Revert the commit(s) on `fix/hooks-copier-verify` via `git revert <commit-sha>` or close PR #1 without merging.
2. Re-run `python3 scripts/verify.py` to confirm repository baseline state.
