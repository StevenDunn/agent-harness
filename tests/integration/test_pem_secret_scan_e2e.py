"""Higher-scope black-box subprocess E2E tests for PEM private key scanning in scripts/verify.py."""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
VERIFY_SCRIPT = REPO_ROOT / "scripts" / "verify.py"


def _seed_minimal_repo(tmp_path: Path) -> None:
    (tmp_path / "docs" / "adr").mkdir(parents=True)
    (tmp_path / "docs" / "adr" / "INDEX.md").write_text("# ADR Index\n", encoding="utf-8")
    shutil.copy(REPO_ROOT / "ruff.toml", tmp_path / "ruff.toml")


def test_verify_e2e_blocks_committed_pem_private_key_in_hook_scope(tmp_path: Path) -> None:
    _seed_minimal_repo(tmp_path)
    dash = "-" * 5

    # Public certificate must pass cleanly
    (tmp_path / "cert.pem").write_text(
        f"{dash}BEGIN CERTIFICATE{dash}\nMIIB...\n{dash}END CERTIFICATE{dash}\n",
        encoding="utf-8",
    )
    env = os.environ.copy()
    env["GITHUB_ACTIONS"] = "true"

    proc_ok = subprocess.run(
        [sys.executable, str(VERIFY_SCRIPT), "--scope", "hook"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        env=env,
    )
    assert proc_ok.returncode == 0, proc_ok.stderr

    # Committed PEM private key must fail closed in --scope hook with GHA ::error:: annotation
    (tmp_path / "key.pem").write_text(
        f"{dash}BEGIN RSA PRIVATE KEY{dash}\nMIIE...\n{dash}END RSA PRIVATE KEY{dash}\n",
        encoding="utf-8",
    )
    proc_bad = subprocess.run(
        [sys.executable, str(VERIFY_SCRIPT), "--scope", "hook"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        env=env,
    )
    assert proc_bad.returncode == 1
    assert "[FAIL] Secret scan failed:" in proc_bad.stderr
    assert "key.pem:1: potential hardcoded secret" in proc_bad.stderr
