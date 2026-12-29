"""Black-box subprocess E2E tests for Dockerfile FROM @sha256: digest pinning in scripts/verify.py."""

from __future__ import annotations

from pathlib import Path
import subprocess

from _e2e_helpers import run_verify, seed_minimal_repo

VALID_DIGEST = "b" * 64


def _seed_repo(tmp_path: Path) -> Path:
    repo = seed_minimal_repo(tmp_path / "repo", copy_scripts=True)
    (repo / ".dockerignore").write_text(".git\n", encoding="utf-8")
    return repo


def _run_verify(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return run_verify(repo, *args)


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
