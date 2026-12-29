"""Unit tests for offline fail-closed Terraform FinOps static checks in scripts/verify.py."""

from __future__ import annotations

import importlib.util
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def _load_verify_module():
    spec = importlib.util.spec_from_file_location("verify", REPO_ROOT / "scripts" / "verify.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_validate_terraform_finops_passes_clean_config(tmp_path: Path) -> None:
    verify = _load_verify_module()
    env_dir = tmp_path / "infra" / "envs" / "prod"
    env_dir.mkdir(parents=True)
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

# finops:ignore=retention — compliance audit archive
resource "aws_cloudwatch_log_group" "audit" {
  name = "/aws/demo/audit"
}

resource "aws_instance" "web" {
  instance_type = "t4g.micro"
  root_block_device {
    volume_type = "gp3"
  }
}

resource "aws_db_instance" "db" {
  instance_class = "db.t4g.micro"
  storage_type   = "gp3"
}
""",
        encoding="utf-8",
    )

    assert verify.validate_terraform_finops(tmp_path / "infra") == []


def test_validate_terraform_finops_catches_all_four_cost_traps(tmp_path: Path) -> None:
    verify = _load_verify_module()
    env_dir = tmp_path / "infra" / "envs" / "prod"
    env_dir.mkdir(parents=True)
    (env_dir / "bad.tf").write_text(
        """
provider "aws" {
  region = "us-east-1"
}

provider "aws" {
  alias  = "west"
  region = "us-west-2"
  default_tags {
    tags = {
      Project = "demo"
    }
  }
}

resource "aws_cloudwatch_log_group" "unbounded" {
  name = "/aws/demo/unbounded"
}

resource "aws_instance" "legacy_ec2" {
  instance_type = "t2.micro"
  root_block_device {
    volume_type = "gp2"
  }
}

resource "aws_db_instance" "legacy_rds" {
  instance_class = "db.m4.large"
  storage_type   = "gp2"
}
""",
        encoding="utf-8",
    )

    errors = verify.validate_terraform_finops(tmp_path / "infra")
    joined = "\n".join(errors)
    assert 'provider "aws" must declare default_tags' in joined
    assert "missing required keys: Environment, ManagedBy, Owner" in joined
    assert "aws_cloudwatch_log_group must set explicit retention_in_days" in joined
    assert joined.count("legacy gp2 volume/storage type detected") == 2
    assert "legacy instance type 't2.micro'" in joined
    assert "legacy instance type 'db.m4.large'" in joined


def test_validate_terraform_finops_ignores_comments(tmp_path: Path) -> None:
    verify = _load_verify_module()
    env_dir = tmp_path / "infra" / "envs" / "prod"
    env_dir.mkdir(parents=True)
    (env_dir / "comments.tf").write_text(
        """
# Avoid volume_type = "gp2" and instance_type = "t2.micro"
// Avoid storage_type = "gp2" and instance_class = "db.t2.micro"
""",
        encoding="utf-8",
    )

    assert verify.validate_terraform_finops(tmp_path / "infra") == []
