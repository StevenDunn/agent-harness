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


def test_detect_latest_tag_and_empty_ledger_and_git_auth_edge_cases(monkeypatch, tmp_path: Path) -> None:
    import subprocess

    real_proc = fleet_sync._run_cmd([sys.executable, "-c", "print('ok')"])
    assert real_proc.returncode == 0
    assert real_proc.stdout.strip() == "ok"

    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *a, **kw: subprocess.CompletedProcess(a[0], 1, stdout="", stderr="fatal"),
    )
    assert fleet_sync.detect_latest_tag(tmp_path) is None

    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *a, **kw: subprocess.CompletedProcess(a[0], 0, stdout="v0.1.0\nv0.3.0\n", stderr=""),
    )
    assert fleet_sync.detect_latest_tag(tmp_path) == "v0.3.0"

    empty_ledger = fleet_sync.render_drift_ledger([], "v0.4.0")
    assert "_No opted-in repositories discovered_" in empty_ledger

    neg_env = fleet_sync.build_git_auth_env({"GIT_CONFIG_COUNT": "-5"})
    assert neg_env["GIT_CONFIG_COUNT"] == "2"

    bad_env = fleet_sync.build_git_auth_env({"GIT_CONFIG_COUNT": "not-an-int"})
    assert bad_env["GIT_CONFIG_COUNT"] == "2"


def test_discover_repos_malformed_lines_and_search_failure(monkeypatch) -> None:
    import json
    import subprocess

    import pytest

    payload_lines = [
        "",
        "{invalid-json",
        json.dumps([1, 2, 3]),
        json.dumps({"full_name": "no-slash", "archived": False, "topics": ["agent-harness"]}),
        json.dumps({"full_name": "example-org/bad-topics", "archived": False, "topics": "not-a-list"}),
        json.dumps({"full_name": "example-org/good-repo", "archived": False, "topics": ["agent-harness"]}),
    ]
    monkeypatch.setattr(
        fleet_sync,
        "_run_cmd",
        lambda cmd, cwd=None, env=None: subprocess.CompletedProcess(
            cmd, 0, stdout="\n".join(payload_lines) + "\n", stderr=""
        ),
    )
    assert fleet_sync.discover_installation_repos("example-org", "agent-harness") == [
        "example-org/good-repo"
    ]

    # Search fallback with blank lines
    def search_with_blanks(cmd: list[str], cwd=None, env=None) -> subprocess.CompletedProcess[str]:
        if "installation/repositories" in cmd:
            return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="403")
        return subprocess.CompletedProcess(cmd, 0, stdout="\nexample-org/repo-a\n\n", stderr="")

    monkeypatch.setattr(fleet_sync, "_run_cmd", search_with_blanks)
    assert fleet_sync.discover_repos("example-org", "agent-harness") == ["example-org/repo-a"]

    # Search fallback failure raises RuntimeError
    monkeypatch.setattr(
        fleet_sync,
        "_run_cmd",
        lambda cmd, cwd=None, env=None: subprocess.CompletedProcess(cmd, 1, stdout="", stderr="rate limit"),
    )
    with pytest.raises(RuntimeError, match="Failed to discover repositories"):
        fleet_sync.discover_repos("example-org", "agent-harness")


