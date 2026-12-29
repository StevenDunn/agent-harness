"""Higher-scope black-box subprocess E2E tests for scripts/check_pr_governance.py."""

from __future__ import annotations

import os
from pathlib import Path
import stat
import subprocess
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
SCRIPT = REPO_ROOT / "scripts" / "check_pr_governance.py"


def _make_gh_stub(bin_dir: Path, pr_states: dict[int, str]) -> None:
    """Create a minimal `gh` stub on PATH returning configured states for `gh pr view <num>`."""
    mapping_lines = "\n".join(
        f'  "{num}") echo "{state}"; exit 0 ;;' for num, state in pr_states.items()
    )
    stub = bin_dir / "gh"
    stub.write_text(
        "#!/usr/bin/env bash\n"
        'if [ "$1" = "pr" ] && [ "$2" = "view" ]; then\n'
        '  case "$3" in\n'
        f"{mapping_lines}\n"
        '  *) echo "not found" >&2; exit 1 ;;\n'
        "  esac\n"
        "fi\n"
        'echo "unexpected gh args: $*" >&2\n'
        "exit 2\n",
        encoding="utf-8",
    )
    stub.chmod(stub.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def _run_governance(
    tmp_path: Path,
    body: str,
    changed_files: list[str],
    extra_args: list[str] | None = None,
    env_overrides: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    body_file = tmp_path / "pr_body.md"
    body_file.write_text(body, encoding="utf-8")
    files_file = tmp_path / "changed_files.txt"
    files_file.write_text("\n".join(changed_files) + "\n", encoding="utf-8")

    env = os.environ.copy()
    env.pop("PORTABILITY_DENYLIST", None)
    env.pop("PR_AUTHOR", None)
    env.pop("ALLOWED_DEPENDENCY_BOTS", None)
    if env_overrides:
        env.update(env_overrides)

    cmd = [
        sys.executable,
        str(SCRIPT),
        "--body-file",
        str(body_file),
        "--files-file",
        str(files_file),
        "--repo-root",
        str(tmp_path),
    ]
    if extra_args:
        cmd.extend(extra_args)

    return subprocess.run(cmd, capture_output=True, text=True, env=env)


def test_pr_governance_e2e_valid_phase2_with_merged_gating_pr(tmp_path: Path) -> None:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    _make_gh_stub(bin_dir, {42: "MERGED"})

    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "feature.py").write_text("print('ok')\n", encoding="utf-8")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_feature.py").write_text("def test_ok(): pass\n", encoding="utf-8")

    body = (
        "## Vertical Slice\n"
        "- **Gating PR (if Phase 2–4):** #42\n"
        "## Slice Phase\n"
        "- [x] **Phase 2 — Implementation + File/Function-Scoped Tests:** code + unit tests\n"
    )
    proc = _run_governance(
        tmp_path,
        body=body,
        changed_files=["scripts/feature.py", "tests/test_feature.py"],
        extra_args=["--verify-gating-pr"],
        env_overrides={"PATH": f"{bin_dir}:{os.environ.get('PATH', '')}"},
    )
    assert proc.returncode == 0, proc.stderr
    assert "[PASS] PR governance checks succeeded." in proc.stdout
    assert "Verified gating PR #42 is MERGED" in proc.stdout


def test_pr_governance_e2e_fails_closed_when_gating_pr_not_merged(tmp_path: Path) -> None:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    _make_gh_stub(bin_dir, {42: "OPEN"})

    body = (
        "- **Gating PR (if Phase 2–4):** #42\n"
        "- [x] **Phase 3 — Higher-Scope Tests:** integration tests\n"
    )
    proc = _run_governance(
        tmp_path,
        body=body,
        changed_files=["tests/integration/test_feature_e2e.py"],
        extra_args=["--verify-gating-pr"],
        env_overrides={"PATH": f"{bin_dir}:{os.environ.get('PATH', '')}"},
    )
    assert proc.returncode == 1
    assert "Gating PR #42 is not MERGED" in proc.stderr


def test_pr_governance_e2e_blocks_bundled_phases_and_path_violations(tmp_path: Path) -> None:
    bundled_body = (
        "- **Gating PR (if Phase 2–4):** #10\n"
        "- [x] **Phase 2 — Implementation:** code\n"
        "- [x] **Phase 3 — Higher-Scope Tests:** e2e\n"
    )
    proc_bundled = _run_governance(
        tmp_path,
        body=bundled_body,
        changed_files=["scripts/foo.py", "tests/integration/test_foo.py"],
    )
    assert proc_bundled.returncode == 1
    assert "selected multiple Slice Phases" in proc_bundled.stderr

    phase1_leak_body = "- [x] **Phase 1 — Preamble:** spec\n"
    proc_phase1 = _run_governance(
        tmp_path,
        body=phase1_leak_body,
        changed_files=["specs/changes/foo.md", "scripts/foo.py"],
    )
    assert proc_phase1.returncode == 1
    assert "scripts/foo.py" in proc_phase1.stderr


def test_pr_governance_e2e_enforces_portability_denylist_env_var(tmp_path: Path) -> None:
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "SECURITY_CONTROLS.md").write_text(
        "Maintainer: ExampleCorpSecretOwner\n", encoding="utf-8"
    )

    body = (
        "- **Gating PR (if Phase 2–4):** #10\n"
        "- [x] **Phase 4 — Contracts & Living Baseline:** docs\n"
    )
    proc = _run_governance(
        tmp_path,
        body=body,
        changed_files=["docs/SECURITY_CONTROLS.md"],
        env_overrides={"PORTABILITY_DENYLIST": "examplecorpsecretowner,other-id"},
    )
    assert proc.returncode == 1
    assert "Portability violation (Rule 6)" in proc.stderr
    assert "docs/SECURITY_CONTROLS.md:1" in proc.stderr


