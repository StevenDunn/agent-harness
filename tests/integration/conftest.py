"""Shared pytest fixtures for higher-scope integration/E2E tests."""

from __future__ import annotations

from pathlib import Path
import sys

import pytest

TESTS_DIR = str(Path(__file__).resolve().parent.parent)
if TESTS_DIR not in sys.path:
    sys.path.insert(0, TESTS_DIR)

from _e2e_helpers import run_verify, seed_minimal_repo  # noqa: E402


@pytest.fixture(autouse=True)
def _clear_inherited_strict_tools(monkeypatch: pytest.MonkeyPatch) -> None:
    """Prevent outer CI VERIFY_STRICT_TOOLS=true from leaking into nested E2E subprocesses."""
    monkeypatch.delenv("VERIFY_STRICT_TOOLS", raising=False)


@pytest.fixture
def seed_repo():
    """Return the canonical temporary repository seeding helper."""
    return seed_minimal_repo


@pytest.fixture
def verify_runner():
    """Return the canonical scripts/verify.py subprocess runner."""
    return run_verify
