"""Unit contract tests for remote state locking and stateful resource protection in SKILL.md."""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILL_MD = REPO_ROOT / "skills" / "terraform-guardrails" / "SKILL.md"


def test_terraform_skill_documents_native_s3_locking_and_stateful_protection() -> None:
    text = SKILL_MD.read_text(encoding="utf-8")

    assert "## Remote State, Locking & Stateful Resource Protection" in text
    assert "use_lockfile = true" in text
    assert "DynamoDB lock tables" in text
    assert "prevent_destroy = true" in text
    assert "deletion_protection = true" in text
    assert "backup_retention_period" in text