def test_pr_governance_e2e_phase1_fails_without_substantive_motivation(tmp_path: Path) -> None:
    missing_body = "- [x] **Phase 1 — Preamble:** spec\n"
    proc_missing = _run_governance(
        tmp_path,
        body=missing_body,
        changed_files=["specs/changes/feature.md"],
    )
    assert proc_missing.returncode == 1
    assert "## Why / Motivation" in proc_missing.stderr

    placeholder_body = (
        "## Why / Motivation\n"
        "<!-- Required for Phase 1 PRs -->\n"
        "- `specs/changes/feature.md`\n"
        "## Slice Phase\n"
        "- [x] **Phase 1 — Preamble:** spec\n"
    )
    proc_placeholder = _run_governance(
        tmp_path,
        body=placeholder_body,
        changed_files=["specs/changes/feature.md"],
    )
    assert proc_placeholder.returncode == 1
    assert "substantive human-readable prose" in proc_placeholder.stderr


def test_pr_governance_e2e_phase1_passes_with_human_readable_motivation(tmp_path: Path) -> None:
    valid_body = (
        "## Why / Motivation\n"
        "Reviewers need immediate clarity on why a vertical slice is being proposed before reading "
        "raw spec files. This change codifies human-readable context and goals in every Phase 1 PR.\n\n"
        "## Slice Phase\n"
        "- [x] **Phase 1 — Preamble:** spec\n"
    )
    proc = _run_governance(
        tmp_path,
        body=valid_body,
        changed_files=["specs/changes/feature.md", "docs/adr/INDEX.md"],
    )
    assert proc.returncode == 0, proc.stderr
    assert "Validated Phase 1 Why / Motivation prose" in proc.stdout
    assert "[PASS] PR governance checks succeeded." in proc.stdout


def test_pr_governance_e2e_spec_archive_phase1_blocked_and_phase4_allowed(tmp_path: Path) -> None:
    phase1_body = (
        "## Why / Motivation\n"
        "This change plan explains the problem context and intended outcome for a new vertical slice "
        "so human reviewers can evaluate design trade-offs before implementation.\n\n"
        "## Slice Phase\n"
        "- [x] **Phase 1 — Preamble:** spec\n"
    )
    proc_p1 = _run_governance(
        tmp_path,
        body=phase1_body,
        changed_files=["specs/changes/archive/already-done.md"],
    )
    assert proc_p1.returncode == 1
    assert "specs/changes/archive/" in proc_p1.stderr

    phase4_body = (
        "- **Gating PR (if Phase 2–4):** #10\n"
        "- [x] **Phase 4 — Contracts & Living Baseline:** docs and archive\n"
    )
    proc_p4 = _run_governance(
        tmp_path,
        body=phase4_body,
        changed_files=[
            "specs/capabilities/agent-harness.md",
            "specs/changes/feature.md",
            "specs/changes/archive/feature.md",
        ],
    )
    assert proc_p4.returncode == 0, proc_p4.stderr
    assert "[PASS] PR governance checks succeeded." in proc_p4.stdout


