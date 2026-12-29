"""Unit tests for stdlib-only scripts/scaffold.py slice and ADR scaffolding CLI."""

from __future__ import annotations

from datetime import date
import importlib.util
from pathlib import Path
import sys

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent


def _load_scaffold():
    spec = importlib.util.spec_from_file_location("scaffold_mod", REPO_ROOT / "scripts" / "scaffold.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_validate_slug_accepts_kebab_case_and_rejects_unsafe_values() -> None:
    scaffold = _load_scaffold()
    assert scaffold.validate_slug("api-rate-limit") == "api-rate-limit"
    assert scaffold.validate_slug("v2") == "v2"

    for bad in ("../escape", "UpperCase", "has spaces", "a/b", "-leading", "trailing-", ""):
        with pytest.raises(ValueError, match="Invalid slug"):
            scaffold.validate_slug(bad)


def test_scaffold_slice_creates_plan_and_refuses_overwrite(tmp_path: Path) -> None:
    scaffold = _load_scaffold()
    created = scaffold.scaffold_slice(tmp_path, "rate-limiting", title="API Rate Limiting")
    assert created == tmp_path / "specs" / "changes" / "rate-limiting.md"
    text = created.read_text(encoding="utf-8")
    assert "# Change Plan: API Rate Limiting" in text
    assert "## Goal & Motivation" in text
    assert "`specs/changes/rate-limiting.md`" in text

    with pytest.raises(FileExistsError, match="already exists"):
        scaffold.scaffold_slice(tmp_path, "rate-limiting")

    # Also refuses when a plan with the same slug already exists in archive/
    archive_dir = tmp_path / "specs" / "changes" / "archive"
    archive_dir.mkdir(parents=True)
    (archive_dir / "old-slice.md").write_text("# archived\n", encoding="utf-8")
    with pytest.raises(FileExistsError, match="already exists in archive"):
        scaffold.scaffold_slice(tmp_path, "old-slice")


def test_scaffold_adr_auto_increments_and_appends_to_index(tmp_path: Path) -> None:
    scaffold = _load_scaffold()
    adr_dir = tmp_path / "docs" / "adr"
    adr_dir.mkdir(parents=True)
    (adr_dir / "ADR-0001-harness.md").write_text("# ADR-0001\n", encoding="utf-8")
    (adr_dir / "ADR-0004-slices.md").write_text("# ADR-0004\n", encoding="utf-8")
    (adr_dir / "INDEX.md").write_text(
        "# Architecture Decision Records\n\n"
        "| ID | Status | Title | Date |\n"
        "| :--- | :--- | :--- | :--- |\n"
        "| [ADR-0001](ADR-0001-harness.md) | Accepted | Harness | 2026-12-01 |\n",
        encoding="utf-8",
    )

    created = scaffold.scaffold_adr(
        tmp_path,
        "cache-backend",
        title="Redis Cache Backend",
        today=date(2026, 12, 29),
    )
    assert created == adr_dir / "ADR-0005-cache-backend.md"
    assert "# ADR-0005: Redis Cache Backend" in created.read_text(encoding="utf-8")

    index_text = (adr_dir / "INDEX.md").read_text(encoding="utf-8")
    assert "| [ADR-0005](ADR-0005-cache-backend.md) | Proposed | Redis Cache Backend | 2026-12-29 |" in index_text


def test_scaffold_adr_sanitizes_markdown_pipes_and_newlines_in_index_row(tmp_path: Path) -> None:
    scaffold = _load_scaffold()
    scaffold.scaffold_adr(
        tmp_path,
        "pipe-and-newline",
        title="Plan | Apply\nSplit Roles",
        today=date(2026, 12, 29),
    )
    index_text = (tmp_path / "docs" / "adr" / "INDEX.md").read_text(encoding="utf-8")
    assert (
        "| [ADR-0001](ADR-0001-pipe-and-newline.md) | Proposed | Plan \\| Apply Split Roles | 2026-12-29 |"
        in index_text
    )