def test_fetch_copier_answers_and_find_open_sync_pr(monkeypatch) -> None:
    import base64
    import json
    import subprocess

    import pytest

    # 404 -> None
    monkeypatch.setattr(
        fleet_sync,
        "_run_cmd",
        lambda cmd, cwd=None, env=None: subprocess.CompletedProcess(cmd, 1, stdout="", stderr="HTTP 404 Not Found"),
    )
    assert fleet_sync.fetch_copier_answers("example-org/repo") is None

    # Non-404 error -> RuntimeError
    monkeypatch.setattr(
        fleet_sync,
        "_run_cmd",
        lambda cmd, cwd=None, env=None: subprocess.CompletedProcess(cmd, 1, stdout="", stderr="HTTP 500"),
    )
    with pytest.raises(RuntimeError, match="Failed to read .copier-answers.yml"):
        fleet_sync.fetch_copier_answers("example-org/repo")

    # Empty content -> None
    monkeypatch.setattr(
        fleet_sync,
        "_run_cmd",
        lambda cmd, cwd=None, env=None: subprocess.CompletedProcess(cmd, 0, stdout="   \n", stderr=""),
    )
    assert fleet_sync.fetch_copier_answers("example-org/repo") is None

    # Valid base64 -> decoded string
    encoded = base64.b64encode(b"_commit: v0.9.0\n").decode("ascii")
    monkeypatch.setattr(
        fleet_sync,
        "_run_cmd",
        lambda cmd, cwd=None, env=None: subprocess.CompletedProcess(cmd, 0, stdout=encoded + "\n", stderr=""),
    )
    assert fleet_sync.fetch_copier_answers("example-org/repo") == "_commit: v0.9.0\n"

    # find_open_sync_pr: command error, invalid JSON, no match, and match
    monkeypatch.setattr(
        fleet_sync,
        "_run_cmd",
        lambda cmd, cwd=None, env=None: subprocess.CompletedProcess(cmd, 1, stdout="", stderr="err"),
    )
    assert fleet_sync.find_open_sync_pr("example-org/repo") is None

    monkeypatch.setattr(
        fleet_sync,
        "_run_cmd",
        lambda cmd, cwd=None, env=None: subprocess.CompletedProcess(cmd, 0, stdout="{bad", stderr=""),
    )
    assert fleet_sync.find_open_sync_pr("example-org/repo") is None

    monkeypatch.setattr(
        fleet_sync,
        "_run_cmd",
        lambda cmd, cwd=None, env=None: subprocess.CompletedProcess(
            cmd, 0, stdout=json.dumps([{"headRefName": "feat/other", "url": "https://example.invalid/1"}]), stderr=""
        ),
    )
    assert fleet_sync.find_open_sync_pr("example-org/repo") is None

    monkeypatch.setattr(
        fleet_sync,
        "_run_cmd",
        lambda cmd, cwd=None, env=None: subprocess.CompletedProcess(
            cmd,
            0,
            stdout=json.dumps(
                [{"headRefName": "chore/copier-update-v0.9.0", "url": "https://example.invalid/pr/9"}]
            ),
            stderr="",
        ),
    )
    assert fleet_sync.find_open_sync_pr("example-org/repo") == "https://example.invalid/pr/9"


def test_has_conflict_markers_handles_clean_binary_skipped_and_conflicted_files(
    monkeypatch, tmp_path: Path
) -> None:
    import subprocess

    (tmp_path / ".git").mkdir()
    (tmp_path / ".git" / "conflict.txt").write_text("<<<<<<< HEAD\n", encoding="utf-8")
    (tmp_path / "binary.bin").write_bytes(b"\x00<<<<<<< HEAD\n")
    (tmp_path / "clean.txt").write_text("no markers here\n", encoding="utf-8")
    (tmp_path / "conflicted.txt").write_text("<<<<<<< HEAD\nfoo\n=======\nbar\n>>>>>>> v0.11.0\n", encoding="utf-8")

    # Clean, short, skipped, and binary files -> False
    monkeypatch.setattr(
        fleet_sync,
        "_run_cmd",
        lambda cmd, cwd=None, env=None: subprocess.CompletedProcess(
            cmd,
            0,
            stdout="??\n M .git/conflict.txt\n M binary.bin\n M clean.txt\n",
            stderr="",
        ),
    )
    assert fleet_sync._has_conflict_markers(tmp_path) is False

    # Conflicted text file -> True
    monkeypatch.setattr(
        fleet_sync,
        "_run_cmd",
        lambda cmd, cwd=None, env=None: subprocess.CompletedProcess(
            cmd,
            0,
            stdout=" M conflicted.txt\n",
            stderr="",
        ),
    )
    assert fleet_sync._has_conflict_markers(tmp_path) is True


