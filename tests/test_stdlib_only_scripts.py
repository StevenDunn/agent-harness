"""AST contract tests enforcing ADR-0015: stdlib-only control plane for scripts/*.py."""

from __future__ import annotations

import ast
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
STDLIB_MODULES = sys.stdlib_module_names | {"__future__"}


def _collect_imported_top_level_modules(py_file: Path) -> set[str]:
    tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imported.add(alias.name.split(".", 1)[0])
        elif isinstance(node, ast.ImportFrom):
            if node.level > 0:
                imported.add(f".{node.module or ''}")
            elif node.module:
                imported.add(node.module.split(".", 1)[0])
    return imported


def test_all_control_plane_scripts_use_stdlib_only() -> None:
    script_files = sorted(SCRIPTS_DIR.glob("*.py"))
    assert len(script_files) >= 4
    local_helper_stems = {p.stem for p in script_files}

    for script in script_files:
        imported = _collect_imported_top_level_modules(script)
        allowed = STDLIB_MODULES | local_helper_stems
        disallowed = sorted(mod for mod in imported if mod not in allowed)
        assert disallowed == [], (
            f"{script.name} violates ADR-0015 (stdlib-only control plane) by importing: "
            f"{', '.join(disallowed)}"
        )


def test_check_pr_governance_remains_strictly_single_file_stdlib_only() -> None:
    gov_script = SCRIPTS_DIR / "check_pr_governance.py"
    assert gov_script.is_file()
    imported = _collect_imported_top_level_modules(gov_script)
    disallowed = sorted(mod for mod in imported if mod not in STDLIB_MODULES)
    assert disallowed == [], (
        "scripts/check_pr_governance.py must remain strictly single-file stdlib-only so "
        "pr-governance.yml can fetch and run it standalone from base.ref; found: "
        f"{', '.join(disallowed)}"
    )


def test_adr_0015_is_present_and_indexed() -> None:
    adr_path = REPO_ROOT / "docs" / "adr" / "ADR-0015-stdlib-only-control-plane.md"
    index_text = (REPO_ROOT / "docs" / "adr" / "INDEX.md").read_text(encoding="utf-8")
    assert adr_path.is_file()
    assert "ADR-0015-stdlib-only-control-plane.md" in index_text
