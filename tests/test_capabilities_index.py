"""Unit contract tests enforcing specs/capabilities/ living baseline integrity."""

from __future__ import annotations

from pathlib import Path
import re

REPO_ROOT = Path(__file__).resolve().parent.parent
CAPABILITIES_DIR = REPO_ROOT / "specs" / "capabilities"
MD_LINK_RE = re.compile(r"\[[^\]]+\]\(([^)#]+\.md)\)")


def test_capabilities_directory_and_index_integrity() -> None:
    assert CAPABILITIES_DIR.is_dir()
    md_files = sorted(p for p in CAPABILITIES_DIR.glob("*.md") if p.is_file())
    assert len(md_files) >= 1
    for path in md_files:
        assert path.read_text(encoding="utf-8").strip(), f"{path.name} must not be empty"

    index_path = CAPABILITIES_DIR / "INDEX.md"
    if not index_path.is_file():
        return

    index_text = index_path.read_text(encoding="utf-8")
    linked_names = {Path(match.group(1)).name for match in MD_LINK_RE.finditer(index_text)}
    domain_files = {p.name for p in md_files if p.name != "INDEX.md"}

    missing_from_index = sorted(domain_files - linked_names)
    assert missing_from_index == [], (
        f"specs/capabilities/INDEX.md is missing links to: {', '.join(missing_from_index)}"
    )

    broken_links = sorted(linked_names - domain_files)
    assert broken_links == [], (
        f"specs/capabilities/INDEX.md contains broken link(s): {', '.join(broken_links)}"
    )
