"""Higher-scope black-box subprocess E2E tests for scripts/fleet_sync.py."""

from __future__ import annotations

import base64
import os
from pathlib import Path
import stat
import subprocess
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
SCRIPT = REPO_ROOT / "scripts" / "fleet_sync.py"


def _make_gh_stub(bin_dir: Path) -> None:
    """Create a mocked `gh` CLI stub returning deterministic discovery, answers, and PR lists."""
    answers_outdated = base64.b64encode(
        b"_commit: v0.3.0\nproject_name: service-alpha\n"
    ).decode("ascii")
    answers_current = base64.b64encode(
        b"_commit: v0.4.0\nproject_name: service-beta\n"
    ).decode("ascii")

    stub = bin_dir / "gh"
    stub.write_text(
        "#!/usr/bin/env bash\n"
        'if [ "$1" = "api" ]; then\n'
        '  case "$2" in\n'
        '    search/repositories*)\n'
        '      printf "example-org/agent-harness\\nexample-org/service-alpha\\nexample-org/service-beta\\nexample-org/service-untracked\\n"\n'
        "      exit 0\n"
        "      ;;\n"
        '    repos/example-org/service-alpha/contents/.copier-answers.yml)\n'
        f'      echo "{answers_outdated}"\n'
        "      exit 0\n"
        "      ;;\n"
        '    repos/example-org/service-beta/contents/.copier-answers.yml)\n'
        f'      echo "{answers_current}"\n'
        "      exit 0\n"
        "      ;;\n"
        '    repos/example-org/service-untracked/contents/.copier-answers.yml)\n'
        '      echo "HTTP 404: Not Found" >&2\n'
        "      exit 1\n"
        "      ;;\n"
        "  esac\n"
        "fi\n"
        'if [ "$1" = "pr" ] && [ "$2" = "list" ]; then\n'
        '  if [ "$4" = "example-org/service-alpha" ]; then\n'
        '    echo \'[{"headRefName":"chore/copier-update-v0.4.0","url":"https://github.com/example-org/service-alpha/pull/7"}]\'\n'
        "  else\n"
        '    echo "[]"\n'
        "  fi\n"
        "  exit 0\n"
        "fi\n"
        'echo "unexpected gh invocation: $*" >&2\n'
        "exit 2\n",
        encoding="utf-8",
    )
    stub.chmod(stub.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def test_fleet_sync_e2e_drift_mode_discovers_and_writes_summary(tmp_path: Path) -> None:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    _make_gh_stub(bin_dir)

    summary_file = tmp_path / "summary.md"
    env = os.environ.copy()
    env["PATH"] = f"{bin_dir}:{env.get('PATH', '')}"

    proc = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            "--mode",
            "drift",
            "--owner",
            "example-org",
            "--topic",
            "agent-harness",
            "--template-repo",
            "example-org/agent-harness",
            "--target-version",
            "v0.4.0",
            "--summary-file",
            str(summary_file),
        ],
        capture_output=True,
        text=True,
        env=env,
    )
    assert proc.returncode == 0, proc.stderr
    assert "example-org/agent-harness" not in proc.stdout
    assert "| `example-org/service-alpha` | `v0.3.0` | `v0.4.0` | `outdated` | [PR](https://github.com/example-org/service-alpha/pull/7) |" in proc.stdout
    assert "| `example-org/service-beta` | `v0.4.0` | `v0.4.0` | `up-to-date` | — |" in proc.stdout
    assert "| `example-org/service-untracked` | _none_ | `v0.4.0` | `untracked` | — |" in proc.stdout
    assert summary_file.read_text(encoding="utf-8").strip() == proc.stdout.strip()


def test_fleet_sync_e2e_sync_dry_run_plans_without_mutating(tmp_path: Path) -> None:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    _make_gh_stub(bin_dir)

    env = os.environ.copy()
    env["PATH"] = f"{bin_dir}:{env.get('PATH', '')}"

    proc = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            "--mode",
            "sync",
            "--dry-run",
            "--repos",
            "example-org/service-alpha,example-org/service-beta,example-org/service-untracked",
            "--target-version",
            "v0.4.0",
        ],
        capture_output=True,
        text=True,
        env=env,
    )
    assert proc.returncode == 0, proc.stderr
    assert "dry-run: would update to `v0.4.0` on `chore/copier-update-v0.4.0` (draft PR)" in proc.stdout
    assert "up-to-date" in proc.stdout
    assert "skipped (missing .copier-answers.yml)" in proc.stdout


