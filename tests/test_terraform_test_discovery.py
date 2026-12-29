"""Unit tests for native terraform test (*.tftest.hcl) auto-discovery in scripts/verify.py."""

from __future__ import annotations

import importlib.util
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def _load_verify_module():
    spec = importlib.util.spec_from_file_location("verify", REPO_ROOT / "scripts" / "verify.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_discover_terraform_test_dirs_finds_roots_and_modules(tmp_path: Path) -> None:
    verify = _load_verify_module()
    infra = tmp_path / "infra"

    # Root with tests/ subdir
    root_tests = infra / "envs" / "prod" / "tests"
    root_tests.mkdir(parents=True)
    (root_tests / "prod.tftest.hcl").write_text('run "basic" {}\n', encoding="utf-8")

    # Reusable module with tests/ subdir
    mod_tests = infra / "modules" / "vpc" / "tests"
    mod_tests.mkdir(parents=True)
    (mod_tests / "vpc.tftest.hcl").write_text('run "vpc" {}\n', encoding="utf-8")

    # Direct *.tftest.hcl inside sibling root
    boot = infra / "bootstrap"
    boot.mkdir(parents=True)
    (boot / "boot.tftest.hcl").write_text('run "boot" {}\n', encoding="utf-8")

    # Should ignore .terraform/ cache
    ignored = infra / "envs" / "prod" / ".terraform" / "modules" / "x"
    ignored.mkdir(parents=True)
    (ignored / "ignored.tftest.hcl").write_text('run "ignored" {}\n', encoding="utf-8")

    found = [p.relative_to(tmp_path).as_posix() for p in verify.discover_terraform_test_dirs(infra)]
    assert found == ["infra/bootstrap", "infra/envs/prod", "infra/modules/vpc"]


def test_discover_terraform_test_dirs_empty_when_no_tftest_files(tmp_path: Path) -> None:
    verify = _load_verify_module()
    env_dir = tmp_path / "infra" / "envs" / "prod"
    env_dir.mkdir(parents=True)
    (env_dir / "main.tf").write_text('terraform { required_version = ">= 1.10" }\n', encoding="utf-8")

    assert verify.discover_terraform_test_dirs(tmp_path / "infra") == []
    assert verify.discover_terraform_test_dirs(tmp_path / "missing") == []
