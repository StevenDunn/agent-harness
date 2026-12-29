"""Higher-scope regression gate permanently pegging unit statement coverage of scripts/*.py at 100%."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent.parent

_COVERAGE_RUNNER = r"""
import dis
import json
import pathlib
import sys
import trace
import types

import pytest

repo_root = pathlib.Path(sys.argv[1]).resolve()
scripts = sorted((repo_root / "scripts").glob("*.py"))


def executable_lines(path: pathlib.Path) -> set[int]:
    code = compile(path.read_text(encoding="utf-8"), str(path), "exec")
    lines: set[int] = set()
    stack = [code]
    while stack:
        current = stack.pop()
        for _, line_no in dis.findlinestarts(current):
            if line_no is not None and line_no > 0:
                lines.add(line_no)
        for const in current.co_consts:
            if isinstance(const, types.CodeType):
                stack.append(const)
    return lines


tracer = trace.Trace(count=1, trace=0)
rc = tracer.runfunc(pytest.main, ["-q", "--ignore=tests/integration"])
results = tracer.results()

report = {}
for script in scripts:
    resolved = script.resolve()
    exec_lines = executable_lines(resolved)
    hit_lines = {
        line_no
        for (filename, line_no), count in results.counts.items()
        if count > 0 and pathlib.Path(filename).resolve() == resolved
    }
    uncovered = sorted(exec_lines - hit_lines)
    report[script.relative_to(repo_root).as_posix()] = {
        "covered": len(exec_lines - set(uncovered)),
        "total": len(exec_lines),
        "uncovered": uncovered,
    }

print("__COVERAGE_JSON__" + json.dumps({"pytest_rc": int(rc), "files": report}))
"""


def test_scripts_unit_statement_coverage_is_100_percent() -> None:
    proc = subprocess.run(
        [sys.executable, "-c", _COVERAGE_RUNNER, str(REPO_ROOT)],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"Coverage runner failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"

    marker = "__COVERAGE_JSON__"
    payload_line = next(
        (line[len(marker):] for line in proc.stdout.splitlines() if line.startswith(marker)),
        None,
    )
    assert payload_line is not None, f"Missing coverage JSON output:\n{proc.stdout}\n{proc.stderr}"

    data = json.loads(payload_line)
    assert data["pytest_rc"] == 0, f"Unit suite failed inside coverage runner:\n{proc.stdout}"
    assert data["files"], "Expected at least one script under scripts/*.py"

    gaps: list[str] = []
    for rel_path, stats in sorted(data["files"].items()):
        if stats["uncovered"]:
            gaps.append(
                f"{rel_path}: {stats['covered']}/{stats['total']} covered; "
                f"uncovered lines: {stats['uncovered']}"
            )
    assert gaps == [], "Unit statement coverage must remain pegged at 100.0%:\n" + "\n".join(gaps)
