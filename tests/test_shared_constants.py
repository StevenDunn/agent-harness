"""Unit contract tests enforcing single-source-of-truth shared control-plane constants."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent


def _load_script(name: str):
    spec = importlib.util.spec_from_file_location(f"mod_{name}", REPO_ROOT / "scripts" / f"{name}.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_verify_and_fleet_sync_share_harness_constants() -> None:
    constants = _load_script("_harness_constants")
    verify = _load_script("verify")
    fleet_sync = _load_script("fleet_sync")

    assert verify.SKIP_DIRS == constants.SKIP_DIRS
    assert verify.DECOUPLED_TEST_DIRS == constants.DECOUPLED_TEST_DIRS
    assert verify.REQUIRED_AWS_DEFAULT_TAGS == constants.REQUIRED_AWS_DEFAULT_TAGS
    assert verify.VERIFY_SCOPES == constants.VERIFY_SCOPES
    assert verify.ADR_INDEX_PATH == constants.ADR_INDEX_PATH
    assert fleet_sync.SKIP_DIRS == constants.SKIP_DIRS
    assert fleet_sync.HOOK_SCOPE == constants.HOOK_SCOPE == "hook"


def test_harness_constants_is_distributed_to_downstream_repos() -> None:
    copier_text = (REPO_ROOT / "copier.yaml").read_text(encoding="utf-8")
    assert "_harness_constants" not in copier_text