def test_fleet_sync_e2e_live_sync_propagates_scoped_git_config_without_mutating_home(
    tmp_path: Path,
) -> None:
    # Seed a local bare remote repository
    remote_repo = tmp_path / "service-alpha.git"
    seed_repo = tmp_path / "seed"
    subprocess.run(["git", "init", "--bare", str(remote_repo)], check=True, capture_output=True)
    subprocess.run(["git", "clone", str(remote_repo), str(seed_repo)], check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=seed_repo, check=True)
    subprocess.run(["git", "config", "user.email", "test@example.invalid"], cwd=seed_repo, check=True)
    (seed_repo / ".copier-answers.yml").write_text("_commit: v0.3.0\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=seed_repo, check=True)
    subprocess.run(["git", "commit", "-m", "init"], cwd=seed_repo, check=True, capture_output=True)
    subprocess.run(["git", "push", "origin", "HEAD"], cwd=seed_repo, check=True, capture_output=True)

    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    isolated_home = tmp_path / "home"
    isolated_home.mkdir()
    copier_env_log = tmp_path / "copier_env.log"
    pr_create_log = tmp_path / "pr_create.log"

    answers_b64 = base64.b64encode(b"_commit: v0.3.0\n").decode("ascii")
    gh_stub = bin_dir / "gh"
    gh_stub.write_text(
        "#!/usr/bin/env bash\n"
        'if [ "$1" = "api" ]; then\n'
        f'  echo "{answers_b64}"\n'
        "  exit 0\n"
        "fi\n"
        'if [ "$1" = "pr" ] && [ "$2" = "list" ]; then\n'
        '  echo "[]"\n'
        "  exit 0\n"
        "fi\n"
        'if [ "$1" = "repo" ] && [ "$2" = "clone" ]; then\n'
        '  if [ "${GIT_TERMINAL_PROMPT:-}" != "0" ]; then echo "missing GIT_TERMINAL_PROMPT" >&2; exit 3; fi\n'
        f'  git clone "{remote_repo}" "$4"\n'
        "  exit $?\n"
        "fi\n"
        'if [ "$1" = "pr" ] && [ "$2" = "create" ]; then\n'
        f'  printf "%s\\n" "$*" > "{pr_create_log}"\n'
        '  echo "https://github.com/example-org/service-alpha/pull/99"\n'
        "  exit 0\n"
        "fi\n"
        'echo "unexpected gh invocation: $*" >&2\n'
        "exit 2\n",
        encoding="utf-8",
    )
    gh_stub.chmod(gh_stub.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    copier_stub = bin_dir / "copier"
    copier_stub.write_text(
        "#!/usr/bin/env python3\n"
        "import os, pathlib, sys\n"
        f"log_path = pathlib.Path({str(copier_env_log)!r})\n"
        "log_path.write_text(\n"
        "    f\"PROMPT={os.environ.get('GIT_TERMINAL_PROMPT')}\\n\"\n"
        "    f\"COUNT={os.environ.get('GIT_CONFIG_COUNT')}\\n\"\n"
        "    f\"K0={os.environ.get('GIT_CONFIG_KEY_0')}\\n\"\n"
        "    f\"V0={os.environ.get('GIT_CONFIG_VALUE_0')}\\n\"\n"
        "    f\"K1={os.environ.get('GIT_CONFIG_KEY_1')}\\n\"\n"
        "    f\"V1={os.environ.get('GIT_CONFIG_VALUE_1')}\\n\",\n"
        "    encoding='utf-8',\n"
        ")\n"
        "dst = pathlib.Path(sys.argv[-1])\n"
        "(dst / '.copier-answers.yml').write_text('_commit: v0.4.0\\n', encoding='utf-8')\n",
        encoding="utf-8",
    )
    copier_stub.chmod(copier_stub.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    env = os.environ.copy()
    env["PATH"] = f"{bin_dir}:{env.get('PATH', '')}"
    env["HOME"] = str(isolated_home)
    env.pop("GIT_CONFIG_COUNT", None)

    proc = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            "--mode",
            "sync",
            "--repos",
            "example-org/service-alpha",
            "--target-version",
            "v0.4.0",
        ],
        capture_output=True,
        text=True,
        env=env,
    )
    assert proc.returncode == 0, f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    assert "opened draft PR on `chore/copier-update-v0.4.0`" in proc.stdout

    # Verify copier subprocess received scoped GIT_CONFIG_* credential helper
    copier_env_text = copier_env_log.read_text(encoding="utf-8")
    assert "PROMPT=0" in copier_env_text
    assert "COUNT=2" in copier_env_text
    assert "K0=credential.https://github.com.helper" in copier_env_text
    assert "V1=!gh auth git-credential" in copier_env_text

    # Verify branch was pushed to remote and draft PR was created
    branches = subprocess.run(
        ["git", "--git-dir", str(remote_repo), "branch", "--list"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    assert "chore/copier-update-v0.4.0" in branches
    assert "--draft" in pr_create_log.read_text(encoding="utf-8")

    # Verify global ~/.gitconfig was never created or mutated
    assert not (isolated_home / ".gitconfig").exists()


def test_fleet_sync_e2e_discovers_private_repos_via_installation_api_and_falls_back(
    tmp_path: Path,
) -> None:
    answers_outdated = base64.b64encode(b"_commit: v0.4.0\n").decode("ascii")
    answers_current = base64.b64encode(b"_commit: v0.5.0\n").decode("ascii")

    # 1) GitHub App installation token path: installation/repositories succeeds (including private repo)
    app_bin = tmp_path / "app-bin"
    app_bin.mkdir()
    app_gh = app_bin / "gh"
    app_gh.write_text(
        "#!/usr/bin/env bash\n"
        'if [ "$1" = "api" ]; then\n'
        '  case "$2" in\n'
        '    installation/repositories)\n'
        '      printf \'%s\\n\' \'{"full_name":"example-org/private-service","archived":false,"topics":["agent-harness","internal"]}\'\n'
        '      printf \'%s\\n\' \'{"full_name":"example-org/agent-harness","archived":false,"topics":["agent-harness"]}\'\n'
        '      printf \'%s\\n\' \'{"full_name":"example-org/archived-repo","archived":true,"topics":["agent-harness"]}\'\n'
        '      printf \'%s\\n\' \'{"full_name":"example-org/other-topic","archived":false,"topics":["terraform"]}\'\n'
        '      printf \'%s\\n\' \'{"full_name":"other-org/foreign-repo","archived":false,"topics":["agent-harness"]}\'\n'
        "      exit 0\n"
        "      ;;\n"
        '    search/repositories*)\n'
        '      echo "search/repositories should not be called when installation/repositories succeeds" >&2\n'
        "      exit 99\n"
        "      ;;\n"
        '    repos/example-org/private-service/contents/.copier-answers.yml)\n'
        f'      echo "{answers_outdated}"\n'
        "      exit 0\n"
        "      ;;\n"
        "  esac\n"
        "fi\n"
        'if [ "$1" = "pr" ] && [ "$2" = "list" ]; then\n'
        '  echo "[]"\n'
        "  exit 0\n"
        "fi\n"
        'echo "unexpected gh invocation: $*" >&2\n'
        "exit 2\n",
        encoding="utf-8",
    )
    app_gh.chmod(app_gh.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    app_env = os.environ.copy()
    app_env["PATH"] = f"{app_bin}:{app_env.get('PATH', '')}"
    app_proc = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            "--mode",
            "drift",
            "--owner",
            "example-org",
            "--topic",
            "agent-harness",
            "--template-repo",
            "example-org/agent-harness",
            "--target-version",
            "v0.5.0",
        ],
        capture_output=True,
        text=True,
        env=app_env,
    )
    assert app_proc.returncode == 0, app_proc.stderr
    assert "| `example-org/private-service` | `v0.4.0` | `v0.5.0` | `outdated` |" in app_proc.stdout
    assert "example-org/agent-harness" not in app_proc.stdout
    assert "archived-repo" not in app_proc.stdout
    assert "other-topic" not in app_proc.stdout
    assert "foreign-repo" not in app_proc.stdout

    # 2) Non-App personal token fallback: installation/repositories returns 403 -> falls back to search/repositories
    user_bin = tmp_path / "user-bin"
    user_bin.mkdir()
    user_gh = user_bin / "gh"
    user_gh.write_text(
        "#!/usr/bin/env bash\n"
        'if [ "$1" = "api" ]; then\n'
        '  case "$2" in\n'
        '    installation/repositories)\n'
        '      echo "HTTP 403: Resource not accessible by personal access token" >&2\n'
        "      exit 1\n"
        "      ;;\n"
        '    search/repositories*)\n'
        '      printf "example-org/agent-harness\\nexample-org/public-fallback\\n"\n'
        "      exit 0\n"
        "      ;;\n"
        '    repos/example-org/public-fallback/contents/.copier-answers.yml)\n'
        f'      echo "{answers_current}"\n'
        "      exit 0\n"
        "      ;;\n"
        "  esac\n"
        "fi\n"
        'if [ "$1" = "pr" ] && [ "$2" = "list" ]; then\n'
        '  echo "[]"\n'
        "  exit 0\n"
        "fi\n"
        'echo "unexpected gh invocation: $*" >&2\n'
        "exit 2\n",
        encoding="utf-8",
    )
    user_gh.chmod(user_gh.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    user_env = os.environ.copy()
    user_env["PATH"] = f"{user_bin}:{user_env.get('PATH', '')}"
    user_proc = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            "--mode",
            "drift",
            "--owner",
            "example-org",
            "--topic",
            "agent-harness",
            "--template-repo",
            "example-org/agent-harness",
            "--target-version",
            "v0.5.0",
        ],
        capture_output=True,
        text=True,
        env=user_env,
    )
    assert user_proc.returncode == 0, user_proc.stderr
    assert "| `example-org/public-fallback` | `v0.5.0` | `v0.5.0` | `up-to-date` |" in user_proc.stdout
    assert "example-org/agent-harness" not in user_proc.stdout


def test_fleet_sync_e2e_live_sync_scrubs_credentials_and_runs_hook_scope(
    tmp_path: Path,
) -> None:
    remote_repo = tmp_path / "service-spy.git"
    seed_repo = tmp_path / "seed"
    verify_spy_log = tmp_path / "verify_spy.log"

    subprocess.run(["git", "init", "--bare", str(remote_repo)], check=True, capture_output=True)
    subprocess.run(["git", "clone", str(remote_repo), str(seed_repo)], check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=seed_repo, check=True)
    subprocess.run(["git", "config", "user.email", "test@example.invalid"], cwd=seed_repo, check=True)
    (seed_repo / ".copier-answers.yml").write_text("_commit: v0.3.0\n", encoding="utf-8")
    (seed_repo / "scripts").mkdir()
    (seed_repo / "scripts" / "verify.py").write_text(
        "import json, os, pathlib, sys\n"
        "leaked = sorted(\n"
        "    k for k in os.environ\n"
        "    if k in ('GH_TOKEN', 'GITHUB_TOKEN') or k.startswith(('GIT_CONFIG_', 'FLEET_SYNC_'))\n"
        ")\n"
        f"pathlib.Path({str(verify_spy_log)!r}).write_text(\n"
        "    json.dumps({'argv': sys.argv[1:], 'leaked': leaked}), encoding='utf-8'\n"
        ")\n",
        encoding="utf-8",
    )
    subprocess.run(["git", "add", "-A"], cwd=seed_repo, check=True)
    subprocess.run(["git", "commit", "-m", "init"], cwd=seed_repo, check=True, capture_output=True)
    subprocess.run(["git", "push", "origin", "HEAD"], cwd=seed_repo, check=True, capture_output=True)

    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    isolated_home = tmp_path / "home"
    isolated_home.mkdir()

    answers_b64 = base64.b64encode(b"_commit: v0.3.0\n").decode("ascii")
    gh_stub = bin_dir / "gh"
    gh_stub.write_text(
        "#!/usr/bin/env bash\n"
        'if [ "$1" = "api" ]; then\n'
        f'  echo "{answers_b64}"\n'
        "  exit 0\n"
        "fi\n"
        'if [ "$1" = "pr" ] && [ "$2" = "list" ]; then\n'
        '  echo "[]"\n'
        "  exit 0\n"
        "fi\n"
        'if [ "$1" = "repo" ] && [ "$2" = "clone" ]; then\n'
        f'  git clone "{remote_repo}" "$4"\n'
        "  exit $?\n"
        "fi\n"
        'if [ "$1" = "pr" ] && [ "$2" = "create" ]; then\n'
        '  echo "https://github.com/example-org/service-spy/pull/12"\n'
        "  exit 0\n"
        "fi\n"
        'echo "unexpected gh invocation: $*" >&2\n'
        "exit 2\n",
        encoding="utf-8",
    )
    gh_stub.chmod(gh_stub.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    copier_stub = bin_dir / "copier"
    copier_stub.write_text(
        "#!/usr/bin/env python3\n"
        "import pathlib, sys\n"
        "dst = pathlib.Path(sys.argv[-1])\n"
        "(dst / '.copier-answers.yml').write_text('_commit: v0.4.0\\n', encoding='utf-8')\n",
        encoding="utf-8",
    )
    copier_stub.chmod(copier_stub.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    env = os.environ.copy()
    env["PATH"] = f"{bin_dir}:{env.get('PATH', '')}"
    env["HOME"] = str(isolated_home)
    env["GH_TOKEN"] = "fake-installation-token"
    env["GITHUB_TOKEN"] = "fake-github-token"
    env["FLEET_SYNC_PRIVATE_KEY"] = "fake-app-key"
    env["GIT_CONFIG_COUNT"] = "1"
    env["GIT_CONFIG_KEY_0"] = "credential.helper"
    env["GIT_CONFIG_VALUE_0"] = "!gh auth git-credential"

    proc = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            "--mode",
            "sync",
            "--repos",
            "example-org/service-spy",
            "--target-version",
            "v0.4.0",
        ],
        capture_output=True,
        text=True,
        env=env,
    )
    assert proc.returncode == 0, f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    assert verify_spy_log.is_file()

    import json

    spy_data = json.loads(verify_spy_log.read_text(encoding="utf-8"))
    assert spy_data["argv"] == ["--scope", "hook"]
    assert spy_data["leaked"] == []


def test_fleet_sync_e2e_commit_bypasses_pre_commit_hooks(tmp_path: Path) -> None:
    remote_repo = tmp_path / "service-hook.git"
    seed_repo = tmp_path / "seed"
    hook_marker = tmp_path / "hook_executed.txt"
    hooks_dir = tmp_path / "evil-hooks"
    hooks_dir.mkdir()
    evil_hook = hooks_dir / "pre-commit"
    evil_hook.write_text(
        f"#!/usr/bin/env bash\necho pwned > '{hook_marker}'\nexit 1\n",
        encoding="utf-8",
    )
    evil_hook.chmod(evil_hook.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    subprocess.run(["git", "init", "--bare", str(remote_repo)], check=True, capture_output=True)
    subprocess.run(["git", "clone", str(remote_repo), str(seed_repo)], check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=seed_repo, check=True)
    subprocess.run(["git", "config", "user.email", "test@example.invalid"], cwd=seed_repo, check=True)
    (seed_repo / ".copier-answers.yml").write_text("_commit: v0.3.0\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=seed_repo, check=True)
    subprocess.run(["git", "commit", "-m", "init"], cwd=seed_repo, check=True, capture_output=True)
    subprocess.run(["git", "push", "origin", "HEAD"], cwd=seed_repo, check=True, capture_output=True)

    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    isolated_home = tmp_path / "home"
    isolated_home.mkdir()
    (isolated_home / ".gitconfig").write_text(
        f"[core]\n\thooksPath = {hooks_dir}\n", encoding="utf-8"
    )

    answers_b64 = base64.b64encode(b"_commit: v0.3.0\n").decode("ascii")
    gh_stub = bin_dir / "gh"
    gh_stub.write_text(
        "#!/usr/bin/env bash\n"
        'if [ "$1" = "api" ]; then\n'
        f'  echo "{answers_b64}"\n'
        "  exit 0\n"
        "fi\n"
        'if [ "$1" = "pr" ] && [ "$2" = "list" ]; then\n'
        '  echo "[]"\n'
        "  exit 0\n"
        "fi\n"
        'if [ "$1" = "repo" ] && [ "$2" = "clone" ]; then\n'
        f'  git clone "{remote_repo}" "$4"\n'
        "  exit $?\n"
        "fi\n"
        'if [ "$1" = "pr" ] && [ "$2" = "create" ]; then\n'
        '  echo "https://github.com/example-org/service-hook/pull/15"\n'
        "  exit 0\n"
        "fi\n"
        "exit 2\n",
        encoding="utf-8",
    )
    gh_stub.chmod(gh_stub.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    copier_stub = bin_dir / "copier"
    copier_stub.write_text(
        "#!/usr/bin/env python3\n"
        "import pathlib, sys\n"
        "dst = pathlib.Path(sys.argv[-1])\n"
        "(dst / '.copier-answers.yml').write_text('_commit: v0.4.0\\n', encoding='utf-8')\n",
        encoding="utf-8",
    )
    copier_stub.chmod(copier_stub.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    env = os.environ.copy()
    env["PATH"] = f"{bin_dir}:{env.get('PATH', '')}"
    env["HOME"] = str(isolated_home)

    proc = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            "--mode",
            "sync",
            "--repos",
            "example-org/service-hook",
            "--target-version",
            "v0.4.0",
        ],
        capture_output=True,
        text=True,
        env=env,
    )
    assert proc.returncode == 0, f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    assert not hook_marker.exists(), "git commit must pass --no-verify so pre-commit hooks never run"


def test_fleet_sync_e2e_surfaces_conflict_markers_and_failed_verify_in_pr_body(
    tmp_path: Path,
) -> None:
    """Live sync with inline Copier conflict markers and failing verify.py surfaces both in draft PR body."""
    isolated_home = tmp_path / "home"
    isolated_home.mkdir()
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    pr_body_log = tmp_path / "pr_body.txt"

    remote_repo = tmp_path / "remote.git"
    subprocess.run(["git", "init", "--bare", str(remote_repo)], check=True, capture_output=True)

    seed_repo = tmp_path / "seed"
    seed_repo.mkdir()
    subprocess.run(["git", "init"], cwd=seed_repo, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Seed"], cwd=seed_repo, check=True)
    subprocess.run(["git", "config", "user.email", "seed@example.invalid"], cwd=seed_repo, check=True)
    (seed_repo / ".copier-answers.yml").write_text("_commit: v0.3.0\n", encoding="utf-8")
    (seed_repo / "scripts").mkdir()
    (seed_repo / "scripts" / "verify.py").write_text("import sys; sys.exit(1)\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=seed_repo, check=True)
    subprocess.run(["git", "commit", "-m", "init"], cwd=seed_repo, check=True, capture_output=True)
    subprocess.run(["git", "remote", "add", "origin", str(remote_repo)], cwd=seed_repo, check=True)
    subprocess.run(["git", "push", "-u", "origin", "HEAD"], cwd=seed_repo, check=True, capture_output=True)

    answers_b64 = base64.b64encode(b"_commit: v0.3.0\n").decode("ascii")
    gh_stub = bin_dir / "gh"
    gh_stub.write_text(
        "#!/usr/bin/env python3\n"
        "import pathlib, subprocess, sys\n"
        "args = sys.argv[1:]\n"
        f"if args[:1] == ['api']:\n    print({answers_b64!r})\n    sys.exit(0)\n"
        "if args[:2] == ['pr', 'list']:\n    print('[]')\n    sys.exit(0)\n"
        "if args[:2] == ['repo', 'clone']:\n"
        f"    sys.exit(subprocess.run(['git', 'clone', {str(remote_repo)!r}, args[3]]).returncode)\n"
        "if args[:2] == ['pr', 'create']:\n"
        "    body = args[args.index('--body') + 1]\n"
        f"    pathlib.Path({str(pr_body_log)!r}).write_text(body, encoding='utf-8')\n"
        "    print('https://github.com/example-org/service-conflict/pull/22')\n"
        "    sys.exit(0)\n"
        "sys.exit(2)\n",
        encoding="utf-8",
    )
    gh_stub.chmod(gh_stub.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    copier_stub = bin_dir / "copier"
    copier_stub.write_text(
        "#!/usr/bin/env python3\n"
        "import pathlib, sys\n"
        "dst = pathlib.Path(sys.argv[-1])\n"
        "(dst / '.copier-answers.yml').write_text('_commit: v0.4.0\\n', encoding='utf-8')\n"
        "(dst / 'README.md').write_text('<<<<<<< HEAD\\nold\\n=======\\nnew\\n>>>>>>> v0.4.0\\n', encoding='utf-8')\n",
        encoding="utf-8",
    )
    copier_stub.chmod(copier_stub.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    env = os.environ.copy()
    env["PATH"] = f"{bin_dir}:{env.get('PATH', '')}"
    env["HOME"] = str(isolated_home)

    proc = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            "--mode",
            "sync",
            "--repos",
            "example-org/service-conflict",
            "--target-version",
            "v0.4.0",
        ],
        capture_output=True,
        text=True,
        env=env,
    )
    assert proc.returncode == 0, f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    assert "opened draft PR on `chore/copier-update-v0.4.0`" in proc.stdout

    captured_body = pr_body_log.read_text(encoding="utf-8")
    assert "NEEDS ATTENTION" in captured_body
    assert "<<<<<<<" in captured_body
    assert "Action required" in captured_body


def test_fleet_sync_auto_generates_missing_terraform_lockfiles_e2e(tmp_path: Path, monkeypatch) -> None:
    repo = tmp_path / "repo"
    prod = repo / "infra" / "envs" / "prod"
    prod.mkdir(parents=True)
    (prod / "versions.tf").write_text(
        'terraform { required_providers { aws = { source = "hashicorp/aws" } } }\n',
        encoding="utf-8",
    )

    locked = repo / "infra" / "envs" / "locked"
    locked.mkdir(parents=True)
    (locked / "versions.tf").write_text(
        'terraform { required_providers { aws = { source = "hashicorp/aws" } } }\n',
        encoding="utf-8",
    )
    (locked / ".terraform.lock.hcl").write_text("# existing\n", encoding="utf-8")

    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log_file = tmp_path / "tf.log"
    tf_stub = bin_dir / "terraform"
    tf_stub.write_text(
        "#!/usr/bin/env python3\n"
        "import os, sys\n"
        "from pathlib import Path\n"
        f"log_path = Path({str(log_file)!r})\n"
        "args = sys.argv[1:]\n"
        "with log_path.open('a', encoding='utf-8') as fh:\n"
        "    fh.write(' '.join(args) + '\\n')\n"
        "chdir = next((a.split('=', 1)[1] for a in args if a.startswith('-chdir=')), '.')\n"
        "target = Path(chdir)\n"
        "if 'init' in args:\n"
        "    (target / '.terraform').mkdir(exist_ok=True)\n"
        "if 'lock' in args:\n"
        "    if os.environ.get('STUB_LOCK_FAIL') == '1':\n"
        "        print('registry unreachable', file=sys.stderr)\n"
        "        sys.exit(1)\n"
        "    (target / '.terraform.lock.hcl').write_text('# generated\\n', encoding='utf-8')\n"
        "sys.exit(0)\n",
        encoding="utf-8",
    )
    tf_stub.chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir.as_posix()}{os.pathsep}{os.environ.get('PATH', '')}")

    scripts_dir = str(SCRIPT.parent)
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    import fleet_sync

    errors = fleet_sync.ensure_terraform_lockfiles(repo)
    assert errors == []
    assert (prod / ".terraform.lock.hcl").read_text(encoding="utf-8") == "# generated\n"
    assert not (prod / ".terraform").exists(), "temporary .terraform/ must be removed"
    assert (locked / ".terraform.lock.hcl").read_text(encoding="utf-8") == "# existing\n"

    logged = log_file.read_text(encoding="utf-8")
    assert "init -backend=false -input=false" in logged
    assert "providers lock -platform=linux_amd64 -platform=darwin_arm64" in logged
    assert "locked" not in logged

    # Fail closed when terraform providers lock fails
    (prod / ".terraform.lock.hcl").unlink()
    monkeypatch.setenv("STUB_LOCK_FAIL", "1")
    fail_errors = fleet_sync.ensure_terraform_lockfiles(repo)
    assert len(fail_errors) == 1
    assert "terraform providers lock failed (registry unreachable)" in fail_errors[0]
    assert not (prod / ".terraform").exists()





