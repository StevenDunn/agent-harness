"""Shared stdlib-only control-plane constants for scripts/verify.py and scripts/fleet_sync.py."""

from __future__ import annotations

from pathlib import Path

SKIP_DIRS: frozenset[str] = frozenset({".git", ".terraform", "__pycache__", ".venv"})
DECOUPLED_TEST_DIRS: tuple[str, ...] = ("integration", "e2e", "security")
VERIFY_SCOPES: tuple[str, ...] = ("hook", "unit", "integration", "all")
HOOK_SCOPE: str = "hook"
ADR_INDEX_PATH: Path = Path("docs/adr/INDEX.md")
HARNESS_CONFIG_PATH: Path = Path(".harness.toml")
REQUIRED_AWS_DEFAULT_TAGS: tuple[str, ...] = ("Project", "Environment", "ManagedBy", "Owner")
