"""Unit and contract tests for scripts/fleet_sync.py and .github/workflows/fleet-sync.yml."""

from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import fleet_sync  # noqa: E402


def test_parse_and_select_latest_semver_tag() -> None:
    assert fleet_sync.parse_semver("v0.3.0") == (0, 3, 0)
    assert fleet_sync.parse_semver("1.12.4") == (1, 12, 4)
    assert fleet_sync.parse_semver("v0.3.0-rc1") is None
    assert fleet_sync.parse_semver("not-a-tag") is None

    assert (
        fleet_sync.select_latest_semver_tag(["v0.1.0", "v0.10.0", "v0.3.2", "invalid", "v0.2.9"])
        == "v0.10.0"
    )
    assert fleet_sync.select_latest_semver_tag(["release-1", "main"]) is None


def test_parse_copier_commit_and_classify_drift() -> None:
    sample_answers = (
        "# Changes here will be overwritten by Copier\n"
        "_commit: v0.3.0\n"
        "_src_path: gh:example-org/agent-harness\n"
        "project_name: demo-service\n"
    )
    assert fleet_sync.parse_copier_commit(sample_answers) == "v0.3.0"
    assert fleet_sync.parse_copier_commit('_commit: "v0.4.1" # pinned\n') == "v0.4.1"
    assert fleet_sync.parse_copier_commit("project_name: demo\n") is None

    assert fleet_sync.classify_drift(None, "v0.4.0") == "untracked"
    assert fleet_sync.classify_drift("v0.4.0", "v0.4.0") == "up-to-date"
    assert fleet_sync.classify_drift("v0.5.0", "v0.4.0") == "up-to-date"
    assert fleet_sync.classify_drift("v0.3.0", "v0.4.0") == "outdated"
    assert fleet_sync.classify_drift("abc1234", "v0.4.0") == "outdated"


def test_render_drift_ledger_and_sync_pr_body() -> None:
    records = [
        fleet_sync.DriftRecord(
            repo="example-org/service-a",
            pinned="v0.3.0",
            target="v0.4.0",
            status="outdated",
            open_pr="https://github.com/example-org/service-a/pull/12",
            action="dry-run: would update",
        ),
        fleet_sync.DriftRecord(
            repo="example-org/service-b",
            pinned="v0.4.0",
            target="v0.4.0",
            status="up-to-date",
        ),
    ]
    ledger = fleet_sync.render_drift_ledger(records, "v0.4.0")
    assert "Fleet Copier Drift Ledger (Target: `v0.4.0`)" in ledger
    assert "| `example-org/service-a` | `v0.3.0` | `v0.4.0` | `outdated` | [PR](https://github.com/example-org/service-a/pull/12) |" in ledger
    assert "| `example-org/service-b` | `v0.4.0` | `v0.4.0` | `up-to-date` | — | — |" in ledger

    body = fleet_sync.build_sync_pr_body(
        target="v0.4.0",
        pinned="v0.3.0",
        template_repo="example-org/agent-harness",
        verify_ok=False,
        has_conflicts=True,
    )
    assert "<!-- rule-7-exception: Automated Copier harness sync to v0.4.0 -->" in body
    assert "`v0.3.0` -> `v0.4.0`" in body
    assert "NEEDS ATTENTION" in body
    assert "<<<<<<<" in body


def test_fleet_sync_workflow_and_copier_exclusion_contract() -> None:
    workflow = (REPO_ROOT / ".github/workflows/fleet-sync.yml").read_text(encoding="utf-8")
    assert "actions/create-github-app-token@" in workflow
    assert "actions/create-github-app-token@v2" not in workflow
    assert "client-id:" in workflow
    assert "app-id:" not in workflow
    assert "secrets.FLEET_SYNC_APP_CLIENT_ID" in workflow
    assert "secrets.FLEET_SYNC_APP_ID" in workflow
    assert "secrets.FLEET_SYNC_APP_PRIVATE_KEY" in workflow
    assert "github.repository_owner" in workflow
    assert "vars.FLEET_SYNC_TOPIC" in workflow
    assert "scripts/fleet_sync.py" in workflow
    assert "contents: read" in workflow

    copier = (REPO_ROOT / "copier.yaml").read_text(encoding="utf-8")
    assert ".github/workflows/fleet-sync.yml" in copier
    assert "/scripts/fleet_sync.py" in copier
    assert "/docs/runbooks/fleet-copier-sync.md" in copier


