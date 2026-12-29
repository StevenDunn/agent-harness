"""Unit and contract tests for mise.toml, .devcontainer/devcontainer.json, and verify.py TOML/JSON gates."""

import json
from pathlib import Path
import re
import sys
import tomllib

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import verify  # noqa: E402


def test_mise_toml_is_valid_and_matches_ci_versions() -> None:
    mise_path = REPO_ROOT / "mise.toml"
    data = tomllib.loads(mise_path.read_text(encoding="utf-8"))

    tools = data.get("tools", {})
    assert tools.get("python") == "3.12"
    assert "terraform" in tools
    assert "tflint" in tools

    # Enforce version lockstep with .github/workflows/verify.yml
    verify_wf = (REPO_ROOT / ".github/workflows/verify.yml").read_text(encoding="utf-8")
    gitleaks_match = re.search(r"gitleaks/releases/download/v([0-9]+\.[0-9]+\.[0-9]+)/", verify_wf)
    trivy_match = re.search(r"trivy/releases/download/v([0-9]+\.[0-9]+\.[0-9]+)/", verify_wf)
    ruff_match = re.search(r"ruff==([0-9]+\.[0-9]+\.[0-9]+)", verify_wf)
    assert gitleaks_match is not None
    assert trivy_match is not None
    assert ruff_match is not None

    assert tools.get("gitleaks") == gitleaks_match.group(1)
    assert tools.get("trivy") == trivy_match.group(1)
    assert tools.get("ruff") == ruff_match.group(1)

    mise_jinja = (REPO_ROOT / "mise.toml.jinja").read_text(encoding="utf-8")
    assert f'gitleaks = "{gitleaks_match.group(1)}"' in mise_jinja
    assert f'trivy = "{trivy_match.group(1)}"' in mise_jinja
    assert f'ruff = "{ruff_match.group(1)}"' in mise_jinja
    assert "{%- if include_terraform %}" in mise_jinja

    tasks = data.get("tasks", {})
    assert tasks["verify-hook"]["run"] == "python3 scripts/verify.py --scope hook"
    assert tasks["verify"]["run"] == "python3 scripts/verify.py"
    assert tasks["verify-integration"]["run"] == "python3 scripts/verify.py --scope integration"
    assert tasks["verify-all"]["run"] == "python3 scripts/verify.py --scope all"
    assert tasks["doctor"]["run"] == "python3 scripts/verify.py --doctor"
    assert tasks["new-slice"]["run"] == "python3 scripts/scaffold.py slice"
    assert tasks["new-adr"]["run"] == "python3 scripts/scaffold.py adr"
    assert tasks["check-pr"]["run"] == "python3 scripts/check_pr_governance.py --git-diff-base origin/main"
    for task_header in ("[tasks.doctor]", "[tasks.new-slice]", "[tasks.new-adr]", "[tasks.check-pr]"):
        assert task_header in mise_jinja


def test_ruff_toml_is_valid_and_protected_by_copier() -> None:
    ruff_cfg = tomllib.loads((REPO_ROOT / "ruff.toml").read_text(encoding="utf-8"))
    assert ruff_cfg["target-version"] == "py312"
    selected = set(ruff_cfg["lint"]["select"])
    assert {"E", "F", "W", "UP", "B"}.issubset(selected)

    verify_text = (REPO_ROOT / "scripts" / "verify.py").read_text(encoding="utf-8")
    assert 'Path("ruff.toml")' in verify_text
    assert '"Ruff Python Lint"' in verify_text
    assert 'shutil.which("ruff")' in verify_text


def test_devcontainer_json_is_strict_json_non_root_and_delegates_to_mise() -> None:
    dev_path = REPO_ROOT / ".devcontainer" / "devcontainer.json"
    cfg = json.loads(dev_path.read_text(encoding="utf-8"))

    assert cfg["remoteUser"] == "vscode"
    assert cfg["remoteUser"] not in ("root", "0")
    assert cfg["containerEnv"]["MISE_YES"] == "1"
    assert "mise trust && mise install" in cfg["postCreateCommand"]
    features = cfg["features"]
    assert any("mise" in key for key in features)
    assert any("github-cli" in key for key in features)
    extensions = cfg["customizations"]["vscode"]["extensions"]
    assert "ms-python.python" in extensions
    assert "hashicorp.terraform" in extensions

    jinja_text = (REPO_ROOT / ".devcontainer" / "devcontainer.json.jinja").read_text(encoding="utf-8")
    assert "{{ project_name }}" in jinja_text
    assert "{%- if include_terraform %}" in jinja_text
    assert '"remoteUser": "vscode"' in jinja_text


def test_copier_protects_mise_and_devcontainer_with_skip_if_exists() -> None:
    copier = (REPO_ROOT / "copier.yaml").read_text(encoding="utf-8")
    assert '  - "mise.toml"' in copier
    assert '  - ".devcontainer/devcontainer.json"' in copier
    assert '  - "ruff.toml"' in copier


def test_verify_validates_toml_and_devcontainer_json_fail_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / "mise.toml").write_text('[tools]\npython = "3.12\n', encoding="utf-8")
    (tmp_path / ".devcontainer").mkdir()
    (tmp_path / ".devcontainer" / "devcontainer.json").write_text("{bad json", encoding="utf-8")

    toml_errors = verify.validate_toml_configs()
    assert len(toml_errors) == 1
    assert "mise.toml: invalid TOML" in toml_errors[0]

    json_errors = verify.validate_json_configs()
    assert len(json_errors) == 1
    assert ".devcontainer/devcontainer.json: invalid JSON" in json_errors[0]

    (tmp_path / "mise.toml").write_text('[tools]\npython = "3.12"\n', encoding="utf-8")
    (tmp_path / ".devcontainer" / "devcontainer.json").write_text('{"remoteUser": "vscode"}\n', encoding="utf-8")
    assert verify.validate_toml_configs() == []
    assert verify.validate_json_configs() == []


def test_githooks_are_executable_and_wired_into_mise_and_devcontainer() -> None:
    pre_commit = REPO_ROOT / ".githooks" / "pre-commit"
    pre_push = REPO_ROOT / ".githooks" / "pre-push"

    for hook, expected_cmd in (
        (pre_commit, "python3 scripts/verify.py --scope hook"),
        (pre_push, "python3 scripts/verify.py"),
    ):
        assert hook.is_file(), f"Missing Git hook: {hook}"
        mode = hook.stat().st_mode
        assert mode & 0o111, f"Git hook must be executable: {hook}"
        text = hook.read_text(encoding="utf-8")
        assert text.startswith("#!/usr/bin/env sh\n")
        assert "set -eu" in text
        assert expected_cmd in text

    assert "--scope hook" not in pre_push.read_text(encoding="utf-8")

    mise_cfg = tomllib.loads((REPO_ROOT / "mise.toml").read_text(encoding="utf-8"))
    assert mise_cfg["tasks"]["setup-hooks"]["run"] == "git config core.hooksPath .githooks"
    mise_jinja = (REPO_ROOT / "mise.toml.jinja").read_text(encoding="utf-8")
    assert 'run = "git config core.hooksPath .githooks"' in mise_jinja

    dev_cfg = json.loads((REPO_ROOT / ".devcontainer" / "devcontainer.json").read_text(encoding="utf-8"))
    assert "git config core.hooksPath .githooks" in dev_cfg["postCreateCommand"]
    dev_jinja = (REPO_ROOT / ".devcontainer" / "devcontainer.json.jinja").read_text(encoding="utf-8")
    assert "git config core.hooksPath .githooks" in dev_jinja
