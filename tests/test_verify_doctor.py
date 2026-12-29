"""Unit tests for scripts/verify.py --doctor environment diagnostics and mise doctor task."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import sys
import tomllib

REPO_ROOT = Path(__file__).resolve().parent.parent


def _load_verify():
    spec = importlib.util.spec_from_file_location("verify_doctor_mod", REPO_ROOT / "scripts" / "verify.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_run_doctor_passes_and_warns_on_missing_hooks_or_tools(tmp_path: Path, monkeypatch, capsys) -> None:
    verify = _load_verify()
    (tmp_path / "docs" / "adr").mkdir(parents=True)
    (tmp_path / "docs" / "adr" / "INDEX.md").write_text("# ADR Index\n", encoding="utf-8")
    (tmp_path / "mise.toml").write_text(
        '[tools]\npython = "3.12"\nnonexistent_tool_xyz = "1.0.0"\n',
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)

    rc = verify.run_doctor()
    out = capsys.readouterr().out
    assert rc == 0
    assert "[OK] Python:" in out
    assert "[OK] ADR Index:" in out
    assert "[OK] Harness Config:" in out
    assert "[WARN] Tool 'nonexistent_tool_xyz' (pinned 1.0.0): not found on PATH -> run 'mise install'" in out


def test_run_doctor_fails_closed_on_invalid_harness_toml(tmp_path: Path, monkeypatch, capsys) -> None:
    verify = _load_verify()
    (tmp_path / "docs" / "adr").mkdir(parents=True)
    (tmp_path / "docs" / "adr" / "INDEX.md").write_text("# ADR Index\n", encoding="utf-8")
    (tmp_path / ".harness.toml").write_text("[verify]\ndisable_secret_scan = true\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    rc = verify.run_doctor()
    captured = capsys.readouterr()
    assert rc == 1
    assert "[FAIL] Harness Config:" in captured.err
    assert "disable_secret_scan" in captured.err


def test_mise_toml_and_jinja_define_doctor_task() -> None:
    mise_data = tomllib.loads((REPO_ROOT / "mise.toml").read_text(encoding="utf-8"))
    assert mise_data["tasks"]["doctor"]["run"] == "python3 scripts/verify.py --doctor"

    jinja_text = (REPO_ROOT / "mise.toml.jinja").read_text(encoding="utf-8")
    assert "[tasks.doctor]" in jinja_text
    assert 'run = "python3 scripts/verify.py --doctor"' in jinja_text