def test_build_git_auth_env_injects_scoped_helper_and_preserves_existing() -> None:
    env = fleet_sync.build_git_auth_env({"PATH": "/usr/bin", "GH_TOKEN": "ephemeral-app-token"})
    assert env["GIT_TERMINAL_PROMPT"] == "0"
    assert env["GIT_CONFIG_COUNT"] == "2"
    assert env["GIT_CONFIG_KEY_0"] == "credential.https://github.com.helper"
    assert env["GIT_CONFIG_VALUE_0"] == ""
    assert env["GIT_CONFIG_KEY_1"] == "credential.https://github.com.helper"
    assert env["GIT_CONFIG_VALUE_1"] == "!gh auth git-credential"
    # Token must never be copied into any GIT_CONFIG_VALUE_* entry
    for key, val in env.items():
        if key.startswith("GIT_CONFIG_VALUE_"):
            assert "ephemeral-app-token" not in val

    # Existing GIT_CONFIG_* entries are preserved and appended to
    existing = {
        "GIT_CONFIG_COUNT": "1",
        "GIT_CONFIG_KEY_0": "core.autocrlf",
        "GIT_CONFIG_VALUE_0": "false",
    }
    merged = fleet_sync.build_git_auth_env(existing)
    assert merged["GIT_CONFIG_COUNT"] == "3"
    assert merged["GIT_CONFIG_KEY_0"] == "core.autocrlf"
    assert merged["GIT_CONFIG_VALUE_0"] == "false"
    assert merged["GIT_CONFIG_KEY_1"] == "credential.https://github.com.helper"
    assert merged["GIT_CONFIG_VALUE_1"] == ""
    assert merged["GIT_CONFIG_KEY_2"] == "credential.https://github.com.helper"
    assert merged["GIT_CONFIG_VALUE_2"] == "!gh auth git-credential"


def test_discover_repos_prefers_installation_repositories_and_filters(monkeypatch) -> None:
    import json
    import subprocess

    calls: list[list[str]] = []
    payload_lines = [
        json.dumps({"full_name": "Example-Org/private-service", "archived": False, "topics": ["Agent-Harness", "aws"]}),
        json.dumps({"full_name": "example-org/agent-harness", "archived": False, "topics": ["agent-harness"]}),
        json.dumps({"full_name": "example-org/archived-repo", "archived": True, "topics": ["agent-harness"]}),
        json.dumps({"full_name": "example-org/untagged-repo", "archived": False, "topics": ["terraform"]}),
        json.dumps({"full_name": "other-org/foreign-repo", "archived": False, "topics": ["agent-harness"]}),
        json.dumps({"full_name": "example-org/public-service", "archived": False, "topics": ["agent-harness"]}),
    ]

    def fake_run_cmd(cmd: list[str], cwd=None, env=None) -> subprocess.CompletedProcess[str]:
        calls.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, stdout="\n".join(payload_lines) + "\n", stderr="")

    monkeypatch.setattr(fleet_sync, "_run_cmd", fake_run_cmd)
    repos = fleet_sync.discover_repos(
        owner="example-org",
        topic="agent-harness",
        exclude_repo="example-org/agent-harness",
    )
    assert repos == ["Example-Org/private-service", "example-org/public-service"]
    assert len(calls) == 1
    assert "installation/repositories" in calls[0]


def test_discover_repos_falls_back_to_search_for_non_app_token(monkeypatch) -> None:
    import subprocess

    calls: list[list[str]] = []

    def fake_run_cmd(cmd: list[str], cwd=None, env=None) -> subprocess.CompletedProcess[str]:
        calls.append(cmd)
        if "installation/repositories" in cmd:
            return subprocess.CompletedProcess(
                cmd, 1, stdout="", stderr="gh: Resource not accessible by personal access token (HTTP 403)"
            )
        return subprocess.CompletedProcess(
            cmd,
            0,
            stdout="example-org/agent-harness\nexample-org/demo-service\n",
            stderr="",
        )

    monkeypatch.setattr(fleet_sync, "_run_cmd", fake_run_cmd)
    repos = fleet_sync.discover_repos(
        owner="example-org",
        topic="agent-harness",
        exclude_repo="example-org/agent-harness",
    )
    assert repos == ["example-org/demo-service"]
    assert len(calls) == 2
    assert "installation/repositories" in calls[0]
    assert any(arg.startswith("search/repositories?") for arg in calls[1])


def test_build_scrubbed_verify_env_strips_tokens_and_git_config() -> None:
    scrubbed = fleet_sync.build_scrubbed_verify_env(
        {
            "PATH": "/usr/bin",
            "GH_TOKEN": "ghs_secret_app_token",
            "GITHUB_TOKEN": "ghs_workflow_token",
            "GIT_CONFIG_COUNT": "2",
            "GIT_CONFIG_KEY_0": "credential.https://github.com.helper",
            "GIT_CONFIG_VALUE_0": "!gh auth git-credential",
            "FLEET_SYNC_APP_PRIVATE_KEY": "secret-key",
            "FLEET_SYNC_TOPIC": "agent-harness",
        }
    )
    assert scrubbed == {"PATH": "/usr/bin", "VERIFY_SKIP_EXTRA_GATES": "true"}

    # Ensure sync_repository passes --scope HOOK_SCOPE, --no-verify, and scrubbed env without --trust
    src = (REPO_ROOT / "scripts" / "fleet_sync.py").read_text(encoding="utf-8")
    assert '"--scope", HOOK_SCOPE' in src
    assert fleet_sync.HOOK_SCOPE == "hook"
    assert '"commit", "--no-verify"' in src
    assert src.count("env=build_scrubbed_verify_env()") >= 2
    assert "--trust" not in src

