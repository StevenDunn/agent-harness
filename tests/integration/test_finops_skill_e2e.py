"""Higher-scope E2E tests verifying Copier-rendered FinOps & Cost Hygiene guidance in SKILL.md."""

from __future__ import annotations

from pathlib import Path
import shutil
import subprocess

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
SKILL_MD = REPO_ROOT / "skills" / "terraform-guardrails" / "SKILL.md"


def _assert_finops_skill_contract(text: str) -> None:
    assert "## FinOps & Cost Hygiene" in text
    assert "Gateway VPC Endpoints" in text
    assert "Graviton" in text
    assert "gp3" in text
    assert "retention_in_days" in text
    assert "## Cost Impact" in text
    assert "AWS Budgets" in text
    assert "50%" in text and "80%" in text and "100%" in text
    assert "AWS Cost Anomaly Detection" in text
    assert "Cost Allocation Tags" in text


def test_finops_skill_e2e_copier_rendered(tmp_path: Path) -> None:
    if shutil.which("copier") is None:
        # Still verify the source skill directly when copier is absent locally;
        # template-test.yml exercises full Copier v9 rendering in CI.
        _assert_finops_skill_contract(SKILL_MD.read_text(encoding="utf-8"))
        return

    dest = tmp_path / "downstream-tf"
    proc = subprocess.run(
        [
            "copier",
            "copy",
            "--defaults",
            "--vcs-ref=HEAD",
            "--data",
            "project_name=finops-skill-demo",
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
    assert rendered.is_file(), "Expected skills/terraform-guardrails/SKILL.md to be rendered"
    _assert_finops_skill_contract(rendered.read_text(encoding="utf-8"))