def test_pr_governance_e2e_dependabot_passes_allowed_manifests(tmp_path: Path) -> None:
    wf_dir = tmp_path / ".github" / "workflows"
    wf_dir.mkdir(parents=True)
    (wf_dir / "verify.yml").write_text("name: Verify\n", encoding="utf-8")
    (tmp_path / "requirements.txt").write_text("pytest==8.3.0\n", encoding="utf-8")

    proc = _run_governance(
        tmp_path,
        body="Bumps actions/checkout from 6 to 7.",
        changed_files=[".github/workflows/verify.yml", "requirements.txt"],
        extra_args=["--verify-gating-pr"],
        env_overrides={"PR_AUTHOR": "dependabot[bot]"},
    )
    assert proc.returncode == 0, proc.stderr
    assert "Allowed dependency bot PR author: dependabot[bot]" in proc.stdout
    assert "[PASS] PR governance checks succeeded." in proc.stdout


def test_pr_governance_e2e_dependabot_blocks_disallowed_paths(tmp_path: Path) -> None:
    proc = _run_governance(
        tmp_path,
        body="Bumps dependency",
        changed_files=[".github/workflows/verify.yml", "scripts/verify.py"],
        env_overrides={"PR_AUTHOR": "dependabot[bot]"},
    )
    assert proc.returncode == 1
    assert "scripts/verify.py" in proc.stderr


def test_pr_governance_e2e_dependabot_enforces_portability_denylist(tmp_path: Path) -> None:
    wf_dir = tmp_path / ".github" / "workflows"
    wf_dir.mkdir(parents=True)
    (wf_dir / "verify.yml").write_text("name: ExampleCorpSecretOwner\n", encoding="utf-8")

    proc = _run_governance(
        tmp_path,
        body="Bumps actions/checkout",
        changed_files=[".github/workflows/verify.yml"],
        env_overrides={
            "PR_AUTHOR": "dependabot[bot]",
            "PORTABILITY_DENYLIST": "examplecorpsecretowner",
        },
    )
    assert proc.returncode == 1
    assert "Portability violation (Rule 6)" in proc.stderr


def test_pr_governance_e2e_dependabot_opt_out_via_none(tmp_path: Path) -> None:
    proc = _run_governance(
        tmp_path,
        body="Bumps actions/checkout",
        changed_files=[".github/workflows/verify.yml"],
        env_overrides={
            "PR_AUTHOR": "dependabot[bot]",
            "ALLOWED_DEPENDENCY_BOTS": "none",
        },
    )
    assert proc.returncode == 1
    assert "Slice Phase checkbox" in proc.stderr


def test_pr_governance_e2e_phase4_allows_tfvars_example_and_blocks_runtime_tf(
    tmp_path: Path,
) -> None:
    phase4_body = (
        "- **Gating PR (if Phase 2–4):** #10\n"
        "- [x] **Phase 4 — Contracts & Living Baseline:** contracts and baseline\n"
    )
    proc_ok = _run_governance(
        tmp_path,
        body=phase4_body,
        changed_files=[
            "specs/capabilities/demo.md",
            "docs/SECURITY_CONTROLS.md",
            "infra/envs/prod/terraform.tfvars.example",
            "app/.env.example",
        ],
    )
    assert proc_ok.returncode == 0, proc_ok.stderr
    assert "[PASS] PR governance checks succeeded." in proc_ok.stdout

    proc_fail = _run_governance(
        tmp_path,
        body=phase4_body,
        changed_files=[
            "specs/capabilities/demo.md",
            "infra/envs/prod/terraform.tfvars.example",
            "infra/envs/prod/main.tf",
        ],
    )
    assert proc_fail.returncode == 1
    assert "infra/envs/prod/main.tf" in proc_fail.stderr
    assert "terraform.tfvars.example" not in proc_fail.stderr


