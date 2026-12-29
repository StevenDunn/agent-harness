"""Black-box subprocess E2E tests for additive-only .harness.toml configuration in scripts/verify.py."""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
VERIFY_SCRIPT = REPO_ROOT / "scripts" / "verify.py"
CONSTANTS_SCRIPT = REPO_ROOT / "scripts" / "_harness_constants.py"


def _seed_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    (repo / "docs" / "adr").mkdir(parents=True)
    (repo / "docs" / "adr" / "INDEX.md").write_text("# ADR Index\n", encoding="utf-8")
    (repo / "scripts").mkdir(parents=True)
    shutil.copy2(VERIFY_SCRIPT, repo / "scripts" / "verify.py")
    shutil.copy2(CONSTANTS_SCRIPT, repo / "scripts" / "_harness_constants.py")
    shutil.copy2(REPO_ROOT / "ruff.toml", repo / "ruff.toml")
    return repo


def _run_verify(
    repo: Path,
    *args: str,
    extra_env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env.pop("VERIFY_STRICT_TOOLS", None)
    env.pop("GITHUB_ACTIONS", None)
    if extra_env:
        env.update(extra_env)
    return subprocess.run(
        [sys.executable, "scripts/verify.py", *args],
        cwd=repo,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def test_harness_toml_e2e_runs_extra_gates_and_validates_extra_configs(tmp_path: Path) -> None:
    repo = _seed_repo(tmp_path)
    (repo / "vendor_cache").mkdir()
    # Synthetic secret inside extra_skip_dirs should be skipped
    (repo / "vendor_cache" / "fixture.txt").write_text(
        "AWS_ACCESS_KEY_ID=" + "AKIA" + "0123456789ABCDEF\n",
        encoding="utf-8",
    )
    (repo / "config").mkdir()
    (repo / "config" / "app.json").write_text('{"ok": true}\n', encoding="utf-8")
    (repo / ".harness.toml").write_text(
        """
[verify]
extra_skip_dirs = ["vendor_cache"]
extra_json_configs = ["config/app.json"]

[[verify.extra_gates]]
name = "Custom Unit Gate"
command = ["python3", "-c", "print('EXTRA_UNIT_RAN')"]
scope = "unit"

[[verify.extra_gates]]
name = "Custom Integration Gate"
command = ["python3", "-c", "print('EXTRA_INT_RAN')"]
scope = "integration"
""",
        encoding="utf-8",
    )

    unit_proc = _run_verify(repo)
    assert unit_proc.returncode == 0, f"stdout={unit_proc.stdout}\nstderr={unit_proc.stderr}"
    assert "EXTRA_UNIT_RAN" in unit_proc.stdout
    assert "EXTRA_INT_RAN" not in unit_proc.stdout

    int_proc = _run_verify(repo, "--scope", "integration")
    assert int_proc.returncode == 0, f"stdout={int_proc.stdout}\nstderr={int_proc.stderr}"
    assert "EXTRA_INT_RAN" in int_proc.stdout
    assert "EXTRA_UNIT_RAN" not in int_proc.stdout

    # Malformed extra JSON config must fail closed
    (repo / "config" / "app.json").write_text("{ invalid json", encoding="utf-8")
    bad_json_proc = _run_verify(repo, "--scope", "hook")
    assert bad_json_proc.returncode == 1
    assert "JSON config validation failed" in bad_json_proc.stderr
    assert "config/app.json" in bad_json_proc.stderr


def test_harness_toml_e2e_failing_extra_gate_and_invalid_schema_fail_closed(tmp_path: Path) -> None:
    repo = _seed_repo(tmp_path)
    (repo / ".harness.toml").write_text(
        """
[verify]
disable_secret_scan = true
""",
        encoding="utf-8",
    )
    bad_schema = _run_verify(repo, "--scope", "hook", extra_env={"GITHUB_ACTIONS": "true"})
    assert bad_schema.returncode == 1
    assert "[FAIL] Harness config validation failed:" in bad_schema.stderr
    assert "unknown key(s) in [verify]: disable_secret_scan" in bad_schema.stderr
    assert "::error title=Verification Gate Failed::Harness config validation failed" in bad_schema.stdout

    (repo / ".harness.toml").write_text(
        """
[[verify.extra_gates]]
name = "Failing Custom Gate"
command = ["python3", "-c", "import sys; sys.exit(1)"]
""",
        encoding="utf-8",
    )
    fail_gate = _run_verify(repo)
    assert fail_gate.returncode == 1
    assert "[FAIL] Gate failed: Failing Custom Gate" in fail_gate.stderr


def test_harness_toml_e2e_required_tool_skips_locally_and_fails_in_strict_ci(tmp_path: Path) -> None:
    repo = _seed_repo(tmp_path)
    (repo / ".harness.toml").write_text(
        """
[[verify.extra_gates]]
name = "Missing Binary Gate"
command = ["nonexistent_harness_tool_999", "--version"]
scope = "integration"
required_tool = "nonexistent_harness_tool_999"
""",
        encoding="utf-8",
    )

    local_proc = _run_verify(repo, "--scope", "integration")
    assert local_proc.returncode == 0, f"stdout={local_proc.stdout}\nstderr={local_proc.stderr}"
    assert "[skip] Missing Binary Gate: nonexistent_harness_tool_999 binary not found on PATH" in local_proc.stdout

    strict_proc = _run_verify(repo, "--scope", "integration", extra_env={"VERIFY_STRICT_TOOLS": "true"})
    assert strict_proc.returncode == 1
    assert "Missing Binary Gate" in strict_proc.stderr


def test_harness_toml_e2e_skip_extra_gates_and_reject_path_traversal(tmp_path: Path) -> None:
    repo = _seed_repo(tmp_path)
    (repo / ".harness.toml").write_text(
        """
[[verify.extra_gates]]
name = "Untrusted Hook Gate"
command = ["python3", "-c", "import sys; sys.exit(99)"]
scope = "hook"
""",
        encoding="utf-8",
    )

    # Without VERIFY_SKIP_EXTRA_GATES, the hook gate executes and fails
    normal_proc = _run_verify(repo, "--scope", "hook")
    assert normal_proc.returncode == 1
    assert "[FAIL] Gate failed: Untrusted Hook Gate" in normal_proc.stderr

    # With VERIFY_SKIP_EXTRA_GATES=true (as set by scripts/fleet_sync.py), extra_gates are skipped
    skipped_proc = _run_verify(
        repo,
        "--scope",
        "hook",
        extra_env={"VERIFY_SKIP_EXTRA_GATES": "true"},
    )
    assert skipped_proc.returncode == 0, f"stdout={skipped_proc.stdout}\nstderr={skipped_proc.stderr}"
    assert "disabled via VERIFY_SKIP_EXTRA_GATES=true" in skipped_proc.stdout

    # Even with VERIFY_SKIP_EXTRA_GATES=true, path-traversal in .harness.toml still fails closed
    (repo / ".harness.toml").write_text(
        """
[verify]
extra_json_configs = ["../../outside.json"]
""",
        encoding="utf-8",
    )
    traversal_proc = _run_verify(
        repo,
        "--scope",
        "hook",
        extra_env={"VERIFY_SKIP_EXTRA_GATES": "true"},
    )
    assert traversal_proc.returncode == 1
    assert "[FAIL] Harness config validation failed:" in traversal_proc.stderr
    assert "must be a repository-relative path without '..' traversal" in traversal_proc.stderr

