"""Black-box subprocess E2E tests for offline Terraform FinOps checks in scripts/verify.py."""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
VERIFY_SCRIPT = REPO_ROOT / "scripts" / "verify.py"


def _init_temp_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    (repo / "docs" / "adr").mkdir(parents=True)
    (repo / "docs" / "adr" / "INDEX.md").write_text("# ADR Index\n", encoding="utf-8")
    (repo / "scripts").mkdir(parents=True)
    shutil.copy2(VERIFY_SCRIPT, repo / "scripts" / "verify.py")
    shutil.copy2(REPO_ROOT / "scripts" / "_harness_constants.py", repo / "scripts" / "_harness_constants.py")
    shutil.copy2(REPO_ROOT / "ruff.toml", repo / "ruff.toml")
    return repo


def _run_verify(repo: Path, extra_env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env.pop("VERIFY_STRICT_TOOLS", None)
    if extra_env:
        env.update(extra_env)
    return subprocess.run(
        [sys.executable, "scripts/verify.py"],
        cwd=repo,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def test_verify_finops_e2e_fails_closed_with_gha_annotation_and_passes_when_clean(tmp_path: Path) -> None:
    repo = _init_temp_repo(tmp_path)
    env_dir = repo / "infra" / "envs" / "prod"
    env_dir.mkdir(parents=True)
    (env_dir / "main.tf").write_text(
        """
provider "aws" {
  region = "us-east-1"
}

resource "aws_cloudwatch_log_group" "app" {
  name = "/aws/demo/app"
}

resource "aws_instance" "web" {
  instance_type = "t2.micro"
  root_block_device {
    volume_type = "gp2"
  }
}
""",
        encoding="utf-8",
    )

    fail_proc = _run_verify(repo, extra_env={"GITHUB_ACTIONS": "true"})
    assert fail_proc.returncode == 1
    assert "Terraform FinOps static validation failed" in fail_proc.stderr
    assert 'provider "aws" must declare default_tags' in fail_proc.stderr
    assert "aws_cloudwatch_log_group must set explicit retention_in_days" in fail_proc.stderr
    assert "legacy gp2 volume/storage type detected" in fail_proc.stderr
    assert "legacy instance type 't2.micro'" in fail_proc.stderr
    assert "::error title=Verification Gate Failed::Terraform FinOps static validation failed" in fail_proc.stdout

    # Remediate all four cost traps and verify clean pass
    (env_dir / "main.tf").write_text(
        """
provider "aws" {
  region = "us-east-1"
  default_tags {
    tags = {
      Project     = "demo"
      Environment = "prod"
      ManagedBy   = "terraform"
      Owner       = "platform-engineering"
    }
  }
}

resource "aws_cloudwatch_log_group" "app" {
  name              = "/aws/demo/app"
  retention_in_days = 30
}

resource "aws_instance" "web" {
  instance_type = "t4g.micro"
  root_block_device {
    volume_type = "gp3"
  }
}
""",
        encoding="utf-8",
    )

    pass_proc = _run_verify(repo)
    assert pass_proc.returncode == 0, f"stdout={pass_proc.stdout}\nstderr={pass_proc.stderr}"
    assert "[PASS] All deterministic gates succeeded." in pass_proc.stdout
