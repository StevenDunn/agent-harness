"""Black-box subprocess E2E tests for offline Terraform FinOps checks in scripts/verify.py."""

from __future__ import annotations

from pathlib import Path
import subprocess

from _e2e_helpers import run_verify, seed_minimal_repo


def _init_temp_repo(tmp_path: Path) -> Path:
    return seed_minimal_repo(tmp_path / "repo", copy_scripts=True)


def _run_verify(repo: Path, extra_env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return run_verify(repo, env_overrides=extra_env)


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
