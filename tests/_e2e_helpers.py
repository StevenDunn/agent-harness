"""Canonical test-only helpers for seeding temporary repositories and invoking scripts/verify.py."""

from __future__ import annotations

from collections.abc import Mapping
import os
from pathlib import Path
import shutil
import subprocess
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent
VERIFY_SCRIPT = REPO_ROOT / "scripts" / "verify.py"
HARNESS_CONSTANTS_SCRIPT = REPO_ROOT / "scripts" / "_harness_constants.py"


def seed_minimal_repo(
    root: Path,
    *,
    copy_scripts: bool = False,
    init_git: bool = False,
) -> Path:
    """Create a minimal repository skeleton at ``root`` suitable for verify.py tests."""
    root.mkdir(parents=True, exist_ok=True)
    adr_dir = root / "docs" / "adr"
    adr_dir.mkdir(parents=True, exist_ok=True)
    (adr_dir / "INDEX.md").write_text("# ADR Index\n", encoding="utf-8")

    if copy_scripts:
        scripts_dir = root / "scripts"
        scripts_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(VERIFY_SCRIPT, scripts_dir / "verify.py")
        shutil.copy2(HARNESS_CONSTANTS_SCRIPT, scripts_dir / "_harness_constants.py")
        ruff_toml = REPO_ROOT / "ruff.toml"
        if ruff_toml.is_file():
            shutil.copy2(ruff_toml, root / "ruff.toml")

    if init_git:
        for git_cmd in (
            ["git", "init"],
            ["git", "config", "user.name", "Harness Test"],
            ["git", "config", "user.email", "harness-test@example.invalid"],
        ):
            proc = subprocess.run(git_cmd, cwd=root, capture_output=True, text=True, check=False)
            if proc.returncode != 0:
                raise RuntimeError(f"Git setup command failed ({' '.join(git_cmd)}): {proc.stderr}")

    return root


def run_verify(
    cwd: Path,
    *args: str,
    script_path: Path | None = None,
    env_overrides: Mapping[str, str | None] | None = None,
    clear_strict: bool = True,
) -> subprocess.CompletedProcess[str]:
    """Invoke ``scripts/verify.py`` in a subprocess against ``cwd``."""
    env = os.environ.copy()
    if clear_strict:
        env.pop("VERIFY_STRICT_TOOLS", None)
    if env_overrides:
        for key, value in env_overrides.items():
            if value is None:
                env.pop(key, None)
            else:
                env[key] = value

    target_script = script_path
    if target_script is None:
        local_script = cwd / "scripts" / "verify.py"
        target_script = local_script if local_script.is_file() else VERIFY_SCRIPT

    return subprocess.run(
        [sys.executable, str(target_script), *args],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
