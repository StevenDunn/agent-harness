"""Black-box subprocess E2E tests for scripts/verify.py --doctor workstation diagnostics."""

from __future__ import annotations

from pathlib import Path
import subprocess
import sys

from _e2e_helpers import seed_minimal_repo


def _seed_git_repo(tmp_path: Path) -> Path:
    return seed_minimal_repo(tmp_path / "repo", copy_scripts=True, init_git=True)


def test_verify_doctor_e2e_checks_git_hooks_and_invalid_harness_toml(tmp_path: Path) -> None:
    repo = _seed_git_repo(tmp_path)

    # Without core.hooksPath configured, doctor warns with setup-hooks remediation
    warn_proc = subprocess.run(
        [sys.executable, "scripts/verify.py", "--doctor"],
        cwd=repo,
        capture_output=True,
        text=True,
        check=False,
    )
    assert warn_proc.returncode == 0, f"stdout={warn_proc.stdout}\nstderr={warn_proc.stderr}"
    assert "[OK] Python:" in warn_proc.stdout
    assert "[WARN] Git Hooks: core.hooksPath is <unset>" in warn_proc.stdout
    assert "mise run setup-hooks" in warn_proc.stdout

    # Enabling core.hooksPath = .githooks resolves the warning cleanly
    subprocess.run(
        ["git", "config", "core.hooksPath", ".githooks"],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    )
    ok_proc = subprocess.run(
        [sys.executable, "scripts/verify.py", "--doctor"],
        cwd=repo,
        capture_output=True,
        text=True,
        check=False,
    )
    assert ok_proc.returncode == 0, f"stdout={ok_proc.stdout}\nstderr={ok_proc.stderr}"
    assert "[OK] Git Hooks: core.hooksPath is '.githooks'" in ok_proc.stdout
    assert "[PASS] Doctor: workstation is ready." in ok_proc.stdout

    # Invalid .harness.toml fails closed in --doctor
    (repo / ".harness.toml").write_text("[verify]\nunknown_key = true\n", encoding="utf-8")
    fail_proc = subprocess.run(
        [sys.executable, "scripts/verify.py", "--doctor"],
        cwd=repo,
        capture_output=True,
        text=True,
        check=False,
    )
    assert fail_proc.returncode == 1
    assert "[FAIL] Harness Config:" in fail_proc.stderr
    assert "unknown_key" in fail_proc.stderr
