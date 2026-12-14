# Change Plan: Fix Hooks JSON, Copier Exclude, and Verification Gates

## Summary
Fix three defects in the repository harness configuration and deterministic verification script:
1. Repair invalid JSON syntax (stray leading `i`) in `.gemini/hooks.json` and align its blocked destructive command list with `.claude/settings.json` by adding `terraform destroy -auto-approve`.
2. Update `_exclude` in `copier.yaml` from `copier.yml` to `copier.yaml` so Copier does not copy the template definition into generated projects.
3. Harden `scripts/verify.py` to validate JSON syntax on `.gemini/hooks.json` and `.claude/settings.json`, decouple `pytest` test discovery from `infra/` (fixing the `_test.py` → `*_test.py` glob typo), and run `terraform init -backend=false` followed by `terraform validate` for each root environment under `infra/envs/<env>/`.

## Target Files
- `.gemini/hooks.json`
- `copier.yaml`
- `scripts/verify.py`

## Invariants
- Both `.gemini/hooks.json` and `.claude/settings.json` must parse as valid UTF-8 JSON and block the same destructive shell commands (`terraform apply -auto-approve`, `terraform destroy -auto-approve`, `rm -rf /`, `aws iam create-access-key`).
- `copier.yaml` must exclude itself (`copier.yaml`) so generated repositories do not inherit the template configuration file.
- `scripts/verify.py` remains fail-closed:
  - Secret scanning and JSON syntax validation run unconditionally on every invocation.
  - `pytest` discovery checks `tests/` for `test_*.py` or `*_test.py` independently of whether `infra/` exists.
  - When `infra/` exists, `terraform fmt -check -recursive infra` and `checkov` run on `infra/`, and each root environment under `infra/envs/<env>/` runs `terraform -chdir=<env_dir> init -backend=false` and `terraform -chdir=<env_dir> validate`.
- No credentials, static AWS keys, or policy bypasses are introduced.

## Verification
- Run `python3 scripts/verify.py` and confirm exit code `0` with all active gates passing.
- Verify JSON validation fails closed on malformed JSON, `pytest` detection triggers independently of `infra/` for both `test_*.py` and `*_test.py`, and Terraform environment discovery targets `infra/envs/<env>/` (tested in temporary scratch directories without leaving artifacts in the repo).

## Rollback Steps
1. Revert the merge commit (or commit(s) on `fix/hooks-copier-verify`) via `git revert <commit-sha>`.
2. Re-run `python3 scripts/verify.py` to confirm repository baseline state.
