"""Higher-scope E2E tests verifying Copier-rendered S3 state locking and stateful protection in SKILL.md."""

from __future__ import annotations

from pathlib import Path
import shutil
import subprocess

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent.parent

pytestmark = [
    pytest.mark.copier,
    pytest.mark.skipif(
        shutil.which("copier") is None,
        reason="copier CLI not installed on PATH (enforced in .github/workflows/template-test.yml)",
    ),
]


def _assert_state_resilience_contract(text: str) -> None:
    assert "## Remote State, Locking & Stateful Resource Protection" in text
    assert "use_lockfile = true" in text
    assert "DynamoDB lock tables" in text
    assert "prevent_destroy = true" in text
    assert "deletion_protection = true" in text
    assert "backup_retention_period" in text


def test_state_resilience_skill_e2e_copier_rendered(tmp_path: Path) -> None:
    dest = tmp_path / "downstream-tf"
    proc = subprocess.run(
        [
            "copier",
            "copy",
            "--defaults",
            "--vcs-ref=HEAD",
            "--data",
            "project_name=state-resilience-demo",
            "--data",
            "include_terraform=true",
            "--data",
            "aws_region=us-east-2",
            str(REPO_ROOT),
            str(dest),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        pytest.fail(f"copier copy failed: {proc.stderr}\n{proc.stdout}")

    rendered = dest / "skills" / "terraform-guardrails" / "SKILL.md"
    assert rendered.is_file()
    _assert_state_resilience_contract(rendered.read_text(encoding="utf-8"))
