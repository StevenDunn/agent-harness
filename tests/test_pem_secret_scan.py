"""Unit tests for PEM private key detection in scripts/verify.py scan_secrets."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent


def _load_verify_module():
    spec = importlib.util.spec_from_file_location("verify", REPO_ROOT / "scripts" / "verify.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_scan_secrets_detects_pem_private_key_headers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    verify = _load_verify_module()
    monkeypatch.chdir(tmp_path)

    dash = "-" * 5
    for idx, label in enumerate(
        [
            "RSA PRIVATE KEY",
            "EC PRIVATE KEY",
            "OPENSSH PRIVATE KEY",
            "ENCRYPTED PRIVATE KEY",
            "PRIVATE KEY",
        ]
    ):
        (tmp_path / f"key_{idx}.pem").write_text(f"{dash}BEGIN {label}{dash}\n", encoding="utf-8")

    hits = verify.scan_secrets()
    assert len(hits) == 5
    for idx in range(5):
        assert any(f"key_{idx}.pem:1:" in hit for hit in hits)


def test_scan_secrets_allows_public_certificates_and_clean_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    verify = _load_verify_module()
    monkeypatch.chdir(tmp_path)

    dash = "-" * 5
    (tmp_path / "cert.pem").write_text(f"{dash}BEGIN CERTIFICATE{dash}\n", encoding="utf-8")
    (tmp_path / "pub.pem").write_text(f"{dash}BEGIN PUBLIC KEY{dash}\n", encoding="utf-8")
    assert verify.scan_secrets() == []
