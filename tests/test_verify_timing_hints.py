"""Unit tests for per-gate timing and actionable fix hints in scripts/verify.py."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent


def _load_verify():
    spec = importlib.util.spec_from_file_location("verify_timing_mod", REPO_ROOT / "scripts" / "verify.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_run_static_checks_emits_actionable_hint_on_failure(capsys) -> None:
    verify = _load_verify()
    checks = [
        verify.StaticCheck(
            "Dockerfile hardening validation failed",
            lambda: ["Dockerfile:1: unpinned base image"],
            hint="Pin base images to @sha256:<64-hex> and set a non-root USER.",
        )
    ]
    rc = verify.run_static_checks(checks)
    err = capsys.readouterr().err
    assert rc == 1
    assert "[FAIL] Dockerfile hardening validation failed:" in err
    assert "Hint: Pin base images to @sha256:<64-hex>" in err


def test_run_gates_prints_per_gate_timing_and_fix_hints(capsys) -> None:
    verify = _load_verify()
    rc_ok = verify.run_gates([("Fast Check", [sys.executable, "-c", "pass"])])
    out = capsys.readouterr().out
    assert rc_ok == 0
    assert "[PASS] Fast Check (" in out
    assert "s)" in out
    assert "[INFO] Completed 1 gate(s) in " in out

    rc_fail = verify.run_gates([("Ruff Python Lint", [sys.executable, "-c", "import sys; sys.exit(1)"])])
    err = capsys.readouterr().err
    assert rc_fail == 1
    assert "[FAIL] Gate failed: Ruff Python Lint" in err
    assert "Hint: Run 'ruff check --fix .' to auto-fix lint issues." in err
