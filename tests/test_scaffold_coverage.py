"""Unit tests achieving 100% statement coverage on scripts/scaffold.py."""

from __future__ import annotations

import argparse
from pathlib import Path
import runpy
import sys

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import scaffold  # noqa: E402


def test_scaffold_helpers_and_edge_cases(monkeypatch, tmp_path: Path) -> None:
    assert scaffold.default_title_from_slug("api-rate-limit") == "Api Rate Limit"
    assert scaffold.next_adr_number(tmp_path / "nonexistent") == 1

    # Fresh repo without INDEX.md creates INDEX.md header + row
    created = scaffold.scaffold_adr(tmp_path, "first-decision")
    assert created.name == "ADR-0001-first-decision.md"
    index_text = (tmp_path / "docs" / "adr" / "INDEX.md").read_text(encoding="utf-8")
    assert "# Architecture Decision Records" in index_text
    assert "| [ADR-0001](ADR-0001-first-decision.md) |" in index_text

    # Collision guard when target file already exists
    monkeypatch.setattr(scaffold, "next_adr_number", lambda _d: 1)
    with pytest.raises(FileExistsError, match="ADR file already exists"):
        scaffold.scaffold_adr(tmp_path, "first-decision")


def test_scaffold_main_cli_and_entrypoint(monkeypatch, tmp_path: Path, capsys) -> None:
    assert scaffold.main(["--repo-root", str(tmp_path), "slice", "demo-slice"]) == 0
    assert "[CREATED]" in capsys.readouterr().out

    # Duplicate slice triggers error handler
    assert scaffold.main(["--repo-root", str(tmp_path), "slice", "demo-slice"]) == 1
    assert "[FAIL]" in capsys.readouterr().err

    assert scaffold.main(["--repo-root", str(tmp_path), "adr", "demo-adr"]) == 0
    out = capsys.readouterr().out
    assert "[CREATED]" in out and "[UPDATED]" in out

    # Defensive fallback return 1 if command is unknown
    monkeypatch.setattr(
        scaffold,
        "parse_args",
        lambda _argv=None: argparse.Namespace(command="other", repo_root=tmp_path),
    )
    assert scaffold.main([]) == 1

    # __main__ entrypoint
    monkeypatch.setattr(
        sys, "argv", ["scaffold.py", "--repo-root", str(tmp_path), "slice", "second-slice"]
    )
    with pytest.raises(SystemExit) as exc:
        runpy.run_path(str(REPO_ROOT / "scripts" / "scaffold.py"), run_name="__main__")
    assert exc.value.code == 0
