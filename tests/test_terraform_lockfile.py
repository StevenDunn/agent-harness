"""Unit tests for Terraform provider lockfile (.terraform.lock.hcl) guardrail."""

from __future__ import annotations

import importlib.util
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def _load_verify_module():
    spec = importlib.util.spec_from_file_location("verify_mod_lockfile", REPO_ROOT / "scripts" / "verify.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_validate_terraform_lockfiles_enforces_root_presence_and_forbids_modules(
    tmp_path: Path,
) -> None:
    verify = _load_verify_module()
    infra = tmp_path / "infra"

    # Root declaring required_providers without lockfile -> fails closed
    prod = infra / "envs" / "prod"
    prod.mkdir(parents=True)
    (prod / "versions.tf").write_text(
        'terraform {\n  required_providers {\n    aws = { source = "hashicorp/aws" }\n  }\n}\n',
        encoding="utf-8",
    )
    errors = verify.validate_terraform_lockfiles(infra)
    assert len(errors) == 1
    assert "missing .terraform.lock.hcl" in errors[0]
    assert "providers lock" in errors[0]

    # Adding .terraform.lock.hcl in root -> passes
    (prod / ".terraform.lock.hcl").write_text("# lockfile\n", encoding="utf-8")
    assert verify.validate_terraform_lockfiles(infra) == []

    # Minimal root without required_providers -> not falsely rejected
    minimal = infra / "bootstrap"
    minimal.mkdir(parents=True)
    (minimal / "main.tf").write_text('terraform { required_version = ">= 1.10.0" }\n', encoding="utf-8")
    assert verify.validate_terraform_lockfiles(infra) == []

    # Module committing .terraform.lock.hcl -> fails closed
    mod = infra / "modules" / "vpc"
    mod.mkdir(parents=True)
    (mod / "main.tf").write_text('terraform { required_version = ">= 1.5.0" }\n', encoding="utf-8")
    (mod / ".terraform.lock.hcl").write_text("# forbidden\n", encoding="utf-8")
    mod_errors = verify.validate_terraform_lockfiles(infra)
    assert len(mod_errors) == 1
    assert "infra/modules/" in mod_errors[0]


def test_terraform_guardrails_skill_documents_lockfile_rule() -> None:
    skill = (REPO_ROOT / "skills" / "terraform-guardrails" / "SKILL.md").read_text(encoding="utf-8")
    assert ".terraform.lock.hcl" in skill
    assert "providers lock" in skill
    assert "infra/modules/" in skill
