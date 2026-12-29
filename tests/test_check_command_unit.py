"""Unit tests achieving 100% statement coverage on scripts/check_command.py."""

from __future__ import annotations

import io
from pathlib import Path
import runpy
import sys

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import check_command  # noqa: E402


def test_extract_command_edge_cases() -> None:
    assert check_command.extract_command("claude", {}, "   ") == ""
    assert check_command.extract_command("claude", {}, "{not-json") == "{not-json"
    assert check_command.extract_command("claude", {}, '["list-not-dict"]') == ""
    assert check_command.extract_command("claude", {}, '{"tool_input": "not-a-dict"}') == ""
    assert (
        check_command.extract_command("claude", {}, '{"tool_input": {"command": "echo hi"}}')
        == "echo hi"
    )
    with pytest.raises(ValueError, match="Unsupported mode"):
        check_command.extract_command("unknown", {}, "")


def test_main_and_entrypoint_paths(monkeypatch, capsys) -> None:
    # Gemini mode clean
    monkeypatch.setenv("TOOL_INPUT", "echo safe")
    assert check_command.main(["--gemini"]) == 0

    # Gemini mode blocked
    monkeypatch.setenv("TOOL_INPUT", "terraform apply --auto-approve")
    assert check_command.main(["--gemini"]) == 2
    assert "[BLOCKED]" in capsys.readouterr().err

    # Claude mode clean via stdin
    monkeypatch.setattr(sys, "stdin", io.StringIO('{"tool_input": {"command": "ls -la"}}'))
    assert check_command.main(["--claude"]) == 0

    # __main__ entrypoint
    monkeypatch.setenv("TOOL_INPUT", "echo ok")
    monkeypatch.setattr(sys, "argv", ["check_command.py", "--gemini"])
    with pytest.raises(SystemExit) as exc:
        runpy.run_path(str(REPO_ROOT / "scripts" / "check_command.py"), run_name="__main__")
    assert exc.value.code == 0
