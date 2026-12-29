"""Unit tests for the StaticCheck registry and aggregated diagnostics in scripts/verify.py."""

from __future__ import annotations

import importlib.util
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def _load_verify_module():
    spec = importlib.util.spec_from_file_location("verify_mod", REPO_ROOT / "scripts" / "verify.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_run_static_checks_aggregates_all_failures_in_one_pass(capsys, monkeypatch) -> None:
    verify = _load_verify_module()
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)

    checks = [
        verify.StaticCheck("Check A failed", lambda: ["a-err-1"]),
        verify.StaticCheck("Check B ok", lambda: []),
        verify.StaticCheck("Check C failed", lambda: ["c-err-1", "c-err-2"]),
    ]
    rc = verify.run_static_checks(checks)
    captured = capsys.readouterr()

    assert rc == 1
    assert "[FAIL] Check A failed:" in captured.err
    assert "a-err-1" in captured.err
    assert "Check B ok" not in captured.err
    assert "[FAIL] Check C failed:" in captured.err
    assert "c-err-1" in captured.err
    assert "c-err-2" in captured.err
    assert "::error" not in captured.out


def test_run_static_checks_emits_gha_annotations_and_passes_when_clean(capsys, monkeypatch) -> None:
    verify = _load_verify_module()
    monkeypatch.setenv("GITHUB_ACTIONS", "true")

    assert verify.run_static_checks([verify.StaticCheck("Clean", lambda: [])]) == 0
    assert capsys.readouterr().out == ""

    checks = [
        verify.StaticCheck("First check failed", lambda: ["err1"]),
        verify.StaticCheck("Second check failed", lambda: ["err2"]),
    ]
    rc = verify.run_static_checks(checks)
    captured = capsys.readouterr()

    assert rc == 1
    assert "::error title=Verification Gate Failed::First check failed" in captured.out
    assert "::error title=Verification Gate Failed::Second check failed" in captured.out


def test_hook_static_checks_registry_contains_core_offline_checks() -> None:
    verify = _load_verify_module()
    labels = [c.label for c in verify.HOOK_STATIC_CHECKS]
    assert labels == [
        "Secret scan failed",
        "JSON config validation failed",
        "TOML config validation failed",
        "Dockerfile hardening validation failed",
    ]
