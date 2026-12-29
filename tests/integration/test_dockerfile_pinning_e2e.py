"""Black-box subprocess E2E tests for Dockerfile FROM @sha256: digest pinning in scripts/verify.py."""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
VERIFY_SCRIPT = REPO_ROOT / "scripts" / "verify.py"
VALID_DIGEST = "b" * 64


def _seed_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    (repo / "docs" / "adr").mkdir(parents=True)
    (repo / "docs" / "adr" / "INDEX.md").write_text("# ADR Index\n", encoding="utf-8")
    (repo / "scripts").mkdir(parents=True)
    shutil.copy2(VERIFY_SCRIPT, repo / "scripts" / "verify.py")
    shutil.copy2(REPO_ROOT / "scripts" / "_harness_constants.py", repo / "scripts" / "_harness_constants.py")
    shutil.copy2(REPO_ROOT / "ruff.toml", repo / "ruff.toml")
    (repo / ".dockerignore").write_text(".git\n", encoding="utf-8")
    return repo


def _run_verify(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env.pop("VERIFY_STRICT_TOOLS", None)
    return subprocess.run(
        [sys.executable, "scripts/verify.py", *args],
        cwd=repo,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def test_verify_dockerfile_digest_pinning_e2e_hook_and_unit(tmp_path: Path) -> None:
    repo = _seed_repo(tmp_path)
    (repo / "Dockerfile").write_text(
        "FROM python:3.12-slim\nUSER 65532:65532\n",
        encoding="utf-8",
    )

    # Fails closed in both --scope hook and default --scope unit
    for scope_args in (("--scope", "hook"), ()):
        fail_proc = _run_verify(repo, *scope_args)
        assert fail_proc.returncode == 1
        assert "Dockerfile hardening validation failed" in fail_proc.stderr
        assert "must be pinned to an immutable @sha256:<64-hex> digest" in fail_proc.stderr

    # Passes with @sha256-pinned external image, stage alias, and scratch
    (repo / "Dockerfile").write_text(
        f"FROM --platform=linux/amd64 python:3.12-slim@sha256:{VALID_DIGEST} AS builder\n"
        "FROM builder AS runtime_prep\n"
        "FROM scratch\n"
        "USER 65532:65532\n",
        encoding="utf-8",
    )
    for scope_args in (("--scope", "hook"), ()):
        pass_proc = _run_verify(repo, *scope_args)
        assert pass_proc.returncode == 0, f"stdout={pass_proc.stdout}\nstderr={pass_proc.stderr}"
        assert "[PASS] All deterministic gates succeeded." in pass_proc.stdout
