"""Unit contract tests for template-only pytest.ini configuration and Copier exclusion."""

from __future__ import annotations

import configparser
from pathlib import Path

from _yaml_helpers import load_workflow_yaml

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_pytest_ini_enforces_strict_markers_and_config() -> None:
    ini_path = REPO_ROOT / "pytest.ini"
    assert ini_path.is_file(), "Expected pytest.ini at repository root"

    parser = configparser.ConfigParser()
    parser.read(ini_path, encoding="utf-8")
    assert parser.has_section("pytest")
    assert parser.get("pytest", "testpaths").strip() == "tests"
    addopts = parser.get("pytest", "addopts")
    assert "--strict-markers" in addopts
    assert "--strict-config" in addopts
    markers = parser.get("pytest", "markers")
    assert "copier:" in markers


def test_copier_yaml_excludes_pytest_ini() -> None:
    copier_cfg = load_workflow_yaml(REPO_ROOT / "copier.yaml")
    excludes = copier_cfg.get("_exclude") or []
    assert "pytest.ini" in excludes, "pytest.ini must remain template-only via copier.yaml _exclude"
