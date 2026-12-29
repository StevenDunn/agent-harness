#!/usr/bin/env python3
"""Stdlib-only scaffolding CLI for vertical-slice change plans and ADRs."""

from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path
import re
import sys

SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
ADR_FILE_RE = re.compile(r"^ADR-(\d{4})-.*\.md$")


def validate_slug(slug: str) -> str:
    if not SLUG_RE.match(slug):
        raise ValueError(
            f"Invalid slug '{slug}': must be lowercase kebab-case matching [a-z0-9]+(-[a-z0-9]+)*"
        )
    return slug


def default_title_from_slug(slug: str) -> str:
    return " ".join(part.capitalize() for part in slug.split("-"))


def next_adr_number(adr_dir: Path) -> int:
    if not adr_dir.is_dir():
        return 1
    highest = 0
    for entry in adr_dir.iterdir():
        match = ADR_FILE_RE.match(entry.name)
        if match:
            highest = max(highest, int(match.group(1)))
    return highest + 1


def scaffold_slice(repo_root: Path, slug: str, title: str | None = None) -> Path:
    validate_slug(slug)
    changes_dir = repo_root / "specs" / "changes"
    target = changes_dir / f"{slug}.md"
    archived = changes_dir / "archive" / f"{slug}.md"
    if target.exists():
        raise FileExistsError(f"Change plan already exists: {target}")
    if archived.exists():
        raise FileExistsError(f"Change plan already exists in archive: {archived}")

    heading = title.strip() if title and title.strip() else default_title_from_slug(slug)
    changes_dir.mkdir(parents=True, exist_ok=True)
    content = f"""# Change Plan: {heading}

## Goal & Motivation
<!-- Describe the problem context (from the ADR) and goal for this vertical slice. -->

## Target Files Across Phases
- **Phase 1 (Preamble):**
  - `specs/changes/{slug}.md`
- **Phase 2 (Implementation + Unit Tests):**
  - <!-- implementation files and tightly coupled unit tests -->
- **Phase 3 (Higher-Scope E2E Tests):**
  - <!-- decoupled tests under tests/integration/, tests/e2e/, or tests/security/ (or state why N/A) -->
- **Phase 4 (Contracts & Living Baseline):**
  - `specs/capabilities/`
  - Archive `specs/changes/{slug}.md` → `specs/changes/archive/{slug}.md`

## Invariants
1. <!-- Key correctness, security, or portability invariants -->

## Verification Strategy
- **Phase 2:** `python3 scripts/verify.py`
- **Phase 3:** `python3 scripts/verify.py --scope all`

## Rollback Steps
1. Revert the Phase 2–4 commits.
2. Re-run `python3 scripts/verify.py --scope all`.
"""
    target.write_text(content, encoding="utf-8")
    return target


def scaffold_adr(
    repo_root: Path,
    slug: str,
    title: str | None = None,
    today: date | None = None,
) -> Path:
    validate_slug(slug)
    adr_dir = repo_root / "docs" / "adr"
    adr_dir.mkdir(parents=True, exist_ok=True)

    num = next_adr_number(adr_dir)
    adr_id = f"ADR-{num:04d}"
    filename = f"{adr_id}-{slug}.md"
    target = adr_dir / filename
    if target.exists():
        raise FileExistsError(f"ADR file already exists: {target}")

    heading = title.strip() if title and title.strip() else default_title_from_slug(slug)
    iso_date = (today or date.today()).isoformat()
    content = f"""# {adr_id}: {heading}

- **Status:** Proposed
- **Date:** {iso_date}

## Context
<!-- What problem or architectural trade-off motivated this decision? -->

## Decision
<!-- What is the chosen architecture and why? -->

## Consequences
- **Positive:** <!-- benefits -->
- **Negative / Trade-offs:** <!-- costs or constraints -->
"""
    target.write_text(content, encoding="utf-8")

    index_path = adr_dir / "INDEX.md"
    table_heading = " ".join(heading.splitlines()).replace("|", "\\|")
    row = f"| [{adr_id}]({filename}) | Proposed | {table_heading} | {iso_date} |\n"
    if not index_path.exists():
        header = (
            "# Architecture Decision Records\n\n"
            "| ID | Status | Title | Date |\n"
            "| :--- | :--- | :--- | :--- |\n"
        )
        index_path.write_text(header + row, encoding="utf-8")
    else:
        existing = index_path.read_text(encoding="utf-8")
        prefix = "" if existing.endswith("\n") or not existing else "\n"
        index_path.write_text(existing + prefix + row, encoding="utf-8")

    return target


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Scaffold vertical-slice change plans and numbered ADRs."
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path("."),
        help="Repository root directory (defaults to current working directory).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    slice_parser = sub.add_parser("slice", help="Create a new specs/changes/<slug>.md plan.")
    slice_parser.add_argument("slug", help="Lowercase kebab-case slice slug (e.g., api-rate-limit).")
    slice_parser.add_argument("--title", default=None, help="Optional human-readable title.")

    adr_parser = sub.add_parser(
        "adr", help="Create the next docs/adr/ADR-NNNN-<slug>.md and append to docs/adr/INDEX.md."
    )
    adr_parser.add_argument("slug", help="Lowercase kebab-case ADR slug (e.g., event-bus-choice).")
    adr_parser.add_argument("--title", default=None, help="Optional human-readable title.")

    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        if args.command == "slice":
            created = scaffold_slice(args.repo_root, args.slug, args.title)
            print(f"[CREATED] {created}")
            return 0
        if args.command == "adr":
            created = scaffold_adr(args.repo_root, args.slug, args.title)
            print(f"[CREATED] {created}")
            print(f"[UPDATED] {args.repo_root / 'docs' / 'adr' / 'INDEX.md'}")
            return 0
    except (ValueError, FileExistsError) as exc:
        print(f"[FAIL] {exc}", file=sys.stderr)
        return 1
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