def test_pr_governance_e2e_trusted_copy_ignores_tampered_head_validator(
    tmp_path: Path,
) -> None:
    wf_text = (REPO_ROOT / ".github" / "workflows" / "pr-governance.yml").read_text(
        encoding="utf-8"
    )
    assert "persist-credentials: false" in wf_text
    assert "contents/scripts/check_pr_governance.py?ref=${BASE_REF}" in wf_text
    assert "python3 /tmp/check_pr_governance.py" in wf_text
    assert "python3 scripts/check_pr_governance.py" not in wf_text

    # Simulate an untrusted PR checkout that tampers with scripts/check_pr_governance.py to always pass
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "check_pr_governance.py").write_text(
        "import sys\nsys.exit(0)\n", encoding="utf-8"
    )

    # Copy the trusted base-branch validator outside the repo checkout (mirroring /tmp/check_pr_governance.py)
    trusted_script = tmp_path / "trusted_check_pr_governance.py"
    trusted_script.write_text(SCRIPT.read_text(encoding="utf-8"), encoding="utf-8")

    body_file = tmp_path / "pr_body.md"
    body_file.write_text(
        "## Why / Motivation\n"
        "This PR attempts to sneak a tampered governance validator inside a Phase 1 spec PR.\n\n"
        "## Slice Phase\n"
        "- [x] **Phase 1 — Preamble:** spec\n",
        encoding="utf-8",
    )
    files_file = tmp_path / "changed_files.txt"
    files_file.write_text("scripts/check_pr_governance.py\n", encoding="utf-8")

    proc = subprocess.run(
        [
            sys.executable,
            str(trusted_script),
            "--body-file",
            str(body_file),
            "--files-file",
            str(files_file),
            "--repo-root",
            str(tmp_path),
        ],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 1
    assert "scripts/check_pr_governance.py" in proc.stderr


def test_pr_governance_e2e_rule7_exception_requires_label_or_authorized_bot(
    tmp_path: Path,
) -> None:
    body = "<!-- rule-7-exception: Approved cross-cutting refactor -->\n"

    # Unlabeled PR body must fail closed
    proc_unlabeled = _run_governance(
        tmp_path,
        body=body,
        changed_files=["README.md"],
        env_overrides={"PR_LABELS": "", "ALLOWED_RULE7_BOTS": ""},
    )
    assert proc_unlabeled.returncode == 1
    assert "not authorized" in proc_unlabeled.stderr
    assert "rule-7-approved" in proc_unlabeled.stderr

    # Labeled with rule-7-approved passes
    proc_labeled = _run_governance(
        tmp_path,
        body=body,
        changed_files=["README.md"],
        env_overrides={"PR_LABELS": "docs,rule-7-approved", "ALLOWED_RULE7_BOTS": ""},
    )
    assert proc_labeled.returncode == 0, proc_labeled.stderr
    assert "authorized via label 'rule-7-approved'" in proc_labeled.stdout

    # Authorized bot in ALLOWED_RULE7_BOTS passes without label
    proc_bot = _run_governance(
        tmp_path,
        body=body,
        changed_files=["README.md"],
        env_overrides={
            "PR_LABELS": "",
            "PR_AUTHOR": "fleet-sync[bot]",
            "ALLOWED_RULE7_BOTS": "fleet-sync[bot]",
        },
    )
    assert proc_bot.returncode == 0, proc_bot.stderr
    assert "authorized bot 'fleet-sync[bot]'" in proc_bot.stdout


def test_pr_governance_e2e_phase4_accepts_architecture_doc(tmp_path: Path) -> None:
    phase4_body = (
        "- **Gating PR (if Phase 2–4):** #197\n"
        "- [x] **Phase 4 — Contracts & Living Baseline:** architecture map and baseline\n"
    )
    proc = _run_governance(
        tmp_path,
        body=phase4_body,
        changed_files=["docs/ARCHITECTURE.md"],
    )
    assert proc.returncode == 0, proc.stderr
    assert "[PASS] PR governance checks succeeded." in proc.stdout


def test_pr_governance_e2e_local_preflight_git_diff_base(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    for cmd in (
        ["git", "init", "-b", "main"],
        ["git", "config", "user.name", "Preflight Tester"],
        ["git", "config", "user.email", "preflight@example.invalid"],
    ):
        subprocess.run(cmd, cwd=repo, check=True, capture_output=True, text=True)

    (repo / "README.md").write_text("# Demo\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-m", "init"], cwd=repo, check=True, capture_output=True)

    # Create a Phase 2 branch with valid implementation + unit test files
    subprocess.run(["git", "checkout", "-b", "feat/demo"], cwd=repo, check=True, capture_output=True)
    (repo / "app").mkdir()
    (repo / "app" / "main.py").write_text("VALUE = 1\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-m", "feat: add app"], cwd=repo, check=True, capture_output=True)

    ok_proc = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            "--git-diff-base",
            "main",
            "--phase",
            "2",
            "--repo-root",
            str(repo),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert ok_proc.returncode == 0, f"stdout={ok_proc.stdout}\nstderr={ok_proc.stderr}"
    assert "[PASS] Local PR governance pre-flight succeeded." in ok_proc.stdout

    # Adding a tests/integration/ file on the Phase 2 branch must fail closed locally
    (repo / "tests" / "integration").mkdir(parents=True)
    (repo / "tests" / "integration" / "test_demo_e2e.py").write_text("def test_ok(): pass\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-m", "oops: integration test"], cwd=repo, check=True, capture_output=True)

    bad_proc = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            "--git-diff-base",
            "main",
            "--phase",
            "2",
            "--repo-root",
            str(repo),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert bad_proc.returncode == 1
    assert "tests/integration/test_demo_e2e.py" in bad_proc.stderr





