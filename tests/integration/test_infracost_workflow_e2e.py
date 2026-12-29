"""Higher-scope E2E tests verifying Copier-rendered Infracost gate in .github/workflows/terraform.yml."""

from __future__ import annotations

from pathlib import Path
import re
import shutil
import subprocess

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
TEMPLATE_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "terraform.yml.jinja"
SHA_USES_RE = re.compile(r"^\s*uses:\s*[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)?@[0-9a-f]{40}\b")
ANY_USES_RE = re.compile(r"^\s*uses:\s*\S+")


def _assert_infracost_contract(workflow_text: str) -> None:
    uses_lines = [line for line in workflow_text.splitlines() if ANY_USES_RE.match(line)]
    assert uses_lines
    for line in uses_lines:
        assert SHA_USES_RE.match(line), f"Action not pinned to 40-char SHA: {line.strip()}"

    assert "  infracost:" in workflow_text
    infracost_section = workflow_text.split("  infracost:", 1)[1].split("  apply:", 1)[0]
    assert "if: github.event_name == 'pull_request' && vars.ENABLE_INFRACOST == 'true'" in infracost_section
    assert "timeout-minutes: 10" in infracost_section
    assert "infracost/actions/setup@57439dfedd082925ec2ea437469312b772518f17" in infracost_section
    assert "secrets.INFRACOST_API_KEY" in infracost_section
    assert "--behavior=update" in infracost_section
    assert "vars.INFRACOST_MAX_MONTHLY_DIFF" in infracost_section
    assert "Infracost Monthly Cap Exceeded" in infracost_section
    assert "aws-actions/configure-aws-credentials" not in infracost_section
    assert "hashFiles('/tmp/" not in infracost_section


def test_infracost_workflow_e2e_copier_rendered(tmp_path: Path) -> None:
    if shutil.which("copier") is None:
        # Still verify the template directly when copier is absent locally;
        # template-test.yml exercises full Copier v9 rendering in CI.
        _assert_infracost_contract(TEMPLATE_WORKFLOW.read_text(encoding="utf-8"))
        return

    dest = tmp_path / "downstream-tf"
    proc = subprocess.run(
        [
            "copier",
            "copy",
            "--defaults",
            "--vcs-ref=HEAD",
            "--data",
            "project_name=finops-demo",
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

    rendered = dest / ".github" / "workflows" / "terraform.yml"
    assert rendered.is_file(), "Expected .github/workflows/terraform.yml to be rendered"
    text = rendered.read_text(encoding="utf-8")
    assert "{% raw" not in text and "{% endraw" not in text
    _assert_infracost_contract(text)