def test_sync_repository_all_paths(monkeypatch) -> None:
    import subprocess

    # Dry run
    action, pr_url = fleet_sync.sync_repository("org/repo", "v0.1.0", "v0.2.0", "org/harness", dry_run=True)
    assert "dry-run" in action and pr_url is None

    def make_runner(fail_at: str | None = None, *, empty_diff: bool = False, create_verify: bool = True):
        def fake_run(cmd: list[str], cwd=None, env=None) -> subprocess.CompletedProcess[str]:
            if cmd[:3] == ["gh", "repo", "clone"]:
                if fail_at == "clone":
                    return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="clone err")
                repo_dir = Path(cmd[4])
                repo_dir.mkdir(parents=True, exist_ok=True)
                if create_verify:
                    (repo_dir / "scripts").mkdir(parents=True, exist_ok=True)
                    (repo_dir / "scripts" / "verify.py").write_text("# stub\n", encoding="utf-8")
                return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")
            if cmd[:2] == ["git", "checkout"]:
                if fail_at == "checkout":
                    return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="checkout err")
                return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")
            if cmd[:2] == ["copier", "update"]:
                if fail_at == "copier":
                    return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="copier err")
                return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")
            if cmd[:2] == ["git", "status"]:
                return subprocess.CompletedProcess(cmd, 0, stdout="" if empty_diff else " M README.md\n", stderr="")
            if len(cmd) >= 2 and cmd[1] == "scripts/verify.py":
                return subprocess.CompletedProcess(cmd, 1 if fail_at == "verify" else 0, stdout="", stderr="")
            if cmd[:2] == ["git", "commit"]:
                if fail_at == "commit":
                    return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="commit err")
                return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")
            if cmd[:2] == ["git", "push"]:
                if fail_at == "push":
                    return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="push err")
                return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")
            if cmd[:3] == ["gh", "pr", "create"]:
                if fail_at == "pr_create":
                    return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="pr err")
                return subprocess.CompletedProcess(cmd, 0, stdout="https://example.invalid/pr/42\n", stderr="")
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

        return fake_run

    monkeypatch.setattr(fleet_sync, "find_open_sync_pr", lambda repo, branch_prefix="": None)
    for stage, expected in (
        ("clone", "error: clone failed"),
        ("checkout", "error: branch checkout failed"),
        ("copier", "error: copier update failed"),
        ("commit", "error: commit failed"),
        ("push", "error: push failed"),
        ("pr_create", "error: draft PR creation failed"),
    ):
        monkeypatch.setattr(fleet_sync, "_run_cmd", make_runner(stage))
        act, url = fleet_sync.sync_repository("org/repo", "v0.1.0", "v0.2.0", "org/harness", dry_run=False)
        assert expected in act and url is None

    # No-op diff
    monkeypatch.setattr(fleet_sync, "_run_cmd", make_runner(empty_diff=True))
    act, url = fleet_sync.sync_repository("org/repo", "v0.1.0", "v0.2.0", "org/harness", dry_run=False)
    assert "no-op" in act and url is None

    # Existing PR updated
    monkeypatch.setattr(fleet_sync, "_run_cmd", make_runner())
    monkeypatch.setattr(fleet_sync, "find_open_sync_pr", lambda repo, branch_prefix="": "https://example.invalid/pr/7")
    act, url = fleet_sync.sync_repository("org/repo", "v0.1.0", "v0.2.0", "org/harness", dry_run=False)
    assert "updated draft PR" in act and url == "https://example.invalid/pr/7"

    # New PR opened (with failing verify.py --scope hook)
    monkeypatch.setattr(fleet_sync, "_run_cmd", make_runner("verify"))
    monkeypatch.setattr(fleet_sync, "find_open_sync_pr", lambda repo, branch_prefix="": None)
    act, url = fleet_sync.sync_repository("org/repo", "v0.1.0", "v0.2.0", "org/harness", dry_run=False)
    assert "opened draft PR" in act and url == "https://example.invalid/pr/42"


def test_main_and_entrypoint_paths(monkeypatch, tmp_path: Path) -> None:
    import runpy

    import pytest

    # Missing target version
    monkeypatch.setattr(fleet_sync, "detect_latest_tag", lambda root: None)
    assert fleet_sync.main(["--owner", "org"]) == 1

    # Missing owner when --repos omitted
    assert fleet_sync.main(["--target-version", "v0.2.0", "--owner", ""]) == 1

    # discover_repos raises RuntimeError
    monkeypatch.setattr(fleet_sync, "discover_repos", lambda *a, **kw: (_ for _ in ()).throw(RuntimeError("api down")))
    assert fleet_sync.main(["--target-version", "v0.2.0", "--owner", "org"]) == 1

    # discover_repos succeeds with clean drift run
    monkeypatch.setattr(fleet_sync, "discover_repos", lambda *a, **kw: [])
    assert fleet_sync.main(["--target-version", "v0.2.0", "--owner", "org"]) == 0

    # Sync mode covering outdated (ok + error), up-to-date, untracked, fetch exception, and summary file
    answers_map = {
        "org/outdated-ok": "_commit: v0.1.0\n",
        "org/outdated-err": "_commit: v0.1.0\n",
        "org/current": "_commit: v0.2.0\n",
        "org/untracked": None,
    }

    def fake_fetch(repo: str) -> str | None:
        if repo == "org/boom":
            raise RuntimeError("boom")
        return answers_map[repo]

    def fake_sync(repo: str, pinned, target: str, template_repo: str, dry_run: bool) -> tuple[str, str | None]:
        if repo == "org/outdated-err":
            return "error: push failed", None
        return "opened draft PR", "https://example.invalid/pr/10"

    monkeypatch.setattr(fleet_sync, "fetch_copier_answers", fake_fetch)
    monkeypatch.setattr(fleet_sync, "find_open_sync_pr", lambda repo: None)
    monkeypatch.setattr(fleet_sync, "sync_repository", fake_sync)

    summary_file = tmp_path / "out" / "summary.md"
    rc = fleet_sync.main(
        [
            "--mode",
            "sync",
            "--target-version",
            "v0.2.0",
            "--repos",
            "org/outdated-ok,org/outdated-err,org/current,org/untracked,org/boom",
            "--summary-file",
            str(summary_file),
        ]
    )
    assert rc == 1
    summary_text = summary_file.read_text(encoding="utf-8")
    assert "org/outdated-ok" in summary_text
    assert "skipped (missing .copier-answers.yml)" in summary_text
    assert "boom" in summary_text

    # Cover sys.path bootstrap branch and __main__ entrypoint
    scripts_dir = str(REPO_ROOT / "scripts")
    monkeypatch.setattr(sys, "path", [p for p in sys.path if p != scripts_dir])
    monkeypatch.setattr(sys, "argv", ["fleet_sync.py", "--target-version", "v0.2.0", "--owner", ""])
    with pytest.raises(SystemExit) as exc:
        runpy.run_path(str(REPO_ROOT / "scripts" / "fleet_sync.py"), run_name="__main__")
    assert exc.value.code == 1
    assert scripts_dir in sys.path


