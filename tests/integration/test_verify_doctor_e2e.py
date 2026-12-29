"""Black-box subprocess E2E tests for scripts/verify.py --doctor workstation diagnostics."""

from __future__ import annotations

from pathlib import Path
import shutil
import subprocess
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
VERIFY_SCRIPT = REPO_ROOT / "scripts" / "verify.py"
CONSTANTS_SCRIPT = REPO_ROOT / "scripts" / "_harness_constants.py"


def _seed_git_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    (repo / "docs" / "adr").mkdir(parents=True)
    (repo / "docs" / "adr" / "INDEX.md").write_text("# ADR Index\n", encoding="utf-8")
    (repo / "scripts").mkdir(parents=True)
    shutil.copy2(VERIFY_SCRIPT, repo / "scripts" / "verify.py")
    shutil.copy2(CONSTANTS_SCRIPT, repo / "scripts" / "_harness_constants.py")
    subprocess.run(["git", "init"], cwd=repo, check=True, capture_output=True, text=True)
    return repo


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
