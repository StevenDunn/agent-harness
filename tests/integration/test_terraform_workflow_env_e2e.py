"""Higher-scope E2E tests verifying prod environment and configurable TF_WORKING_DIR in starter workflow."""

from __future__ import annotations

from pathlib import Path
import shutil
import subprocess

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
TEMPLATE_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "terraform.yml.jinja"


def _assert_env_and_dir_contract(workflow_text: str) -> None:
    workflow_env = workflow_text.split("env:", 1)[1].split("jobs:", 1)[0]
    assert "TF_WORKING_DIR" not in workflow_env
    assert "vars." not in workflow_env

    assert workflow_text.count("TF_WORKING_DIR: ${{ vars.TF_WORKING_DIR || 'infra/envs/prod' }}") == 4
    assert workflow_text.count('- "infra/**"') == 2
    assert "infra/envs/**" not in workflow_text
    apply_section = workflow_text.split("  apply:", 1)[1].split("  drift:", 1)[0]
    assert "environment: prod" in apply_section
    assert "GITHUB_STEP_SUMMARY" in apply_section
    assert 'tf_dir = os.environ.get("TF_WORKING_DIR", "infra/envs/prod")' in workflow_text


def test_terraform_workflow_env_and_dir_e2e_copier_rendered(tmp_path: Path) -> None:
    if shutil.which("copier") is None:
        _assert_env_and_dir_contract(TEMPLATE_WORKFLOW.read_text(encoding="utf-8"))
        return

    dest = tmp_path / "downstream-tf"
    proc = subprocess.run(
        [
            "copier",
            "copy",
            "--defaults",
            "--vcs-ref=HEAD",
            "--data",
            "project_name=env-dir-demo",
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
    assert rendered.is_file()
    _assert_env_and_dir_contract(rendered.read_text(encoding="utf-8"))
