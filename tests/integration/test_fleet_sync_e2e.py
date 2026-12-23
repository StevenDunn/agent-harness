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
