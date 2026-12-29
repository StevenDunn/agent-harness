"""Unit tests for Dockerfile FROM @sha256: digest pinning in scripts/verify.py."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
VALID_DIGEST = "a" * 64


def _load_verify_module():
    spec = importlib.util.spec_from_file_location("verify", REPO_ROOT / "scripts" / "verify.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_validate_dockerfile_rejects_unpinned_and_short_digest_images(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    verify = _load_verify_module()
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".dockerignore").write_text(".git\n", encoding="utf-8")

    (tmp_path / "Dockerfile").write_text(
        "FROM python:3.12-slim AS builder\n"
        "FROM ubuntu:latest AS middle\n"
        "FROM alpine:3.20@sha256:deadbeef\n"
        "USER 65532:65532\n",
        encoding="utf-8",
    )
    errors = verify.validate_dockerfile()
    assert len(errors) == 3
    assert any("python:3.12-slim" in err for err in errors)
    assert any("ubuntu:latest" in err for err in errors)
    assert any("alpine:3.20@sha256:deadbeef" in err for err in errors)


def test_validate_dockerfile_allows_sha256_pinned_scratch_and_stage_aliases(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    verify = _load_verify_module()
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".dockerignore").write_text(".git\n", encoding="utf-8")

    (tmp_path / "Dockerfile").write_text(
        f"FROM --platform=linux/amd64 python:3.12-slim@sha256:{VALID_DIGEST} AS builder\n"
        "FROM builder AS app\n"
        "FROM scratch\n"
        "USER 65532:65532\n",
        encoding="utf-8",
    )
    assert verify.validate_dockerfile() == []
