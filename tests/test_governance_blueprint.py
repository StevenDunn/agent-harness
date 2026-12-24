"""Unit and contract tests for .github/CODEOWNERS and docs/contracts/github-main-ruleset.json."""

import json
from pathlib import Path
import sys

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import verify  # noqa: E402


def test_github_main_ruleset_blueprint_contract() -> None:
    ruleset_path = REPO_ROOT / "docs" / "contracts" / "github-main-ruleset.json"
    assert ruleset_path.is_file()
    cfg = json.loads(ruleset_path.read_text(encoding="utf-8"))

    assert cfg["target"] == "branch"
    assert cfg["enforcement"] == "active"
    assert "~DEFAULT_BRANCH" in cfg["conditions"]["ref_name"]["include"]
    # Portable contract: no hardcoded bypass actor IDs or repo-specific identifiers
    assert "bypass_actors" not in cfg

    rules_by_type = {rule["type"]: rule for rule in cfg["rules"]}
    assert "deletion" in rules_by_type
    assert "non_fast_forward" in rules_by_type

    pr_params = rules_by_type["pull_request"]["parameters"]
    assert pr_params["required_approving_review_count"] >= 1
    assert pr_params["dismiss_stale_reviews_on_push"] is True
    assert pr_params["require_code_owner_review"] is True
    assert pr_params["required_review_thread_resolution"] is True

    status_params = rules_by_type["required_status_checks"]["parameters"]
    assert status_params["strict_required_status_checks_policy"] is True
    contexts = {item["context"] for item in status_params["required_status_checks"]}
    assert {"verify", "pr-governance"}.issubset(contexts)


def test_codeowners_blueprint_covers_control_plane_and_is_portable() -> None:
    codeowners_path = REPO_ROOT / ".github" / "CODEOWNERS"
    assert codeowners_path.is_file()
    text = codeowners_path.read_text(encoding="utf-8")

    # Starter template lines must remain commented so fresh forks have zero invalid-handle warnings
    active_lines = [
        line.strip()
        for line in text.splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    assert active_lines == []

    for expected_path in (
        "/AGENTS.md",
        "/.github/workflows/",
        "/.github/CODEOWNERS",
        "/.gemini/",
        "/.claude/",
        "/.githooks/",
        "/scripts/",
        "/docs/SECURITY_CONTROLS.md",
        "/infra/",
    ):
        assert expected_path in text, f"CODEOWNERS blueprint missing protected path: {expected_path}"

    assert "@<org>/" in text

    copier_text = (REPO_ROOT / "copier.yaml").read_text(encoding="utf-8")
    skip_section = copier_text.split("_skip_if_exists:")[1]
    exclude_section = copier_text.split("_skip_if_exists:")[0]
    assert '".github/CODEOWNERS"' in skip_section
    assert '".github/CODEOWNERS"' not in exclude_section


def test_verify_validates_github_ruleset_json_fail_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    ruleset = tmp_path / "docs" / "contracts" / "github-main-ruleset.json"
    ruleset.parent.mkdir(parents=True)

    ruleset.write_text("{invalid json\n", encoding="utf-8")
    errors = verify.validate_json_configs()
    assert len(errors) == 1
    assert "docs/contracts/github-main-ruleset.json: invalid JSON" in errors[0]

    ruleset.write_text('{"target": "branch"}\n', encoding="utf-8")
    assert verify.validate_json_configs() == []