def test_ensure_terraform_lockfiles_and_workflow_setup(tmp_path: Path, monkeypatch) -> None:
    import subprocess

    # Workflow installs SHA-pinned hashicorp/setup-terraform
    wf = (REPO_ROOT / ".github" / "workflows" / "fleet-sync.yml").read_text(encoding="utf-8")
    assert "hashicorp/setup-terraform@dfe3c3f87815947d99a8997f908cb6525fc44e9e" in wf
    assert "terraform_wrapper: false" in wf

    # 1. No infra/ directory -> empty errors
    assert fleet_sync.ensure_terraform_lockfiles(tmp_path) == []

    # 2. Root with lockfile + root without required_providers -> skipped
    locked = tmp_path / "infra" / "envs" / "locked"
    locked.mkdir(parents=True)
    (locked / "versions.tf").write_text("terraform { required_providers {} }\n", encoding="utf-8")
    (locked / ".terraform.lock.hcl").write_text("# locked\n", encoding="utf-8")

    no_prov = tmp_path / "infra" / "envs" / "noprov"
    no_prov.mkdir(parents=True)
    (no_prov / "main.tf").write_text('output "x" { value = 1 }\n', encoding="utf-8")
    assert fleet_sync.ensure_terraform_lockfiles(tmp_path) == []

    # 3. Missing lockfile + terraform absent on PATH -> graceful no-op
    prod = tmp_path / "infra" / "envs" / "prod"
    prod.mkdir(parents=True)
    (prod / "versions.tf").write_text("terraform { required_providers { aws = {} } }\n", encoding="utf-8")
    monkeypatch.setattr(fleet_sync.shutil, "which", lambda _name: None)
    assert fleet_sync.ensure_terraform_lockfiles(tmp_path) == []

    # 4. terraform present: success (and removes temporary .terraform/)
    monkeypatch.setattr(fleet_sync.shutil, "which", lambda _name: "/usr/bin/terraform")

    def fake_ok(cmd: list[str], cwd=None, env=None):
        if "init" in cmd:
            (prod / ".terraform").mkdir(exist_ok=True)
        return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

    monkeypatch.setattr(fleet_sync, "_run_cmd", fake_ok)
    assert fleet_sync.ensure_terraform_lockfiles(tmp_path) == []
    assert not (prod / ".terraform").exists()

    # 5. terraform init failure
    monkeypatch.setattr(
        fleet_sync,
        "_run_cmd",
        lambda cmd, cwd=None, env=None: subprocess.CompletedProcess(cmd, 1, stdout="", stderr="init boom"),
    )
    init_errs = fleet_sync.ensure_terraform_lockfiles(tmp_path)
    assert len(init_errs) == 1 and "terraform init failed (init boom)" in init_errs[0]

    # 6. terraform providers lock failure
    def fake_lock_fail(cmd: list[str], cwd=None, env=None):
        if "lock" in cmd:
            return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="lock boom")
        return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

    monkeypatch.setattr(fleet_sync, "_run_cmd", fake_lock_fail)
    lock_errs = fleet_sync.ensure_terraform_lockfiles(tmp_path)
    assert len(lock_errs) == 1 and "terraform providers lock failed (lock boom)" in lock_errs[0]

    # 7. sync_repository surfaces ensure_terraform_lockfiles failure cleanly
    monkeypatch.setattr(
        fleet_sync,
        "_run_cmd",
        lambda cmd, cwd=None, env=None: subprocess.CompletedProcess(cmd, 0, stdout="", stderr=""),
    )
    monkeypatch.setattr(fleet_sync, "ensure_terraform_lockfiles", lambda _wd: ["infra/envs/prod: lock failed"])
    action, pr_url = fleet_sync.sync_repository(
        "org/demo", "v0.1.0", "v0.2.0", "org/agent-harness", dry_run=False
    )
    assert pr_url is None
    assert "terraform lockfile generation failed" in action



